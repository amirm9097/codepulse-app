#include "app.h"
#include "quiet_hours.h"
#include <string.h>
#include <stdlib.h>

typedef struct {
    App *app;
    char *respond_id;
    GPtrArray *conflicts;
    char *action_error;
} SyncContext;

static const char *category_for(const char *kind, const char *url)
{
    if (url != NULL) {
        if (g_str_has_prefix(url, "/contests") || g_str_has_prefix(url, "/battles") || g_str_has_prefix(url, "/friends")) return "competition";
        if (g_str_has_prefix(url, "/teams")) return "team";
        if (g_str_has_prefix(url, "/learning")) return "learning";
        if (g_str_has_prefix(url, "/profile/trophies")) return "achievements";
        if (g_str_has_prefix(url, "/settings")) return "account";
    }
    if (kind == NULL) return NULL;
    if (strcmp(kind, "contest") == 0) return "competition";
    if (strcmp(kind, "daily") == 0 || strcmp(kind, "review") == 0 || strcmp(kind, "goal") == 0) return "daily";
    if (strcmp(kind, "learning") == 0) return "learning";
    if (strcmp(kind, "team") == 0) return "team";
    if (strcmp(kind, "achievement") == 0) return "achievements";
    if (strcmp(kind, "sync") == 0 || strcmp(kind, "account") == 0) return "account";
    return NULL;
}

static char *route_for(const char *kind, const char *url)
{
    if (url != NULL && *url != '\0') {
        if (*url == '/') return g_strdup(url);
        char *fixed = g_strdup_printf("/%s", url);
        return fixed;
    }
    if (kind != NULL) {
        if (strcmp(kind, "contest") == 0) return g_strdup("/contests");
        if (strcmp(kind, "daily") == 0) return g_strdup("/daily");
        if (strcmp(kind, "review") == 0) return g_strdup("/reviews");
        if (strcmp(kind, "goal") == 0) return g_strdup("/goals");
        if (strcmp(kind, "learning") == 0) return g_strdup("/learning");
        if (strcmp(kind, "team") == 0) return g_strdup("/teams");
        if (strcmp(kind, "achievement") == 0) return g_strdup("/profile/trophies");
    }
    return g_strdup("/settings?tab=notifications");
}

static gboolean in_quiet_hours(App *app, const JVal *prefs, const char *kind)
{
    if (kind != NULL && (strcmp(kind, "account") == 0 || strcmp(kind, "system") == 0)) return FALSE;
    if (settings_bool(app, "quiet_hours", FALSE)) {
        char *start_text = settings_string(app, "quiet_start", "22:00");
        char *end_text = settings_string(app, "quiet_end", "07:00");
        GDateTime *local_now = g_date_time_new_now_local();
        int now_minutes = g_date_time_get_hour(local_now) * 60 + g_date_time_get_minute(local_now);
        g_date_time_unref(local_now);
        gboolean active = quiet_hours_active(1, start_text, end_text, now_minutes) != 0;
        g_free(start_text);
        g_free(end_text);
        if (active) return TRUE;
    }
    JVal *start = j_get(prefs, "quiet_start");
    JVal *end = j_get(prefs, "quiet_end");
    if (start == NULL || end == NULL || start->type != J_NUM || end->type != J_NUM) return FALSE;
    int start_hour = (int)start->u.n;
    int end_hour = (int)end->u.n;
    if (start_hour == end_hour) return FALSE;
    GDateTime *now = g_date_time_new_now_local();
    int hour = g_date_time_get_hour(now);
    g_date_time_unref(now);
    if (start_hour < end_hour) return hour >= start_hour && hour < end_hour;
    return hour >= start_hour || hour < end_hour;
}

static void on_poll_result(App *app, const char *raw, gpointer data)
{
    (void)data;
    if (raw == NULL || *raw == '\0') return;
    JVal *root = j_parse(raw);
    if (root == NULL) return;
    if (!j_bool(root, "ok", FALSE)) {
        int status = j_int(root, "status", 0);
        gboolean no_session = j_bool(root, "noSession", FALSE);
        if (status == 401 && !no_session && !app->session_notice_shown) {
            app->session_notice_shown = TRUE;
            app_notify(app, L(app, "Session expired", "نشست منقضی شد"),
                L(app, "Sign in to CODEPULSE again to get notifications.", "برای دریافت اعلان‌ها دوباره وارد کدپالس شو."), "/login");
        }
        j_free(root);
        return;
    }
    JVal *prefs = j_parse(j_str(root, "prefs", "{}"));
    if (prefs == NULL) prefs = j_parse("{}");
    JVal *page = j_parse(j_str(root, "notifications", "{}"));
    JVal *contests = j_parse(j_str(root, "contests", "[]"));
    if (prefs == NULL || page == NULL) {
        j_free(root); j_free(prefs); j_free(page); j_free(contests);
        return;
    }
    gboolean notifications_on = settings_bool(app, "notifications", TRUE);
    gboolean contest_reminders = settings_bool(app, "contest_reminders", TRUE);
    gboolean daily_reminders = settings_bool(app, "daily_reminders", TRUE);
    char *reminder_time = settings_string(app, "daily_reminder_time", "19:00");
    char *last_poll = settings_string(app, "last_poll", "");
    GDateTime *baseline = parse_iso(last_poll);
    gboolean first_poll = baseline == NULL;
    gboolean in_app = j_bool(prefs, "in_app", TRUE);

    if (in_app) {
        JVal *rows = j_get(page, "results");
        for (int i = j_len(rows) - 1; i >= 0; i--) {
            JVal *item = j_at(rows, i);
            if (item == NULL) continue;
            int id = j_int(item, "id", 0);
            if (id <= 0) continue;
            char id_buf[32];
            g_snprintf(id_buf, sizeof(id_buf), "%d", id);
            if (settings_seen_has(app, "notification_ids", id_buf)) continue;
            settings_seen_add(app, "notification_ids", id_buf, 500);
            if (first_poll) continue;
            if (!notifications_on) continue;
            const char *kind = j_str(item, "kind", "");
            const char *url = j_str(item, "url", "");
            const char *category = category_for(kind, url);
            if (category != NULL && !j_bool(prefs, category, TRUE)) continue;
            if (category != NULL && strcmp(category, "competition") == 0 && g_str_has_prefix(url, "/contests") && !contest_reminders) continue;
            if ((category != NULL && strcmp(category, "daily") == 0) || strcmp(kind, "daily") == 0 || strcmp(kind, "review") == 0 || strcmp(kind, "goal") == 0) {
                if (!daily_reminders) continue;
            }
            if (in_quiet_hours(app, prefs, kind)) continue;
            char *route = route_for(kind, url);
            app_notify(app, j_str(item, "title", "CODEPULSE"), j_str(item, "message", ""), route);
            g_free(route);
        }
    }

    if (notifications_on && contest_reminders && j_bool(prefs, "competition", TRUE) && !in_quiet_hours(app, prefs, "contest")) {
        GDateTime *now = g_date_time_new_now_utc();
        for (int i = 0; i < j_len(contests); i++) {
            JVal *contest = j_at(contests, i);
            if (contest == NULL) continue;
            const char *start_raw = j_str(contest, "start_at", "");
            GDateTime *start = parse_iso(start_raw);
            if (start == NULL) continue;
            gint64 until = g_date_time_difference(start, now);
            g_date_time_unref(start);
            if (until <= 0 || until > G_TIME_SPAN_DAY) continue;
            /* One reminder per contest poll: one day, three hours, then twenty minutes. */
            int window = until <= 20 * 60 * G_TIME_SPAN_SECOND ? 2
                : until <= 3 * 60 * 60 * G_TIME_SPAN_SECOND ? 1
                : 0;
            int id = j_int(contest, "id", 0);
            const char *source = j_str(contest, "__cpSource", "saved");
            char *key = g_strdup_printf("contest:%s:%d:%s%s", source, id, start_raw,
                window == 0 ? ":1d" : window == 1 ? ":3h" : "");
            if (!settings_seen_has(app, "contest_keys", key)) {
                settings_seen_add(app, "contest_keys", key, 300);
                char *message;
                const char *title;
                if (window == 2) {
                    int minutes = (int)(until / (60 * G_TIME_SPAN_SECOND));
                    if (minutes < 1) minutes = 1;
                    title = L(app, "Contest starting soon", "مسابقه به‌زودی شروع می‌شود");
                    message = g_strdup_printf("%s %s %d %s", j_str(contest, "name", "Contest"),
                        L(app, "starts in", "شروع می‌شود در"), minutes, L(app, "minutes.", "دقیقه."));
                } else if (window == 1) {
                    int hours = (int)((until + 30 * 60 * G_TIME_SPAN_SECOND) / (60 * 60 * G_TIME_SPAN_SECOND));
                    if (hours < 1) hours = 1;
                    title = L(app, "Contest reminder", "یادآوری مسابقه");
                    message = g_strdup_printf("%s %s %d %s", j_str(contest, "name", "Contest"),
                        L(app, "starts in about", "حدود"), hours, L(app, "hours.", "ساعت دیگر شروع می‌شود."));
                } else {
                    title = L(app, "Contest reminder", "یادآوری مسابقه");
                    message = g_strdup_printf("%s %s", j_str(contest, "name", "Contest"),
                        L(app, "starts in about 1 day.", "حدود ۱ روز دیگر شروع می‌شود."));
                }
                app_notify(app, title, message, "/contests");
                g_free(message);
            }
            g_free(key);
        }
        g_date_time_unref(now);
    }

    if (notifications_on && daily_reminders && j_bool(prefs, "daily", TRUE) && !in_quiet_hours(app, prefs, "daily")) {
        int hour = 19, minute = 0;
        if (time_is_valid(reminder_time)) {
            hour = (reminder_time[0] - '0') * 10 + (reminder_time[1] - '0');
            minute = (reminder_time[3] - '0') * 10 + (reminder_time[4] - '0');
        }
        GDateTime *local = g_date_time_new_now_local();
        char *today = g_date_time_format(local, "%Y-%m-%d");
        char *last_daily = settings_string(app, "last_daily_reminder", "");
        gboolean due = g_date_time_get_hour(local) > hour
            || (g_date_time_get_hour(local) == hour && g_date_time_get_minute(local) >= minute);
        if (due && strcmp(last_daily, today) != 0) {
            settings_set_string(app, "last_daily_reminder", today);
            app_notify(app, L(app, "Daily practice", "تمرین روزانه"),
                L(app, "Your daily practice is ready.", "تمرین روزانه‌ات آماده است."), "/daily");
        }
        g_free(today);
        g_free(last_daily);
        g_date_time_unref(local);
    }

    char *stamp = now_iso();
    settings_set_string(app, "last_poll", stamp);
    g_free(stamp);
    cp_settings_save(app);

    if (baseline != NULL) g_date_time_unref(baseline);
    g_free(reminder_time);
    g_free(last_poll);
    j_free(prefs);
    j_free(page);
    j_free(contests);
    j_free(root);
}

void poll_start(App *app)
{
    if (app->web == NULL || !app->online) return;
    gboolean need_contests = settings_bool(app, "notifications", TRUE) && settings_bool(app, "contest_reminders", TRUE);
    js_call_poll(app, need_contests, on_poll_result, NULL);
}

static void sync_finish(SyncContext *ctx, gboolean success, const char *error, gboolean refresh_cache)
{
    (void)refresh_cache;
    App *app = ctx->app;
    g_free(app->last_sync_error);
    app->last_sync_error = success ? g_strdup("") : g_strdup(error != NULL ? error : "Synchronization failed.");
    if (ctx->action_error != NULL && *ctx->action_error != '\0') {
        g_free(app->last_sync_error);
        app->last_sync_error = g_strdup(ctx->action_error);
    }
    g_ptr_array_set_size(app->conflicts, 0);
    for (guint i = 0; i < ctx->conflicts->len; i++) {
        g_ptr_array_add(app->conflicts, g_strdup((const char *)ctx->conflicts->pdata[i]));
    }
    if (ctx->conflicts->len > 0) {
        GString *list = g_string_new(NULL);
        for (guint i = 0; i < ctx->conflicts->len; i++) {
            if (i > 0) g_string_append(list, ", ");
            g_string_append(list, (const char *)ctx->conflicts->pdata[i]);
        }
        app_notify(app, L(app, "Sync conflict", "تعارض همگام‌سازی"),
            list->str, "");
        g_string_free(list, TRUE);
    }
    update_bars(app);
    if (ctx->respond_id != NULL) respond_bridge(app, ctx->respond_id, TRUE, build_state_json(app), NULL);
    g_ptr_array_free(ctx->conflicts, TRUE);
    g_free(ctx->action_error);
    g_free(ctx->respond_id);
    g_free(ctx);
}

static void on_sync_collect(App *app, const char *raw, gpointer data)
{
    SyncContext *ctx = data;
    JVal *root = j_parse(raw);
    if (root == NULL) {
        sync_finish(ctx, FALSE, "The server sent invalid data. Cached data is unchanged.", FALSE);
        return;
    }
    int status = j_int(root, "status", 0);
    gboolean no_session = j_bool(root, "noSession", FALSE);
    if (status != 200) {
        char *error;
        if (no_session) error = g_strdup(L(app, "Sign in to CODEPULSE to sync.", "برای همگام‌سازی وارد کدپالس شو."));
        else if (status == 401) {
            error = g_strdup(L(app, "Session expired. Sign in again.", "نشست منقضی شد. دوباره وارد شو."));
            if (!app->session_notice_shown) {
                app->session_notice_shown = TRUE;
                app_notify(app, L(app, "Session expired", "نشست منقضی شد"),
                    L(app, "Sign in to CODEPULSE again to sync offline changes.", "برای همگام‌سازی تغییرات آفلاین دوباره وارد کدپالس شو."), "/login");
            }
        } else {
            const char *detail = j_str(root, "error", "");
            error = g_strdup_printf("%s %s", L(app, "Could not refresh cached data.", "به‌روزرسانی داده‌های ذخیره‌شده ناموفق بود."), detail);
        }
        sync_finish(ctx, FALSE, error, FALSE);
        g_free(error);
        j_free(root);
        return;
    }
    JVal *data_obj = j_get(root, "data");
    const char *keys[] = { "overview", "plan", "daily", "problems", "learning_paths", "learning_progress", "profile", "prefs", "weak_topics", "streak", "weekly_summary" };
    for (guint i = 0; i < G_N_ELEMENTS(keys); i++) {
        const char *value = j_str(data_obj, keys[i], NULL);
        if (value != NULL) cache_set(app, keys[i], value);
    }
    cache_remove_prefix(app, "problem_");
    char *stamp = now_iso();
    cache_set_last_sync(app, stamp);
    g_free(stamp);
    cache_save(app);
    char *cache_script = build_cache_script(app);
    if (cache_script != NULL && *cache_script != '\0') js_eval(app, cache_script);
    g_free(cache_script);
    sync_finish(ctx, TRUE, NULL, TRUE);
    j_free(root);
}

static void on_sync_actions(App *app, const char *raw, gpointer data)
{
    SyncContext *ctx = data;
    JVal *root = j_parse(raw);
    if (root == NULL) {
        sync_finish(ctx, FALSE, "The server sent invalid data. Your changes stay in the queue.", FALSE);
        return;
    }
    int status = j_int(root, "status", 0);
    if (status != 200) {
        char *error;
        if (j_bool(root, "noSession", FALSE)) error = g_strdup(L(app, "Sign in to CODEPULSE to sync.", "برای همگام‌سازی وارد کدپالس شو."));
        else if (status == 401) error = g_strdup(L(app, "Session expired. Sign in again.", "نشست منقضی شد. دوباره وارد شو."));
        else if (status == 0) error = g_strdup(L(app, "Cannot reach the CODEPULSE server. Your changes stay in the queue.", "به سرور کدپالس نمی‌رسیم. تغییرات تو در صف می‌مانند."));
        else error = g_strdup_printf("%s %d", L(app, "The server refused the offline changes.", "سرور تغییرات آفلاین را نپذیرفت."), status);
        sync_finish(ctx, FALSE, error, FALSE);
        g_free(error);
        j_free(root);
        return;
    }
    JVal *body = j_parse(j_str(root, "body", "{}"));
    JVal *rows = body != NULL ? j_get(body, "results") : NULL;
    GPtrArray *queue_items = queue_load(app);
    for (int i = 0; i < j_len(rows); i++) {
        JVal *row = j_at(rows, i);
        if (row == NULL) continue;
        const char *id = j_str(row, "id", "");
        const char *action_status = j_str(row, "status", "");
        JVal *server = j_get(row, "server");
        if (server != NULL && server->type == J_OBJ) {
            int problem_id = j_int(server, "id", 0);
            if (problem_id > 0) {
                char key[64];
                g_snprintf(key, sizeof(key), "problem_%d", problem_id);
                char *json = j_to_json(server);
                cache_set(app, key, json);
                g_free(json);
            }
        }
        const char *title = NULL;
        for (guint q = 0; q < queue_items->len; q++) {
            QueueItem *item = (QueueItem *)queue_items->pdata[q];
            if (strcmp(item->id, id) == 0) { title = item->title; break; }
        }
        if (strcmp(action_status, "conflict") == 0) {
            g_ptr_array_add(ctx->conflicts, g_strdup(title != NULL ? title : "Offline change"));
            queue_remove(app, id);
        } else if (strcmp(action_status, "applied") == 0 || strcmp(action_status, "duplicate") == 0) {
            queue_remove(app, id);
        } else if (strcmp(action_status, "not_found") == 0) {
            char *label = g_strdup_printf("%s%s", title != NULL ? title : "Offline change", L(app, " (removed on the server)", " (در سرور حذف شده)"));
            g_ptr_array_add(ctx->conflicts, label);
            queue_remove(app, id);
        } else {
            const char *detail = j_str(row, "detail", "");
            g_free(ctx->action_error);
            ctx->action_error = g_strdup_printf("%s %s", L(app, "One offline change was rejected:", "یک تغییر آفلاین رد شد:"), detail);
            queue_remove(app, id);
        }
    }
    if (body != NULL) cache_save(app);
    queue_free_items(queue_items);
    j_free(body);
    j_free(root);
    js_call_collect(app, on_sync_collect, ctx);
}

void sync_start(App *app, const char *respond_id)
{
    if (!app->network_available) {
        g_free(app->last_sync_error);
        app->last_sync_error = g_strdup(L(app, "No internet connection.", "اینترنت در دسترس نیست."));
        update_bars(app);
        if (respond_id != NULL) respond_bridge(app, respond_id, TRUE, build_state_json(app), NULL);
        return;
    }
    SyncContext *ctx = g_new0(SyncContext, 1);
    ctx->app = app;
    ctx->respond_id = g_strdup(respond_id);
    ctx->conflicts = g_ptr_array_new_with_free_func(g_free);
    if (queue_count(app) > 0) {
        char *wire = queue_wire_json(app);
        js_call_api(app, "POST", "/offline/sync/", wire, on_sync_actions, ctx);
        g_free(wire);
    } else {
        js_call_collect(app, on_sync_collect, ctx);
    }
}

