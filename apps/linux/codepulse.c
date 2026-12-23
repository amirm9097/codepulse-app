#include <gtk/gtk.h>
#include <webkit2/webkit2.h>
#include <libsoup/soup.h>
#include <gdk/gdk.h>
#include <stdlib.h>
#include <string.h>

#define DEFAULT_URL "https://codepulse-app-ten.vercel.app"
#define APP_VERSION "1.1.0"

static const char *start_url = DEFAULT_URL;
static GtkWidget *update_bar = NULL;
static GtkWidget *update_label = NULL;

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

static char *find_icon(void)
{
    char *exe = g_file_read_link("/proc/self/exe", NULL);
    char *exe_icon = NULL;
    if (exe != NULL) {
        char *dir = g_path_get_dirname(exe);
        exe_icon = g_build_filename(dir, "codepulse.png", NULL);
        g_free(dir);
        g_free(exe);
    }
    const char *installed = "/usr/share/icons/hicolor/256x256/apps/codepulse.png";
    if (exe_icon != NULL && g_file_test(exe_icon, G_FILE_TEST_IS_REGULAR)) return exe_icon;
    g_free(exe_icon);
    if (g_file_test(installed, G_FILE_TEST_IS_REGULAR)) return g_strdup(installed);
    if (g_file_test("codepulse.png", G_FILE_TEST_IS_REGULAR)) return g_strdup("codepulse.png");
    return NULL;
}

static char *root_url(void)
{
    GUri *u = g_uri_parse(start_url, G_URI_FLAGS_NONE, NULL);
    if (u == NULL || g_uri_get_scheme(u) == NULL || g_uri_get_host(u) == NULL) {
        if (u != NULL) g_uri_unref(u);
        return g_strdup(DEFAULT_URL);
    }
    int port = g_uri_get_port(u);
    char *root = port > 0
        ? g_strdup_printf("%s://%s:%d", g_uri_get_scheme(u), g_uri_get_host(u), port)
        : g_strdup_printf("%s://%s", g_uri_get_scheme(u), g_uri_get_host(u));
    g_uri_unref(u);
    return root;
}

static int compare_versions(const char *a, const char *b)
{
    char **pa = g_strsplit(a, ".", -1);
    char **pb = g_strsplit(b, ".", -1);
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

static gboolean show_update(gpointer data)
{
    const char *latest = data;
    if (latest != NULL && update_bar != NULL && update_label != NULL) {
        char *msg = g_strdup_printf("New CODEPULSE version %s is available.", latest);
        gtk_label_set_text(GTK_LABEL(update_label), msg);
        g_free(msg);
        gtk_widget_set_no_show_all(update_bar, FALSE);
        gtk_widget_show_all(update_bar);
    }
    g_free(data);
    return G_SOURCE_REMOVE;
}

static gpointer check_update_thread(gpointer data)
{
    (void)data;
    char *root = root_url();
    char *url = g_strconcat(root, "/downloads/version.txt", NULL);
    g_free(root);

    SoupSession *session = soup_session_new();
    SoupMessage *msg = soup_message_new("GET", url);
    g_free(url);
    if (msg != NULL) {
        soup_message_headers_replace(soup_message_get_request_headers(msg), "Cache-Control", "no-cache");
        GBytes *bytes = soup_session_send_and_read(session, msg, NULL, NULL);
        if (bytes != NULL && soup_message_get_status(msg) == 200) {
            gsize len = 0;
            const char *body = g_bytes_get_data(bytes, &len);
            if (body != NULL && len > 0) {
                char *latest = g_strstrip(g_strndup(body, MIN(len, (gsize)20)));
                if (g_ascii_isdigit(latest[0]) && compare_versions(latest, APP_VERSION) > 0) {
                    g_idle_add(show_update, g_strdup(latest));
                }
                g_free(latest);
            }
        }
        if (bytes != NULL) g_bytes_unref(bytes);
        g_object_unref(msg);
    }
    g_object_unref(session);
    return NULL;
}

static void on_update_download(GtkButton *button, gpointer data)
{
    (void)button;
    (void)data;
    char *root = root_url();
    char *url = g_strconcat(root, "/#download", NULL);
    open_external(url);
    g_free(url);
    g_free(root);
    if (update_bar != NULL) gtk_widget_hide(update_bar);
}

static void on_update_close(GtkButton *button, gpointer data)
{
    (void)button;
    (void)data;
    if (update_bar != NULL) gtk_widget_hide(update_bar);
}

int main(int argc, char **argv)
{
    gtk_init(&argc, &argv);

    const char *env = g_getenv("CODEPULSE_URL");
    if (env != NULL && *env != '\0') start_url = env;
    if (argc > 1 && g_str_has_prefix(argv[1], "--url=") && argv[1][6] != '\0') start_url = argv[1] + 6;

    GtkCssProvider *css = gtk_css_provider_new();
    gtk_css_provider_load_from_data(css,
        "window { background-color: #080b09; }"
        "#update-bar { background-color: #12281b; }"
        "#update-label { color: #4ade80; }"
        "#update-bar button { color: #4ade80; background-image: none; background-color: #1b3a29; border: 1px solid #2d5a40; box-shadow: none; text-shadow: none; }"
        "#update-bar button:hover { background-color: #244d36; }"
        "#update-bar button:active { background-color: #2d5a40; }",
        -1, NULL);
    gtk_style_context_add_provider_for_screen(gdk_screen_get_default(), GTK_STYLE_PROVIDER(css),
                                              GTK_STYLE_PROVIDER_PRIORITY_APPLICATION);
    g_object_unref(css);

    GtkWidget *window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(window), "CODEPULSE");
    gtk_window_set_default_size(GTK_WINDOW(window), 1200, 800);
    char *icon_path = find_icon();
    GdkPixbuf *icon = icon_path != NULL ? gdk_pixbuf_new_from_file(icon_path, NULL) : NULL;
    if (icon != NULL) {
        gtk_window_set_icon(GTK_WINDOW(window), icon);
        gtk_window_set_default_icon(icon);
        g_object_unref(icon);
    } else {
        gtk_window_set_icon_name(GTK_WINDOW(window), "codepulse");
        gtk_window_set_default_icon_name("codepulse");
    }
    g_free(icon_path);

    GtkWidget *box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);

    update_bar = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
    gtk_widget_set_name(update_bar, "update-bar");
    gtk_container_set_border_width(GTK_CONTAINER(update_bar), 6);
    update_label = gtk_label_new("");
    gtk_widget_set_name(update_label, "update-label");
    gtk_label_set_xalign(GTK_LABEL(update_label), 0.0f);
    gtk_widget_set_hexpand(update_label, TRUE);
    gtk_box_pack_start(GTK_BOX(update_bar), update_label, TRUE, TRUE, 0);
    GtkWidget *download_button = gtk_button_new_with_label("Download");
    g_signal_connect(download_button, "clicked", G_CALLBACK(on_update_download), NULL);
    gtk_box_pack_end(GTK_BOX(update_bar), download_button, FALSE, FALSE, 0);
    GtkWidget *close_button = gtk_button_new_with_label("Close");
    g_signal_connect(close_button, "clicked", G_CALLBACK(on_update_close), NULL);
    gtk_box_pack_end(GTK_BOX(update_bar), close_button, FALSE, FALSE, 0);
    gtk_widget_set_no_show_all(update_bar, TRUE);
    gtk_box_pack_start(GTK_BOX(box), update_bar, FALSE, FALSE, 0);

    GtkWidget *web = webkit_web_view_new();
    gtk_widget_set_vexpand(web, TRUE);
    gtk_box_pack_start(GTK_BOX(box), web, TRUE, TRUE, 0);
    gtk_container_add(GTK_CONTAINER(window), box);

    g_signal_connect(window, "destroy", G_CALLBACK(gtk_main_quit), NULL);
    g_signal_connect(web, "decide-policy", G_CALLBACK(on_decide_policy), NULL);
    g_signal_connect(web, "create", G_CALLBACK(on_create), NULL);
    g_signal_connect(web, "notify::title", G_CALLBACK(on_title), window);

    webkit_web_view_load_uri(WEBKIT_WEB_VIEW(web), start_url);
    gtk_widget_show_all(window);
    g_thread_unref(g_thread_new("update-check", check_update_thread, NULL));
    gtk_main();
    return 0;
}
