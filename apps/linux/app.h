#ifndef CP_APP_H
#define CP_APP_H

#include <gtk/gtk.h>
#include <webkit2/webkit2.h>
#include <libsoup/soup.h>
#include <gio/gio.h>
#include "json.h"

#define CP_VERSION "1.3.0"
#define CP_DEFAULT_URL "https://codepulse-app-ten.vercel.app"
#define CP_DEFAULT_API "https://codepulse-api-chi.vercel.app/api"

typedef struct App App;
typedef void (*AsyncResultFn)(App *app, const char *result, gpointer data);

typedef struct {
    gboolean checked;
    gboolean available;
    gboolean mandatory;
    gboolean downloading;
    gboolean downloaded;
    gboolean verified;
    char *latest;
    char *notes;
    char *date;
    char *url;
    char *sha256;
    char *error;
    guint64 size;
    double progress;
} UpdateState;

typedef struct {
    char *id;
    char *type;
    char *title;
    char *notes;
    char *base_updated_at;
    char *payload;
    int problem_id;
    gboolean bookmarked;
} QueueItem;

typedef struct {
    char *id;
    AsyncResultFn fn;
    gpointer data;
} JsPending;

struct App {
    char *start_url;
    char *site_root;
    char *api_base;

    GtkWidget *window;
    GtkWidget *web;
    GtkWidget *bars;
    GtkWidget *nav_bar;
    GtkWidget *nav_home_btn;
    GtkWidget *nav_back_btn;
    GtkWidget *nav_forward_btn;
    GtkWidget *nav_reload_btn;
    GtkWidget *offline_bar;
    GtkWidget *offline_label;
    GtkWidget *offline_sync_btn;
    GtkWidget *offline_online_btn;
    GtkWidget *update_bar;
    GtkWidget *update_label;
    GtkWidget *update_open_btn;
    GtkWidget *update_close_btn;
    GtkWidget *notice_bar;
    GtkWidget *notice_label;
    GtkWidget *notice_open_btn;
    GtkWidget *progress_dialog;
    GtkWidget *progress_bar;
    GtkWidget *progress_label;
    GtkWidget *install_dialog;

    GtkStatusIcon *tray;
    GtkWidget *tray_menu;
    GtkWidget *tray_startup_item;
    gboolean tray_available;

    GKeyFile *settings;
    GKeyFile *cache;
    GKeyFile *queue;
    char *settings_path;
    char *cache_path;
    char *queue_path;

    char *language;
    gboolean online;
    gboolean network_available;
    gboolean offline_by_failure;
    gboolean session_notice_shown;
    gboolean exiting;
    gboolean fullscreen;
    gboolean tray_hint_shown;
    char *last_site_url;

    guint notify_timer;
    guint sync_timer;
    guint notice_timer;
    guint tray_timer;

    UpdateState update;
    gboolean update_dialog_open;
    char *last_update_check;
    char *last_sync_error;
    GPtrArray *conflicts;

    GDBusConnection *dbus;
    GHashTable *notif_targets;
    guint32 notify_serial;
    char *notice_route;

    GHashTable *js_pending;
    guint js_seq;
    char *user_script_source;
    gboolean initial_sync_done;
};

/* storage.c */
void cp_paths_init(App *app);
void cp_settings_load(App *app);
void cp_settings_save(App *app);
void cp_cache_load(App *app);
void cp_queue_load(App *app);
gboolean settings_bool(App *app, const char *key, gboolean fallback);
void settings_set_bool(App *app, const char *key, gboolean value);
char *settings_string(App *app, const char *key, const char *fallback);
void settings_set_string(App *app, const char *key, const char *value);
gboolean setting_from_bridge(App *app, const char *bridge_key, const JVal *value);
gboolean settings_seen_has(App *app, const char *key, const char *item);
void settings_seen_add(App *app, const char *key, const char *item, int max_items);
char *cache_get(App *app, const char *key);
void cache_set(App *app, const char *key, const char *value);
void cache_remove_prefix(App *app, const char *prefix);
void cache_save(App *app);
void cache_clear(App *app);
gboolean cache_has_data(App *app);
char *cache_last_sync(App *app);
void cache_set_last_sync(App *app, const char *stamp);
GPtrArray *queue_load(App *app);
void queue_free_items(GPtrArray *items);
void queue_free_item(QueueItem *item);
void queue_upsert(App *app, const char *type, int problem_id, const char *title, const char *notes, gboolean bookmarked, const char *base);
void queue_raw_upsert(App *app, const char *type, const char *title, const char *payload_json);
void queue_remove(App *app, const char *id);
int queue_count(App *app);
char *queue_wire_json(App *app);
char *queue_summaries_json(App *app);
int compare_versions(const char *a, const char *b);
gboolean version_valid(const char *v);
gboolean time_is_valid(const char *t);
char *now_iso(void);
GDateTime *parse_iso(const char *s);
char *site_root_of(const char *url);
gboolean is_allowed_update_url(const char *url, const char *site_base);
gboolean local_network_available(void);
const char *L(App *app, const char *en, const char *fa);
void set_language_from_code(App *app, const char *code);

/* notify.c */
void notify_init(App *app);
void app_notify(App *app, const char *title, const char *message, const char *route);
void show_notice_bar(App *app, const char *title, const char *message, const char *route);
void notice_bar_hide(App *app);

/* updater.c */
void update_check_start(App *app, gboolean manual, const char *respond_id);
void update_download_start(App *app);
void show_update_dialog(App *app);
void show_install_dialog(App *app);

/* sync.c */
void poll_start(App *app);
void sync_start(App *app, const char *respond_id);

/* codepulse.c */
char *build_state_json(App *app);
void respond_bridge(App *app, const char *id, gboolean ok, const char *data_json, const char *error);
void js_eval(App *app, const char *script);
void js_call_api(App *app, const char *method, const char *path, const char *body_json, AsyncResultFn fn, gpointer data);
void js_call_collect(App *app, AsyncResultFn fn, gpointer data);
void js_call_poll(App *app, gboolean need_contests, AsyncResultFn fn, gpointer data);
void navigate_to(App *app, const char *route_or_url);
void show_app_window(App *app);
void update_bars(App *app);
void apply_startup_setting(App *app, gboolean enabled);
void handle_shortcut(App *app, const char *name);
void open_route_or_file(App *app, const char *route);
char *build_user_script(App *app);
char *build_cache_script(App *app);
void bridge_on_script_message(WebKitUserContentManager *manager, WebKitJavascriptResult *result, gpointer data);

#endif
