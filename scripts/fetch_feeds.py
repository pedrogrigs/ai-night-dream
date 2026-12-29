#!/usr/bin/env python3
"""Fetch and curate live AI, labs, innovation & real builder project feeds into data/feeds.json."""
from __future__ import annotations

import datetime as dt
import email.utils
import html
import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

USER_AGENT = "Mozilla/5.0 (compatible; AI-Night-Dream/1.0)"
TIMEOUT = 12

RSS_SOURCES = [
    {
        "tag": "OPENAI",
        "bucket": "labs",
        "source": "OpenAI",
        "url": "https://openai.com/news/rss.xml",
        "limit": 7,
    },
    {
        "tag": "ANTHROPIC",
        "bucket": "labs",
        "source": "Anthropic News",
        "url": "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_anthropic_news.xml",
        "limit": 6,
    },
    {
        "tag": "ANTHROPIC · ENG",
        "bucket": "labs",
        "source": "Anthropic Engineering",
        "url": "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_anthropic_engineering.xml",
        "limit": 5,
    },
    {
        "tag": "GOOGLE DEEPMIND",
        "bucket": "labs",
        "source": "DeepMind",
        "url": "https://deepmind.google/blog/rss.xml",
        "limit": 6,
    },
    {
        "tag": "GOOGLE AI",
        "bucket": "labs",
        "source": "Google AI",
        "url": "https://blog.google/technology/ai/rss/",
        "limit": 6,
    },
    {
        "tag": "HUGGING FACE",
        "bucket": "projects",
        "source": "Hugging Face",
        "url": "https://huggingface.co/blog/feed.xml",
        "limit": 6,
    },
    {
        "tag": "MERCADO & IA",
        "bucket": "business",
        "source": "TechCrunch AI",
        "url": "https://techcrunch.com/category/artificial-intelligence/feed/",
        "limit": 6,
    },
    {
        "tag": "PRODUTO · LAUNCH",
        "bucket": "business",
        "source": "Product Hunt",
        "url": "https://www.producthunt.com/feed",
        "limit": 6,
    },
    {
        "tag": "IA · BUILDERS",
        "bucket": "projects",
        "source": "Simon Willison",
        "url": "https://simonwillison.net/atom/everything/",
        "limit": 5,
    },
]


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
        iso = raw.replace("Z", "+00:00")
        parsed = dt.datetime.fromisoformat(iso)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc).isoformat()
    except Exception:
        return ""


def http_get(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, application/rss+xml, application/xml, text/xml, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read().decode("utf-8", errors="ignore")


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

    for entry in entries[: cfg["limit"]]:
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

        title = clean_text(title_el.text if title_el is not None else "", max_len=115)
        summary = clean_text(desc_el.text if desc_el is not None else "", max_len=175)
        if not title:
            continue
        if summary.lower().startswith(title.lower()[:35]):
            summary = ""

        items_out.append(
            {
                "tag": cfg["tag"],
                "bucket": cfg["bucket"],
                "source": cfg["source"],
                "title": title,
                "summary": summary,
                "published": parse_date(date_el.text if date_el is not None else ""),
                "meta": "",
                "url": link,
            }
        )
    return items_out


def fetch_github_ai() -> list[dict]:
    items_out: list[dict] = []
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=45)).strftime("%Y-%m-%d")
    queries = [
        f"created:>{since} topic:ai-agents stars:>80",
        f"created:>{since} topic:llm stars:>100",
        f"created:>{since} topic:ai stars:>150",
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
            if not full or full in seen:
                continue
            seen.add(full)
            stars = repo.get("stargazers_count", 0)
            lang = repo.get("language") or "Open Source"
            desc = clean_text(repo.get("description") or "", max_len=170)
            if not desc:
                continue
            stars_str = f"{stars / 1000:.1f}k ★" if stars >= 1000 else f"{stars} ★"
            items_out.append(
                {
                    "tag": "PROJETO · GITHUB",
                    "bucket": "projects",
                    "source": "GitHub",
                    "title": full,
                    "summary": desc,
                    "published": parse_date(repo.get("pushed_at")),
                    "meta": f"{stars_str} · {lang}",
                    "url": repo.get("html_url", ""),
                }
            )
            if len(items_out) >= 8:
                return items_out
    return items_out


AI_KEYWORDS = (
    "ai", "llm", "gpt", "claude", "anthropic", "openai", "gemini", "deepmind",
    "agent", "mcp", "model", "neural", "diffusion", "rag", "prompt", "copilot",
    "saas", "automation", "workflow", "inference", "whisper", "coding", "voice",
)


def fetch_hn_projects() -> list[dict]:
    items_out: list[dict] = []
    endpoints = [
        (
            "SHOW HN · PROJETO",
            "projects",
            "https://hn.algolia.com/api/v1/search_by_date?query=LLM%20OR%20AI%20OR%20Claude%20OR%20agent&tags=show_hn&numericFilters=points>20&hitsPerPage=15",
            6,
        ),
        (
            "RADAR · HACKER NEWS",
            "business",
            "https://hn.algolia.com/api/v1/search_by_date?query=OpenAI%20OR%20Anthropic%20OR%20DeepMind%20OR%20Gemini%20OR%20Claude&tags=story&numericFilters=points>80&hitsPerPage=15",
            6,
        ),
    ]
    seen: set[str] = set()
    for tag, bucket, url, limit in endpoints:
        try:
            data = json.loads(http_get(url))
        except Exception as exc:
            print(f"[WARN] HN {tag}: {exc}")
            continue
        count = 0
        for hit in data.get("hits", []):
            title = clean_text(hit.get("title"), max_len=115)
            if not title or title.lower() in seen:
                continue
            low = title.lower()
            if not any(re.search(r"\b" + re.escape(k) + r"\b", low) for k in AI_KEYWORDS):
                continue
            clean_title = re.sub(r"^Show HN:\s*", "", title, flags=re.I)
            seen.add(low)
            pts = hit.get("points") or 0
            comments = hit.get("num_comments") or 0
            domain = ""
            if hit.get("url"):
                domain = urllib.parse.urlparse(hit["url"]).netloc.replace("www.", "")
            meta_parts = [f"{pts} pts", f"{comments} com."]
            if domain:
                meta_parts.append(domain)
            items_out.append(
                {
                    "tag": tag,
                    "bucket": bucket,
                    "source": "Hacker News",
                    "title": clean_title,
                    "summary": f"Projeto real lançado por builders na comunidade ({domain or 'Hacker News'})."
                    if bucket == "projects"
                    else f"Tendência em IA e inovação com alta discussão técnica ({domain or 'Hacker News'}).",
                    "published": parse_date(hit.get("created_at")),
                    "meta": " · ".join(meta_parts),
                    "url": hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}",
                }
            )
            count += 1
            if count >= limit:
                break
    return items_out


def interleave(items: list[dict]) -> list[dict]:
    """Balance labs, real projects, and AI business/market so rotation stays diverse."""
    by_source: dict[str, list[dict]] = {}
    for item in items:
        by_source.setdefault(item["source"], []).append(item)

    for src_items in by_source.values():
        src_items.sort(key=lambda x: x.get("published") or "", reverse=True)

    order = [
        "OpenAI",
        "GitHub",
        "Anthropic News",
        "Product Hunt",
        "DeepMind",
        "Hacker News",
        "Anthropic Engineering",
        "Google AI",
        "Simon Willison",
        "Hugging Face",
        "TechCrunch AI",
    ]
    result: list[dict] = []
    seen_titles: set[str] = set()
    max_rounds = 8
    for _ in range(max_rounds):
        added_any = False
        for src in order:
            queue = by_source.get(src)
            while queue:
                cand = queue.pop(0)
                key = cand["title"].lower()[:60]
                if key in seen_titles:
                    continue
                seen_titles.add(key)
                result.append(cand)
                added_any = True
                break
        if not added_any:
            break
    return result[:48]


def main() -> None:
    all_items: list[dict] = []
    for cfg in RSS_SOURCES:
        all_items.extend(fetch_rss(cfg))
    all_items.extend(fetch_github_ai())
    all_items.extend(fetch_hn_projects())

    curated = interleave(all_items)
    payload = {
        "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "count": len(curated),
        "items": curated,
    }

    out_path = Path(__file__).resolve().parent.parent / "data" / "feeds.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(curated)} curated items to {out_path}")


if __name__ == "__main__":
    main()
