package app.codepulse.mobile;

import android.app.Activity;
import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.lang.reflect.Method;
import java.util.Calendar;

/** Native Android notifications: channels, permission, polls and local reminders. */
public class Notifier {
    public static final String CHANNEL_ALERTS = "codepulse_alerts";
    public static final String CHANNEL_REMINDERS = "codepulse_reminders";
    public static final String CHANNEL_UPDATES = "codepulse_updates";
    public static final String CHANNEL_SYNC = "codepulse_sync";
    public static final String CHANNEL_BACKGROUND = "codepulse_background";
    public static final int UPDATE_NOTIFICATION_ID = 9901;

    private final Context context;
    private final NativeStore store;
    private final NotificationManager manager;

    public Notifier(Context context, NativeStore store) {
        this.context = context;
        this.store = store;
        this.manager = (NotificationManager) context.getSystemService(Context.NOTIFICATION_SERVICE);
        ensureChannels();
    }

    public void ensureChannels() {
        if (Build.VERSION.SDK_INT < 26 || manager == null) return;
        try {
            Class<?> channelClass = Class.forName("android.app.NotificationChannel");
            Class<?> managerClass = Class.forName("android.app.NotificationManager");
            Method createChannel = managerClass.getMethod("createNotificationChannel", channelClass);
            Object alerts = makeChannel(channelClass, CHANNEL_ALERTS, "CODEPULSE notifications", "Contest, battle, friend and account notifications", 4);
            Object reminders = makeChannel(channelClass, CHANNEL_REMINDERS, "CODEPULSE reminders", "Contest starting and daily practice reminders", 3);
            Object updates = makeChannel(channelClass, CHANNEL_UPDATES, "CODEPULSE updates", "Update checks and download progress", 2);
            Object sync = makeChannel(channelClass, CHANNEL_SYNC, "CODEPULSE sync", "Offline synchronization messages", 2);
            Object background = makeChannel(channelClass, CHANNEL_BACKGROUND, "CODEPULSE background", "Background notification status", 2);
            createChannel.invoke(manager, alerts);
            createChannel.invoke(manager, reminders);
            createChannel.invoke(manager, updates);
            createChannel.invoke(manager, sync);
            createChannel.invoke(manager, background);
        } catch (Exception e) {
            // Channels are optional on older releases; notifications still work.
        }
    }

    private Object makeChannel(Class<?> channelClass, String id, String name, String description, int importance) throws Exception {
        Object channel = channelClass.getConstructor(String.class, CharSequence.class, int.class).newInstance(id, name, importance);
        Method setDescription = channelClass.getMethod("setDescription", String.class);
        setDescription.invoke(channel, description);
        Method enableVibration = channelClass.getMethod("enableVibration", boolean.class);
        enableVibration.invoke(channel, importance >= 3);
        return channel;
    }

    public boolean canPost() {
        if (manager == null) return false;
        if (Build.VERSION.SDK_INT >= 33) {
            try {
                if (context.checkSelfPermission("android.permission.POST_NOTIFICATIONS") != 0) return false;
            } catch (Exception e) {
                // Fall through to areNotificationsEnabled.
            }
        }
        if (Build.VERSION.SDK_INT >= 24) {
            try {
                Method method = manager.getClass().getMethod("areNotificationsEnabled");
                Object result = method.invoke(manager);
                if (result instanceof Boolean) return (Boolean) result;
            } catch (Exception e) {
                return true;
            }
        }
        return true;
    }

    public String permissionState() {
        if (manager == null) return "unsupported";
        if (canPost()) return "granted";
        if (Build.VERSION.SDK_INT >= 33) return "prompt";
        return "denied";
    }

    public void requestPermission(Activity activity) {
        if (activity == null || Build.VERSION.SDK_INT < 33) {
            // Before Android 13 the system has no runtime notification permission dialog.
            if (Build.VERSION.SDK_INT >= 26 && !canPost()) openNotificationSettings();
            return;
        }
        try {
            activity.requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 1001);
        } catch (Exception e) {
            // Ignore; state() reports the permission as not granted.
        }
    }

    public void openNotificationSettings() {
        try {
            Intent intent;
            if (Build.VERSION.SDK_INT >= 26) {
                intent = new Intent("android.settings.APP_NOTIFICATION_SETTINGS");
                intent.putExtra("android.provider.extra.APP_PACKAGE", context.getPackageName());
            } else {
                intent = new Intent("android.settings.APPLICATION_DETAILS_SETTINGS");
                intent.setData(Uri.parse("package:" + context.getPackageName()));
            }
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (Exception ignored) {
            // Ignore.
        }
    }

    public void notifyRoute(String route, int id, String title, String message, String channel) {
        if (!canPost()) return;
        try {
            Notification.Builder builder = new Notification.Builder(context);
            builder.setSmallIcon(context.getApplicationInfo().icon);
            builder.setContentTitle(title == null ? "CODEPULSE" : title);
            builder.setContentText(message == null ? "" : message);
            if (message != null && message.length() > 60) {
                builder.setStyle(new Notification.BigTextStyle().bigText(message));
            }
            builder.setAutoCancel(true);
            builder.setColor(0xFF00C878);
            builder.setPriority(Notification.PRIORITY_HIGH);
            Intent intent = new Intent(context, MainActivity.class);
            intent.setAction(Intent.ACTION_VIEW);
            intent.setData(Uri.parse("codepulse://open"));
            intent.putExtra("codepulse_route", route == null ? "/settings?tab=notifications" : route);
            intent.addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            PendingIntent pending = PendingIntent.getActivity(context, id, intent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            builder.setContentIntent(pending);
            builder.addAction(android.R.drawable.ic_menu_view, "Open", pending);
            if (Build.VERSION.SDK_INT >= 26) {
                try {
                    Method setChannelId = Notification.Builder.class.getMethod("setChannelId", String.class);
                    setChannelId.invoke(builder, channel == null ? CHANNEL_ALERTS : channel);
                } catch (Exception ignored) {
                    // Channel is optional.
                }
            }
            manager.notify(id, builder.build());
        } catch (Exception e) {
            // Never crash the app because a notification failed.
        }
    }

    /** Contest notification with an Open contest button that starts the contest link. */
    public void notifyContest(String title, String message, String url, int id) {
        if (!canPost()) return;
        try {
            Notification.Builder builder = new Notification.Builder(context);
            builder.setSmallIcon(context.getApplicationInfo().icon);
            builder.setContentTitle(title == null ? "CODEPULSE" : title);
            builder.setContentText(message == null ? "" : message);
            if (message != null && message.length() > 60) {
                builder.setStyle(new Notification.BigTextStyle().bigText(message));
            }
            builder.setAutoCancel(true);
            builder.setColor(0xFF00C878);
            builder.setPriority(Notification.PRIORITY_HIGH);
            PendingIntent open;
            if (url != null && (url.startsWith("http://") || url.startsWith("https://"))) {
                Intent external = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
                external.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                open = PendingIntent.getActivity(context, id, external, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            } else {
                Intent intent = new Intent(context, MainActivity.class);
                intent.setAction(Intent.ACTION_VIEW);
                intent.setData(Uri.parse("codepulse://contests"));
                intent.putExtra("codepulse_route", "/contests");
                intent.addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
                open = PendingIntent.getActivity(context, id, intent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            }
            builder.setContentIntent(open);
            builder.addAction(android.R.drawable.ic_menu_send, "Open contest", open);
            if (Build.VERSION.SDK_INT >= 26) {
                try {
                    Method setChannelId = Notification.Builder.class.getMethod("setChannelId", String.class);
                    setChannelId.invoke(builder, CHANNEL_REMINDERS);
                } catch (Exception ignored) {
                    // Channel is optional.
                }
            }
            manager.notify(id, builder.build());
        } catch (Exception e) {
            // Never crash the app because a notification failed.
        }
    }

    /** Persistent notification that keeps the process alive for background polling. */
    public Notification backgroundNotification() {
        Notification.Builder builder = new Notification.Builder(context);
        builder.setSmallIcon(context.getApplicationInfo().icon);
        builder.setContentTitle("CODEPULSE notifications are active");
        builder.setContentText("Contest and smart reminders can arrive while the app is hidden.");
        builder.setOngoing(true);
        builder.setAutoCancel(false);
        builder.setColor(0xFF00C878);
        builder.setPriority(Notification.PRIORITY_LOW);
        Intent intent = new Intent(context, MainActivity.class);
        intent.setAction(Intent.ACTION_VIEW);
        intent.setData(Uri.parse("codepulse://settings"));
        intent.putExtra("codepulse_route", "/settings?tab=application");
        intent.addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent pending = PendingIntent.getActivity(
                context, BackgroundService.NOTIFICATION_ID, intent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        builder.setContentIntent(pending);
        if (Build.VERSION.SDK_INT >= 26) {
            try {
                Method setChannelId = Notification.Builder.class.getMethod("setChannelId", String.class);
                setChannelId.invoke(builder, CHANNEL_BACKGROUND);
            } catch (Exception ignored) {
                // Channel is optional.
            }
        }
        return builder.build();
    }

    public void notifyUpdateProgress(int percent, String text) {
        if (!canPost()) return;
        try {
            Notification.Builder builder = new Notification.Builder(context);
            builder.setSmallIcon(context.getApplicationInfo().icon);
            builder.setContentTitle("CODEPULSE update");
            builder.setContentText(text);
            builder.setOngoing(true);
            builder.setAutoCancel(false);
            builder.setColor(0xFF00C878);
            builder.setPriority(Notification.PRIORITY_LOW);
            Intent intent = new Intent(context, MainActivity.class);
            intent.setAction(Intent.ACTION_VIEW);
            intent.setData(Uri.parse("codepulse://settings"));
            PendingIntent pending = PendingIntent.getActivity(context, UPDATE_NOTIFICATION_ID, intent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            builder.setContentIntent(pending);
            if (Build.VERSION.SDK_INT >= 26) {
                try {
                    Method setChannelId = Notification.Builder.class.getMethod("setChannelId", String.class);
                    setChannelId.invoke(builder, CHANNEL_UPDATES);
                } catch (Exception ignored) {
                    // Channel is optional.
                }
            }
            if (percent >= 0) {
                builder.setProgress(100, Math.max(0, Math.min(100, percent)), false);
            } else {
                builder.setProgress(0, 0, true);
            }
            manager.notify(UPDATE_NOTIFICATION_ID, builder.build());
        } catch (Exception e) {
            // Ignore.
        }
    }

    public void cancelUpdateProgress() {
        if (manager == null) return;
        try {
            manager.cancel(UPDATE_NOTIFICATION_ID);
        } catch (Exception ignored) {
            // Ignore.
        }
    }

    // ---------- poll handling ----------

    /** Handles the result of the JS poll (prefs, unread notifications, upcoming contests). */
    /** True while the user's local quiet hours are active. */
    public static boolean localQuietHoursActive(NativeStore store) {
        if (store == null || !store.getBool("quiet_hours", false)) return false;
        Calendar now = Calendar.getInstance();
        int nowMin = now.get(Calendar.HOUR_OF_DAY) * 60 + now.get(Calendar.MINUTE);
        return QuietHours.active(true, store.getString("quiet_start", "22:00"),
                store.getString("quiet_end", "07:00"), nowMin);
    }

    public void handlePoll(String prefsRaw, String listRaw, String contestsRaw) {
        try {
            JSONObject prefs = new JSONObject(prefsRaw == null ? "{}" : prefsRaw);
            JSONObject page = new JSONObject(listRaw == null ? "{}" : listRaw);
            JSONArray contests = new JSONArray(contestsRaw == null ? "[]" : contestsRaw);

            boolean notificationsOn = store.getBool("notifications", true);
            boolean contestReminders = store.getBool("contest_reminders", true);
            boolean dailyReminders = store.getBool("daily_reminders", true);
            String reminderTime = store.getString("daily_reminder_time", "19:00");
            String lastPoll = store.getString("last_poll", "");
            long baseline = NativeStore.parseIso(lastPoll);
            boolean firstPoll = baseline < 0;
            boolean inApp = prefs.optBoolean("in_app", true);

            if (inApp) {
                JSONArray rows = page.optJSONArray("results");
                if (rows != null) {
                    // Oldest first, so notifications appear in order.
                    for (int i = rows.length() - 1; i >= 0; i--) {
                        JSONObject item = rows.optJSONObject(i);
                        if (item == null) continue;
                        int id = item.optInt("id", 0);
                        if (id <= 0) continue;
                        String key = String.valueOf(id);
                        if (store.seenHas("notification_ids", key)) continue;
                        store.seenAdd("notification_ids", key, 500);
                        if (firstPoll) continue;
                        if (!notificationsOn) continue;
                        String kind = item.optString("kind", "");
                        String url = item.optString("url", "");
                        String category = categoryFor(kind, url);
                        if (category != null && !prefs.optBoolean(category, true)) continue;
                        if ("competition".equals(category) && url.startsWith("/contests") && !contestReminders) continue;
                        if ("daily".equals(category) || "daily".equals(kind) || "review".equals(kind) || "goal".equals(kind)) {
                            if (!dailyReminders) continue;
                        }
                        if (inQuietHours(prefs, kind)) continue;
                        String channel = isReminder(kind, category) ? CHANNEL_REMINDERS : CHANNEL_ALERTS;
                        notifyRoute(routeFor(kind, url), 2000 + (id % 100000), item.optString("title", "CODEPULSE"),
                                item.optString("message", ""), channel);
                    }
                }
            }

            if (notificationsOn && contestReminders && prefs.optBoolean("competition", true) && !inQuietHours(prefs, "contest")) {
                long now = System.currentTimeMillis();
                for (int i = 0; i < contests.length(); i++) {
                    JSONObject contest = contests.optJSONObject(i);
                    if (contest == null) continue;
                    String startRaw = contest.optString("start_at", "");
                    long start = NativeStore.parseIso(startRaw);
                    if (start < 0) continue;
                    long until = start - now;
                    if (until <= 0 || until > 24L * 60L * 60L * 1000L) continue;
                    // Windows: one day, three hours, then the existing twenty minutes.
                    int window = until <= 20L * 60L * 1000L ? 2
                            : until <= 3L * 60L * 60L * 1000L ? 1
                            : 0;
                    int id = contest.optInt("id", 0);
                    String source = contest.optString("__cpSource", "saved");
                    String key = "contest:" + source + ":" + id + ":" + startRaw;
                    String windowKey = key + (window == 0 ? ":1d" : window == 1 ? ":3h" : "");
                    if (!store.seenHas("contest_keys", windowKey)) {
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
                        notifyContest(title, message, contest.optString("url", ""),
                                300 + (Math.abs(windowKey.hashCode()) % 10000));
                    }
                }
            }

            if (notificationsOn && dailyReminders && prefs.optBoolean("daily", true) && !inQuietHours(prefs, "daily")) {
                maybeDailyReminder(reminderTime);
            }

            store.setString("last_poll", NativeStore.nowIso());
        } catch (Exception e) {
            // A bad response must not crash the app.
        }
    }

    private boolean isReminder(String kind, String category) {
        return "contest".equals(kind) || "daily".equals(kind) || "review".equals(kind) || "goal".equals(kind)
                || "competition".equals(category) || "daily".equals(category);
    }

    /** Fires the local daily practice reminder once per day at the chosen time (also works offline). */
    public void maybeDailyReminder(String reminderTime) {
        if (!store.getBool("notifications", true) || !store.getBool("daily_reminders", true)) return;
        if (localQuietHoursActive(store)) return;
        if (!NativeStore.validTime(reminderTime)) reminderTime = "19:00";
        int hour = Integer.parseInt(reminderTime.substring(0, 2));
        int minute = Integer.parseInt(reminderTime.substring(3, 5));
        Calendar now = Calendar.getInstance();
        String today = String.format("%04d-%02d-%02d", now.get(Calendar.YEAR), now.get(Calendar.MONTH) + 1, now.get(Calendar.DAY_OF_MONTH));
        String last = store.getString("last_daily_reminder", "");
        boolean due = now.get(Calendar.HOUR_OF_DAY) > hour
                || (now.get(Calendar.HOUR_OF_DAY) == hour && now.get(Calendar.MINUTE) >= minute);
        if (!due || today.equals(last)) return;
        store.setString("last_daily_reminder", today);
        notifyRoute("/daily", 401, "Daily practice", "Your daily practice is ready.", CHANNEL_REMINDERS);
    }

    public void tickDailyReminder() {
        String prefsRaw = store.cacheGet("prefs");
        boolean allowed = true;
        String kind = "daily";
        if (prefsRaw != null && !prefsRaw.isEmpty()) {
            try {
                JSONObject prefs = new JSONObject(prefsRaw);
                allowed = prefs.optBoolean("daily", true) && !inQuietHours(prefs, kind);
            } catch (Exception ignored) {
                // Use defaults.
            }
        }
        if (allowed) maybeDailyReminder(store.getString("daily_reminder_time", "19:00"));
    }

    private static String categoryFor(String kind, String url) {
        if (url != null && !url.isEmpty()) {
            if (url.startsWith("/contests") || url.startsWith("/battles") || url.startsWith("/friends")) return "competition";
            if (url.startsWith("/teams")) return "team";
            if (url.startsWith("/learning")) return "learning";
            if (url.startsWith("/profile/trophies")) return "achievements";
            if (url.startsWith("/settings")) return "account";
        }
        if ("contest".equals(kind)) return "competition";
        if ("daily".equals(kind) || "review".equals(kind) || "goal".equals(kind)) return "daily";
        if ("learning".equals(kind)) return "learning";
        if ("team".equals(kind)) return "team";
        if ("achievement".equals(kind)) return "achievements";
        if ("sync".equals(kind) || "account".equals(kind)) return "account";
        return null;
    }

    private static String routeFor(String kind, String url) {
        if (url != null && !url.isEmpty()) return url.startsWith("/") ? url : "/" + url;
        if ("contest".equals(kind)) return "/contests";
        if ("daily".equals(kind)) return "/daily";
        if ("review".equals(kind)) return "/reviews";
        if ("goal".equals(kind)) return "/goals";
        if ("learning".equals(kind)) return "/learning";
        if ("team".equals(kind)) return "/teams";
        if ("achievement".equals(kind)) return "/profile/trophies";
        return "/settings?tab=notifications";
    }

    private boolean inQuietHours(JSONObject prefs, String kind) {
        if ("account".equals(kind) || "system".equals(kind)) return false;
        if (localQuietHoursActive(store)) return true;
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
