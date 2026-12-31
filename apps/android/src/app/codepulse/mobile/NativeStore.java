package app.codepulse.mobile;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.text.ParseException;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.Date;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.TimeZone;
import java.util.UUID;

/**
 * Local settings, offline cache and offline action queue.
 * No auth tokens or passwords are stored here.
 */
public class NativeStore {
    private static final String PREFS = "codepulse_native";
    private static final Object LOCK = new Object();

    private final SharedPreferences prefs;
    private final File cacheFile;
    private final File queueFile;

    private JSONObject cacheData = new JSONObject();
    private JSONObject overrides = new JSONObject();
    private String lastSync = "";
    private JSONArray queue = new JSONArray();

    public NativeStore(Context context) {
        prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        cacheFile = new File(context.getFilesDir(), "offline_cache.json");
        queueFile = new File(context.getFilesDir(), "offline_queue.json");
        loadCache();
        loadQueue();
    }

    // ---------- settings ----------

    public boolean getBool(String key, boolean fallback) {
        return prefs.getBoolean(key, fallback);
    }

    public void setBool(String key, boolean value) {
        prefs.edit().putBoolean(key, value).apply();
    }

    public String getString(String key, String fallback) {
        String value = prefs.getString(key, fallback);
        return value == null ? fallback : value;
    }

    public void setString(String key, String value) {
        prefs.edit().putString(key, value == null ? "" : value).apply();
    }

    public static boolean validTime(String value) {
        if (value == null || value.length() != 5 || value.charAt(2) != ':') return false;
        for (int i = 0; i < 5; i++) {
            if (i == 2) continue;
            if (value.charAt(i) < '0' || value.charAt(i) > '9') return false;
        }
        int hour = Integer.parseInt(value.substring(0, 2));
        int minute = Integer.parseInt(value.substring(3, 5));
        return hour >= 0 && hour <= 23 && minute >= 0 && minute <= 59;
    }

    /** Maps bridge keys to stored settings. Returns false for unknown keys or bad values. */
    public static String storageKeyFor(String bridgeKey) {
        if ("notifications".equals(bridgeKey)) return "notifications";
        if ("contestReminders".equals(bridgeKey)) return "contest_reminders";
        if ("dailyReminders".equals(bridgeKey)) return "daily_reminders";
        if ("autoUpdateChecks".equals(bridgeKey)) return "auto_update";
        if ("offlineSync".equals(bridgeKey)) return "offline_sync";
        if ("backgroundNotifications".equals(bridgeKey)) return "background_notifications";
        if ("appLock".equals(bridgeKey)) return "app_lock";
        if ("closedReminders".equals(bridgeKey)) return "closed_reminders";
        if ("quietHours".equals(bridgeKey)) return "quiet_hours";
        return null;
    }

    // ---------- seen lists (avoid duplicate notifications) ----------

    public synchronized boolean seenHas(String name, String item) {
        JSONArray list = loadSeen(name);
        for (int i = 0; i < list.length(); i++) {
            if (item.equals(list.optString(i))) return true;
        }
        return false;
    }

    public synchronized void seenAdd(String name, String item, int max) {
        JSONArray list = loadSeen(name);
        for (int i = 0; i < list.length(); i++) {
            if (item.equals(list.optString(i))) return;
        }
        list.put(item);
        while (list.length() > max) list.remove(0);
        prefs.edit().putString("seen_" + name, list.toString()).apply();
    }

    private JSONArray loadSeen(String name) {
        try {
            return new JSONArray(prefs.getString("seen_" + name, "[]"));
        } catch (Exception e) {
            return new JSONArray();
        }
    }

    // ---------- cache ----------

    private void loadCache() {
        try {
            JSONObject root = new JSONObject(readFile(cacheFile));
            cacheData = root.optJSONObject("data");
            if (cacheData == null) cacheData = new JSONObject();
            overrides = root.optJSONObject("overrides");
            if (overrides == null) overrides = new JSONObject();
            lastSync = root.optString("last_sync", "");
        } catch (Exception e) {
            cacheData = new JSONObject();
            overrides = new JSONObject();
            lastSync = "";
        }
    }

    public synchronized void cacheSet(String key, String rawJson) {
        try {
            cacheData.put(key, rawJson == null ? "" : rawJson);
        } catch (JSONException e) {
            // Ignore a value that cannot be stored.
        }
    }

    public synchronized String cacheGet(String key) {
        return cacheData.optString(key, "");
    }

    public synchronized void removeOverrides() {
        overrides = new JSONObject();
    }

    public synchronized void setOverride(int problemId, JSONObject server) {
        try {
            overrides.put(String.valueOf(problemId), server);
        } catch (JSONException e) {
            // Ignore.
        }
    }

    public synchronized boolean hasData() {
        return cacheData.length() > 0;
    }

    public synchronized String lastSync() {
        return lastSync == null ? "" : lastSync;
    }

    public synchronized void saveCache(String stamp) {
        lastSync = stamp == null ? "" : stamp;
        try {
            JSONObject root = new JSONObject();
            root.put("data", cacheData);
            root.put("overrides", overrides);
            root.put("last_sync", lastSync);
            writeFile(cacheFile, root.toString());
        } catch (JSONException e) {
            // Ignore.
        }
    }

    public synchronized void clearCache() {
        cacheData = new JSONObject();
        overrides = new JSONObject();
        lastSync = "";
        try {
            JSONObject root = new JSONObject();
            root.put("data", cacheData);
            root.put("overrides", overrides);
            root.put("last_sync", "");
            writeFile(cacheFile, root.toString());
        } catch (JSONException e) {
            // Ignore.
        }
    }

    static Object parseAny(String raw) {
        if (raw == null) return null;
        String text = raw.trim();
        try {
            if (text.startsWith("[")) return new JSONArray(text);
            return new JSONObject(text);
        } catch (Exception e) {
            return null;
        }
    }

    // ---------- queue ----------

    private void loadQueue() {
        try {
            queue = new JSONArray(readFile(queueFile));
        } catch (Exception e) {
            queue = new JSONArray();
        }
    }

    private void saveQueue() {
        writeFile(queueFile, queue.toString());
    }

    public synchronized int queueCount() {
        return queue.length();
    }

    public synchronized void queueUpsert(String type, int problemId, String title, String notes, boolean bookmarked, String base) {
        try {
            for (int i = 0; i < queue.length(); i++) {
                JSONObject existing = queue.optJSONObject(i);
                if (existing == null) continue;
                if (type.equals(existing.optString("type")) && existing.optInt("problemId") == problemId) {
                    existing.put("notes", notes == null ? "" : notes);
                    existing.put("bookmarked", bookmarked);
                    existing.put("baseUpdatedAt", base == null ? "" : base);
                    if (title != null && !title.isEmpty()) existing.put("title", title);
                    saveQueue();
                    return;
                }
            }
            JSONObject item = new JSONObject();
            item.put("id", UUID.randomUUID().toString());
            item.put("type", type);
            item.put("problemId", problemId);
            item.put("title", title == null || title.isEmpty() ? "Problem" : title);
            item.put("notes", notes == null ? "" : notes);
            item.put("bookmarked", bookmarked);
            item.put("baseUpdatedAt", base == null ? "" : base);
            item.put("createdAt", nowIso());
            queue.put(item);
            saveQueue();
        } catch (JSONException e) {
            // Ignore.
        }
    }

    /** Stores one general offline action (status, review, goal) with its own JSON payload. */
    public synchronized void queueRawAction(String type, String title, JSONObject payload) {
        if (type == null || payload == null) return;
        try {
            String matchKey = type + ":" + payload.optInt("problem_id", 0) + ":" + payload.optInt("review_id", 0)
                    + ":" + payload.optInt("goal_id", 0);
            for (int i = 0; i < queue.length(); i++) {
                JSONObject existing = queue.optJSONObject(i);
                if (existing == null) continue;
                if (type.equals(existing.optString("type")) && matchKey.equals(existing.optString("match"))) {
                    if ("goal_progress".equals(type)) {
                        JSONObject old = existing.optJSONObject("payload");
                        int total = (old == null ? 0 : old.optInt("increment", 0)) + payload.optInt("increment", 0);
                        payload.put("increment", total);
                    }
                    existing.put("payload", payload);
                    existing.put("title", title == null || title.isEmpty() ? "Offline change" : title);
                    saveQueue();
                    return;
                }
            }
            JSONObject item = new JSONObject();
            item.put("id", UUID.randomUUID().toString());
            item.put("type", type);
            item.put("title", title == null || title.isEmpty() ? "Offline change" : title);
            item.put("payload", payload);
            item.put("match", matchKey);
            item.put("createdAt", nowIso());
            queue.put(item);
            saveQueue();
        } catch (JSONException e) {
            // Ignore.
        }
    }

    public synchronized void queueRemove(String id) {
        if (id == null) return;
        JSONArray next = new JSONArray();
        for (int i = 0; i < queue.length(); i++) {
            JSONObject item = queue.optJSONObject(i);
            if (item != null && !id.equals(item.optString("id"))) next.put(item);
        }
        queue = next;
        saveQueue();
    }

    public synchronized String queueTitle(String id) {
        for (int i = 0; i < queue.length(); i++) {
            JSONObject item = queue.optJSONObject(i);
            if (item != null && id.equals(item.optString("id"))) return item.optString("title", "Offline change");
        }
        return "Offline change";
    }

    /** Body for POST /api/offline/sync/. */
    public synchronized String queueWireJson() {
        JSONArray actions = new JSONArray();
        for (int i = 0; i < queue.length(); i++) {
            JSONObject item = queue.optJSONObject(i);
            if (item == null) continue;
            try {
                JSONObject action = new JSONObject();
                action.put("id", item.optString("id"));
                action.put("type", item.optString("type"));
                JSONObject rawPayload = item.optJSONObject("payload");
                if (rawPayload != null) {
                    action.put("payload", rawPayload);
                    actions.put(action);
                    continue;
                }
                JSONObject payload = new JSONObject();
                payload.put("problem_id", item.optInt("problemId"));
                payload.put("base_updated_at", item.optString("baseUpdatedAt"));
                if ("problem_notes".equals(item.optString("type"))) {
                    payload.put("personal_notes", item.optString("notes"));
                } else {
                    payload.put("is_bookmarked", item.optBoolean("bookmarked"));
                }
                action.put("payload", payload);
                actions.put(action);
            } catch (JSONException e) {
                // Skip.
            }
        }
        JSONObject body = new JSONObject();
        try {
            body.put("actions", actions);
        } catch (JSONException e) {
            // Ignore.
        }
        return body.toString();
    }

    /** API cache entries for the website offline UI, keyed by API path. */
    public synchronized String buildApiCacheJson() {
        JSONObject out = new JSONObject();
        if (lastSync == null || lastSync.isEmpty()) return out.toString();
        String[][] defs = {
                {"overview", "/overview/"},
                {"plan", "/plan/"},
                {"daily", "/daily/"},
                {"problems", "/problems/?is_bookmarked=true&page_size=100&ordering=-updated_at"},
                {"learning_paths", "/learning/paths/"},
                {"learning_progress", "/learning/progress/"},
                {"profile", "/auth/profile/"},
                {"prefs", "/notifications/preferences/"},
                {"weak_topics", "/analytics/weak-topics/"},
                {"streak", "/analytics/streak/"},
                {"weekly_summary", "/analytics/weekly-summary/"},
                {"reviews", "/reviews/?page_size=100&ordering=due_at"}
        };
        for (String[] def : defs) {
            String raw = cacheData.optString(def[0], "");
            if (raw.isEmpty()) continue;
            Object parsed = parseAny(raw);
            if (parsed == null) continue;
            try {
                JSONObject entry = new JSONObject();
                entry.put("data", parsed);
                entry.put("savedAt", lastSync);
                out.put(def[1], entry);
            } catch (JSONException e) {
                // Skip a value that cannot be encoded.
            }
        }
        return out.toString();
    }

    // ---------- helpers ----------

    public static String nowIso() {
        SimpleDateFormat format = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.US);
        format.setTimeZone(TimeZone.getTimeZone("UTC"));
        return format.format(new Date());
    }

    /** Parses an ISO-8601 timestamp with fractional seconds or an offset. Returns -1 on error. */
    public static long parseIso(String raw) {
        if (raw == null || raw.isEmpty()) return -1;
        try {
            String text = raw.trim();
            int dot = text.indexOf('.');
            int zone = -1;
            for (int i = 0; i < text.length(); i++) {
                char c = text.charAt(i);
                if ((c == 'Z' || c == 'z') && i > 10) { zone = i; break; }
                if ((c == '+' || c == '-') && i > 10) { zone = i; break; }
            }
            if (zone < 0) zone = text.length();
            String base = text.substring(0, dot >= 0 && dot < zone ? dot : zone);
            String fraction = dot >= 0 && dot < zone ? text.substring(dot + 1, zone) : "";
            while (fraction.length() < 3) fraction = fraction + "0";
            if (fraction.length() > 3) fraction = fraction.substring(0, 3);
            String zonePart = text.substring(zone);
            if (zonePart.isEmpty() || zonePart.equalsIgnoreCase("Z")) zonePart = "Z";
            else {
                // Normalize +0330 to +03:30
                if (zonePart.length() == 5) zonePart = zonePart.substring(0, 3) + ":" + zonePart.substring(3);
            }
            String normalized = base + "." + fraction + zonePart;
            SimpleDateFormat format = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSSXXX", Locale.US);
            format.setLenient(false);
            return format.parse(normalized).getTime();
        } catch (ParseException e) {
            try {
                SimpleDateFormat fallback = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US);
                fallback.setTimeZone(TimeZone.getTimeZone("UTC"));
                return fallback.parse(raw.trim()).getTime();
            } catch (Exception ignored) {
                return -1;
            }
        } catch (Exception e) {
            return -1;
        }
    }

    public static int compareVersions(String a, String b) {
        String[] pa = (a == null ? "0" : a).split("\\.");
        String[] pb = (b == null ? "0" : b).split("\\.");
        int n = Math.max(pa.length, pb.length);
        for (int i = 0; i < n; i++) {
            int va = 0, vb = 0;
            try { if (i < pa.length) va = Integer.parseInt(pa[i].replaceAll("[^0-9].*", "")); } catch (Exception ignored) { }
            try { if (i < pb.length) vb = Integer.parseInt(pb[i].replaceAll("[^0-9].*", "")); } catch (Exception ignored) { }
            if (va < vb) return -1;
            if (va > vb) return 1;
        }
        return 0;
    }

    public static boolean validVersion(String value) {
        if (value == null || value.isEmpty() || value.length() > 24) return false;
        return value.matches("^[0-9]+(\\.[0-9]+){0,3}$");
    }

    private static String readFile(File file) throws IOException {
        if (!file.exists()) return "";
        FileInputStream input = new FileInputStream(file);
        try {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int read;
            while ((read = input.read(buffer)) > 0) out.write(buffer, 0, read);
            return new String(out.toByteArray(), "UTF-8");
        } finally {
            try { input.close(); } catch (IOException ignored) { }
        }
    }

    private static void writeFile(File file, String text) {
        FileOutputStream output = null;
        try {
            File temp = new File(file.getParentFile(), file.getName() + ".tmp");
            output = new FileOutputStream(temp);
            output.write(text.getBytes("UTF-8"));
            output.getFD().sync();
            output.close();
            output = null;
            if (file.exists()) file.delete();
            if (!temp.renameTo(file)) {
                // Fall back to a direct write.
                output = new FileOutputStream(file);
                output.write(text.getBytes("UTF-8"));
                output.close();
                output = null;
                temp.delete();
            }
        } catch (IOException e) {
            // Ignore disk errors; the in-memory state stays valid.
        } finally {
            if (output != null) {
                try { output.close(); } catch (IOException ignored) { }
            }
        }
    }
}
