#include <gtk/gtk.h>
#include <webkit2/webkit2.h>
#include <gdk/gdk.h>

#define DEFAULT_URL "https://codepulse-app-ten.vercel.app"

static const char *start_url = DEFAULT_URL;

static gboolean is_internal(const char *uri)
{
    if (uri == NULL) return FALSE;
    GUri *target = g_uri_parse(uri, G_URI_FLAGS_NONE, NULL);
    GUri *start = g_uri_parse(start_url, G_URI_FLAGS_NONE, NULL);
    gboolean internal = FALSE;
    if (target != NULL && start != NULL) {
        const char *ts = g_uri_get_scheme(target);
        const char *ss = g_uri_get_scheme(start);
        const char *th = g_uri_get_host(target);
        const char *sh = g_uri_get_host(start);
        internal = ts != NULL && ss != NULL && th != NULL && sh != NULL
            && g_ascii_strcasecmp(ts, ss) == 0
            && g_ascii_strcasecmp(th, sh) == 0;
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

static gboolean on_decide_policy(WebKitWebView *web, WebKitPolicyDecision *decision,
                                 WebKitPolicyDecisionType type, gpointer data)
{
    (void)web;
    (void)data;
    if (type != WEBKIT_POLICY_DECISION_TYPE_NAVIGATION_ACTION &&
        type != WEBKIT_POLICY_DECISION_TYPE_NEW_WINDOW_ACTION) {
        return FALSE;
    }
    WebKitNavigationAction *action =
        webkit_navigation_policy_decision_get_navigation_action(WEBKIT_NAVIGATION_POLICY_DECISION(decision));
    const char *uri = webkit_uri_request_get_uri(webkit_navigation_action_get_request(action));
    if (!is_internal(uri)) {
        webkit_policy_decision_ignore(decision);
        open_external(uri);
        return TRUE;
    }
    return FALSE;
}

static GtkWidget *on_create(WebKitWebView *web, WebKitNavigationAction *action, gpointer data)
{
    (void)web;
    (void)data;
    const char *uri = webkit_uri_request_get_uri(webkit_navigation_action_get_request(action));
    open_external(uri);
    return NULL;
}

static void on_title(WebKitWebView *web, GParamSpec *pspec, gpointer window)
{
    (void)pspec;
    const char *title = webkit_web_view_get_title(web);
    gtk_window_set_title(GTK_WINDOW(window), (title != NULL && *title != '\0') ? title : "CODEPULSE");
}

int main(int argc, char **argv)
{
    gtk_init(&argc, &argv);

    const char *env = g_getenv("CODEPULSE_URL");
    if (env != NULL && *env != '\0') start_url = env;
    if (argc > 1 && g_str_has_prefix(argv[1], "--url=") && argv[1][6] != '\0') start_url = argv[1] + 6;

    GtkWidget *window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(window), "CODEPULSE");
    gtk_window_set_default_size(GTK_WINDOW(window), 1200, 800);
    gtk_window_set_icon_name(GTK_WINDOW(window), "codepulse");

    GtkWidget *web = webkit_web_view_new();
    gtk_container_add(GTK_CONTAINER(window), web);

    g_signal_connect(window, "destroy", G_CALLBACK(gtk_main_quit), NULL);
    g_signal_connect(web, "decide-policy", G_CALLBACK(on_decide_policy), NULL);
    g_signal_connect(web, "create", G_CALLBACK(on_create), NULL);
    g_signal_connect(web, "notify::title", G_CALLBACK(on_title), window);

    webkit_web_view_load_uri(WEBKIT_WEB_VIEW(web), start_url);
    gtk_widget_show_all(window);
    gtk_main();
    return 0;
}
