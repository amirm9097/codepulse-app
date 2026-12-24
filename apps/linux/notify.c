#include "app.h"

typedef struct {
    App *app;
    char *title;
    char *message;
    char *route;
} NotifyRequest;

static void notify_request_free(NotifyRequest *request)
{
    if (request == NULL) return;
    g_free(request->title);
    g_free(request->message);
    g_free(request->route);
    g_free(request);
}

static gboolean hide_notice_idle(gpointer data)
{
    App *app = data;
    app->notice_timer = 0;
    if (app->notice_bar != NULL) gtk_widget_hide(app->notice_bar);
    return G_SOURCE_REMOVE;
}

void notice_bar_hide(App *app)
{
    if (app->notice_timer > 0) {
        g_source_remove(app->notice_timer);
        app->notice_timer = 0;
    }
    if (app->notice_bar != NULL) gtk_widget_hide(app->notice_bar);
}

void show_notice_bar(App *app, const char *title, const char *message, const char *route)
{
    if (app->notice_bar == NULL || app->notice_label == NULL) return;
    char *text = g_strdup_printf("%s%s%s", title != NULL ? title : "", message != NULL && *message != '\0' ? " - " : "", message != NULL ? message : "");
    gtk_label_set_text(GTK_LABEL(app->notice_label), text);
    g_free(text);
    g_free(app->notice_route);
    app->notice_route = g_strdup(route != NULL ? route : "");
    gtk_widget_set_no_show_all(app->notice_bar, FALSE);
    gtk_widget_show_all(app->notice_bar);
    if (app->notice_timer > 0) g_source_remove(app->notice_timer);
    app->notice_timer = g_timeout_add_seconds(9, hide_notice_idle, app);
}

static void on_action_invoked(GDBusConnection *connection, const char *sender, const char *object_path,
                              const char *interface_name, const char *signal_name, GVariant *parameters, gpointer data)
{
    (void)connection; (void)sender; (void)object_path; (void)interface_name; (void)signal_name;
    App *app = data;
    guint32 id = 0;
    const char *action = NULL;
    g_variant_get(parameters, "(u&s)", &id, &action);
    if (action == NULL || strcmp(action, "default") != 0) return;
    char *route = g_hash_table_lookup(app->notif_targets, GUINT_TO_POINTER(id));
    if (route == NULL) return;
    char *copy = g_strdup(route);
    g_hash_table_remove(app->notif_targets, GUINT_TO_POINTER(id));
    show_app_window(app);
    open_route_or_file(app, copy);
    g_free(copy);
}

static void on_notification_closed(GDBusConnection *connection, const char *sender, const char *object_path,
                                   const char *interface_name, const char *signal_name, GVariant *parameters, gpointer data)
{
    (void)connection; (void)sender; (void)object_path; (void)interface_name; (void)signal_name;
    App *app = data;
    guint32 id = 0;
    guint32 reason = 0;
    g_variant_get(parameters, "(uu)", &id, &reason);
    g_hash_table_remove(app->notif_targets, GUINT_TO_POINTER(id));
}

static void on_notify_called(GObject *source, GAsyncResult *result, gpointer data)
{
    NotifyRequest *request = data;
    GError *error = NULL;
    GVariant *reply = g_dbus_connection_call_finish(G_DBUS_CONNECTION(source), result, &error);
    if (reply == NULL) {
        if (error != NULL) g_error_free(error);
        show_notice_bar(request->app, request->title, request->message, request->route);
        notify_request_free(request);
        return;
    }
    guint32 id = 0;
    g_variant_get(reply, "(u)", &id);
    g_variant_unref(reply);
    if (id > 0) {
        g_hash_table_insert(request->app->notif_targets, GUINT_TO_POINTER(id), g_strdup(request->route != NULL ? request->route : ""));
    } else {
        show_notice_bar(request->app, request->title, request->message, request->route);
    }
    notify_request_free(request);
}

void notify_init(App *app)
{
    app->notif_targets = g_hash_table_new_full(g_direct_hash, g_direct_equal, NULL, g_free);
    GError *error = NULL;
    app->dbus = g_bus_get_sync(G_BUS_TYPE_SESSION, NULL, &error);
    if (app->dbus == NULL) {
        if (error != NULL) g_error_free(error);
        return;
    }
    g_dbus_connection_signal_subscribe(app->dbus, "org.freedesktop.Notifications", "org.freedesktop.Notifications",
        "ActionInvoked", "/org/freedesktop/Notifications", NULL, G_DBUS_SIGNAL_FLAGS_NONE, on_action_invoked, app, NULL);
    g_dbus_connection_signal_subscribe(app->dbus, "org.freedesktop.Notifications", "org.freedesktop.Notifications",
        "NotificationClosed", "/org/freedesktop/Notifications", NULL, G_DBUS_SIGNAL_FLAGS_NONE, on_notification_closed, app, NULL);
}

void app_notify(App *app, const char *title, const char *message, const char *route)
{
    if (title == NULL || *title == '\0') return;
    if (app->dbus == NULL) {
        show_notice_bar(app, title, message, route);
        return;
    }
    NotifyRequest *request = g_new0(NotifyRequest, 1);
    request->app = app;
    request->title = g_strdup(title);
    request->message = g_strdup(message != NULL ? message : "");
    request->route = g_strdup(route != NULL ? route : "");
    GVariantBuilder hints;
    g_variant_builder_init(&hints, G_VARIANT_TYPE("a{sv}"));
    const gchar *actions[] = { "default", "Open", NULL };
    g_dbus_connection_call(app->dbus,
        "org.freedesktop.Notifications",
        "/org/freedesktop/Notifications",
        "org.freedesktop.Notifications",
        "Notify",
        g_variant_new("(susss@as@a{sv}i)", "CODEPULSE", (guint32)0, "codepulse",
                      title, message != NULL ? message : "",
                      g_variant_new_strv(actions, -1),
                      g_variant_builder_end(&hints), 9000),
        G_VARIANT_TYPE("(u)"),
        G_DBUS_CALL_FLAGS_NONE, 4000, NULL, on_notify_called, request);
}
