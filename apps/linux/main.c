#include "app.h"
#include <glib/gstdio.h>
#include <string.h>
#include <stdlib.h>

static char *find_icon_path(void)
{
    char *exe = g_file_read_link("/proc/self/exe", NULL);
    char *near = NULL;
    if (exe != NULL) {
        char *dir = g_path_get_dirname(exe);
        near = g_build_filename(dir, "codepulse.png", NULL);
        g_free(dir);
        g_free(exe);
    }
    const char *installed = "/usr/share/icons/hicolor/256x256/apps/codepulse.png";
    if (near != NULL && g_file_test(near, G_FILE_TEST_IS_REGULAR)) return near;
    g_free(near);
    if (g_file_test(installed, G_FILE_TEST_IS_REGULAR)) return g_strdup(installed);
    if (g_file_test("codepulse.png", G_FILE_TEST_IS_REGULAR)) return g_strdup("codepulse.png");
    return NULL;
}

static gboolean is_internal(App *app, const char *uri)
{
    if (uri == NULL) return FALSE;
    GUri *target = g_uri_parse(uri, G_URI_FLAGS_NONE, NULL);
    GUri *start = g_uri_parse(app->start_url, G_URI_FLAGS_NONE, NULL);
    gboolean internal = FALSE;
    if (target != NULL && start != NULL) {
        const char *ts = g_uri_get_scheme(target);
        const char *ss = g_uri_get_scheme(start);
        const char *th = g_uri_get_host(target);
        const char *sh = g_uri_get_host(start);
        internal = ts != NULL && ss != NULL && th != NULL && sh != NULL
            && g_ascii_strcasecmp(ts, ss) == 0 && g_ascii_strcasecmp(th, sh) == 0;
    }
    if (target != NULL) g_uri_unref(target);
    if (start != NULL) g_uri_unref(start);
    return internal;
}

static void open_external(const char *uri)
{
    if (uri == NULL) return;
    if (g_str_has_prefix(uri, "http://") || g_str_has_prefix(uri, "https://") || g_str_has_prefix(uri, "mailto:")) {
        g_app_info_launch_default_for_uri(uri, NULL, NULL);
    }
}

void show_app_window(App *app)
{
    if (app->window == NULL) return;
    gtk_widget_show(app->window);
    gtk_window_deiconify(GTK_WINDOW(app->window));
    gtk_window_present(GTK_WINDOW(app->window));
}

void open_route_or_file(App *app, const char *route)
{
    if (route == NULL || *route == '\0') return;
    if (g_str_has_prefix(route, "file://")) {
        g_app_info_launch_default_for_uri(route, NULL, NULL);
        return;
    }
    show_app_window(app);
    navigate_to(app, route);
}

void navigate_to(App *app, const char *route_or_url)
{
    if (app->web == NULL || route_or_url == NULL) return;
    if (g_str_has_prefix(route_or_url, "file://")) {
        open_route_or_file(app, route_or_url);
        return;
    }
    char *target = g_str_has_prefix(route_or_url, "/")
        ? g_strconcat(app->site_root, route_or_url, NULL)
        : g_strdup(route_or_url);
    app->offline_by_failure = FALSE;
    webkit_web_view_load_uri(WEBKIT_WEB_VIEW(app->web), target);
    g_free(target);
}

static void update_nav_buttons(App *app)
{
    if (app->nav_back_btn == NULL || app->web == NULL) return;
    WebKitWebView *web = WEBKIT_WEB_VIEW(app->web);
    gtk_widget_set_sensitive(app->nav_back_btn, webkit_web_view_can_go_back(web));
    gtk_widget_set_sensitive(app->nav_forward_btn, webkit_web_view_can_go_forward(web));
}

void update_bars(App *app)
{
    app->online = app->network_available && !app->offline_by_failure;
    if (app->offline_bar == NULL) return;
    if (app->online || !app->offline_by_failure) {
        gtk_widget_hide(app->offline_bar);
        return;
    }
    char *last = cache_last_sync(app);
    const char *when = (last != NULL && *last != '\0') ? last : L(app, "never", "هرگز");
    const char *prefix = app->network_available
        ? L(app, "Cannot reach CODEPULSE.", "به کدپالس نمی‌رسیم.")
        : L(app, "You are offline.", "آفلاین هستید.");
    char *text = g_strdup_printf("%s %s: %s", prefix, L(app, "Last sync", "آخرین همگام‌سازی"), when);
    gtk_label_set_text(GTK_LABEL(app->offline_label), text);
    g_free(text);
    g_free(last);
    gtk_widget_set_sensitive(app->offline_sync_btn, app->network_available);
    gtk_widget_set_no_show_all(app->offline_bar, FALSE);
    gtk_widget_show_all(app->offline_bar);
}

void handle_shortcut(App *app, const char *name)
{
    if (app->web == NULL || name == NULL) return;
    WebKitWebView *web = WEBKIT_WEB_VIEW(app->web);
    if (strcmp(name, "reload") == 0) webkit_web_view_reload(web);
    else if (strcmp(name, "fullscreen") == 0) {
        app->fullscreen = !app->fullscreen;
        if (app->fullscreen) gtk_window_fullscreen(GTK_WINDOW(app->window));
        else gtk_window_unfullscreen(GTK_WINDOW(app->window));
    } else if (strcmp(name, "zoom-in") == 0) {
        webkit_web_view_set_zoom_level(web, MIN(3.0, webkit_web_view_get_zoom_level(web) + 0.1));
    } else if (strcmp(name, "zoom-out") == 0) {
        webkit_web_view_set_zoom_level(web, MAX(0.4, webkit_web_view_get_zoom_level(web) - 0.1));
    } else if (strcmp(name, "zoom-reset") == 0) {
        webkit_web_view_set_zoom_level(web, 1.0);
    } else if (strcmp(name, "back") == 0) {
        if (webkit_web_view_can_go_back(web)) webkit_web_view_go_back(web);
    } else if (strcmp(name, "forward") == 0) {
        if (webkit_web_view_can_go_forward(web)) webkit_web_view_go_forward(web);
    } else if (strcmp(name, "copy-link") == 0) {
        const char *uri = webkit_web_view_get_uri(web);
        GtkClipboard *clipboard = gtk_clipboard_get(GDK_SELECTION_CLIPBOARD);
        gtk_clipboard_set_text(clipboard, uri != NULL ? uri : app->site_root, -1);
        show_notice_bar(app, "CODEPULSE", L(app, "Page link copied to the clipboard.", "پیوند صفحه در کلیپ‌بورد کپی شد."), "");
    }
}

void apply_startup_setting(App *app, gboolean enabled)
{
    (void)app;
    char *dir = g_build_filename(g_get_user_config_dir(), "autostart", NULL);
    char *path = g_build_filename(dir, "codepulse.desktop", NULL);
    if (enabled) {
        g_mkdir_with_parents(dir, 0700);
        char *exe = g_file_read_link("/proc/self/exe", NULL);
        if (exe == NULL) exe = g_strdup("codepulse");
        char *content = g_strdup_printf(
            "[Desktop Entry]\nType=Application\nName=CODEPULSE\nComment=CODEPULSE\n"
            "Exec=\"%s\" --startup\nIcon=codepulse\nTerminal=false\nX-GNOME-Autostart-enabled=true\n", exe);
        g_file_set_contents(path, content, -1, NULL);
        g_free(content);
        g_free(exe);
    } else {
        g_unlink(path);
    }
    g_free(dir);
    g_free(path);
}

static void on_title(WebKitWebView *web, GParamSpec *pspec, gpointer data)
{
    (void)pspec;
    App *app = data;
    const char *title = webkit_web_view_get_title(web);
    gtk_window_set_title(GTK_WINDOW(app->window), (title != NULL && *title != '\0') ? title : "CODEPULSE");
}

static gboolean on_decide_policy(WebKitWebView *web, WebKitPolicyDecision *decision, WebKitPolicyDecisionType type, gpointer data)
{
    (void)web;
    App *app = data;
    if (type != WEBKIT_POLICY_DECISION_TYPE_NAVIGATION_ACTION && type != WEBKIT_POLICY_DECISION_TYPE_NEW_WINDOW_ACTION) return FALSE;
    WebKitNavigationAction *action = webkit_navigation_policy_decision_get_navigation_action(WEBKIT_NAVIGATION_POLICY_DECISION(decision));
    const char *uri = webkit_uri_request_get_uri(webkit_navigation_action_get_request(action));
    if (!is_internal(app, uri)) {
        webkit_policy_decision_ignore(decision);
        open_external(uri);
        return TRUE;
    }
    return FALSE;
}

static GtkWidget *on_create(WebKitWebView *web, WebKitNavigationAction *action, gpointer data)
{
    (void)web;
    App *app = data;
    const char *uri = webkit_uri_request_get_uri(webkit_navigation_action_get_request(action));
    if (is_internal(app, uri)) navigate_to(app, uri);
    else open_external(uri);
    return NULL;
}

static void on_language_done(GObject *source, GAsyncResult *res, gpointer data)
{
    App *app = data;
    GError *error = NULL;
    JSCValue *value = webkit_web_view_evaluate_javascript_finish(WEBKIT_WEB_VIEW(source), res, &error);
    if (value != NULL) {
        char *text = jsc_value_to_string(value);
        if (text != NULL && (*text == 'f' || *text == 'e') && strlen(text) == 2) set_language_from_code(app, text);
        g_free(text);
        g_object_unref(value);
    }
    if (error != NULL) g_error_free(error);
}

static void on_load_changed(WebKitWebView *web, WebKitLoadEvent event, gpointer data)
{
    App *app = data;
    update_nav_buttons(app);
    if (event != WEBKIT_LOAD_FINISHED) return;
    const char *uri = webkit_web_view_get_uri(web);
    app->offline_by_failure = FALSE;
    if (uri != NULL && g_str_has_prefix(uri, app->site_root)) {
        g_free(app->last_site_url);
        app->last_site_url = g_strdup(uri);
    }
    app->session_notice_shown = FALSE;
    update_bars(app);
    char *cache_script = build_cache_script(app);
    if (cache_script != NULL && *cache_script != '\0') js_eval(app, cache_script);
    g_free(cache_script);
    webkit_web_view_evaluate_javascript(web,
        "(function(){try{return localStorage.getItem('codepulse_language')||'';}catch(e){return '';}})()",
        -1, NULL, NULL, NULL, on_language_done, app);
    poll_start(app);
    if (!app->initial_sync_done && settings_bool(app, "offline_sync", TRUE)) {
        app->initial_sync_done = TRUE;
        sync_start(app, NULL);
    }
}

static gboolean on_load_failed(WebKitWebView *web, WebKitLoadEvent event, gchar *uri, GError *error, gpointer data)
{
    (void)web; (void)event; (void)uri;
    App *app = data;
    if (error != NULL && error->code == WEBKIT_NETWORK_ERROR_CANCELLED) return FALSE;
    if (app->exiting) return FALSE;
    app->offline_by_failure = TRUE;
    update_bars(app);
    return TRUE;
}

static void on_web_process_terminated(WebKitWebView *web, WebKitWebProcessTerminationReason reason, gpointer data)
{
    (void)reason;
    App *app = data;
    if (app->exiting) return;
    show_notice_bar(app, L(app, "CODEPULSE recovered", "کدپالس بازیابی شد"),
        L(app, "The page was reloaded after a display problem.", "صفحه پس از مشکل نمایش دوباره بارگذاری شد."), "");
    webkit_web_view_reload(web);
}

static void on_download_finished(WebKitDownload *download, gpointer data)
{
    App *app = data;
    const char *path = g_object_get_data(G_OBJECT(download), "cp-path");
    if (path == NULL) return;
    char *uri = g_filename_to_uri(path, NULL, NULL);
    char *message = g_strdup_printf("%s: %s", L(app, "Saved to", "ذخیره شد در"), path);
    app_notify(app, L(app, "Download complete", "دانلود تمام شد"), message, uri != NULL ? uri : "");
    g_free(message);
    g_free(uri);
}

static void on_download_failed(WebKitDownload *download, GError *error, gpointer data)
{
    (void)download;
    App *app = data;
    app_notify(app, L(app, "Download failed", "دانلود ناموفق بود"), error != NULL ? error->message : "", "");
}

static void on_download_started(WebKitWebContext *context, WebKitDownload *download, gpointer data)
{
    (void)context;
    App *app = data;
    const char *suggested = NULL;
    WebKitURIResponse *response = webkit_download_get_response(download);
    if (response != NULL) suggested = webkit_uri_response_get_suggested_filename(response);
    if (suggested == NULL || *suggested == '\0') {
        WebKitURIRequest *request = webkit_download_get_request(download);
        const char *uri = request != NULL ? webkit_uri_request_get_uri(request) : NULL;
        if (uri != NULL) suggested = strrchr(uri, '/') != NULL ? strrchr(uri, '/') + 1 : uri;
    }
    if (suggested == NULL || *suggested == '\0') suggested = "codepulse-download";
    GtkWidget *dialog = gtk_file_chooser_dialog_new(L(app, "Save file", "ذخیرهٔ فایل"), GTK_WINDOW(app->window),
        GTK_FILE_CHOOSER_ACTION_SAVE,
        L(app, "Cancel", "لغو"), GTK_RESPONSE_CANCEL,
        L(app, "Save", "ذخیره"), GTK_RESPONSE_ACCEPT, NULL);
    gtk_file_chooser_set_do_overwrite_confirmation(GTK_FILE_CHOOSER(dialog), TRUE);
    const char *downloads = g_get_user_special_dir(G_USER_DIRECTORY_DOWNLOAD);
    gtk_file_chooser_set_current_folder(GTK_FILE_CHOOSER(dialog), downloads != NULL ? downloads : g_get_home_dir());
    gtk_file_chooser_set_current_name(GTK_FILE_CHOOSER(dialog), suggested);
    if (gtk_dialog_run(GTK_DIALOG(dialog)) == GTK_RESPONSE_ACCEPT) {
        char *path = gtk_file_chooser_get_filename(GTK_FILE_CHOOSER(dialog));
        char *uri = g_filename_to_uri(path, NULL, NULL);
        if (uri != NULL) webkit_download_set_destination(download, uri);
        g_object_set_data_full(G_OBJECT(download), "cp-path", g_strdup(path), g_free);
        g_signal_connect(download, "finished", G_CALLBACK(on_download_finished), app);
        g_signal_connect(download, "failed", G_CALLBACK(on_download_failed), app);
        g_free(uri);
        g_free(path);
    } else {
        webkit_download_cancel(download);
    }
    gtk_widget_destroy(dialog);
}

static void on_notice_open(GtkButton *button, gpointer data)
{
    (void)button;
    App *app = data;
    char *route = g_strdup(app->notice_route != NULL ? app->notice_route : "");
    notice_bar_hide(app);
    if (*route != '\0') open_route_or_file(app, route);
    g_free(route);
}

static void on_notice_close(GtkButton *button, gpointer data)
{
    (void)button;
    notice_bar_hide(data);
}

static void on_nav_home(GtkButton *button, gpointer data)
{
    (void)button;
    App *app = data;
    navigate_to(app, app->site_root);
}

static void on_nav_back(GtkButton *button, gpointer data)
{
    (void)button;
    App *app = data;
    WebKitWebView *web = WEBKIT_WEB_VIEW(app->web);
    if (webkit_web_view_can_go_back(web)) webkit_web_view_go_back(web);
    update_nav_buttons(app);
}

static void on_nav_forward(GtkButton *button, gpointer data)
{
    (void)button;
    App *app = data;
    WebKitWebView *web = WEBKIT_WEB_VIEW(app->web);
    if (webkit_web_view_can_go_forward(web)) webkit_web_view_go_forward(web);
    update_nav_buttons(app);
}

static void on_nav_reload(GtkButton *button, gpointer data)
{
    (void)button;
    App *app = data;
    if (app->web == NULL) return;
    webkit_web_view_reload(WEBKIT_WEB_VIEW(app->web));
}

static void on_uri_changed(WebKitWebView *web, GParamSpec *pspec, gpointer data)
{
    (void)web;
    (void)pspec;
    update_nav_buttons(data);
}

static void on_offline_sync(GtkButton *button, gpointer data)
{
    (void)button;
    App *app = data;
    sync_start(app, NULL);
    poll_start(app);
}

static void on_offline_open(GtkButton *button, gpointer data)
{
    (void)button;
    App *app = data;
    // The user asked to go online. Try the real page even if the network monitor
    // still reports offline; the load result decides and falls back on failure.
    app->network_available = TRUE;
    app->offline_by_failure = FALSE;
    navigate_to(app, app->site_root);
}

static void on_update_open(GtkButton *button, gpointer data)
{
    (void)button;
    show_update_dialog(data);
}

static void on_update_hide(GtkButton *button, gpointer data)
{
    (void)button;
    App *app = data;
    gtk_widget_hide(app->update_bar);
}

static void on_network_changed(GNetworkMonitor *monitor, gboolean available, gpointer data)
{
    (void)monitor;
    App *app = data;
    gboolean was = app->network_available;
    app->network_available = available;
    if (available == was) {
        update_bars(app);
        return;
    }
    if (available) {
        app->offline_by_failure = FALSE;
        update_bars(app);
        if (app->web != NULL) webkit_web_view_reload(WEBKIT_WEB_VIEW(app->web));
        poll_start(app);
        if (settings_bool(app, "offline_sync", TRUE)) sync_start(app, NULL);
    } else {
        app->offline_by_failure = FALSE;
        update_bars(app);
    }
}

static gboolean on_notify_tick(gpointer data)
{
    poll_start(data);
    return G_SOURCE_CONTINUE;
}

static gboolean on_sync_tick(gpointer data)
{
    App *app = data;
    if (settings_bool(app, "offline_sync", TRUE) && app->network_available) sync_start(app, NULL);
    return G_SOURCE_CONTINUE;
}

static gboolean on_auto_update_tick(gpointer data)
{
    App *app = data;
    if (settings_bool(app, "auto_update", TRUE)) update_check_start(app, FALSE, NULL);
    return G_SOURCE_REMOVE;
}

static gboolean check_tray_embedded(gpointer data)
{
    App *app = data;
    if (app->tray != NULL) {
        gboolean embedded = gtk_status_icon_is_embedded(app->tray);
        app->tray_available = embedded;
    }
    return G_SOURCE_CONTINUE;
}

static gboolean hide_on_startup(gpointer data)
{
    App *app = data;
    if (app->tray_available && settings_bool(app, "minimize_tray", TRUE)) gtk_widget_hide(app->window);
    return G_SOURCE_REMOVE;
}

static gboolean on_window_state(GtkWidget *widget, GdkEventWindowState *event, gpointer data)
{
    App *app = data;
    if ((event->changed_mask & GDK_WINDOW_STATE_ICONIFIED) && (event->new_window_state & GDK_WINDOW_STATE_ICONIFIED)) {
        if (app->tray_available && settings_bool(app, "minimize_tray", TRUE)) gtk_widget_hide(widget);
    }
    return FALSE;
}

static void on_window_destroy(GtkWidget *widget, gpointer data)
{
    App *app = data;
    int width = 0, height = 0;
    gtk_window_get_size(GTK_WINDOW(widget), &width, &height);
    GdkWindow *window = gtk_widget_get_window(widget);
    gboolean maximized = window != NULL && (gdk_window_get_state(window) & GDK_WINDOW_STATE_MAXIMIZED);
    if (width > 300 && height > 300) {
        g_key_file_set_integer(app->settings, "settings", "window_width", width);
        g_key_file_set_integer(app->settings, "settings", "window_height", height);
    }
    g_key_file_set_boolean(app->settings, "settings", "window_maximized", maximized);
    cp_settings_save(app);
    gtk_main_quit();
}

static gboolean on_delete(GtkWidget *widget, GdkEvent *event, gpointer data)
{
    (void)event;
    App *app = data;
    if (!app->exiting && app->tray_available && settings_bool(app, "close_tray", TRUE)) {
        gtk_widget_hide(widget);
        if (!settings_bool(app, "tray_hint_shown", FALSE)) {
            settings_set_bool(app, "tray_hint_shown", TRUE);
            cp_settings_save(app);
            app_notify(app, "CODEPULSE", L(app, "CODEPULSE is still running in the tray.", "کدپالس در سینی سیستم در حال اجرا است."), "");
        }
        return TRUE;
    }
    return FALSE;
}

static void tray_activate(GtkStatusIcon *icon, gpointer data)
{
    (void)icon;
    show_app_window(data);
}

static void tray_popup(GtkStatusIcon *icon, GtkMenu *menu, gpointer data)
{
    (void)icon; (void)data;
    gtk_menu_popup_at_pointer(menu, NULL);
}

static void tray_route(GtkMenuItem *item, gpointer data)
{
    App *app = data;
    const char *route = g_object_get_data(G_OBJECT(item), "route");
    if (route == NULL) return;
    show_app_window(app);
    navigate_to(app, route);
}

static void tray_check_updates(GtkMenuItem *item, gpointer data)
{
    (void)item;
    update_check_start(data, TRUE, NULL);
}

static void tray_startup_toggled(GtkCheckMenuItem *item, gpointer data)
{
    App *app = data;
    gboolean active = gtk_check_menu_item_get_active(item);
    if (active == settings_bool(app, "startup_on_login", FALSE)) return;
    settings_set_bool(app, "startup_on_login", active);
    cp_settings_save(app);
    apply_startup_setting(app, active);
}

static void tray_exit(GtkMenuItem *item, gpointer data)
{
    (void)item;
    App *app = data;
    app->exiting = TRUE;
    gtk_widget_destroy(app->window);
}

static GtkWidget *tray_add_route(App *app, GtkWidget *menu, const char *label, const char *route)
{
    GtkWidget *item = gtk_menu_item_new_with_label(label);
    g_object_set_data_full(G_OBJECT(item), "route", g_strdup(route), g_free);
    g_signal_connect(item, "activate", G_CALLBACK(tray_route), app);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), item);
    return item;
}

static void build_tray(App *app)
{
    GdkPixbuf *icon = NULL;
    char *icon_path = find_icon_path();
    if (icon_path != NULL) icon = gdk_pixbuf_new_from_file(icon_path, NULL);
    g_free(icon_path);
    if (icon == NULL) return;
    GdkPixbuf *scaled = gdk_pixbuf_scale_simple(icon, 24, 24, GDK_INTERP_BILINEAR);
    app->tray = gtk_status_icon_new_from_pixbuf(scaled != NULL ? scaled : icon);
    if (scaled != NULL) g_object_unref(scaled);
    g_object_unref(icon);
    gtk_status_icon_set_tooltip_text(app->tray, "CODEPULSE");
    gtk_status_icon_set_visible(app->tray, TRUE);
    GtkWidget *menu = gtk_menu_new();
    app->tray_menu = menu;
    GtkWidget *open = gtk_menu_item_new_with_label(L(app, "Open CODEPULSE", "باز کردن کدپالس"));
    g_signal_connect(open, "activate", G_CALLBACK(tray_activate), app);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), open);
    tray_add_route(app, menu, L(app, "Open Dashboard", "باز کردن داشبورد"), "/dashboard");
    tray_add_route(app, menu, L(app, "Open Daily Practice", "باز کردن تمرین روزانه"), "/daily");
    tray_add_route(app, menu, L(app, "Open Upcoming Contests", "باز کردن مسابقات پیش‌رو"), "/contests");
    tray_add_route(app, menu, L(app, "Open Notifications", "باز کردن اعلان‌ها"), "/settings?tab=notifications");
    tray_add_route(app, menu, L(app, "Application Settings", "تنظیمات برنامه"), "/settings?tab=application");
    GtkWidget *update = gtk_menu_item_new_with_label(L(app, "Check for Updates", "بررسی به‌روزرسانی"));
    g_signal_connect(update, "activate", G_CALLBACK(tray_check_updates), app);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), update);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), gtk_separator_menu_item_new());
    app->tray_startup_item = gtk_check_menu_item_new_with_label(L(app, "Start with the computer", "شروع با روشن شدن رایانه"));
    gtk_check_menu_item_set_active(GTK_CHECK_MENU_ITEM(app->tray_startup_item), settings_bool(app, "startup_on_login", FALSE));
    g_signal_connect(app->tray_startup_item, "toggled", G_CALLBACK(tray_startup_toggled), app);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), app->tray_startup_item);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), gtk_separator_menu_item_new());
    GtkWidget *exit_item = gtk_menu_item_new_with_label(L(app, "Exit", "خروج"));
    g_signal_connect(exit_item, "activate", G_CALLBACK(tray_exit), app);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), exit_item);
    gtk_widget_show_all(menu);
    g_signal_connect(app->tray, "activate", G_CALLBACK(tray_activate), app);
    g_signal_connect(app->tray, "popup-menu", G_CALLBACK(tray_popup), app);
}

static GtkWidget *make_bar(App *app, const char *name, const char *label_name, GtkWidget **label_out)
{
    (void)app;
    GtkWidget *bar = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
    gtk_widget_set_name(bar, name);
    gtk_container_set_border_width(GTK_CONTAINER(bar), 6);
    GtkWidget *label = gtk_label_new("");
    gtk_widget_set_name(label, label_name);
    gtk_label_set_xalign(GTK_LABEL(label), 0.0f);
    gtk_widget_set_hexpand(label, TRUE);
    gtk_label_set_ellipsize(GTK_LABEL(label), PANGO_ELLIPSIZE_END);
    gtk_box_pack_start(GTK_BOX(bar), label, TRUE, TRUE, 0);
    gtk_widget_set_no_show_all(bar, TRUE);
    *label_out = label;
    return bar;
}

int main(int argc, char **argv)
{
    gtk_init(&argc, &argv);
    App *app = g_new0(App, 1);
    app->start_url = g_strdup(CP_DEFAULT_URL);
    const char *env = g_getenv("CODEPULSE_URL");
    if (env != NULL && *env != '\0') {
        g_free(app->start_url);
        app->start_url = g_strdup(env);
    }
    gboolean startup = FALSE;
    for (int i = 1; i < argc; i++) {
        if (g_str_has_prefix(argv[i], "--url=") && argv[i][6] != '\0') {
            g_free(app->start_url);
            app->start_url = g_strdup(argv[i] + 6);
        } else if (strcmp(argv[i], "--startup") == 0) {
            startup = TRUE;
        }
    }
    const char *api_env = g_getenv("CODEPULSE_API_URL");
    app->api_base = g_strdup(api_env != NULL && *api_env != '\0' ? api_env : CP_DEFAULT_API);
    app->site_root = site_root_of(app->start_url);
    app->conflicts = g_ptr_array_new_with_free_func(g_free);
    app->js_pending = g_hash_table_new_full(g_str_hash, g_str_equal, g_free, g_free);
    app->last_sync_error = g_strdup("");

    cp_paths_init(app);
    cp_settings_load(app);
    cp_cache_load(app);
    cp_queue_load(app);
    app->network_available = local_network_available();
    app->online = app->network_available;
    app->initial_sync_done = FALSE;

    notify_init(app);

    GtkCssProvider *css = gtk_css_provider_new();
    gtk_css_provider_load_from_data(css,
        "window { background-color: #080b09; color: #e8f3ec; }\n"
        "#nav-bar { background-color: #102019; border-bottom: 1px solid #1d2b23; }\n"
        "#nav-brand { color: #4ade80; font-weight: 700; font-size: 14px; padding-right: 10px; }\n"
        "#nav-bar button { color: #4ade80; background-image: none; background-color: #1b3a29; border: 1px solid #2d5a40; box-shadow: none; text-shadow: none; padding: 4px 10px; }\n"
        "#nav-bar button:hover { background-color: #244d36; }\n"
        "#nav-bar button:disabled { color: #4d6b5c; background-color: #14251c; }\n"
        "#offline-bar { background-color: #2b230d; }\n"
        "#offline-label { color: #e8c878; }\n"
        "#notice-bar { background-color: #12281b; }\n"
        "#notice-label { color: #4ade80; }\n"
        "#update-bar { background-color: #12281b; }\n"
        "#update-label { color: #4ade80; }\n"
        "#update-bar button, #offline-bar button, #notice-bar button { color: #4ade80; background-image: none; background-color: #1b3a29; border: 1px solid #2d5a40; box-shadow: none; text-shadow: none; }\n"
        "#update-bar button:hover, #offline-bar button:hover, #notice-bar button:hover { background-color: #244d36; }\n"
        "#update-bar button:active, #offline-bar button:active, #notice-bar button:active { background-color: #2d5a40; }\n"
        "dialog, messagedialog { background-color: #0f1713; }\n"
        "dialog label, messagedialog label { color: #e8f3ec; }\n"
        "#dialog-title { font-size: 16px; font-weight: 700; color: #4ade80; }\n"
        "#muted-label { color: #8aa094; font-size: 12px; }\n"
        "#warning-label { color: #d8a23a; font-size: 12px; }\n"
        "#section-heading { font-weight: 700; }\n"
        "textview, textview text { background-color: #0f1713; color: #e8f3ec; }\n"
        "entry { background-color: #0b120e; color: #e8f3ec; border-color: #1d2b23; }\n"
        "dialog button, messagedialog button { background-color: #1b3a29; background-image: none; color: #4ade80; border: 1px solid #2d5a40; box-shadow: none; text-shadow: none; }\n"
        "dialog button:hover, messagedialog button:hover { background-color: #244d36; }\n"
        "#primary-button { background-color: #00c878; background-image: none; box-shadow: none; text-shadow: none; color: #04120a; border: 1px solid #00c878; }\n"
        "#primary-button:hover { background-color: #00e08a; }\n",
        -1, NULL);
    gtk_style_context_add_provider_for_screen(gdk_screen_get_default(), GTK_STYLE_PROVIDER(css), GTK_STYLE_PROVIDER_PRIORITY_APPLICATION);
    g_object_unref(css);

    app->window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(app->window), "CODEPULSE");
    int width = g_key_file_get_integer(app->settings, "settings", "window_width", NULL);
    int height = g_key_file_get_integer(app->settings, "settings", "window_height", NULL);
    gtk_window_set_default_size(GTK_WINDOW(app->window), width > 300 ? width : 1200, height > 300 ? height : 800);
    char *icon_path = find_icon_path();
    if (icon_path != NULL) {
        GdkPixbuf *icon = gdk_pixbuf_new_from_file(icon_path, NULL);
        if (icon != NULL) {
            gtk_window_set_icon(GTK_WINDOW(app->window), icon);
            gtk_window_set_default_icon(icon);
            g_object_unref(icon);
        } else {
            gtk_window_set_icon_name(GTK_WINDOW(app->window), "codepulse");
        }
    } else {
        gtk_window_set_icon_name(GTK_WINDOW(app->window), "codepulse");
    }
    g_free(icon_path);

    GtkWidget *box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);

    app->nav_bar = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
    gtk_widget_set_name(app->nav_bar, "nav-bar");
    gtk_container_set_border_width(GTK_CONTAINER(app->nav_bar), 8);
    GtkWidget *nav_brand = gtk_label_new("CODEPULSE");
    gtk_widget_set_name(nav_brand, "nav-brand");
    gtk_box_pack_start(GTK_BOX(app->nav_bar), nav_brand, FALSE, FALSE, 0);
    app->nav_home_btn = gtk_button_new_with_label(L(app, "Home", "خانه"));
    g_signal_connect(app->nav_home_btn, "clicked", G_CALLBACK(on_nav_home), app);
    gtk_box_pack_start(GTK_BOX(app->nav_bar), app->nav_home_btn, FALSE, FALSE, 0);
    app->nav_back_btn = gtk_button_new_with_label(L(app, "Back", "عقب"));
    g_signal_connect(app->nav_back_btn, "clicked", G_CALLBACK(on_nav_back), app);
    gtk_box_pack_start(GTK_BOX(app->nav_bar), app->nav_back_btn, FALSE, FALSE, 0);
    app->nav_forward_btn = gtk_button_new_with_label(L(app, "Forward", "جلو"));
    g_signal_connect(app->nav_forward_btn, "clicked", G_CALLBACK(on_nav_forward), app);
    gtk_box_pack_start(GTK_BOX(app->nav_bar), app->nav_forward_btn, FALSE, FALSE, 0);
    app->nav_reload_btn = gtk_button_new_with_label(L(app, "Reload", "بارگذاری"));
    g_signal_connect(app->nav_reload_btn, "clicked", G_CALLBACK(on_nav_reload), app);
    gtk_box_pack_start(GTK_BOX(app->nav_bar), app->nav_reload_btn, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(box), app->nav_bar, FALSE, FALSE, 0);

    app->notice_bar = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
    gtk_widget_set_name(app->notice_bar, "notice-bar");
    gtk_container_set_border_width(GTK_CONTAINER(app->notice_bar), 6);
    app->notice_label = gtk_label_new("");
    gtk_widget_set_name(app->notice_label, "notice-label");
    gtk_label_set_xalign(GTK_LABEL(app->notice_label), 0.0f);
    gtk_label_set_ellipsize(GTK_LABEL(app->notice_label), PANGO_ELLIPSIZE_END);
    gtk_widget_set_hexpand(app->notice_label, TRUE);
    gtk_box_pack_start(GTK_BOX(app->notice_bar), app->notice_label, TRUE, TRUE, 0);
    GtkWidget *notice_open = gtk_button_new_with_label(L(app, "Open", "باز کردن"));
    g_signal_connect(notice_open, "clicked", G_CALLBACK(on_notice_open), app);
    gtk_box_pack_end(GTK_BOX(app->notice_bar), notice_open, FALSE, FALSE, 0);
    GtkWidget *notice_close = gtk_button_new_with_label(L(app, "Close", "بستن"));
    g_signal_connect(notice_close, "clicked", G_CALLBACK(on_notice_close), app);
    gtk_box_pack_end(GTK_BOX(app->notice_bar), notice_close, FALSE, FALSE, 0);
    gtk_widget_set_no_show_all(app->notice_bar, TRUE);
    gtk_box_pack_start(GTK_BOX(box), app->notice_bar, FALSE, FALSE, 0);

    app->offline_bar = make_bar(app, "offline-bar", "offline-label", &app->offline_label);
    app->offline_sync_btn = gtk_button_new_with_label(L(app, "Sync now", "همگام‌سازی الان"));
    g_signal_connect(app->offline_sync_btn, "clicked", G_CALLBACK(on_offline_sync), app);
    gtk_box_pack_end(GTK_BOX(app->offline_bar), app->offline_sync_btn, FALSE, FALSE, 0);
    app->offline_online_btn = gtk_button_new_with_label(L(app, "Open online", "باز کردن آنلاین"));
    g_signal_connect(app->offline_online_btn, "clicked", G_CALLBACK(on_offline_open), app);
    gtk_box_pack_end(GTK_BOX(app->offline_bar), app->offline_online_btn, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(box), app->offline_bar, FALSE, FALSE, 0);

    app->update_bar = make_bar(app, "update-bar", "update-label", &app->update_label);
    app->update_open_btn = gtk_button_new_with_label(L(app, "Update", "به‌روزرسانی"));
    g_signal_connect(app->update_open_btn, "clicked", G_CALLBACK(on_update_open), app);
    gtk_box_pack_end(GTK_BOX(app->update_bar), app->update_open_btn, FALSE, FALSE, 0);
    app->update_close_btn = gtk_button_new_with_label(L(app, "Close", "بستن"));
    g_signal_connect(app->update_close_btn, "clicked", G_CALLBACK(on_update_hide), app);
    gtk_box_pack_end(GTK_BOX(app->update_bar), app->update_close_btn, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(box), app->update_bar, FALSE, FALSE, 0);

    WebKitUserContentManager *ucm = webkit_user_content_manager_new();
    app->user_script_source = build_user_script(app);
    g_signal_connect(ucm, "script-message-received::cpNative", G_CALLBACK(bridge_on_script_message), app);
    webkit_user_content_manager_register_script_message_handler(ucm, "cpNative");
    WebKitUserScript *script = webkit_user_script_new(app->user_script_source,
        WEBKIT_USER_CONTENT_INJECT_ALL_FRAMES, WEBKIT_USER_SCRIPT_INJECT_AT_DOCUMENT_START, NULL, NULL);
    webkit_user_content_manager_add_script(ucm, script);
    webkit_user_script_unref(script);
    app->web = webkit_web_view_new_with_user_content_manager(ucm);
    WebKitSettings *web_settings = webkit_web_view_get_settings(WEBKIT_WEB_VIEW(app->web));
    webkit_settings_set_enable_javascript(web_settings, TRUE);
    webkit_settings_set_enable_developer_extras(web_settings, g_getenv("CODEPULSE_DEVTOOLS") != NULL);
    gtk_widget_set_vexpand(app->web, TRUE);
    gtk_box_pack_start(GTK_BOX(box), app->web, TRUE, TRUE, 0);
    gtk_container_add(GTK_CONTAINER(app->window), box);

    g_signal_connect(app->window, "destroy", G_CALLBACK(on_window_destroy), app);
    g_signal_connect(app->window, "delete-event", G_CALLBACK(on_delete), app);
    g_signal_connect(app->window, "window-state-event", G_CALLBACK(on_window_state), app);
    g_signal_connect(app->web, "decide-policy", G_CALLBACK(on_decide_policy), app);
    g_signal_connect(app->web, "create", G_CALLBACK(on_create), app);
    g_signal_connect(app->web, "notify::title", G_CALLBACK(on_title), app);
    g_signal_connect(app->web, "notify::uri", G_CALLBACK(on_uri_changed), app);
    g_signal_connect(app->web, "load-changed", G_CALLBACK(on_load_changed), app);
    g_signal_connect(app->web, "load-failed", G_CALLBACK(on_load_failed), app);
    g_signal_connect(app->web, "web-process-terminated", G_CALLBACK(on_web_process_terminated), app);
    WebKitWebContext *web_context = webkit_web_view_get_context(WEBKIT_WEB_VIEW(app->web));
    g_signal_connect(web_context, "download-started", G_CALLBACK(on_download_started), app);
    GNetworkMonitor *monitor = g_network_monitor_get_default();
    g_signal_connect(monitor, "network-changed", G_CALLBACK(on_network_changed), app);

    build_tray(app);
    gtk_widget_show_all(app->window);
    if (g_key_file_get_boolean(app->settings, "settings", "window_maximized", NULL)) gtk_window_maximize(GTK_WINDOW(app->window));
    update_bars(app);
    if (settings_bool(app, "startup_on_login", FALSE)) apply_startup_setting(app, TRUE);

    webkit_web_view_load_uri(WEBKIT_WEB_VIEW(app->web), app->start_url);
    app->notify_timer = g_timeout_add_seconds(15, on_notify_tick, app);
    app->sync_timer = g_timeout_add_seconds(300, on_sync_tick, app);
    g_timeout_add_seconds(5, check_tray_embedded, app);
    g_timeout_add_seconds(4, on_auto_update_tick, app);
    if (startup) g_timeout_add_seconds(2, hide_on_startup, app);

    gtk_main();
    return 0;
}
