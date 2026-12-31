package app.codepulse.mobile;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.Calendar;

/**
 * Reminders that still arrive when the app is closed.
 *
 * Android wakes ReminderReceiver about every 15 minutes. The receiver reads the
 * last synced cache and raises contest countdowns, due review reminders, the
 * daily practice reminder, and a streak risk alert. No account token is stored
 * in the native layer, so server-only events (battle invites, tournament
 * rounds, rating changes) arrive while the app or background service runs.
 */
public class ClosedReminders {
    public static final String ACTION_TICK = "app.codepulse.mobile.REMINDER_TICK";
    private static final int REQUEST_CODE = 7100;
    private static final long INTERVAL_MS = 15L * 60L * 1000L;

    public static void schedule(Context context, NativeStore store) {
        try {
            AlarmManager alarm = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
            if (alarm == null) return;
            Intent intent = new Intent(context, ReminderReceiver.class);
            intent.setAction(ACTION_TICK);
            int flags = PendingIntent.FLAG_UPDATE_CURRENT;
            if (Build.VERSION.SDK_INT >= 23) flags |= PendingIntent.FLAG_IMMUTABLE;
            PendingIntent pending = PendingIntent.getBroadcast(context, REQUEST_CODE, intent, flags);
            boolean wanted = store.getBool("notifications", true) && store.getBool("closed_reminders", true);
            if (!wanted) {
                alarm.cancel(pending);
                return;
            }
            alarm.setInexactRepeating(AlarmManager.RTC_WAKEUP, System.currentTimeMillis() + 60000L, INTERVAL_MS, pending);
        } catch (Exception ignored) {
            // The app still works when the alarm cannot be scheduled.
        }
    }

    /** Runs one reminder pass from the cached data. Safe to call repeatedly. */
    public static void run(Context context, NativeStore store, Notifier notifier) {
        try {
            if (!store.getBool("notifications", true)) return;
            if (Notifier.localQuietHoursActive(store)) return;
            JSONObject prefs = parseObject(store.cacheGet("prefs"));
            boolean contestReminders = store.getBool("contest_reminders", true)
                    && prefs.optBoolean("competition", true);
            if (contestReminders && !inQuietHours(prefs, "contest")) {
                remindContests(context, store, notifier);
            }
            boolean daily = store.getBool("daily_reminders", true) && prefs.optBoolean("daily", true);
            if (daily && !inQuietHours(prefs, "daily")) {
                notifier.maybeDailyReminder(store.getString("daily_reminder_time", "19:00"));
                remindDueReviews(store, notifier);
                remindStreakRisk(store, notifier);
            }
        } catch (Exception ignored) {
            // A bad cache must never crash the receiver.
        }
    }

    private static void remindContests(Context context, NativeStore store, Notifier notifier) {
        try {
            JSONArray contests = new JSONArray(store.cacheGet("contests"));
            long now = System.currentTimeMillis();
            for (int i = 0; i < contests.length(); i++) {
                JSONObject contest = contests.optJSONObject(i);
                if (contest == null) continue;
                String startRaw = contest.optString("start_at", "");
                long start = NativeStore.parseIso(startRaw);
                if (start < 0) continue;
                long until = start - now;
                if (until <= 0 || until > 24L * 60L * 60L * 1000L) continue;
                int window = until <= 20L * 60L * 1000L ? 2
                        : until <= 3L * 60L * 60L * 1000L ? 1
                        : 0;
                int id = contest.optInt("id", 0);
                String source = contest.optString("__cpSource", "saved");
                String key = "contest:" + source + ":" + id + ":" + startRaw;
                String windowKey = key + (window == 0 ? ":1d" : window == 1 ? ":3h" : "");
                if (store.seenHas("contest_keys", windowKey)) continue;
                store.seenAdd("contest_keys", windowKey, 300);
                String title;
                String message;
                if (window == 2) {
                    int minutes = (int) Math.max(1, until / 60000L);
                    title = "Contest starting soon";
                    message = contest.optString("name", "Contest") + " starts in " + minutes + " minutes.";
                } else if (window == 1) {
                    int hours = (int) Math.max(1, Math.round(until / 3600000.0));
                    title = "Contest reminder";
                    message = contest.optString("name", "Contest") + " starts in about " + hours + (hours == 1 ? " hour." : " hours.");
                } else {
                    title = "Contest reminder";
                    message = contest.optString("name", "Contest") + " starts in about 1 day.";
                }
                notifier.notifyContest(title, message, contest.optString("url", ""),
                        300 + (Math.abs(windowKey.hashCode()) % 10000));
            }
        } catch (Exception ignored) {
            // Missing contest cache: nothing to remind.
        }
    }

    private static void remindDueReviews(NativeStore store, Notifier notifier) {
        try {
            JSONObject overview = parseObject(store.cacheGet("overview"));
            JSONObject stats = overview.optJSONObject("stats");
            if (stats == null) return;
            int due = stats.optInt("reviews_due", 0);
            if (due <= 0) return;
            Calendar now = Calendar.getInstance();
            if (now.get(Calendar.HOUR_OF_DAY) < 9) return;
            String today = dayString(now);
            if (today.equals(store.getString("last_reviews_reminder", ""))) return;
            store.setString("last_reviews_reminder", today);
            notifier.notifyRoute("/reviews", 421, "Reviews due",
                    due + (due == 1 ? " problem is" : " problems are") + " due for review.", Notifier.CHANNEL_REMINDERS);
        } catch (Exception ignored) {
            // Ignore.
        }
    }

    private static void remindStreakRisk(NativeStore store, Notifier notifier) {
        try {
            JSONObject streak = parseObject(store.cacheGet("streak"));
            int current = streak.optInt("current_streak", 0);
            if (current <= 0) return;
            Calendar now = Calendar.getInstance();
            if (now.get(Calendar.HOUR_OF_DAY) < 20) return;
            String today = dayString(now);
            JSONArray days = streak.optJSONArray("days");
            boolean doneToday = false;
            if (days != null) {
                for (int i = 0; i < days.length(); i++) {
                    JSONObject day = days.optJSONObject(i);
                    if (day != null && today.equals(day.optString("date", "")) && day.optBoolean("active", false)) {
                        doneToday = true;
                        break;
                    }
                }
            }
            if (doneToday) return;
            if (today.equals(store.getString("last_streak_reminder", ""))) return;
            store.setString("last_streak_reminder", today);
            notifier.notifyRoute("/daily", 422, "Keep your streak",
                    "Your " + current + "-day streak is at risk. Solve one problem today.", Notifier.CHANNEL_REMINDERS);
        } catch (Exception ignored) {
            // Ignore.
        }
    }

    private static JSONObject parseObject(String raw) {
        try {
            return new JSONObject(raw == null || raw.isEmpty() ? "{}" : raw);
        } catch (Exception e) {
            return new JSONObject();
        }
    }

    private static String dayString(Calendar now) {
        return String.format("%04d-%02d-%02d", now.get(Calendar.YEAR), now.get(Calendar.MONTH) + 1, now.get(Calendar.DAY_OF_MONTH));
    }

    private static boolean inQuietHours(JSONObject prefs, String kind) {
        if ("account".equals(kind) || "system".equals(kind)) return false;
        if (!prefs.has("quiet_start") || !prefs.has("quiet_end")) return false;
        if (prefs.isNull("quiet_start") || prefs.isNull("quiet_end")) return false;
        int start = prefs.optInt("quiet_start", -1);
        int end = prefs.optInt("quiet_end", -1);
        if (start < 0 || end < 0 || start == end) return false;
        int hour = Calendar.getInstance().get(Calendar.HOUR_OF_DAY);
        if (start < end) return hour >= start && hour < end;
        return hour >= start || hour < end;
    }
}
