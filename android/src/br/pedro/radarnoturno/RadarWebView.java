package br.pedro.radarnoturno;

import android.annotation.SuppressLint;
import android.content.Context;
import android.graphics.Color;
import android.view.KeyEvent;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

public final class RadarWebView {
    public static final String TARGET_URL = "https://pedrogrigs.github.io/ai-night-dream/";

    private RadarWebView() {}

    @SuppressLint("SetJavaScriptEnabled")
    public static WebView create(Context context) {
        WebView webView = new WebView(context);
        webView.setBackgroundColor(Color.BLACK);
        webView.setFocusable(false);
        webView.setFocusableInTouchMode(false);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);
        settings.setMediaPlaybackRequiresUserGesture(false);

        webView.setWebViewClient(new WebViewClient());
        webView.loadUrl(TARGET_URL);
        return webView;
    }

    /**
     * Handles Xiaomi / Android TV D-pad keys inside the screensaver and app.
     * Returns true if handled, false if caller should handle (e.g. Back/Home/Volume).
     */
    public static boolean handleRemoteKey(WebView webView, KeyEvent event, Runnable onExit) {
        if (event.getAction() != KeyEvent.ACTION_DOWN) {
            int code = event.getKeyCode();
            return code == KeyEvent.KEYCODE_DPAD_RIGHT
                || code == KeyEvent.KEYCODE_DPAD_LEFT
                || code == KeyEvent.KEYCODE_DPAD_UP
                || code == KeyEvent.KEYCODE_DPAD_DOWN
                || code == KeyEvent.KEYCODE_DPAD_CENTER
                || code == KeyEvent.KEYCODE_ENTER;
        }
        String action = null;
        switch (event.getKeyCode()) {
            case KeyEvent.KEYCODE_DPAD_RIGHT:
            case KeyEvent.KEYCODE_MEDIA_NEXT:
                action = "next";
                break;
            case KeyEvent.KEYCODE_DPAD_LEFT:
            case KeyEvent.KEYCODE_MEDIA_PREVIOUS:
                action = "prev";
                break;
            case KeyEvent.KEYCODE_DPAD_CENTER:
            case KeyEvent.KEYCODE_ENTER:
            case KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE:
                action = "pause";
                break;
            case KeyEvent.KEYCODE_DPAD_UP:
                action = "dimUp";
                break;
            case KeyEvent.KEYCODE_DPAD_DOWN:
                action = "dimDown";
                break;
            case KeyEvent.KEYCODE_BACK:
            case KeyEvent.KEYCODE_ESCAPE:
                if (onExit != null) {
                    onExit.run();
                    return true;
                }
                return false;
            default:
                return false;
        }
        if (webView != null) {
            webView.evaluateJavascript("window.tvControl && window.tvControl('" + action + "');", null);
        }
        return true;
    }
}
