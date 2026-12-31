package app.codepulse.mobile;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.widget.RemoteViews;

import org.json.JSONArray;
import org.json.JSONObject;

/** Home-screen widget: today's plan, streak, solved count, and next contest countdown. */
public class CodepulseWidget extends AppWidgetProvider {
    private static final int REQUEST_ROOT = 7001;
    private static final int REQUEST_PLAN = 7011;
    private static final int REQUEST_STREAK = 7012;
    private static final int REQUEST_SOLVED = 7013;
    private static final int REQUEST_CONTEST = 7014;

    @Override
    public void onUpdate(Context context, AppWidgetManager manager, int[] appWidgetIds) {
        try {
            for (int id : appWidgetIds) manager.updateAppWidget(id, buildViews(context));
        } catch (Exception ignored) {
            // Ignore widget update failures.
        }
    }

    public static void updateAll(Context context) {
        try {
            AppWidgetManager manager = AppWidgetManager.getInstance(context);
            if (manager == null) return;
            int[] ids = manager.getAppWidgetIds(new ComponentName(context, CodepulseWidget.class));
            if (ids == null || ids.length == 0) return;
            for (int id : ids) manager.updateAppWidget(id, buildViews(context));
        } catch (Exception ignored) {
            // Widgets are optional.
        }
    }

    private static int resId(Context context, String name, String type) {
        return context.getResources().getIdentifier(name, type, context.getPackageName());
    }

    private static String widgetSize(NativeStore store) {
        String size = store.getString("widget_size", "medium");
        if (!"small".equals(size) && !"large".equals(size)) size = "medium";
        return size;
    }

    private static String layoutName(String size) {
        if ("small".equals(size)) return "widget_codepulse_small";
        if ("large".equals(size)) return "widget_codepulse_large";
        return "widget_codepulse_medium";
    }

    private static RemoteViews buildViews(Context context) {
        NativeStore store = new NativeStore(context);
        String size = widgetSize(store);
        int layout = resId(context, layoutName(size), "layout");
        if (layout == 0) layout = resId(context, "widget_codepulse_medium", "layout");
        if (layout == 0) layout = resId(context, "widget_codepulse", "layout");
        RemoteViews views = new RemoteViews(context.getPackageName(), layout);

        JSONObject overview = parseObject(store.cacheGet("overview"));
        JSONObject stats = overview.optJSONObject("stats");
        JSONObject plan = parseObject(store.cacheGet("plan"));
        JSONObject streak = parseObject(store.cacheGet("streak"));
        JSONArray contests = parseArray(store.cacheGet("contests"));

        int solved = stats == null ? -1 : stats.optInt("solved", -1);
        int streakDays = stats == null ? 0 : stats.optInt("streak", 0);
        if (streakDays == 0) streakDays = streak.optInt("current_streak", 0);
        JSONArray items = plan.optJSONArray("items");
        int planItems = items == null ? 0 : items.length();
        int reviewsDue = plan.optInt("reviews_due", stats == null ? 0 : stats.optInt("reviews_due", 0));

        String planText;
        if (planItems == 0 && reviewsDue == 0) planText = "Today: no plan yet";
        else planText = "Today: " + planItems + (planItems == 1 ? " task" : " tasks")
                    + (reviewsDue > 0 ? " · " + reviewsDue + " reviews due" : "");
        String streakText = "Streak: " + streakDays + (streakDays == 1 ? " day" : " days");
        String solvedText = solved >= 0 ? "Solved: " + solved : "Solved: —";
        String contestText = nextContestText(contests);
        String content = store.getString("widget_content", "all");
        boolean showAll = "all".equals(content);

        // Size controls which rows show when "All information" is selected:
        // small = today's plan, medium = plan and next contest, large = everything.
        boolean showPlan = "plan".equals(content) || showAll;
        boolean showContest = "contest".equals(content) || (showAll && !"small".equals(size));
        boolean showStreak = "streak".equals(content) || (showAll && "large".equals(size));
        boolean showSolved = "solved".equals(content) || (showAll && "large".equals(size));

        setText(views, context, "widget_plan", planText);
        setText(views, context, "widget_streak", streakText);
        setText(views, context, "widget_solved", solvedText);
        setText(views, context, "widget_contest", contestText);
        setVisible(views, context, "widget_plan", showPlan);
        setVisible(views, context, "widget_streak", showStreak);
        setVisible(views, context, "widget_solved", showSolved);
        setVisible(views, context, "widget_contest", showContest);

        // Each row opens its own page; the empty background opens the dashboard.
        setClick(context, views, "widget_root", "codepulse://dashboard", REQUEST_ROOT);
        setClick(context, views, "widget_plan", "codepulse://daily", REQUEST_PLAN);
        setClick(context, views, "widget_streak", "codepulse://dashboard", REQUEST_STREAK);
        setClick(context, views, "widget_solved", "codepulse://analytics", REQUEST_SOLVED);
        setClick(context, views, "widget_contest", "codepulse://contests", REQUEST_CONTEST);
        return views;
    }

    private static void setText(RemoteViews views, Context context, String name, String text) {
        int id = resId(context, name, "id");
        if (id != 0) views.setTextViewText(id, text);
    }

    private static void setVisible(RemoteViews views, Context context, String name, boolean visible) {
        int id = resId(context, name, "id");
        if (id != 0) views.setViewVisibility(id, visible ? android.view.View.VISIBLE : android.view.View.GONE);
    }

    private static void setClick(Context context, RemoteViews views, String name, String route, int requestCode) {
        int id = resId(context, name, "id");
        if (id == 0) return;
        Intent open = new Intent(context, MainActivity.class);
        open.setAction(Intent.ACTION_VIEW);
        open.setData(Uri.parse(route));
        open.addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        int flags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (android.os.Build.VERSION.SDK_INT >= 23) flags |= PendingIntent.FLAG_IMMUTABLE;
        PendingIntent pending = PendingIntent.getActivity(context, requestCode, open, flags);
        views.setOnClickPendingIntent(id, pending);
    }

    private static String nextContestText(JSONArray contests) {
        long now = System.currentTimeMillis();
        long soonest = -1;
        String name = "";
        for (int i = 0; i < contests.length(); i++) {
            JSONObject contest = contests.optJSONObject(i);
            if (contest == null) continue;
            long start = NativeStore.parseIso(contest.optString("start_at", ""));
            if (start <= now) continue;
            if (soonest < 0 || start < soonest) {
                soonest = start;
                name = contest.optString("name", "Contest");
            }
        }
        if (soonest < 0) return "Next contest: none saved";
        long diff = soonest - now;
        long days = diff / (24L * 60L * 60L * 1000L);
        long hours = (diff / (60L * 60L * 1000L)) % 24L;
        long minutes = (diff / 60000L) % 60L;
        String countdown = days > 0 ? days + "d " + hours + "h"
                : hours > 0 ? hours + "h " + minutes + "m"
                : Math.max(1, minutes) + "m";
        if (name.length() > 22) name = name.substring(0, 21) + "…";
        return "Next: " + name + " in " + countdown;
    }

    private static JSONObject parseObject(String raw) {
        try {
            return new JSONObject(raw == null || raw.isEmpty() ? "{}" : raw);
        } catch (Exception e) {
            return new JSONObject();
        }
    }

    private static JSONArray parseArray(String raw) {
        try {
            return new JSONArray(raw == null || raw.isEmpty() ? "[]" : raw);
        } catch (Exception e) {
            return new JSONArray();
        }
    }
}
