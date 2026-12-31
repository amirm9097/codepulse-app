#include "app.h"
#include <string.h>
#include <stdlib.h>

static void load_keyfile(GKeyFile *file, const char *path)
{
    GError *error = NULL;
    g_key_file_load_from_file(file, path, G_KEY_FILE_KEEP_COMMENTS, &error);
    if (error != NULL) g_error_free(error);
}

void cp_paths_init(App *app)
{
    const char *override = g_getenv("CODEPULSE_DATA_DIR");
    char *config_dir;
    char *data_dir;
    if (override != NULL && *override != '\0') {
        config_dir = g_build_filename(override, "config", NULL);
        data_dir = g_build_filename(override, "data", NULL);
    } else {
        config_dir = g_build_filename(g_get_user_config_dir(), "codepulse", NULL);
        data_dir = g_build_filename(g_get_user_data_dir(), "codepulse", NULL);
    }
    g_mkdir_with_parents(config_dir, 0700);
    g_mkdir_with_parents(data_dir, 0700);
    app->settings_path = g_build_filename(config_dir, "settings.ini", NULL);
    app->cache_path = g_build_filename(data_dir, "cache.ini", NULL);
    app->queue_path = g_build_filename(data_dir, "queue.ini", NULL);
    g_free(config_dir);
    g_free(data_dir);
}

void cp_settings_load(App *app)
{
    app->settings = g_key_file_new();
    load_keyfile(app->settings, app->settings_path);
    app->language = g_strdup(settings_string(app, "language", "en"));
}

void cp_settings_save(App *app)
{
    GError *error = NULL;
    if (!g_key_file_save_to_file(app->settings, app->settings_path, &error)) {
        if (error != NULL) g_error_free(error);
    }
}

void cp_cache_load(App *app)
{
    app->cache = g_key_file_new();
    load_keyfile(app->cache, app->cache_path);
}

void cp_queue_load(App *app)
{
    app->queue = g_key_file_new();
    load_keyfile(app->queue, app->queue_path);
}

gboolean settings_bool(App *app, const char *key, gboolean fallback)
{
    GError *error = NULL;
    gboolean value = g_key_file_get_boolean(app->settings, "settings", key, &error);
    if (error != NULL) { g_error_free(error); return fallback; }
    return value;
}

void settings_set_bool(App *app, const char *key, gboolean value)
{
    g_key_file_set_boolean(app->settings, "settings", key, value);
}

char *settings_string(App *app, const char *key, const char *fallback)
{
    GError *error = NULL;
    char *value = g_key_file_get_string(app->settings, "settings", key, &error);
    if (error != NULL) { g_error_free(error); return g_strdup(fallback); }
    if (value == NULL) return g_strdup(fallback);
    return value;
}

void settings_set_string(App *app, const char *key, const char *value)
{
    g_key_file_set_string(app->settings, "settings", key, value != NULL ? value : "");
}

gboolean setting_from_bridge(App *app, const char *bridge_key, const JVal *value)
{
    gboolean bool_value = FALSE;
    const char *text = j_string(value);
    if (value != NULL && value->type == J_BOOL) bool_value = value->u.b;
    gboolean is_bool = value != NULL && value->type == J_BOOL;

    if (strcmp(bridge_key, "dailyReminderTime") == 0) {
        if (text == NULL || !time_is_valid(text)) return FALSE;
        settings_set_string(app, "daily_reminder_time", text);
        cp_settings_save(app);
        return TRUE;
    }
    if (strcmp(bridge_key, "quietStart") == 0 || strcmp(bridge_key, "quietEnd") == 0) {
        if (text == NULL || !time_is_valid(text)) return FALSE;
        settings_set_string(app, strcmp(bridge_key, "quietStart") == 0 ? "quiet_start" : "quiet_end", text);
        cp_settings_save(app);
        return TRUE;
    }
    const char *key = NULL;
    if (strcmp(bridge_key, "notifications") == 0) key = "notifications";
    else if (strcmp(bridge_key, "contestReminders") == 0) key = "contest_reminders";
    else if (strcmp(bridge_key, "dailyReminders") == 0) key = "daily_reminders";
    else if (strcmp(bridge_key, "quietHours") == 0) key = "quiet_hours";
    else if (strcmp(bridge_key, "autoUpdateChecks") == 0) key = "auto_update";
    else if (strcmp(bridge_key, "offlineSync") == 0) key = "offline_sync";
    else if (strcmp(bridge_key, "startupOnLogin") == 0) key = "startup_on_login";
    else if (strcmp(bridge_key, "minimizeToTray") == 0) key = "minimize_tray";
    if (key == NULL || !is_bool) return FALSE;
    settings_set_bool(app, key, bool_value);
    cp_settings_save(app);
    if (strcmp(key, "startup_on_login") == 0) apply_startup_setting(app, bool_value);
    if (strcmp(key, "notifications") == 0) app->session_notice_shown = FALSE;
    return TRUE;
}

static gboolean list_has(GKeyFile *file, const char *group, const char *key, const char *item)
{
    GError *error = NULL;
    char *raw = g_key_file_get_string(file, group, key, &error);
    if (error != NULL) { g_error_free(error); return FALSE; }
    if (raw == NULL) return FALSE;
    gboolean found = FALSE;
    char **parts = g_strsplit(raw, ",", -1);
    for (int i = 0; parts[i] != NULL && !found; i++) {
        if (strcmp(parts[i], item) == 0) found = TRUE;
    }
    g_strfreev(parts);
    g_free(raw);
    return found;
}

static void list_add(GKeyFile *file, const char *group, const char *key, const char *item, int max_items)
{
    GError *error = NULL;
    char *raw = g_key_file_get_string(file, group, key, &error);
    if (error != NULL) { g_error_free(error); raw = NULL; }
    GPtrArray *parts = g_ptr_array_new_with_free_func(g_free);
    if (raw != NULL) {
        char **split = g_strsplit(raw, ",", -1);
        for (int i = 0; split[i] != NULL; i++) {
            if (*split[i] != '\0') g_ptr_array_add(parts, g_strdup(split[i]));
        }
        g_strfreev(split);
        g_free(raw);
    }
    g_ptr_array_add(parts, g_strdup(item));
    while ((int)parts->len > max_items) g_ptr_array_remove_index(parts, 0);
    GString *out = g_string_new(NULL);
    for (guint i = 0; i < parts->len; i++) {
        if (i > 0) g_string_append_c(out, ',');
        g_string_append(out, (const char *)parts->pdata[i]);
    }
    g_key_file_set_string(file, group, key, out->str);
    g_string_free(out, TRUE);
    g_ptr_array_free(parts, TRUE);
}

gboolean settings_seen_has(App *app, const char *key, const char *item)
{
    return list_has(app->settings, "seen", key, item);
}

void settings_seen_add(App *app, const char *key, const char *item, int max_items)
{
    list_add(app->settings, "seen", key, item, max_items);
}

char *cache_get(App *app, const char *key)
{
    GError *error = NULL;
    char *value = g_key_file_get_string(app->cache, "data", key, &error);
    if (error != NULL) { g_error_free(error); return NULL; }
    return value;
}

void cache_set(App *app, const char *key, const char *value)
{
    g_key_file_set_string(app->cache, "data", key, value != NULL ? value : "");
}

void cache_remove_prefix(App *app, const char *prefix)
{
    gsize count = 0;
    char **keys = g_key_file_get_keys(app->cache, "data", &count, NULL);
    if (keys == NULL) return;
    for (gsize i = 0; i < count; i++) {
        if (g_str_has_prefix(keys[i], prefix)) g_key_file_remove_key(app->cache, "data", keys[i], NULL);
    }
    g_strfreev(keys);
}

void cache_save(App *app)
{
    GError *error = NULL;
    if (!g_key_file_save_to_file(app->cache, app->cache_path, &error)) {
        if (error != NULL) g_error_free(error);
    }
}

void cache_clear(App *app)
{
    g_key_file_remove_group(app->cache, "data", NULL);
    g_key_file_remove_key(app->cache, "meta", "last_sync", NULL);
    cache_save(app);
}

gboolean cache_has_data(App *app)
{
    gsize count = 0;
    char **keys = g_key_file_get_keys(app->cache, "data", &count, NULL);
    if (keys == NULL) return FALSE;
    g_strfreev(keys);
    return count > 0;
}

char *cache_last_sync(App *app)
{
    GError *error = NULL;
    char *value = g_key_file_get_string(app->cache, "meta", "last_sync", &error);
    if (error != NULL) { g_error_free(error); return NULL; }
    return value;
}

void cache_set_last_sync(App *app, const char *stamp)
{
    g_key_file_set_string(app->cache, "meta", "last_sync", stamp != NULL ? stamp : "");
}

void queue_free_item(QueueItem *item)
{
    if (item == NULL) return;
    g_free(item->id);
    g_free(item->type);
    g_free(item->title);
    g_free(item->notes);
    g_free(item->base_updated_at);
    g_free(item->payload);
    g_free(item);
}

void queue_free_items(GPtrArray *items)
{
    if (items == NULL) return;
    for (guint i = 0; i < items->len; i++) queue_free_item((QueueItem *)items->pdata[i]);
    g_ptr_array_free(items, TRUE);
}

GPtrArray *queue_load(App *app)
{
    GPtrArray *items = g_ptr_array_new();
    gsize count = 0;
    char **keys = g_key_file_get_keys(app->queue, "queue", &count, NULL);
    if (keys == NULL) return items;
    for (gsize i = 0; i < count; i++) {
        char *raw = g_key_file_get_string(app->queue, "queue", keys[i], NULL);
        if (raw == NULL) continue;
        JVal *obj = j_parse(raw);
        g_free(raw);
        if (obj == NULL || obj->type != J_OBJ) { j_free(obj); continue; }
        QueueItem *item = g_new0(QueueItem, 1);
        item->id = g_strdup(j_str(obj, "id", keys[i]));
        item->type = g_strdup(j_str(obj, "type", ""));
        item->title = g_strdup(j_str(obj, "title", ""));
        item->notes = g_strdup(j_str(obj, "notes", ""));
        item->base_updated_at = g_strdup(j_str(obj, "baseUpdatedAt", ""));
        item->problem_id = j_int(obj, "problemId", 0);
        item->bookmarked = j_bool(obj, "bookmarked", FALSE);
        JVal *payload_val = j_get(obj, "payload");
        item->payload = payload_val != NULL && payload_val->type == J_OBJ ? g_strdup(j_to_json(payload_val)) : NULL;
        j_free(obj);
        if (item->problem_id > 0 || (item->payload != NULL && *item->payload != '\0')) g_ptr_array_add(items, item);
        else queue_free_item(item);
    }
    g_strfreev(keys);
    return items;
}

static char *queue_item_storage_json(QueueItem *item)
{
    GString *out = g_string_new("{");
    char *q = json_quote(item->id); g_string_append_printf(out, "\"id\":%s,", q); g_free(q);
    q = json_quote(item->type); g_string_append_printf(out, "\"type\":%s,", q); g_free(q);
    g_string_append_printf(out, "\"problemId\":%d,", item->problem_id);
    q = json_quote(item->title); g_string_append_printf(out, "\"title\":%s,", q); g_free(q);
    q = json_quote(item->notes ? item->notes : ""); g_string_append_printf(out, "\"notes\":%s,", q); g_free(q);
    g_string_append_printf(out, "\"bookmarked\":%s,", item->bookmarked ? "true" : "false");
    q = json_quote(item->base_updated_at ? item->base_updated_at : ""); g_string_append_printf(out, "\"baseUpdatedAt\":%s,", q); g_free(q);
    if (item->payload != NULL && *item->payload != '\0') g_string_append_printf(out, "\"payload\":%s,", item->payload);
    char *stamp = now_iso();
    q = json_quote(stamp); g_string_append_printf(out, "\"createdAt\":%s}", q); g_free(q);
    g_free(stamp);
    return g_string_free(out, FALSE);
}

static void queue_save_item(App *app, QueueItem *item)
{
    char *json = queue_item_storage_json(item);
    g_key_file_set_string(app->queue, "queue", item->id, json);
    g_free(json);
    GError *error = NULL;
    if (!g_key_file_save_to_file(app->queue, app->queue_path, &error)) {
        if (error != NULL) g_error_free(error);
    }
}

void queue_upsert(App *app, const char *type, int problem_id, const char *title, const char *notes, gboolean bookmarked, const char *base)
{
    GPtrArray *items = queue_load(app);
    QueueItem *existing = NULL;
    for (guint i = 0; i < items->len; i++) {
        QueueItem *item = (QueueItem *)items->pdata[i];
        if (strcmp(item->type, type) == 0 && item->problem_id == problem_id) { existing = item; break; }
    }
    if (existing != NULL) {
        // One pending action per problem and type, so the queue never has two competing changes.
        g_free(existing->notes);
        existing->notes = g_strdup(notes != NULL ? notes : "");
        existing->bookmarked = bookmarked;
        g_free(existing->base_updated_at);
        existing->base_updated_at = g_strdup(base != NULL ? base : "");
        if (title != NULL && *title != '\0') {
            g_free(existing->title);
            existing->title = g_strdup(title);
        }
        queue_save_item(app, existing);
        queue_free_items(items);
        return;
    }
    QueueItem *item = g_new0(QueueItem, 1);
    item->id = g_uuid_string_random();
    item->type = g_strdup(type);
    item->problem_id = problem_id;
    item->title = g_strdup(title != NULL && *title != '\0' ? title : "Problem");
    item->notes = g_strdup(notes != NULL ? notes : "");
    item->bookmarked = bookmarked;
    item->base_updated_at = g_strdup(base != NULL ? base : "");
    queue_save_item(app, item);
    queue_free_item(item);
    queue_free_items(items);
}

void queue_raw_upsert(App *app, const char *type, const char *title, const char *payload_json)
{
    if (type == NULL || payload_json == NULL || *payload_json == '\0') return;
    QueueItem *item = g_new0(QueueItem, 1);
    item->id = g_uuid_string_random();
    item->type = g_strdup(type);
    item->problem_id = 0;
    item->title = g_strdup(title != NULL && *title != '\0' ? title : "Offline change");
    item->notes = g_strdup("");
    item->base_updated_at = g_strdup("");
    item->payload = g_strdup(payload_json);
    queue_save_item(app, item);
    queue_free_item(item);
}

void queue_remove(App *app, const char *id)
{
    if (id == NULL) return;
    g_key_file_remove_key(app->queue, "queue", id, NULL);
    GError *error = NULL;
    if (!g_key_file_save_to_file(app->queue, app->queue_path, &error)) {
        if (error != NULL) g_error_free(error);
    }
}

int queue_count(App *app)
{
    gsize count = 0;
    char **keys = g_key_file_get_keys(app->queue, "queue", &count, NULL);
    if (keys == NULL) return 0;
    g_strfreev(keys);
    return (int)count;
}

char *queue_wire_json(App *app)
{
    GPtrArray *items = queue_load(app);
    GString *out = g_string_new("{\"actions\":[");
    for (guint i = 0; i < items->len; i++) {
        QueueItem *item = (QueueItem *)items->pdata[i];
        if (i > 0) g_string_append_c(out, ',');
        char *qid = json_quote(item->id);
        char *qtype = json_quote(item->type);
        if (item->payload != NULL && *item->payload != '\0') {
            g_string_append_printf(out, "{\"id\":%s,\"type\":%s,\"payload\":%s}", qid, qtype, item->payload);
            g_free(qid); g_free(qtype);
            continue;
        }
        char *qbase = json_quote(item->base_updated_at ? item->base_updated_at : "");
        g_string_append_printf(out, "{\"id\":%s,\"type\":%s,\"payload\":{\"problem_id\":%d,\"base_updated_at\":%s,", qid, qtype, item->problem_id, qbase);
        if (strcmp(item->type, "problem_notes") == 0) {
            char *qnotes = json_quote(item->notes ? item->notes : "");
            g_string_append_printf(out, "\"personal_notes\":%s", qnotes);
            g_free(qnotes);
        } else {
            g_string_append_printf(out, "\"is_bookmarked\":%s", item->bookmarked ? "true" : "false");
        }
        g_string_append(out, "}}");
        g_free(qid); g_free(qtype); g_free(qbase);
    }
    g_string_append(out, "]}");
    queue_free_items(items);
    return g_string_free(out, FALSE);
}

char *queue_summaries_json(App *app)
{
    GPtrArray *items = queue_load(app);
    GString *out = g_string_new("[");
    for (guint i = 0; i < items->len; i++) {
        QueueItem *item = (QueueItem *)items->pdata[i];
        if (i > 0) g_string_append_c(out, ',');
        char *qid = json_quote(item->id);
        char *qtype = json_quote(item->type);
        const char *kind = strcmp(item->type, "problem_notes") == 0 ? " - note" : strcmp(item->type, "problem_bookmark") == 0 ? " - bookmark" : "";
        char *label = g_strdup_printf("%s%s", item->title, kind);
        char *qlabel = json_quote(label);
        g_string_append_printf(out, "{\"id\":%s,\"type\":%s,\"label\":%s}", qid, qtype, qlabel);
        g_free(qid); g_free(qtype); g_free(label); g_free(qlabel);
    }
    g_string_append_c(out, ']');
    queue_free_items(items);
    return g_string_free(out, FALSE);
}

int compare_versions(const char *a, const char *b)
{
    char **pa = g_strsplit(a != NULL ? a : "0", ".", -1);
    char **pb = g_strsplit(b != NULL ? b : "0", ".", -1);
    int result = 0;
    unsigned int n = MAX(g_strv_length(pa), g_strv_length(pb));
    for (unsigned int i = 0; i < n && result == 0; i++) {
        int va = pa[i] != NULL ? atoi(pa[i]) : 0;
        int vb = pb[i] != NULL ? atoi(pb[i]) : 0;
        if (va != vb) result = va < vb ? -1 : 1;
    }
    g_strfreev(pa);
    g_strfreev(pb);
    return result;
}

gboolean version_valid(const char *v)
{
    if (v == NULL || *v == '\0' || strlen(v) > 24) return FALSE;
    int dots = 0;
    int digits = 0;
    for (const char *p = v; *p; p++) {
        if (*p == '.') {
            if (digits == 0) return FALSE;
            digits = 0;
            dots++;
            if (dots > 3) return FALSE;
        } else if (*p >= '0' && *p <= '9') {
            digits++;
        } else {
            return FALSE;
        }
    }
    return digits > 0 && dots >= 1;
}

gboolean time_is_valid(const char *t)
{
    if (t == NULL || strlen(t) != 5 || t[2] != ':') return FALSE;
    if (!g_ascii_isdigit(t[0]) || !g_ascii_isdigit(t[1]) || !g_ascii_isdigit(t[3]) || !g_ascii_isdigit(t[4])) return FALSE;
    int hour = (t[0] - '0') * 10 + (t[1] - '0');
    int minute = (t[3] - '0') * 10 + (t[4] - '0');
    return hour >= 0 && hour <= 23 && minute >= 0 && minute <= 59;
}

char *now_iso(void)
{
    GDateTime *dt = g_date_time_new_now_utc();
    char *base = g_date_time_format(dt, "%Y-%m-%dT%H:%M:%S");
    char *out = g_strconcat(base, "Z", NULL);
    g_free(base);
    g_date_time_unref(dt);
    return out;
}

GDateTime *parse_iso(const char *s)
{
    if (s == NULL || *s == '\0') return NULL;
    return g_date_time_new_from_iso8601(s, NULL);
}

char *site_root_of(const char *url)
{
    GUri *u = g_uri_parse(url, G_URI_FLAGS_NONE, NULL);
    if (u == NULL) return g_strdup(CP_DEFAULT_URL);
    const char *scheme = g_uri_get_scheme(u);
    const char *host = g_uri_get_host(u);
    if (scheme == NULL || host == NULL) {
        g_uri_unref(u);
        return g_strdup(CP_DEFAULT_URL);
    }
    int port = g_uri_get_port(u);
    char *root = port > 0 ? g_strdup_printf("%s://%s:%d", scheme, host, port) : g_strdup_printf("%s://%s", scheme, host);
    g_uri_unref(u);
    return root;
}

gboolean is_allowed_update_url(const char *url, const char *site_base)
{
    if (url == NULL) return FALSE;
    GUri *target = g_uri_parse(url, G_URI_FLAGS_NONE, NULL);
    GUri *site = g_uri_parse(site_base, G_URI_FLAGS_NONE, NULL);
    if (target == NULL || site == NULL) {
        if (target != NULL) g_uri_unref(target);
        if (site != NULL) g_uri_unref(site);
        return FALSE;
    }
    const char *ts = g_uri_get_scheme(target);
    const char *ss = g_uri_get_scheme(site);
    gboolean allowed = FALSE;
    if (ts != NULL && g_ascii_strcasecmp(ts, "https") == 0) {
        allowed = TRUE;
    } else if (ts != NULL && ss != NULL && g_ascii_strcasecmp(ts, "http") == 0 && g_ascii_strcasecmp(ss, "http") == 0) {
        const char *th = g_uri_get_host(target);
        const char *sh = g_uri_get_host(site);
        int tp = g_uri_get_port(target);
        int sp = g_uri_get_port(site);
        gboolean loopback = th != NULL && (strcmp(th, "127.0.0.1") == 0 || strcmp(th, "localhost") == 0 || strcmp(th, "::1") == 0);
        allowed = loopback && th != NULL && sh != NULL && g_ascii_strcasecmp(th, sh) == 0 && tp == sp;
    }
    g_uri_unref(target);
    g_uri_unref(site);
    return allowed;
}

gboolean local_network_available(void)
{
    GNetworkMonitor *monitor = g_network_monitor_get_default();
    return g_network_monitor_get_network_available(monitor);
}

const char *L(App *app, const char *en, const char *fa)
{
    return (app->language != NULL && strcmp(app->language, "fa") == 0) ? fa : en;
}

void set_language_from_code(App *app, const char *code)
{
    if (code == NULL) return;
    const char *value = strcmp(code, "fa") == 0 ? "fa" : (strcmp(code, "en") == 0 ? "en" : NULL);
    if (value == NULL) return;
    if (app->language != NULL && strcmp(app->language, value) == 0) return;
    g_free(app->language);
    app->language = g_strdup(value);
    settings_set_string(app, "language", value);
    cp_settings_save(app);
}
