package app.codepulse.mobile;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.DownloadManager;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.drawable.Icon;
import android.net.ConnectivityManager;
import android.net.NetworkInfo;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.DownloadListener;
import android.webkit.JavascriptInterface;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class MainActivity extends Activity implements SyncManager.Host {
    private static final String DEFAULT_URL = "https://codepulse-app-ten.vercel.app";
    private static final String DEFAULT_API = "https://codepulse-api-chi.vercel.app/api";
    private static final int BG = 0xFF080B09;
    private static final int GREEN = 0xFF4ADE80;

    private WebView web;
    private NativeStore store;
    private Notifier notifier;
    private Updater updater;
    private SyncManager sync;
    private final Handler main = new Handler(Looper.getMainLooper());
    private String version = "1.3.0";
    private String siteRoot;
    private String startUrl;
    private String apiBase;
    private String userScript;

    private LinearLayout noticeBar;
    private TextView noticeText;
    private Button noticeOpen;
    private String noticeRoute = "";
    private LinearLayout offlineBar;
    private TextView offlineText;
    private LinearLayout updateBar;
    private TextView updateText;

    private boolean networkAvailable = true;
    private boolean offlineByFailure = false;
    private boolean mainFrameError = false;
    private String lastSiteUrl = "";
    private String notifiedUpdateVersion = "";
    private boolean receiverRegistered = false;
    private boolean loadingOfflineFallback = false;
    private boolean showingOfflineFallback = false;
    private static final int LOCK_REQUEST_CODE = 7402;
    private boolean appUnlocked = false;
    private boolean lockPromptActive = false;

    private final BroadcastReceiver networkReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            boolean now = computeOnline();
            if (now == networkAvailable) return;
            networkAvailable = now;
            onNetworkChanged();
        }
    };

    private final Runnable pollTick = new Runnable() {
        @Override
        public void run() {
            if (sync != null) sync.poll();
            if (notifier != null) notifier.tickDailyReminder();
            main.postDelayed(this, 15000L);
        }
    };

    private final Runnable syncTick = new Runnable() {
        @Override
        public void run() {
            if (sync != null && networkAvailable && store.getBool("offline_sync", true)) {
                sync.sync(null);
            }
            main.postDelayed(this, 300000L);
        }
    };

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        getWindow().getDecorView().setBackgroundColor(BG);

        PackageManager pm = getPackageManager();
        try {
            PackageInfo info = pm.getPackageInfo(getPackageName(), 0);
            if (info.versionName != null) version = info.versionName;
        } catch (Exception ignored) {
            // Use the default version.
        }

        Uri parsed = Uri.parse(DEFAULT_URL);
        siteRoot = parsed.getScheme() + "://" + parsed.getHost();
        apiBase = DEFAULT_API;

        store = new NativeStore(this);
        notifier = new Notifier(this, store);
        sync = new SyncManager(store, notifier, this);
        updater = new Updater(getApplicationContext(), store, notifier, siteRoot, version, new Updater.Listener() {
            @Override
            public void onUpdateChanged() {
                updateBars();
                if (updater.isAvailable()) {
                    String latest = updater.toJson().optString("latest", "");
                    if (!latest.isEmpty() && !latest.equals(notifiedUpdateVersion) && !updater.isDownloading()) {
                        notifiedUpdateVersion = latest;
                        notifier.notifyRoute("/settings?tab=application", 5000, "CODEPULSE update available",
                                "Version " + latest + " is available. Open Application settings to download it.",
                                Notifier.CHANNEL_UPDATES);
                    }
                }
            }
        });
        userScript = buildUserScript();

        buildUi();
        setupWebView();
        buildShortcuts();
        syncBackgroundService();
        ClosedReminders.schedule(this, store);

        networkAvailable = computeOnline();
        lastSiteUrl = store.getString("last_site_url", "");
        startUrl = DEFAULT_URL;

        String route = routeFromIntent(getIntent());
        if (savedInstanceState != null) {
            if (web.restoreState(savedInstanceState) == null) {
                web.loadUrl(route != null ? siteRoot + route : startUrl);
            }
        } else if (route != null) {
            web.loadUrl(siteRoot + route);
        } else if (!lastSiteUrl.isEmpty() && isInternal(lastSiteUrl)) {
            web.loadUrl(lastSiteUrl);
        } else {
            web.loadUrl(startUrl);
        }

        try {
            registerReceiver(networkReceiver, new IntentFilter(ConnectivityManager.CONNECTIVITY_ACTION));
            receiverRegistered = true;
        } catch (Exception ignored) {
            // Network changes are still checked on resume and on timers.
        }

        main.postDelayed(new Runnable() {
            @Override
            public void run() {
                if (store.getBool("auto_update", true) && !updater.isChecked()) updater.check(false, null);
            }
        }, 4000L);
        main.postDelayed(pollTick, 5000L);
        main.postDelayed(syncTick, 300000L);
        updateBars();
    }

    // ---------- user interface ----------

    private int dp(int value) {
        return Math.round(getResources().getDisplayMetrics().density * value);
    }

    private Button barButton(String label, int color) {
        Button button = new Button(this);
        button.setText(label);
        button.setTextSize(12);
        button.setTextColor(GREEN);
        button.setBackgroundColor(0xFF1B3A29);
        button.setAllCaps(false);
        button.setPadding(dp(10), dp(2), dp(10), dp(2));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.setMargins(dp(4), 0, 0, 0);
        button.setLayoutParams(params);
        button.setMinHeight(0);
        button.setMinimumHeight(0);
        button.setMinWidth(0);
        button.setMinimumWidth(0);
        return button;
    }

    private TextView barText(int color) {
        TextView text = new TextView(this);
        text.setTextColor(color);
        text.setTextSize(12);
        text.setGravity(Gravity.CENTER_VERTICAL);
        text.setPadding(dp(12), dp(8), dp(6), dp(8));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        text.setLayoutParams(params);
        return text;
    }

    private void buildUi() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BG);

        noticeBar = new LinearLayout(this);
        noticeBar.setOrientation(LinearLayout.HORIZONTAL);
        noticeBar.setBackgroundColor(0xFF12281B);
        noticeBar.setGravity(Gravity.CENTER_VERTICAL);
        noticeBar.setPadding(dp(4), dp(4), dp(4), dp(4));
        noticeText = barText(GREEN);
        noticeBar.addView(noticeText);
        noticeOpen = barButton("Open", GREEN);
        noticeOpen.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                String route = noticeRoute;
                noticeBar.setVisibility(View.GONE);
                if (route != null && !route.isEmpty()) navigateTo(route);
            }
        });
        noticeBar.addView(noticeOpen);
        Button noticeClose = barButton("Close", GREEN);
        noticeClose.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                noticeBar.setVisibility(View.GONE);
            }
        });
        noticeBar.addView(noticeClose);
        noticeBar.setVisibility(View.GONE);
        root.addView(noticeBar);

        offlineBar = new LinearLayout(this);
        offlineBar.setOrientation(LinearLayout.HORIZONTAL);
        offlineBar.setBackgroundColor(0xFF2B230D);
        offlineBar.setGravity(Gravity.CENTER);
        offlineBar.setPadding(dp(4), dp(4), dp(4), dp(4));
        offlineText = barText(0xFFE8C878);
        offlineText.setGravity(Gravity.CENTER);
        offlineBar.addView(offlineText);
        offlineBar.setVisibility(View.GONE);
        root.addView(offlineBar);

        updateBar = new LinearLayout(this);
        updateBar.setOrientation(LinearLayout.HORIZONTAL);
        updateBar.setBackgroundColor(0xFF12281B);
        updateBar.setGravity(Gravity.CENTER_VERTICAL);
        updateBar.setPadding(dp(4), dp(4), dp(4), dp(4));
        updateText = barText(GREEN);
        updateBar.addView(updateText);
        Button updateBtn = barButton("Update", GREEN);
        updateBtn.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                navigateTo("/settings?tab=application");
            }
        });
        updateBar.addView(updateBtn);
        Button updateClose = barButton("Close", GREEN);
        updateClose.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                updateBar.setVisibility(View.GONE);
            }
        });
        updateBar.addView(updateClose);
        updateBar.setVisibility(View.GONE);
        root.addView(updateBar);

        web = new WebView(this);
        web.setBackgroundColor(BG);
        web.setLayoutParams(new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        root.addView(web);
        setContentView(root);
    }

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    private void setupWebView() {
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setSupportZoom(false);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(true);
        if (Build.VERSION.SDK_INT >= 21) settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);

        web.addJavascriptInterface(new Host(), "CodePulseHost");

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                if (isInternal(url)) return false;
                openExternal(url);
                return true;
            }

            @Override
            public void onPageStarted(WebView view, String url, Bitmap favicon) {
                if (isOfflineFallbackUrl(url) && (loadingOfflineFallback || showingOfflineFallback)) return;
                loadingOfflineFallback = false;
                showingOfflineFallback = false;
                mainFrameError = false;
                if (url != null && (url.startsWith("http://") || url.startsWith("https://"))) {
                    evalJs(userScript);
                }
            }

            @Override
            public void onPageCommitVisible(WebView view, String url) {
                if (url != null && (url.startsWith("http://") || url.startsWith("https://"))) {
                    evalJs(userScript);
                }
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                if (loadingOfflineFallback && isOfflineFallbackUrl(url)) {
                    loadingOfflineFallback = false;
                    showingOfflineFallback = true;
                    offlineByFailure = true;
                    updateBars();
                    return;
                }
                if (showingOfflineFallback && isOfflineFallbackUrl(url)) {
                    offlineByFailure = true;
                    updateBars();
                    return;
                }
                if (mainFrameError) {
                    mainFrameError = false;
                    offlineByFailure = true;
                    updateBars();
                    showOfflineFallback(view);
                    return;
                }
                loadingOfflineFallback = false;
                showingOfflineFallback = false;
                offlineByFailure = false;
                if (url != null && isInternal(url)) {
                    lastSiteUrl = url;
                    store.setString("last_site_url", url);
                }
                evalJs(userScript);
                readLanguage();
                updateBars();
                sync.poll();
                if (!sync.hasInitialSyncDone() && store.getBool("offline_sync", true)) {
                    sync.setInitialSyncDone();
                    sync.sync(null);
                }
            }

            @Override
            public void onReceivedError(WebView view, int errorCode, String description, String failingUrl) {
                if (failingUrl == null || !isInternal(failingUrl)) return;
                mainFrameError = true;
                offlineByFailure = true;
                updateBars();
            }
        });
        web.setWebChromeClient(new WebChromeClient());
        web.setDownloadListener(new DownloadListener() {
            @Override
            public void onDownloadStart(String url, String userAgent, String contentDisposition, String mimeType, long contentLength) {
                startDownload(url, contentDisposition, mimeType);
            }
        });
    }

    private void startDownload(String url, String contentDisposition, String mimeType) {
        if (url == null || !(url.startsWith("http://") || url.startsWith("https://"))) {
            Toast.makeText(this, "This download type is not supported by the app.", Toast.LENGTH_LONG).show();
            return;
        }
        try {
            String name = URLUtil.guessFileName(url, contentDisposition, mimeType);
            DownloadManager.Request request = new DownloadManager.Request(Uri.parse(url));
            String cookie = CookieManager.getInstance().getCookie(url);
            if (cookie != null && !cookie.isEmpty()) request.addRequestHeader("Cookie", cookie);
            request.setMimeType(mimeType);
            request.setTitle(name);
            request.setDescription("CODEPULSE download");
            request.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            request.setDestinationInExternalFilesDir(this, Environment.DIRECTORY_DOWNLOADS, name);
            DownloadManager manager = (DownloadManager) getSystemService(DOWNLOAD_SERVICE);
            if (manager == null) throw new IllegalStateException("Download manager is not available");
            manager.enqueue(request);
            showNotice("Download started: " + name, "");
        } catch (Exception e) {
            showNotice("The download could not start: " + e.getMessage(), "");
        }
    }

    private void showNotice(String message, String route) {
        noticeText.setText(message == null ? "" : message);
        noticeRoute = route == null ? "" : route;
        noticeOpen.setVisibility(noticeRoute.isEmpty() ? View.GONE : View.VISIBLE);
        noticeBar.setVisibility(View.VISIBLE);
        main.removeCallbacks(noticeHide);
        main.postDelayed(noticeHide, 8000L);
    }

    private final Runnable noticeHide = new Runnable() {
        @Override
        public void run() {
            if (noticeBar != null) noticeBar.setVisibility(View.GONE);
        }
    };

    private void updateBars() {
        if (offlineBar == null) return;
        boolean fallback = offlineByFailure;
        if (!fallback) {
            offlineBar.setVisibility(View.GONE);
        } else {
            String when = formatSyncTime(store.lastSync());
            String text = "You are offline";
            if (!when.isEmpty()) text += " · Data from the last sync: " + when;
            offlineText.setText(text);
            offlineBar.setVisibility(showingOfflineFallback ? View.GONE : View.VISIBLE);
        }
        if (updater != null && updater.isChecked() && updater.isAvailable()) {
            JSONObject update = updater.toJson();
            updateText.setText(update.optBoolean("mandatory", false)
                    ? "A required CODEPULSE update is available."
                    : "A new CODEPULSE version is available.");
            updateBar.setVisibility(View.VISIBLE);
        } else {
            updateBar.setVisibility(View.GONE);
        }
    }

    private String formatSyncTime(String stamp) {
        if (stamp == null || stamp.isEmpty()) return "";
        try {
            long ms = NativeStore.parseIso(stamp);
            if (ms <= 0) return stamp;
            String language = store == null ? "en" : store.getString("language", "en");
            java.util.Locale locale = "fa".equals(language) ? new java.util.Locale("fa", "IR") : java.util.Locale.US;
            return java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM, java.text.DateFormat.SHORT, locale)
                    .format(new java.util.Date(ms));
        } catch (Exception ignored) {
            return stamp;
        }
    }

    private boolean isOfflineFallbackUrl(String url) {
        return url == null || url.isEmpty() || url.equals("about:blank")
                || url.startsWith("data:") || url.startsWith("about:");
    }

    private void showOfflineFallback(WebView view) {
        if (view == null) return;
        loadingOfflineFallback = true;
        showingOfflineFallback = false;
        view.stopLoading();
        view.loadDataWithBaseURL(null, buildOfflineFallbackHtml(), "text/html", "utf-8", null);
    }

    /** CODEPULSE styled offline page used when the cached site shell is not available. */
    private String buildOfflineFallbackHtml() {
        String stamp = store == null ? "" : store.lastSync();
        if (stamp == null) stamp = "";
        String stampJs = JSONObject.quote(stamp).replace("</", "<\\/");
        String retryJs = JSONObject.quote(siteRoot + "/");
        StringBuilder h = new StringBuilder();
        h.append("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">");
        h.append("<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">");
        h.append("<title>CODEPULSE - Offline</title><style>");
        h.append("*{box-sizing:border-box}html,body{margin:0;min-height:100%;background:#0a0c0b;color:#eef4ef;font-family:Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',sans-serif}");
        h.append("body{min-height:100vh;display:flex;flex-direction:column}");
        h.append(".bar{height:32px;flex:0 0 32px;display:flex;align-items:center;justify-content:center;gap:8px;padding:0 12px;font-size:11px;font-weight:600;color:#dbb264;background:rgba(219,178,100,.14);border-bottom:1px solid rgba(255,255,255,.075);white-space:nowrap;overflow:hidden}");
        h.append(".bar svg{flex:0 0 auto}.bar .sync{opacity:.8;overflow:hidden;text-overflow:ellipsis}");
        h.append("main{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:32px 24px 64px;text-align:center;background:radial-gradient(700px 320px at 50% 0%,rgba(25,195,125,.10),transparent 62%)}");
        h.append(".logo{width:72px;height:72px;border-radius:18px;overflow:hidden;box-shadow:0 18px 40px rgba(0,0,0,.35),0 0 0 1px rgba(25,195,125,.22)}");
        h.append(".logo svg{display:block;width:100%;height:100%}");
        h.append(".eyebrow{margin:20px 0 6px;font-size:11px;font-weight:700;letter-spacing:.14em;color:#7a877f}");
        h.append("h1{margin:0;font-size:26px;line-height:1.2;font-weight:650;letter-spacing:-.02em}");
        h.append("p.sub{max-width:360px;margin:12px 0 0;font-size:13px;line-height:1.65;color:#a6b2aa}");
        h.append("button{appearance:none;border:1px solid rgba(25,195,125,.35);background:#129a62;color:#fff;font:inherit;font-size:13px;font-weight:600;border-radius:10px;padding:10px 22px;margin-top:22px}");
        h.append("button:active{transform:translateY(1px)}");
        h.append("p.hint{max-width:320px;margin:16px 0 0;font-size:11px;line-height:1.6;color:#7a877f}");
        h.append("</style></head><body>");
        h.append("<div class=\"bar\" role=\"status\"><svg width=\"13\" height=\"13\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M12 20h.01\"/><path d=\"M8.5 16.429a5 5 0 017 0\"/><path d=\"M5 12.859a10 10 0 015.17-2.69\"/><path d=\"M19 12.859a10 10 0 00-2.007-1.523\"/><path d=\"M2 8.82a15 15 0 014.177-2.643\"/><path d=\"M22 8.82a15 15 0 00-11.288-3.764\"/><path d=\"M2 2l20 20\"/></svg>");
        h.append("<span>You are offline</span><span class=\"sync\" id=\"sync\"></span></div>");
        h.append("<main><div class=\"logo\" aria-hidden=\"true\"><svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 64 64\">");
        h.append("<defs><linearGradient id=\"cp-grad\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"1\"><stop offset=\"0\" stop-color=\"#2ee29a\"/><stop offset=\"0.55\" stop-color=\"#19c37d\"/><stop offset=\"1\" stop-color=\"#0b7f50\"/></linearGradient>");
        h.append("<linearGradient id=\"cp-shine\" x1=\"0\" y1=\"0\" x2=\"0\" y2=\"1\"><stop offset=\"0\" stop-color=\"#ffffff\" stop-opacity=\"0.28\"/><stop offset=\"0.5\" stop-color=\"#ffffff\" stop-opacity=\"0\"/></linearGradient></defs>");
        h.append("<rect width=\"64\" height=\"64\" rx=\"16\" fill=\"url(#cp-grad)\"/><rect x=\"1\" y=\"1\" width=\"62\" height=\"30\" rx=\"15\" fill=\"url(#cp-shine)\"/>");
        h.append("<path d=\"M45 18.5A19 19 0 1 0 45 45.5\" fill=\"none\" stroke=\"#ffffff\" stroke-width=\"5.4\" stroke-linecap=\"round\"/>");
        h.append("<path d=\"M15 32h9.5l4.2-8.5 6.2 17 4.1-8.5H50\" fill=\"none\" stroke=\"#06301f\" stroke-width=\"3.6\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/></svg></div>");
        h.append("<p class=\"eyebrow\">CODEPULSE</p><h1>You are offline</h1>");
        h.append("<p class=\"sub\">CODEPULSE cannot reach the server right now. Check your internet connection and try again.</p>");
        h.append("<button id=\"retry\" type=\"button\">Try again</button>");
        h.append("<p class=\"hint\">Pages from your last sync open automatically when they are cached.</p></main>");
        h.append("<script>(function(){var stamp=").append(stampJs).append(";var retry=").append(retryJs).append(";");
        h.append("try{var box=document.getElementById('sync');if(stamp){var d=new Date(stamp);var text=isNaN(d.getTime())?stamp:d.toLocaleString('en-US');box.textContent=' \\u00b7 Data from the last sync: '+text;}}catch(e){}");
        h.append("document.getElementById('retry').addEventListener('click',function(){location.href=retry;});");
        h.append("})();</script></body></html>");
        return h.toString();
    }

    // ---------- SyncManager.Host ----------

    @Override
    public void evalJs(String script) {
        if (web == null || script == null) return;
        web.evaluateJavascript(script, null);
    }

    @Override
    public void onSyncStateChanged() {
        updateBars();
    }

    @Override
    public boolean isOnline() {
        return networkAvailable;
    }

    @Override
    public void openAssetUrl(String route) {
        navigateTo(route);
    }

    @Override
    public void refreshWidgets() {
        CodepulseWidget.updateAll(this);
    }

    // ---------- optional app lock (screen lock, fingerprint, or face) ----------

    private boolean isDeviceSecure() {
        try {
            android.app.KeyguardManager manager = (android.app.KeyguardManager) getSystemService(KEYGUARD_SERVICE);
            return manager != null && manager.isDeviceSecure();
        } catch (Exception e) {
            return false;
        }
    }

    private void maybePromptAppLock() {
        if (store == null) return;
        if (!store.getBool("app_lock", false)) {
            appUnlocked = true;
            return;
        }
        if (!isDeviceSecure()) {
            // The device lock was removed. Turn app lock off instead of locking the user out.
            store.setBool("app_lock", false);
            appUnlocked = true;
            return;
        }
        if (appUnlocked || lockPromptActive) return;
        try {
            android.app.KeyguardManager manager = (android.app.KeyguardManager) getSystemService(KEYGUARD_SERVICE);
            Intent intent = manager == null ? null
                    : manager.createConfirmDeviceCredentialIntent("Unlock CODEPULSE", "Use your screen lock, fingerprint, or face.");
            if (intent == null) {
                appUnlocked = true;
                return;
            }
            lockPromptActive = true;
            startActivityForResult(intent, LOCK_REQUEST_CODE);
        } catch (Exception e) {
            appUnlocked = true;
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != LOCK_REQUEST_CODE) return;
        lockPromptActive = false;
        if (resultCode == RESULT_OK) {
            appUnlocked = true;
        } else {
            // The user cancelled the device lock check: close the app.
            finish();
        }
    }

    // ---------- navigation ----------

    private boolean isInternal(String url) {
        if (url == null) return false;
        try {
            Uri target = Uri.parse(url);
            Uri base = Uri.parse(siteRoot);
            return target.getScheme() != null && target.getHost() != null
                    && target.getScheme().equalsIgnoreCase(base.getScheme())
                    && target.getHost().equalsIgnoreCase(base.getHost());
        } catch (Exception e) {
            return false;
        }
    }

    private void openExternal(String url) {
        try {
            Uri uri = Uri.parse(url);
            String scheme = uri.getScheme();
            if ("http".equalsIgnoreCase(scheme) || "https".equalsIgnoreCase(scheme) || "mailto".equalsIgnoreCase(scheme) || "tel".equalsIgnoreCase(scheme)) {
                startActivity(new Intent(Intent.ACTION_VIEW, uri));
            }
        } catch (Exception ignored) {
            // No installed app can open this link.
        }
    }

    private void navigateTo(String routeOrUrl) {
        if (routeOrUrl == null || routeOrUrl.isEmpty()) return;
        String target = routeOrUrl.startsWith("/") ? siteRoot + routeOrUrl : routeOrUrl;
        offlineByFailure = false;
        mainFrameError = false;
        loadingOfflineFallback = false;
        showingOfflineFallback = false;
        if (web != null) web.loadUrl(target);
        updateBars();
    }

    private void onNetworkChanged() {
        if (networkAvailable) {
            boolean hadFallback = showingOfflineFallback || loadingOfflineFallback;
            offlineByFailure = false;
            mainFrameError = false;
            loadingOfflineFallback = false;
            showingOfflineFallback = false;
            updateBars();
            if (web != null) {
                if (hadFallback) {
                    web.loadUrl(isInternal(lastSiteUrl) ? lastSiteUrl : siteRoot + "/");
                } else {
                    web.reload();
                }
            }
            sync.poll();
            if (store.getBool("offline_sync", true)) sync.sync(null);
        } else {
            offlineByFailure = false;
            mainFrameError = false;
            updateBars();
        }
    }

    private boolean computeOnline() {
        try {
            ConnectivityManager manager = (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
            if (manager == null) return true;
            NetworkInfo info = manager.getActiveNetworkInfo();
            return info != null && info.isConnected();
        } catch (Exception e) {
            return true;
        }
    }

    // ---------- language ----------

    private void readLanguage() {
        if (web == null) return;
        web.evaluateJavascript("(function(){try{return localStorage.getItem('codepulse_language')||'';}catch(e){return '';}})()", new ValueCallback<String>() {
            @Override
            public void onReceiveValue(String value) {
                if (value == null) return;
                if (value.contains("\"fa\"")) store.setString("language", "fa");
                else if (value.contains("\"en\"")) store.setString("language", "en");
            }
        });
    }

    // ---------- intents, deep links, share ----------

    private static String routeFromPath(String path, String query) {
        String base = (path == null || path.isEmpty()) ? "/" : path;
        return query == null || query.isEmpty() ? base : base + "?" + query;
    }

    private String routeFromIntent(Intent intent) {
        if (intent == null) return null;
        String extra = intent.getStringExtra("codepulse_route");
        if (extra != null && !extra.isEmpty()) return extra.startsWith("/") ? extra : "/" + extra;
        if (Intent.ACTION_SEND.equals(intent.getAction())) {
            String text = intent.getStringExtra(Intent.EXTRA_TEXT);
            if (text != null) {
                Matcher matcher = Pattern.compile("https?://[^\\s]+").matcher(text);
                if (matcher.find()) {
                    String link = matcher.group();
                    Uri shared = Uri.parse(link);
                    if (isInternal(link)) return routeFromPath(shared.getPath(), shared.getQuery());
                    // Share-to-add: open the add form with a shared problem link filled in.
                    return "/problems?add=" + Uri.encode(link);
                }
            }
            return "/";
        }
        Uri data = intent.getData();
        if (data == null) return null;
        if ("codepulse".equalsIgnoreCase(data.getScheme())) {
            String host = data.getHost() == null ? "" : data.getHost();
            String path = data.getPath() == null ? "" : data.getPath();
            if ("notifications".equals(host)) return "/settings?tab=notifications";
            if ("settings".equals(host)) return "/settings?tab=application";
            if ("problem".equals(host)) return "/problems" + path;
            if (!host.isEmpty()) return "/" + host + path;
            if (!path.isEmpty()) return path;
            return "/";
        }
        if (data.getScheme() != null && isInternal(data.toString())) return routeFromPath(data.getPath(), data.getQuery());
        return null;
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        String route = routeFromIntent(intent);
        if (route != null) navigateTo(route);
    }

    // ---------- quick actions (dynamic shortcuts) ----------

    private void buildShortcuts() {
        if (Build.VERSION.SDK_INT < 25) return;
        try {
            Object manager = getSystemService("shortcut");
            if (manager == null) return;
            Class<?> managerClass = Class.forName("android.content.pm.ShortcutManager");
            Class<?> builderClass = Class.forName("android.content.pm.ShortcutInfo$Builder");
            Constructor<?> ctor = builderClass.getConstructor(Context.class, String.class);
            Method setShortLabel = builderClass.getMethod("setShortLabel", CharSequence.class);
            Method setLongLabel = builderClass.getMethod("setLongLabel", CharSequence.class);
            Method setIcon = builderClass.getMethod("setIcon", Icon.class);
            Method setIntent = builderClass.getMethod("setIntent", Intent.class);
            Method build = builderClass.getMethod("build");
            String[][] defs = {
                    {"dashboard", "Dashboard", "codepulse://dashboard"},
                    {"daily", "Daily Practice", "codepulse://daily"},
                    {"contests", "Contests", "codepulse://contests"},
                    {"notifications", "Notifications", "codepulse://notifications"}
            };
            List<Object> shortcuts = new ArrayList<>();
            for (String[] def : defs) {
                Object builder = ctor.newInstance(this, def[0]);
                setShortLabel.invoke(builder, def[1]);
                setLongLabel.invoke(builder, def[1]);
                setIcon.invoke(builder, Icon.createWithResource(this, getApplicationInfo().icon));
                Intent intent = new Intent(this, MainActivity.class);
                intent.setAction(Intent.ACTION_VIEW);
                intent.setData(Uri.parse(def[2]));
                setIntent.invoke(builder, intent);
                shortcuts.add(build.invoke(builder));
            }
            Method setDynamic = managerClass.getMethod("setDynamicShortcuts", List.class);
            setDynamic.invoke(manager, shortcuts);
        } catch (Exception ignored) {
            // Dynamic shortcuts are optional; the app works without them.
        }
    }

    // ---------- share ----------

    private void shareApp() {
        try {
            Intent intent = new Intent(Intent.ACTION_SEND);
            intent.setType("text/plain");
            intent.putExtra(Intent.EXTRA_SUBJECT, "CODEPULSE");
            intent.putExtra(Intent.EXTRA_TEXT, "CODEPULSE - practice for programming contests: " + siteRoot);
            startActivity(Intent.createChooser(intent, "Share CODEPULSE"));
        } catch (Exception e) {
            showNotice("Sharing is not available on this device.", "");
        }
    }

    // ---------- bridge ----------

    private class Host {
        @JavascriptInterface
        public String getOfflineCache() {
            return store.buildApiCacheJson();
        }

        @JavascriptInterface
        public void postMessage(final String json) {
            main.post(new Runnable() {
                @Override
                public void run() {
                    handleMessage(json);
                }
            });
        }
    }

    private void respondOk(String id, JSONObject data) {
        respond(id, true, data, null);
    }

    private void respondOkRaw(String id, String rawData) {
        try {
            respond(id, true, new JSONObject(rawData), null);
        } catch (Exception e) {
            respond(id, false, null, "Invalid native response.");
        }
    }

    private void respondError(String id, String error) {
        respond(id, false, null, error);
    }

    private void respond(String id, boolean ok, JSONObject data, String error) {
        if (id == null || id.isEmpty()) return;
        JSONObject payload = new JSONObject();
        try {
            payload.put("ok", ok);
            if (ok) payload.put("data", data == null ? JSONObject.NULL : data);
            else payload.put("error", error == null ? "Action failed." : error);
        } catch (Exception ignored) {
            // Ignore.
        }
        String payloadText = payload.toString();
        if (id.startsWith("offline-")) {
            String quotedId = JSONObject.quote(id);
            evalJs("window.__cpWait && window.__cpWait[" + quotedId + "] && window.__cpWait[" + quotedId + "](" + payloadText + ");");
        } else {
            evalJs("window.__codepulseNativeResolve && window.__codepulseNativeResolve(" + JSONObject.quote(id) + "," + JSONObject.quote(payloadText) + ");");
        }
    }

    private JSONObject buildState() {
        JSONObject out = new JSONObject();
        try {
            out.put("platform", "android");
            out.put("version", version);
            JSONObject settings = new JSONObject();
            settings.put("notifications", store.getBool("notifications", true));
            settings.put("contestReminders", store.getBool("contest_reminders", true));
            settings.put("dailyReminders", store.getBool("daily_reminders", true));
            settings.put("dailyReminderTime", store.getString("daily_reminder_time", "19:00"));
            settings.put("quietHours", store.getBool("quiet_hours", false));
            settings.put("quietStart", store.getString("quiet_start", "22:00"));
            settings.put("quietEnd", store.getString("quiet_end", "07:00"));
            settings.put("autoUpdateChecks", store.getBool("auto_update", true));
            settings.put("offlineSync", store.getBool("offline_sync", true));
            settings.put("backgroundNotifications", store.getBool("background_notifications", true));
            settings.put("appLock", store.getBool("app_lock", false));
            settings.put("closedReminders", store.getBool("closed_reminders", true));
            settings.put("startupOnLogin", false);
            settings.put("startupMinimized", false);
            settings.put("minimizeToTray", false);
            settings.put("widgetContent", store.getString("widget_content", "all"));
            settings.put("widgetSize", store.getString("widget_size", "medium"));
            out.put("settings", settings);

            JSONObject status = new JSONObject();
            status.put("online", networkAvailable && !offlineByFailure);
            String lastSync = store.lastSync();
            status.put("lastSyncAt", lastSync == null || lastSync.isEmpty() ? JSONObject.NULL : lastSync);
            status.put("pendingActions", store.queueCount());
            JSONArray conflictArray = new JSONArray();
            for (String item : sync.conflicts()) conflictArray.put(item);
            status.put("conflicts", conflictArray);
            status.put("trayAvailable", false);
            status.put("traySupported", false);
            status.put("startupSupported", false);
            status.put("appLockSupported", isDeviceSecure());
            status.put("closedRemindersSupported", true);
            status.put("notificationPermission", notifier.permissionState());
            status.put("update", updater.isChecked() ? updater.toJson() : JSONObject.NULL);
            String checked = updater.lastCheck();
            status.put("lastUpdateCheckAt", checked == null || checked.isEmpty() ? JSONObject.NULL : checked);
            String lastSyncError = sync.lastSyncError();
            status.put("lastSyncError", lastSyncError == null || lastSyncError.isEmpty() ? JSONObject.NULL : lastSyncError);
            out.put("status", status);
        } catch (Exception ignored) {
            // Ignore.
        }
        return out;
    }

    private void handleMessage(String json) {
        try {
            JSONObject message = new JSONObject(json);
            final String id = message.optString("id", "");
            String method = message.optString("method", "");
            JSONObject args = message.optJSONObject("args");
            if (args == null) args = new JSONObject();

            if ("apiResult".equals(method)) {
                sync.onJsResult(id, args.optString("result", ""));
                return;
            }
            if ("state".equals(method)) {
                respondOk(id, buildState());
            } else if ("setSetting".equals(method)) {
                String key = args.optString("key", "");
                Object value = args.opt("value");
                if ("dailyReminderTime".equals(key)) {
                    if (!(value instanceof String) || !NativeStore.validTime((String) value)) {
                        respondError(id, "The reminder time is not valid. Use HH:MM.");
                        return;
                    }
                    store.setString("daily_reminder_time", (String) value);
                } else if ("quietStart".equals(key) || "quietEnd".equals(key)) {
                    if (!(value instanceof String) || !NativeStore.validTime((String) value)) {
                        respondError(id, "The quiet hours time is not valid. Use HH:MM.");
                        return;
                    }
                    store.setString("quietStart".equals(key) ? "quiet_start" : "quiet_end", (String) value);
                } else if ("widgetContent".equals(key)) {
                    String choice = value instanceof String ? (String) value : "";
                    if (!"all".equals(choice) && !"plan".equals(choice) && !"streak".equals(choice)
                            && !"solved".equals(choice) && !"contest".equals(choice)) {
                        respondError(id, "Unknown widget option.");
                        return;
                    }
                    store.setString("widget_content", choice);
                    CodepulseWidget.updateAll(this);
                } else if ("widgetSize".equals(key)) {
                    String choice = value instanceof String ? (String) value : "";
                    if (!"small".equals(choice) && !"medium".equals(choice) && !"large".equals(choice)) {
                        respondError(id, "Unknown widget size.");
                        return;
                    }
                    store.setString("widget_size", choice);
                    CodepulseWidget.updateAll(this);
                } else if ("appLock".equals(key)) {
                    if (!(value instanceof Boolean)) {
                        respondError(id, "Unknown setting or invalid value.");
                        return;
                    }
                    boolean enabled = (Boolean) value;
                    if (enabled && !isDeviceSecure()) {
                        respondError(id, "Set a screen lock on this device first.");
                        return;
                    }
                    store.setBool("app_lock", enabled);
                    appUnlocked = !enabled;
                    if (enabled) main.postDelayed(new Runnable() {
                        @Override
                        public void run() {
                            maybePromptAppLock();
                        }
                    }, 350L);
                } else {
                    String storageKey = NativeStore.storageKeyFor(key);
                    if (storageKey == null || !(value instanceof Boolean)) {
                        respondError(id, "Unknown setting or invalid value.");
                        return;
                    }
                    store.setBool(storageKey, (Boolean) value);
                }
                syncBackgroundService();
                ClosedReminders.schedule(this, store);
                respondOk(id, buildState());
            } else if ("checkUpdate".equals(method)) {
                updater.check(true, new Runnable() {
                    @Override
                    public void run() {
                        respondOk(id, buildState());
                    }
                });
            } else if ("installUpdate".equals(method)) {
                if (updater.isAvailable()) {
                    updater.downloadAndInstall(new Runnable() {
                        @Override
                        public void run() {
                            respondOk(id, buildState());
                        }
                    });
                } else {
                    respondOk(id, buildState());
                }
            } else if ("syncNow".equals(method)) {
                sync.sync(new SyncManager.Callback() {
                    @Override
                    public void onDone() {
                        respondOk(id, buildState());
                    }
                });
            } else if ("clearCache".equals(method)) {
                sync.clearCache();
                evalJs("try{localStorage.removeItem('codepulse_api_cache_v1');}catch(e){}");
                respondOk(id, buildState());
            } else if ("requestNotificationPermission".equals(method)) {
                notifier.requestPermission(MainActivity.this);
                respondOk(id, buildState());
            } else if ("share".equals(method)) {
                shareApp();
                respondOk(id, buildState());
            } else if ("shareText".equals(method)) {
                String text = args.optString("text", "");
                if (text.isEmpty()) {
                    respondError(id, "Nothing to share.");
                    return;
                }
                try {
                    Intent send = new Intent(Intent.ACTION_SEND);
                    send.setType("text/plain");
                    send.putExtra(Intent.EXTRA_SUBJECT, "CODEPULSE");
                    send.putExtra(Intent.EXTRA_TEXT, text);
                    startActivity(Intent.createChooser(send, "Share CODEPULSE"));
                } catch (Exception e) {
                    respondError(id, "Sharing is not available on this device.");
                    return;
                }
                respondOk(id, buildState());
            } else if ("queueAction".equals(method)) {
                String type = args.optString("type", "");
                if (!("problem_notes".equals(type) || "problem_bookmark".equals(type) || "problem_status".equals(type)
                        || "review_complete".equals(type) || "goal_progress".equals(type))) {
                    respondError(id, "Unknown offline action type.");
                    return;
                }
                JSONObject payload = args.optJSONObject("payload");
                if (payload == null) {
                    respondError(id, "Invalid offline action payload.");
                    return;
                }
                store.queueRawAction(type, args.optString("title", "Offline change"), payload);
                JSONObject data = new JSONObject();
                data.put("queued", true);
                data.put("pending", store.queueCount());
                respondOk(id, data);
            } else if ("goOnline".equals(method)) {
                // Trust the user's request and let the page load decide.
                networkAvailable = true;
                offlineByFailure = false;
                navigateTo(siteRoot + "/");
                respondOk(id, buildState());
            } else if ("queueNote".equals(method) || "queueBookmark".equals(method)) {
                int problemId = args.optInt("problemId", 0);
                if (problemId <= 0) {
                    respondError(id, "Invalid problem.");
                    return;
                }
                String label = "Problem #" + problemId;
                if ("queueNote".equals(method)) {
                    store.queueUpsert("problem_notes", problemId, label, args.optString("notes", ""), false, args.optString("baseUpdatedAt", ""));
                } else {
                    store.queueUpsert("problem_bookmark", problemId, label, "", args.optBoolean("bookmarked", false), args.optString("baseUpdatedAt", ""));
                }
                JSONObject data = new JSONObject();
                data.put("queued", true);
                data.put("pending", store.queueCount());
                respondOk(id, data);
            } else if ("shortcut".equals(method)) {
                handleShortcut(args.optString("name", ""));
                if (!id.isEmpty()) {
                    JSONObject data = new JSONObject();
                    data.put("ok", true);
                    respondOk(id, data);
                }
            } else {
                respondError(id, "Unknown application method.");
            }
        } catch (Exception e) {
            // Ignore malformed bridge messages.
        }
    }

    private void handleShortcut(String name) {
        if (web == null || name == null) return;
        if ("reload".equals(name)) {
            web.reload();
        } else if ("back".equals(name)) {
            if (web.canGoBack()) web.goBack();
        } else if ("forward".equals(name)) {
            if (web.canGoForward()) web.goForward();
        } else if ("copy-link".equals(name)) {
            try {
                android.content.ClipboardManager clipboard = (android.content.ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
                if (clipboard != null) {
                    clipboard.setPrimaryClip(android.content.ClipData.newPlainText("CODEPULSE", web.getUrl() == null ? siteRoot : web.getUrl()));
                    showNotice("Page link copied to the clipboard.", "");
                }
            } catch (Exception ignored) {
                // Ignore.
            }
        }
    }

    // ---------- lifecycle ----------

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        if (web != null) web.saveState(outState);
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
    protected void onResume() {
        super.onResume();
        maybePromptAppLock();
        if (web != null) web.onResume();
        boolean now = computeOnline();
        if (now != networkAvailable) {
            networkAvailable = now;
            onNetworkChanged();
        }
        if (updater != null) updater.onResume();
        if (store != null && store.getBool("notifications", true) && notifier != null && notifier.permissionState().equals("denied")) {
            // Keep the state visible in Application settings; no popup here.
        }
        updateBars();
    }

    @Override
    protected void onPause() {
        if (!lockPromptActive && store != null && store.getBool("app_lock", false)) appUnlocked = false;
        if (web != null) {
            // With background notifications on, keep the page bridge active so
            // the notification poll can continue while the app is hidden.
            if (!store.getBool("background_notifications", true)) web.onPause();
            String url = web.getUrl();
            if (url != null && isInternal(url)) store.setString("last_site_url", url);
        }
        super.onPause();
    }

    private void syncBackgroundService() {
        if (store == null) return;
        if (store.getBool("app_lock", false) && !isDeviceSecure()) store.setBool("app_lock", false);
        boolean wanted = store.getBool("background_notifications", true)
                && store.getBool("notifications", true);
        try {
            Intent intent = new Intent(this, BackgroundService.class);
            if (wanted) startService(intent);
            else stopService(intent);
        } catch (Exception ignored) {
            // The app still works when Android refuses the background service.
        }
    }

    @Override
    protected void onDestroy() {
        main.removeCallbacksAndMessages(null);
        try {
            stopService(new Intent(this, BackgroundService.class));
        } catch (Exception ignored) {
            // Ignore a service that is already stopped.
        }
        if (receiverRegistered) {
            try {
                unregisterReceiver(networkReceiver);
            } catch (Exception ignored) {
                // Ignore.
            }
            receiverRegistered = false;
        }
        if (web != null) {
            web.removeJavascriptInterface("CodePulseHost");
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        updateBars();
    }

    // ---------- injected page bridge ----------

    private String buildUserScript() {
        StringBuilder s = new StringBuilder();
        s.append("(function(){\n");
        s.append("if (window.CodePulseNative && window.CodePulseNative.platform === 'android') return;\n");
        s.append("window.__cpWait = window.__cpWait || {};\n");
        s.append("function parsePayload(p){ if (typeof p === 'string') { try { return JSON.parse(p); } catch(e) { return {ok:false,error:'Invalid native response'}; } } return p; }\n");
        s.append("window.__codepulseNativeResolve = function(id, payload){ var cb = window.__cpWait[id]; if (cb) { delete window.__cpWait[id]; cb(parsePayload(payload)); } };\n");
        s.append("window.__cpSeq = 0;\n");
        s.append("window.CodePulseNative = { platform:'android', version:").append(JSONObject.quote(version)).append(", invoke:function(method, args){ return new Promise(function(resolve){ var id='cp'+(++window.__cpSeq); window.__cpWait[id]=resolve; try { window.CodePulseHost.postMessage(JSON.stringify({id:id, method:method, args:args||{}})); } catch(e) { resolve({ok:false, error:'The app bridge is not available.'}); } }); } };\n");
        s.append("var API = ").append(JSONObject.quote(apiBase)).append(";\n");
        s.append("function post(msg){ window.CodePulseHost.postMessage(JSON.stringify(msg)); }\n");
        s.append("function readTokens(){ try { return JSON.parse(localStorage.getItem('codepulse_tokens') || 'null'); } catch(e) { return null; } }\n");
        s.append("async function doFetch(method, path, bodyText, token){\n");
        s.append("  var headers = {'Cache-Control':'no-store'};\n");
        s.append("  if (token) headers['Authorization'] = 'Bearer ' + token;\n");
        s.append("  if (bodyText) headers['Content-Type'] = 'application/json';\n");
        s.append("  var res = await fetch(API + path, {method:method, headers:headers, body:bodyText ? bodyText : undefined, cache:'no-store'});\n");
        s.append("  var text = await res.text();\n");
        s.append("  return {status:res.status, body:text};\n");
        s.append("}\n");
        s.append("window.__cpApi = async function(method, path, bodyText){\n");
        s.append("  try {\n");
        s.append("    var t = readTokens();\n");
        s.append("    if (!t || !t.access) return JSON.stringify({status:401, body:'', noSession:true});\n");
        s.append("    var out = await doFetch(method, path, bodyText, t.access);\n");
        s.append("    if (out.status === 401 && t.refresh) {\n");
        s.append("      try {\n");
        s.append("        var rr = await fetch(API + '/token/refresh/', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({refresh:t.refresh})});\n");
        s.append("        var data = await rr.json();\n");
        s.append("        if (rr.ok && data.access) { t.access = data.access; if (data.refresh) t.refresh = data.refresh; localStorage.setItem('codepulse_tokens', JSON.stringify(t)); out = await doFetch(method, path, bodyText, t.access); }\n");
        s.append("        else { localStorage.removeItem('codepulse_tokens'); out.noSession = true; }\n");
        s.append("      } catch(e) {}\n");
        s.append("    }\n");
        s.append("    return JSON.stringify(out);\n");
        s.append("  } catch(e) { return JSON.stringify({status:0, error:String(e && e.message || e)}); }\n");
        s.append("};\n");
        s.append("window.__cpApiCall = function(id, method, path, body){ window.__cpApi(method, path, body || '').then(function(r){ post({id:id, method:'apiResult', args:{result:r}}); }).catch(function(e){ post({id:id, method:'apiResult', args:{result:JSON.stringify({status:0, error:String(e && e.message || e)})}}); }); };\n");
        s.append("window.__cpCollect = async function(){\n");
        s.append("  var defs = [['overview','/overview/'],['plan','/plan/'],['daily','/daily/'],['problems','/problems/?is_bookmarked=true&page_size=100&ordering=-updated_at'],['learning_paths','/learning/paths/'],['learning_progress','/learning/progress/'],['profile','/auth/profile/'],['prefs','/notifications/preferences/'],['weak_topics','/analytics/weak-topics/'],['streak','/analytics/streak/'],['weekly_summary','/analytics/weekly-summary/'],['reviews','/reviews/?page_size=100&ordering=due_at']];\n");
        s.append("  var out = {status:200, data:{}};\n");
        s.append("  for (var i = 0; i < defs.length; i++) {\n");
        s.append("    var raw = JSON.parse(await window.__cpApi('GET', defs[i][1], ''));\n");
        s.append("    if (raw.noSession) out.noSession = true;\n");
        s.append("    if (raw.status !== 200) { out.status = raw.status; out.error = raw.error || ('HTTP ' + raw.status); return JSON.stringify(out); }\n");
        s.append("    out.data[defs[i][0]] = raw.body;\n");
        s.append("  }\n");
        s.append("  return JSON.stringify(out);\n");
        s.append("};\n");
        s.append("window.__cpCollectCall = function(id){ window.__cpCollect().then(function(r){ post({id:id, method:'apiResult', args:{result:r}}); }).catch(function(e){ post({id:id, method:'apiResult', args:{result:JSON.stringify({status:0, error:String(e && e.message || e)})}}); }); };\n");
        s.append("window.__cpPollData = async function(needContests){\n");
        s.append("  var prefs = JSON.parse(await window.__cpApi('GET', '/notifications/preferences/', ''));\n");
        s.append("  if (prefs.status !== 200) return JSON.stringify({ok:false, status:prefs.status, noSession:!!prefs.noSession, error:prefs.error || ''});\n");
        s.append("  var list = JSON.parse(await window.__cpApi('GET', '/notifications/?page_size=20&ordering=-created_at', ''));\n");
        s.append("  if (list.status !== 200) return JSON.stringify({ok:false, status:list.status, noSession:!!list.noSession, error:list.error || ''});\n");
        s.append("  var contestsBody = '[]';\n");
        s.append("  if (needContests) {\n");
        s.append("    var merged = [];\n");
        s.append("    var saved = JSON.parse(await window.__cpApi('GET', '/contests/upcoming/', ''));\n");
        s.append("    if (saved.status === 200) { var a = JSON.parse(saved.body) || []; for (var i = 0; i < a.length; i++) { a[i].__cpSource = 'saved'; merged.push(a[i]); } }\n");
        s.append("    var shared = JSON.parse(await window.__cpApi('GET', '/contests/platform-upcoming/', ''));\n");
        s.append("    if (shared.status === 200) { var b = JSON.parse(shared.body) || []; for (var j = 0; j < b.length; j++) { b[j].__cpSource = 'platform'; merged.push(b[j]); } }\n");
        s.append("    contestsBody = JSON.stringify(merged);\n");
        s.append("  }\n");
        s.append("  return JSON.stringify({ok:true, prefs:prefs.body, notifications:list.body, contests: contestsBody});\n");
        s.append("};\n");
        s.append("window.__cpPollCall = function(id, needContests){ window.__cpPollData(!!needContests).then(function(r){ post({id:id, method:'apiResult', args:{result:r}}); }).catch(function(e){ post({id:id, method:'apiResult', args:{result:JSON.stringify({ok:false, status:0, error:String(e && e.message || e)})}}); }); };\n");
        s.append("})();\n");
        return s.toString();
    }
}
