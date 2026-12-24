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
    private static final String DEFAULT_API = "https://codepulse-api.vercel.app/api";
    private static final int BG = 0xFF080B09;
    private static final int GREEN = 0xFF4ADE80;

    private WebView web;
    private NativeStore store;
    private Notifier notifier;
    private Updater updater;
    private SyncManager sync;
    private final Handler main = new Handler(Looper.getMainLooper());
    private String version = "1.2.0";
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
    private Button offlineSyncBtn;
    private LinearLayout updateBar;
    private TextView updateText;

    private boolean networkAvailable = true;
    private boolean showingOffline = false;
    private boolean loadingOfflinePage = false;
    private boolean offlineByFailure = false;
    private String lastSiteUrl = "";
    private String notifiedUpdateVersion = "";
    private boolean receiverRegistered = false;

    private final Runnable showOfflineRunnable = new Runnable() {
        @Override
        public void run() {
            if (web == null || showingOffline || loadingOfflinePage) return;
            if (store.getBool("offline_sync", true) && store.hasData()) showOfflinePage();
        }
    };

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
            main.postDelayed(this, 60000L);
        }
    };

    private final Runnable syncTick = new Runnable() {
        @Override
        public void run() {
            if (sync != null && networkAvailable && !showingOffline && store.getBool("offline_sync", true)) {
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
        sync = new SyncManager(getApplicationContext(), store, notifier, this, version);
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
        offlineBar.setGravity(Gravity.CENTER_VERTICAL);
        offlineBar.setPadding(dp(4), dp(4), dp(4), dp(4));
        offlineText = barText(0xFFE8C878);
        offlineBar.addView(offlineText);
        offlineSyncBtn = barButton("Sync now", GREEN);
        offlineSyncBtn.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                sync.sync(null);
            }
        });
        offlineBar.addView(offlineSyncBtn);
        Button onlineBtn = barButton("Open online", GREEN);
        onlineBtn.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (!networkAvailable) {
                    Toast.makeText(MainActivity.this, "No internet connection yet. The app will sync when it returns.", Toast.LENGTH_LONG).show();
                    return;
                }
                offlineByFailure = false;
                navigateTo(siteRoot + "/");
            }
        });
        offlineBar.addView(onlineBtn);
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
                if (loadingOfflinePage) return;
                if (url != null && (url.startsWith("http://") || url.startsWith("https://"))) {
                    evalJs(userScript);
                }
            }

            @Override
            public void onPageCommitVisible(WebView view, String url) {
                if (loadingOfflinePage) return;
                if (url != null && (url.startsWith("http://") || url.startsWith("https://"))) {
                    evalJs(userScript);
                }
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                if (loadingOfflinePage) {
                    loadingOfflinePage = false;
                    showingOffline = true;
                    updateBars();
                    return;
                }
                showingOffline = false;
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
                if (loadingOfflinePage || showingOffline) return;
                offlineByFailure = true;
                updateBars();
                if (store.getBool("offline_sync", true) && store.hasData()) {
                    main.removeCallbacks(showOfflineRunnable);
                    main.postDelayed(showOfflineRunnable, 300L);
                }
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
        boolean online = networkAvailable && !offlineByFailure;
        if (online) {
            offlineBar.setVisibility(View.GONE);
        } else {
            String last = store.lastSync();
            String when = (last == null || last.isEmpty()) ? "never" : last;
            String prefix = networkAvailable ? "Cannot reach CODEPULSE." : "You are offline.";
            offlineText.setText(prefix + " Last sync: " + when);
            offlineSyncBtn.setEnabled(networkAvailable);
            offlineBar.setVisibility(View.VISIBLE);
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

    // ---------- SyncManager.Host ----------

    @Override
    public void evalJs(String script) {
        if (web == null || script == null) return;
        web.evaluateJavascript(script, null);
    }

    @Override
    public void showOfflinePage(String html) {
        if (web == null || html == null) return;
        loadingOfflinePage = true;
        showingOffline = true;
        offlineByFailure = true;
        main.removeCallbacks(showOfflineRunnable);
        web.loadDataWithBaseURL(siteRoot + "/", html, "text/html", "utf-8", null);
        updateBars();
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
    public boolean isShowingOffline() {
        return showingOffline;
    }

    @Override
    public void reloadSite() {
        navFromOffline();
    }

    @Override
    public void openAssetUrl(String route) {
        navigateTo(route);
    }

    private void navFromOffline() {
        String target = (lastSiteUrl != null && !lastSiteUrl.isEmpty() && isInternal(lastSiteUrl)) ? lastSiteUrl : siteRoot + "/";
        offlineByFailure = false;
        showingOffline = false;
        loadingOfflinePage = false;
        if (web != null) web.loadUrl(target);
        updateBars();
    }

    private void showOfflinePage() {
        if (web == null) return;
        showOfflinePage(sync.buildOfflineHtml());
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
        if (!networkAvailable && store.getBool("offline_sync", true) && store.hasData()) {
            showOfflinePage();
            return;
        }
        offlineByFailure = false;
        showingOffline = false;
        loadingOfflinePage = false;
        if (web != null) web.loadUrl(target);
        updateBars();
    }

    private void onNetworkChanged() {
        updateBars();
        if (networkAvailable) {
            offlineByFailure = false;
            if (showingOffline) navFromOffline();
            sync.poll();
            if (store.getBool("offline_sync", true)) sync.sync(null);
        } else {
            offlineByFailure = false;
            updateBars();
            if (store.getBool("offline_sync", true) && store.hasData() && !showingOffline) showOfflinePage();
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
                    Uri shared = Uri.parse(matcher.group());
                    if (isInternal(shared.toString())) return routeFromPath(shared.getPath(), shared.getQuery());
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
            settings.put("autoUpdateChecks", store.getBool("auto_update", true));
            settings.put("offlineSync", store.getBool("offline_sync", true));
            settings.put("startupOnLogin", false);
            settings.put("minimizeToTray", false);
            settings.put("closeToTray", false);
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
                } else {
                    String storageKey = NativeStore.storageKeyFor(key);
                    if (storageKey == null || !(value instanceof Boolean)) {
                        respondError(id, "Unknown setting or invalid value.");
                        return;
                    }
                    store.setBool(storageKey, (Boolean) value);
                }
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
                        if (showingOffline && networkAvailable) {
                            updateBars();
                            navFromOffline();
                        }
                        respondOk(id, buildState());
                    }
                });
            } else if ("clearCache".equals(method)) {
                sync.clearCache();
                if (showingOffline) showOfflinePage();
                respondOk(id, buildState());
            } else if ("requestNotificationPermission".equals(method)) {
                notifier.requestPermission(MainActivity.this);
                respondOk(id, buildState());
            } else if ("share".equals(method)) {
                shareApp();
                respondOk(id, buildState());
            } else if ("goOnline".equals(method)) {
                if (!networkAvailable) {
                    respondError(id, "No internet connection yet. The app will sync when it returns.");
                    return;
                }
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
            if (showingOffline) showOfflinePage();
            else web.reload();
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
        if (keyCode == KeyEvent.KEYCODE_BACK && web != null && web.canGoBack() && !showingOffline) {
            web.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    protected void onResume() {
        super.onResume();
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
        if (web != null) {
            web.onPause();
            String url = web.getUrl();
            if (url != null && isInternal(url)) store.setString("last_site_url", url);
        }
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        main.removeCallbacksAndMessages(null);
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
        s.append("  var defs = [['overview','/overview/'],['plan','/plan/'],['daily','/daily/'],['problems','/problems/?is_bookmarked=true&page_size=100&ordering=-updated_at'],['learning_paths','/learning/paths/'],['learning_progress','/learning/progress/'],['profile','/auth/profile/'],['prefs','/notifications/preferences/']];\n");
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
        s.append("  var list = JSON.parse(await window.__cpApi('GET', '/notifications/?is_read=false&page_size=20&ordering=-created_at', ''));\n");
        s.append("  if (list.status !== 200) return JSON.stringify({ok:false, status:list.status, noSession:!!list.noSession, error:list.error || ''});\n");
        s.append("  var contests = {status:204, body:'[]'};\n");
        s.append("  if (needContests) contests = JSON.parse(await window.__cpApi('GET', '/contests/upcoming/', ''));\n");
        s.append("  return JSON.stringify({ok:true, prefs:prefs.body, notifications:list.body, contests: contests.status === 200 ? contests.body : '[]'});\n");
        s.append("};\n");
        s.append("window.__cpPollCall = function(id, needContests){ window.__cpPollData(!!needContests).then(function(r){ post({id:id, method:'apiResult', args:{result:r}}); }).catch(function(e){ post({id:id, method:'apiResult', args:{result:JSON.stringify({ok:false, status:0, error:String(e && e.message || e)})}}); }); };\n");
        s.append("})();\n");
        return s.toString();
    }
}
