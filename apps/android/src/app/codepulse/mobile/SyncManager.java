package app.codepulse.mobile;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;

/** Offline cache synchronization, action queue upload and notification polling through the page bridge. */
public class SyncManager {
    public interface Host {
        void evalJs(String script);
        void showOfflinePage(String html);
        void onSyncStateChanged();
        boolean isOnline();
        boolean isShowingOffline();
        void reloadSite();
        void openAssetUrl(String route);
    }

    public interface Callback {
        void onDone();
    }

    private static final String[] CACHE_KEYS = {"overview", "plan", "daily", "problems", "learning_paths", "learning_progress", "profile", "prefs"};

    private final Context context;
    private final NativeStore store;
    private final Notifier notifier;
    private final Host host;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final String version;
    private final Map<String, Callback1> pending = new HashMap<>();
    private int sequence = 0;
    private final List<String> conflicts = new ArrayList<>();
    private String lastSyncError = "";
    private boolean sessionNoticeShown = false;
    private boolean initialSyncDone = false;

    public interface Callback1 {
        void onResult(String raw);
    }

    public SyncManager(Context context, NativeStore store, Notifier notifier, Host host, String version) {
        this.context = context;
        this.store = store;
        this.notifier = notifier;
        this.host = host;
        this.version = version;
    }

    public List<String> conflicts() {
        synchronized (this) {
            return new ArrayList<>(conflicts);
        }
    }

    public String lastSyncError() {
        synchronized (this) {
            return lastSyncError;
        }
    }

    public boolean hasInitialSyncDone() {
        synchronized (this) { return initialSyncDone; }
    }

    public void setInitialSyncDone() {
        synchronized (this) { initialSyncDone = true; }
    }

    private String nextId() {
        synchronized (this) {
            return "cpjs" + (++sequence);
        }
    }

    private void call(String scriptPrefix, Callback1 callback) {
        String id = nextId();
        synchronized (this) {
            pending.put(id, callback);
        }
        host.evalJs(scriptPrefix.replace("__ID__", JSONObject.quote(id)));
    }

    /** Called by MainActivity when the page sends method=apiResult. */
    public void onJsResult(String id, String raw) {
        Callback1 callback;
        synchronized (this) {
            callback = pending.remove(id);
        }
        if (callback != null && raw != null) callback.onResult(raw);
    }

    // ---------- notification polling ----------

    public void poll() {
        if (!host.isOnline() || host.isShowingOffline()) return;
        boolean needContests = store.getBool("notifications", true) && store.getBool("contest_reminders", true);
        call("window.__cpPollCall && window.__cpPollCall(__ID__," + (needContests ? "true" : "false") + ");", new Callback1() {
            @Override
            public void onResult(String raw) {
                handlePoll(raw);
            }
        });
    }

    private void handlePoll(String raw) {
        try {
            JSONObject root = new JSONObject(raw);
            if (!root.optBoolean("ok", false)) {
                int status = root.optInt("status", 0);
                boolean noSession = root.optBoolean("noSession", false);
                if (status == 401 && !noSession && !sessionNoticeShown) {
                    sessionNoticeShown = true;
                    notifier.notifyRoute("/login", 5101, "Session expired",
                            "Sign in to CODEPULSE again to get notifications.", Notifier.CHANNEL_ALERTS);
                }
                return;
            }
            String prefs = root.optString("prefs", "{}");
            String notifications = root.optString("notifications", "{}");
            String contests = root.optString("contests", "[]");
            notifier.handlePoll(prefs, notifications, contests);
            if (prefs != null && !prefs.isEmpty()) {
                store.cacheSet("prefs", prefs);
                store.saveCache(store.lastSync());
            }
        } catch (Exception e) {
            // Ignore malformed poll results.
        }
    }

    // ---------- sync ----------

    public void sync(final Callback done) {
        if (!host.isOnline()) {
            synchronized (this) {
                lastSyncError = "No internet connection.";
                conflicts.clear();
            }
            host.onSyncStateChanged();
            if (done != null) done.onDone();
            return;
        }
        synchronized (this) {
            conflicts.clear();
        }
        if (store.queueCount() > 0) {
            String wire = store.queueWireJson();
            call("window.__cpApiCall && window.__cpApiCall(__ID__, 'POST', '/offline/sync/', " + JSONObject.quote(wire) + ");", new Callback1() {
                @Override
                public void onResult(String raw) {
                    handleActions(raw, done);
                }
            });
        } else {
            collect(done);
        }
    }

    private void handleActions(String raw, final Callback done) {
        try {
            JSONObject root = new JSONObject(raw);
            int status = root.optInt("status", 0);
            if (status != 200) {
                String error;
                if (root.optBoolean("noSession", false)) error = "Sign in to CODEPULSE to sync.";
                else if (status == 401) error = "Session expired. Sign in again.";
                else if (status == 0) error = "Cannot reach the CODEPULSE server. Your changes stay in the queue.";
                else error = "The server refused the offline changes (" + status + ").";
                synchronized (this) {
                    lastSyncError = error;
                }
                host.onSyncStateChanged();
                if (done != null) done.onDone();
                return;
            }
            JSONObject body = new JSONObject(root.optString("body", "{}"));
            JSONArray rows = body.optJSONArray("results");
            String actionError = "";
            if (rows != null) {
                for (int i = 0; i < rows.length(); i++) {
                    JSONObject row = rows.optJSONObject(i);
                    if (row == null) continue;
                    String id = row.optString("id", "");
                    String actionStatus = row.optString("status", "");
                    JSONObject server = row.optJSONObject("server");
                    if (server != null) {
                        int problemId = server.optInt("id", 0);
                        if (problemId > 0) store.setOverride(problemId, server);
                    }
                    String title = store.queueTitle(id);
                    if ("conflict".equals(actionStatus)) {
                        synchronized (this) {
                            conflicts.add(title);
                        }
                        store.queueRemove(id);
                    } else if ("applied".equals(actionStatus) || "duplicate".equals(actionStatus)) {
                        store.queueRemove(id);
                    } else if ("not_found".equals(actionStatus)) {
                        synchronized (this) {
                            conflicts.add(title + " (removed on the server)");
                        }
                        store.queueRemove(id);
                    } else {
                        actionError = "One offline change was rejected: " + row.optString("detail", "");
                        store.queueRemove(id);
                    }
                }
            }
            if (!actionError.isEmpty()) {
                synchronized (this) {
                    lastSyncError = actionError;
                }
            }
        } catch (Exception e) {
            synchronized (this) {
                lastSyncError = "The server sent invalid data. Your changes stay in the queue.";
            }
            host.onSyncStateChanged();
            if (done != null) done.onDone();
            return;
        }
        collect(done);
    }

    private void collect(final Callback done) {
        call("window.__cpCollectCall && window.__cpCollectCall(__ID__);", new Callback1() {
            @Override
            public void onResult(String raw) {
                handleCollect(raw);
                if (done != null) done.onDone();
            }
        });
    }

    private void handleCollect(String raw) {
        try {
            JSONObject root = new JSONObject(raw);
            int status = root.optInt("status", 0);
            boolean noSession = root.optBoolean("noSession", false);
            if (status != 200) {
                String error;
                if (noSession) {
                    error = "Sign in to CODEPULSE to sync.";
                } else if (status == 401) {
                    error = "Session expired. Sign in again.";
                    if (!sessionNoticeShown) {
                        sessionNoticeShown = true;
                        notifier.notifyRoute("/login", 5102, "Session expired",
                                "Sign in to CODEPULSE again to sync offline changes.", Notifier.CHANNEL_ALERTS);
                    }
                } else {
                    error = "Could not refresh cached data. " + root.optString("error", "");
                }
                synchronized (this) {
                    lastSyncError = error;
                }
                host.onSyncStateChanged();
                return;
            }
            JSONObject data = root.optJSONObject("data");
            if (data != null) {
                for (String key : CACHE_KEYS) {
                    String value = data.optString(key, null);
                    if (value != null) store.cacheSet(key, value);
                }
                store.removeOverrides();
                store.saveCache(NativeStore.nowIso());
            }
            synchronized (this) {
                lastSyncError = "";
            }
            host.onSyncStateChanged();
            if (host.isShowingOffline() && host.isOnline()) host.reloadSite();
        } catch (Exception e) {
            synchronized (this) {
                lastSyncError = "The server sent invalid data. Cached data is unchanged.";
            }
            host.onSyncStateChanged();
        }
    }

    public void clearCache() {
        store.clearCache();
        synchronized (this) {
            conflicts.clear();
            lastSyncError = "";
        }
        host.onSyncStateChanged();
    }

    // ---------- offline page ----------

    public String buildOfflineHtml() {
        String template = "";
        try {
            InputStream input = context.getAssets().open("offline.html");
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int read;
            while ((read = input.read(buffer)) > 0) out.write(buffer, 0, read);
            input.close();
            template = new String(out.toByteArray(), "UTF-8");
        } catch (Exception e) {
            return "<!DOCTYPE html><html><body style='background:#080b09;color:#e8f3ec;font-family:sans-serif;padding:24px'>" +
                    "<h2>CODEPULSE Offline</h2><p>Offline data is not available on this device yet.</p></body></html>";
        }
        String lang = "fa".equals(store.getString("language", "en")) ? "fa" : "en";
        String data = store.buildOfflineDataJson().replace("</", "<\\/");
        String queue = store.queueSummariesJson().replace("</", "<\\/");
        String lastSync = store.lastSync();
        return template
                .replace("__LANG__", lang)
                .replace("__DIR__", "fa".equals(lang) ? "rtl" : "ltr")
                .replace("__VERSION__", version)
                .replace("__LAST_SYNC__", lastSync == null ? "" : lastSync.replace("'", ""))
                .replace("__DATA_JSON__", data)
                .replace("__QUEUE_JSON__", queue);
    }
}
