package app.codepulse.mobile;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.KeyEvent;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

public class MainActivity extends Activity {
    private static final String DEFAULT_URL = "https://codepulse-app-ten.vercel.app";
    private WebView web;
    private String startUrl = DEFAULT_URL;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setStatusBarColor(0xFF080B09);
        getWindow().setNavigationBarColor(0xFF080B09);
        getWindow().getDecorView().setBackgroundColor(0xFF080B09);
        if (getIntent() != null && getIntent().getDataString() != null) {
            startUrl = getIntent().getDataString();
        }
        web = new WebView(this);
        web.setBackgroundColor(0xFF080B09);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                if (isInternal(url)) {
                    return false;
                }
                openExternal(url);
                return true;
            }
        });
        setContentView(web);
        if (savedInstanceState != null) {
            web.restoreState(savedInstanceState);
        } else {
            web.loadUrl(startUrl);
        }
    }

    private boolean isInternal(String url) {
        try {
            Uri target = Uri.parse(url);
            Uri start = Uri.parse(startUrl);
            return target.getScheme() != null
                && target.getHost() != null
                && target.getScheme().equalsIgnoreCase(start.getScheme())
                && target.getHost().equalsIgnoreCase(start.getHost());
        } catch (Exception e) {
            return false;
        }
    }

    private void openExternal(String url) {
        try {
            Uri uri = Uri.parse(url);
            String scheme = uri.getScheme();
            if ("http".equalsIgnoreCase(scheme) || "https".equalsIgnoreCase(scheme) || "mailto".equalsIgnoreCase(scheme)) {
                startActivity(new Intent(Intent.ACTION_VIEW, uri));
            }
        } catch (Exception e) {
            // Ignore links that no installed app can open.
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        web.saveState(outState);
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK && web != null && web.canGoBack()) {
            web.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
