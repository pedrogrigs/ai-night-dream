#!/usr/bin/env python3
"""Curate high-signal AI, labs, innovation & real builder opportunities in PT-BR."""
from __future__ import annotations

import datetime as dt
import email.utils
import html
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

USER_AGENT = "Mozilla/5.0 (compatible; RadarNoturno/2.0)"
TIMEOUT = 12

RSS_SOURCES = [
    {
        "source": "OpenAI",
        "kind": "lab",
        "url": "https://openai.com/news/rss.xml",
        "limit": 10,
    },
    {
        "source": "Anthropic",
        "kind": "lab",
        "url": "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_anthropic_news.xml",
        "limit": 10,
    },
    {
        "source": "Anthropic Eng",
        "kind": "research",
        "url": "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_anthropic_engineering.xml",
        "limit": 8,
    },
    {
        "source": "Google DeepMind",
        "kind": "lab",
        "url": "https://deepmind.google/blog/rss.xml",
        "limit": 10,
    },
    {
        "source": "Google AI",
        "kind": "lab",
        "url": "https://blog.google/technology/ai/rss/",
        "limit": 10,
    },
    {
        "source": "Hugging Face",
        "kind": "research",
        "url": "https://huggingface.co/blog/feed.xml",
        "limit": 8,
    },
    {
        "source": "TechCrunch AI",
        "kind": "market",
        "url": "https://techcrunch.com/category/artificial-intelligence/feed/",
        "limit": 10,
    },
    {
        "source": "Simon Willison",
        "kind": "research",
        "url": "https://simonwillison.net/atom/everything/",
        "limit": 8,
    },
]

# Reject consumer fluff, lifestyle, HR/PR noise, and generic listicles
NOISE_PATTERNS = [
    r"resolutions",
    r"gift guide",
    r"holiday",
    r"word-guessing",
    r"crossword",
    r"podcast",
    r"webinar",
    r"hiring",
    r"careers",
    r"ways to stick",
    r"tips and prompts of 202",
    r"horoscope",
    r"letter from our ceo",
    r"diversity report",
    r"don't post generated",
    r"sonnet for another machine",
    r"anticapitalist|anti-capitalist|poets",
    r"north korean|cyber alert|ransomware",
    r"^quoting ",
]

AI_TECH_RE = re.compile(
    r"\b(ai|llm|gpt|claude|anthropic|openai|gemini|deepmind|agent|agentic|mcp|model|models|"
    r"neural|diffusion|rag|inference|reasoning|benchmark|voice|video|coding|code|api|sdk|"
    r"workflow|automation|saas|open[- ]source|open[- ]weights|gpu|rust|token|prompt|copilot|"
    r"local|multimodal|robot|robotics|vision|finetun|fine-tun|distill|drafter|quantiz|eval|startup|funding)\b",
    re.I,
)

OPPORTUNITY_RE = re.compile(
    r"\b(api|sdk|saas|workflow|automation|agent|agentic|mcp|voice|financial|business|enterprise|"
    r"launch|introducing|funding|raises|revenue|monetiz|marketplace|builder|no-code|copilot|"
    r"platform|editor|faster|cheaper|open[- ]weights|free|pricing|realtime|phone|whatsapp|video)\b",
    re.I,
)

RESEARCH_RE = re.compile(
    r"\b(engineering|migrating|architecture|eval|evaluation|benchmark|paper|safeguard|cryptanalysis|"
    r"drafter|inference|quantiz|rete|rag|rust|compiler|kernel|weights|training|alignment|"
    r"constitution|self-improvement|sim|isaac|algorithm|protocol|spec)\b",
    re.I,
)

_translate_cache: dict[str, str] = {}


def clean_text(raw: str | None, max_len: int = 190) -> str:
    if not raw:
        return ""
    text = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", raw, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        cut = text[: max_len - 1].rsplit(" ", 1)[0]
        text = cut.rstrip(".,;:- ") + "…"
    return text


def is_noise(title: str, summary: str) -> bool:
    blob = f"{title} {summary}".lower()
    for pat in NOISE_PATTERNS:
        if re.search(pat, blob):
            return True
    return False


def parse_date(raw: str | None) -> str:
    if not raw:
        return ""
    raw = raw.strip()
    try:
        parsed = email.utils.parsedate_to_datetime(raw)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc).isoformat()
    except Exception:
        pass
    try:
        parsed = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc).isoformat()
    except Exception:
        return ""


def http_get(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "application/json, application/rss+xml, application/xml, text/xml, */*",
            "Accept-Encoding": "identity",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def translate_pt(text: str) -> str:
    """Translate concise English headline/summary to natural PT-BR without paid APIs."""
    text = text.strip()
    if not text:
        return ""
    if text in _translate_cache:
        return _translate_cache[text]
    try:
        q = urllib.parse.quote(text)
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=pt&dt=t&q={q}"
        raw = http_get(url)
        data = json.loads(raw)
        translated = "".join(part[0] for part in data[0] if part and part[0])
        translated = clean_pt_terms(translated)
        _translate_cache[text] = translated
        return translated
    except Exception:
        return text


def clean_pt_terms(text: str) -> str:
    text = text.replace("\u200b", "").replace("\ufeff", "")
    replacements = [
        (r"\bAntrópico\b", "Anthropic"),
        (r"\bantrópico\b", "Anthropic"),
        (r"\bde código aberto\b", "open-source"),
        (r"\bcódigo aberto\b", "open-source"),
        (r"\bCódigo aberto\b", "Open-source"),
        (r"\bde open-source\b", "open-source"),
        (r"\bfluxo de trabalho\b", "workflow"),
        (r"\bfluxos de trabalho\b", "workflows"),
        (r"\baprendizado de máquina\b", "machine learning"),
        (r"\binteligência artificial\b", "IA"),
        (r"\bInteligência artificial\b", "IA"),
        (r"\bInteligência Artificial\b", "IA"),
        (r"\bGrandes Modelos de Linguagem\b", "LLMs"),
        (r"\bgrandes modelos de linguagem\b", "LLMs"),
        (r"\s+([.,:;])", r"\1"),
    ]
    out = text
    for pat, repl in replacements:
        out = re.sub(pat, repl, out)
    return re.sub(r"\s+", " ", out).strip()


def classify_lens(source: str, kind: str, title: str, summary: str) -> str:
    blob = f"{title} {summary}"
    if kind == "project":
        return "Projeto real"
    if kind == "opportunity" or (kind == "market" and OPPORTUNITY_RE.search(blob)):
        return "Oportunidade"
    if kind == "research" or RESEARCH_RE.search(blob):
        return "Bom pesquisar"
    if OPPORTUNITY_RE.search(blob) and source in ("OpenAI", "Anthropic", "Google AI", "Google DeepMind", "Hugging Face"):
        return "Oportunidade"
    return "Bom saber"


def fetch_rss(cfg: dict) -> list[dict]:
    items_out: list[dict] = []
    try:
        xml_str = http_get(cfg["url"])
        root = ET.fromstring(xml_str)
    except Exception as exc:
        print(f"[WARN] RSS {cfg['source']}: {exc}")
        return items_out

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    entries = root.findall(".//item")
    is_atom = False
    if not entries:
        entries = root.findall(".//atom:entry", ns)
        is_atom = True

    for entry in entries:
        if len(items_out) >= cfg["limit"]:
            break
        if is_atom:
            title_el = entry.find("atom:title", ns)
            desc_el = entry.find("atom:summary", ns) or entry.find("atom:content", ns)
            date_el = entry.find("atom:updated", ns) or entry.find("atom:published", ns)
            link_el = entry.find("atom:link", ns)
            link = link_el.attrib.get("href", "") if link_el is not None else ""
        else:
            title_el = entry.find("title")
            desc_el = entry.find("description")
            if desc_el is None:
                desc_el = entry.find("{http://purl.org/rss/1.0/modules/content/}encoded")
            date_el = entry.find("pubDate")
            if date_el is None:
                date_el = entry.find("{http://purl.org/dc/elements/1.1/}date")
            link_el = entry.find("link")
            link = (link_el.text or "").strip() if link_el is not None else ""

        raw_title = clean_text(title_el.text if title_el is not None else "", max_len=110)
        raw_summary = clean_text(desc_el.text if desc_el is not None else "", max_len=175)
        if not raw_title or is_noise(raw_title, raw_summary):
            continue
        if cfg["source"] in ("Simon Willison", "TechCrunch AI") and len(raw_summary) < 35:
            continue
        if cfg["source"] in ("Google AI", "TechCrunch AI", "Simon Willison") and not AI_TECH_RE.search(f"{raw_title} {raw_summary}"):
            continue
        if raw_summary.lower().startswith(raw_title.lower()[:32]):
            raw_summary = ""

        lens = classify_lens(cfg["source"], cfg["kind"], raw_title, raw_summary)
        items_out.append(
            {
                "lens": lens,
                "source": cfg["source"],
                "raw_title": raw_title,
                "raw_summary": raw_summary,
                "published": parse_date(date_el.text if date_el is not None else ""),
                "metric": "",
                "url": link,
                "keep_title": False,
            }
        )
    return items_out


def fetch_github_ai() -> list[dict]:
    items_out: list[dict] = []
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=45)).strftime("%Y-%m-%d")
    queries = [
        f"created:>{since} topic:ai-agents stars:>120",
        f"created:>{since} topic:llm stars:>200",
        f"created:>{since} topic:mcp stars:>80",
    ]
    seen: set[str] = set()
    for q in queries:
        url = (
            "https://api.github.com/search/repositories?q="
            + urllib.parse.quote(q)
            + "&sort=stars&order=desc&per_page=6"
        )
        try:
            data = json.loads(http_get(url))
        except Exception as exc:
            print(f"[WARN] GitHub query: {exc}")
            continue
        for repo in data.get("items", []):
            full = repo.get("full_name", "")
            desc = clean_text(repo.get("description") or "", max_len=165)
            if not full or full in seen or not desc:
                continue
            # Keep only Latin-script readable descriptions
            ascii_ratio = sum(1 for c in desc if ord(c) < 128) / max(1, len(desc))
            if ascii_ratio < 0.75:
                continue
            seen.add(full)
            stars = repo.get("stargazers_count", 0)
            lang = repo.get("language") or "Open-source"
            stars_str = f"{stars / 1000:.1f} mil estrelas" if stars >= 1000 else f"{stars} estrelas"
            items_out.append(
                {
                    "lens": "Projeto real",
                    "source": "GitHub",
                    "raw_title": full,
                    "raw_summary": desc,
                    "published": parse_date(repo.get("pushed_at")),
                    "metric": f"{stars_str} · {lang}",
                    "url": repo.get("html_url", ""),
                    "keep_title": True,
                }
            )
            if len(items_out) >= 8:
                return items_out
    return items_out


def fetch_hn_projects() -> list[dict]:
    items_out: list[dict] = []
    endpoints = [
        (
            "project",
            "https://hn.algolia.com/api/v1/search_by_date?query=AI%20OR%20LLM%20OR%20Claude%20OR%20agent&tags=show_hn&numericFilters=points>25&hitsPerPage=15",
            6,
        ),
        (
            "research",
            "https://hn.algolia.com/api/v1/search_by_date?query=OpenAI%20OR%20Anthropic%20OR%20DeepMind%20OR%20Gemini%20OR%20Claude&tags=story&numericFilters=points>100&hitsPerPage=15",
            6,
        ),
    ]
    seen: set[str] = set()
    for kind, url, limit in endpoints:
        try:
            data = json.loads(http_get(url))
        except Exception as exc:
            print(f"[WARN] HN {kind}: {exc}")
            continue
        count = 0
        for hit in data.get("hits", []):
            raw_title = clean_text(hit.get("title"), max_len=115)
            if not raw_title or is_noise(raw_title, ""):
                continue
            if not AI_TECH_RE.search(raw_title):
                continue
            clean_title = re.sub(r"^Show HN:\s*", "", raw_title, flags=re.I)
            key = clean_title.lower()
            if key in seen:
                continue
            seen.add(key)
            pts = hit.get("points") or 0
            comments = hit.get("num_comments") or 0
            domain = ""
            if hit.get("url"):
                domain = urllib.parse.urlparse(hit["url"]).netloc.replace("www.", "")
            # Split "Name – description" if Show HN already carries a real description
            title_part = clean_title
            summary_part = ""
            for sep in (" – ", " — ", " - ", ": "):
                if sep in clean_title and len(clean_title.split(sep, 1)[0]) <= 36:
                    a, b = clean_title.split(sep, 1)
                    if len(b) >= 18:
                        title_part, summary_part = a.strip(), b.strip()
                        break
            lens = classify_lens("Hacker News", kind, clean_title, summary_part)
            metric_parts = [f"{pts} pontos", f"{comments} comentários"]
            if domain:
                metric_parts.append(domain)
            items_out.append(
                {
                    "lens": lens,
                    "source": "Show HN" if kind == "project" else "Hacker News",
                    "raw_title": title_part,
                    "raw_summary": summary_part,
                    "published": parse_date(hit.get("created_at")),
                    "metric": " · ".join(metric_parts),
                    "url": hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}",
                    "keep_title": False,
                }
            )
            count += 1
            if count >= limit:
                break
    return items_out


SOURCE_PRIORITY = {
    "OpenAI": 0,
    "Anthropic": 0,
    "Google DeepMind": 0,
    "GitHub": 0,
    "Anthropic Eng": 1,
    "Hugging Face": 1,
    "Show HN": 1,
    "Google AI": 2,
    "Simon Willison": 2,
    "Hacker News": 2,
    "TechCrunch AI": 3,
}


def interleave_by_lens(items: list[dict]) -> list[dict]:
    """Rotate cleanly across Oportunidade -> Projeto real -> Bom saber -> Bom pesquisar."""
    buckets: dict[str, list[dict]] = {
        "Oportunidade": [],
        "Projeto real": [],
        "Bom saber": [],
        "Bom pesquisar": [],
    }
    for it in items:
        buckets.setdefault(it["lens"], []).append(it)

    for b in buckets.values():
        b.sort(key=lambda x: (SOURCE_PRIORITY.get(x["source"], 5), -(dt.datetime.fromisoformat(x["published"]).timestamp() if x.get("published") else 0)))

    order = ["Oportunidade", "Projeto real", "Bom saber", "Bom pesquisar"]
    chosen: list[dict] = []
    seen: set[str] = set()
    for _ in range(12):
        added = False
        for lens in order:
            q = buckets.get(lens, [])
            while q:
                cand = q.pop(0)
                k = cand["raw_title"].lower()[:50]
                if k in seen:
                    continue
                seen.add(k)
                chosen.append(cand)
                added = True
                break
        if not added:
            break
    return chosen[:32]


def localize_items(items: list[dict]) -> list[dict]:
    localized: list[dict] = []
    for it in items:
        if it["keep_title"]:
            title_pt = it["raw_title"]
        else:
            title_pt = translate_pt(it["raw_title"]).rstrip(".")
        summary_pt = translate_pt(it["raw_summary"]) if it["raw_summary"] else ""
        # Shorten cleanly without trailing clutter
        if len(title_pt) > 96:
            title_pt = title_pt[:95].rsplit(" ", 1)[0].rstrip(".,;:- ") + "…"
        if len(summary_pt) > 170:
            summary_pt = summary_pt[:169].rsplit(" ", 1)[0].rstrip(".,;:- ") + "…"

        localized.append(
            {
                "lens": it["lens"],
                "source": it["source"],
                "title": title_pt,
                "original_title": it["raw_title"] if not it["keep_title"] else "",
                "summary": summary_pt,
                "published": it["published"],
                "metric": it["metric"],
                "url": it["url"],
            }
        )
        time.sleep(0.05)
    return localized


def main() -> None:
    raw_items: list[dict] = []
    for cfg in RSS_SOURCES:
        raw_items.extend(fetch_rss(cfg))
    raw_items.extend(fetch_github_ai())
    raw_items.extend(fetch_hn_projects())

    curated = interleave_by_lens(raw_items)
    localized = localize_items(curated)

    payload = {
        "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "count": len(localized),
        "items": localized,
    }

    out_path = Path(__file__).resolve().parent.parent / "data" / "feeds.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(localized)} localized curated items to {out_path}")


if __name__ == "__main__":
    main()
