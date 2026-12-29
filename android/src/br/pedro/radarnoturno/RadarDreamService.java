package br.pedro.radarnoturno;

import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.service.dreams.DreamService;
import android.view.KeyEvent;
import android.webkit.WebView;

public class RadarDreamService extends DreamService {
    private WebView webView;

    @Override
    public void onAttachedToWindow() {
        super.onAttachedToWindow();
        setInteractive(true);
        setFullscreen(true);
        setScreenBright(false);
        if (getWindow() != null) {
            getWindow().setBackgroundDrawable(new ColorDrawable(Color.BLACK));
        }
        webView = RadarWebView.create(this);
        setContentView(webView);
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        if (RadarWebView.handleRemoteKey(webView, event, this::finish)) {
            return true;
        }
        return super.dispatchKeyEvent(event);
    }

    @Override
    public void onDreamingStarted() {
        super.onDreamingStarted();
        if (webView != null) {
            webView.onResume();
        }
    }

    @Override
    public void onDreamingStopped() {
        super.onDreamingStopped();
        if (webView != null) {
            webView.onPause();
        }
    }

    @Override
    public void onDetachedFromWindow() {
        super.onDetachedFromWindow();
        if (webView != null) {
            webView.destroy();
            webView = null;
        }
    }
}
