#include "app.h"
#include <glib/gstdio.h>
#include <string.h>
#include <stdlib.h>

#define MAX_MANIFEST 262144
#define MAX_INSTALLER (250LL * 1024 * 1024)

typedef struct {
    App *app;
    gboolean manual;
    char *respond_id;
} CheckRequest;

typedef struct {
    App *app;
    UpdateState info;
    char *error;
    gboolean manual;
    char *respond_id;
} CheckResult;

typedef struct {
    App *app;
    gboolean ok;
    char *error;
    char *path;
} DownloadResult;

typedef struct {
    App *app;
    gint64 done;
    gint64 total;
} ProgressUpdate;

static void update_state_clear(UpdateState *state)
{
    g_free(state->latest);
    g_free(state->notes);
    g_free(state->date);
    g_free(state->url);
    g_free(state->sha256);
    g_free(state->error);
    memset(state, 0, sizeof(UpdateState));
}

static gboolean valid_sha256(const char *sha)
{
    if (sha == NULL || strlen(sha) != 64) return FALSE;
    for (const char *p = sha; *p; p++) {
        if (!((*p >= '0' && *p <= '9') || (*p >= 'a' && *p <= 'f') || (*p >= 'A' && *p <= 'F'))) return FALSE;
    }
    return TRUE;
}

static gboolean parse_manifest(App *app, const char *body, UpdateState *out, char **error)
{
    JVal *root = j_parse(body);
    if (root == NULL || root->type != J_OBJ) {
        j_free(root);
        *error = g_strdup("The update manifest is not valid JSON.");
        return FALSE;
    }
    const char *latest = j_str(root, "latest_version", NULL);
    if (latest == NULL) latest = j_str(root, "version", NULL);
    if (!version_valid(latest)) {
        *error = g_strdup("The update manifest has an invalid version.");
        j_free(root);
        return FALSE;
    }
    const char *min_supported = j_str(root, "min_supported_version", "0.0.0");
    if (!version_valid(min_supported)) {
        *error = g_strdup("The update manifest has an invalid minimum version.");
        j_free(root);
        return FALSE;
    }
    JVal *packages = j_get(root, "packages");
    JVal *match = NULL;
    for (int i = 0; i < j_len(packages); i++) {
        JVal *pkg = j_at(packages, i);
        const char *platform = j_str(pkg, "platform", "");
        const char *arch = j_str(pkg, "architecture", "");
        if (strcmp(platform, "linux") == 0 && (strcmp(arch, "x64") == 0 || strcmp(arch, "amd64") == 0 || strcmp(arch, "x86_64") == 0)) {
            match = pkg;
            break;
        }
    }
    if (match == NULL) {
        *error = g_strdup("The update manifest has no Linux x64 package.");
        j_free(root);
        return FALSE;
    }
    const char *url = j_str(match, "download_url", NULL);
    if (!is_allowed_update_url(url, app->site_root)) {
        *error = g_strdup("The update manifest has an unsafe download URL.");
        j_free(root);
        return FALSE;
    }
    gint64 size = j_i64(match, "size", 0);
    if (size <= 0 || size > MAX_INSTALLER) {
        *error = g_strdup("The update manifest has an invalid file size.");
        j_free(root);
        return FALSE;
    }
    const char *sha = j_str(match, "sha256", NULL);
    if (!valid_sha256(sha)) {
        *error = g_strdup("The update manifest has an invalid SHA-256 checksum.");
        j_free(root);
        return FALSE;
    }
    gboolean mandatory = j_bool(root, "mandatory", FALSE) || j_bool(match, "mandatory", FALSE)
        || compare_versions(CP_VERSION, min_supported) < 0;
    update_state_clear(out);
    out->checked = TRUE;
    out->latest = g_strdup(latest);
    out->notes = g_strdup(j_str(root, "release_notes", ""));
    out->date = g_strdup(j_str(root, "release_date", ""));
    out->url = g_strdup(url);
    out->sha256 = g_strdup(sha);
    out->size = (guint64)size;
    out->mandatory = mandatory;
    out->available = compare_versions(latest, CP_VERSION) > 0;
    if (!out->available && compare_versions(CP_VERSION, min_supported) < 0) {
        *error = g_strdup("This version of CODEPULSE is no longer supported, but the manifest has no valid update for it.");
        j_free(root);
        return FALSE;
    }
    j_free(root);
    return TRUE;
}

static gboolean on_update_checked(gpointer data)
{
    CheckResult *result = data;
    App *app = result->app;
    char *stamp = now_iso();
    g_free(app->last_update_check);
    app->last_update_check = stamp;
    if (result->error != NULL) {
        update_state_clear(&app->update);
        app->update.checked = TRUE;
        app->update.error = g_strdup(result->error);
        if (result->manual) show_notice_bar(app, L(app, "Update check failed", "بررسی به‌روزرسانی ناموفق بود"), result->error, "");
    } else {
        update_state_clear(&app->update);
        app->update = result->info;
        memset(&result->info, 0, sizeof(UpdateState));
        if (app->update.available) {
            gtk_label_set_text(GTK_LABEL(app->update_label),
                app->update.mandatory
                    ? L(app, "A required CODEPULSE update is available.", "یک به‌روزرسانی الزامی کدپالس موجود است.")
                    : L(app, "A new CODEPULSE version is available.", "نسخهٔ جدید کدپالس موجود است."));
            gtk_widget_set_no_show_all(app->update_bar, FALSE);
            gtk_widget_show_all(app->update_bar);
            if (app->update.mandatory) show_update_dialog(app);
        } else if (result->manual) {
            show_notice_bar(app, L(app, "CODEPULSE is up to date", "کدپالس به‌روز است"),
                L(app, "You have the latest version.", "آخرین نسخه را داری."), "");
        }
    }
    if (result->respond_id != NULL) respond_bridge(app, result->respond_id, TRUE, build_state_json(app), NULL);
    g_free(result->error);
    g_free(result->respond_id);
    g_free(result);
    return G_SOURCE_REMOVE;
}

static gpointer update_check_thread(gpointer data)
{
    CheckRequest *request = data;
    App *app = request->app;
    CheckResult *result = g_new0(CheckResult, 1);
    result->app = app;
    result->manual = request->manual;
    result->respond_id = request->respond_id;
    char *url = g_strconcat(app->site_root, "/downloads/update.json", NULL);
    SoupSession *session = soup_session_new();
    SoupMessage *msg = soup_message_new("GET", url);
    g_free(url);
    if (msg == NULL) {
        result->error = g_strdup("Could not build the update request.");
    } else {
        soup_message_headers_replace(soup_message_get_request_headers(msg), "Cache-Control", "no-cache");
        GBytes *bytes = soup_session_send_and_read(session, msg, NULL, NULL);
        guint status = soup_message_get_status(msg);
        if (bytes == NULL || status != 200) {
            result->error = g_strdup_printf("Could not download the update manifest (status %u).", status);
        } else {
            gsize len = 0;
            const char *body = g_bytes_get_data(bytes, &len);
            if (len > MAX_MANIFEST) {
                result->error = g_strdup("The update manifest is too large.");
            } else {
                char *copy = g_strndup(body, len);
                char *parse_error = NULL;
                if (!parse_manifest(app, copy, &result->info, &parse_error)) {
                    result->error = parse_error != NULL ? parse_error : g_strdup("The update manifest is invalid.");
                }
                g_free(copy);
            }
        }
        if (bytes != NULL) g_bytes_unref(bytes);
        g_object_unref(msg);
    }
    g_object_unref(session);
    g_free(request->respond_id);
    g_free(request);
            g_idle_add(on_update_checked, result);
    return NULL;
}

void update_check_start(App *app, gboolean manual, const char *respond_id)
{
    CheckRequest *request = g_new0(CheckRequest, 1);
    request->app = app;
    request->manual = manual;
    request->respond_id = g_strdup(respond_id);
    g_thread_unref(g_thread_new("codepulse-update-check", update_check_thread, request));
}

void show_update_dialog(App *app)
{
    if (!app->update.available || app->update_dialog_open) return;
    app->update_dialog_open = TRUE;
    GtkWidget *dialog = gtk_dialog_new_with_buttons(L(app, "CODEPULSE update", "به‌روزرسانی کدپالس"),
        GTK_WINDOW(app->window), GTK_DIALOG_MODAL | GTK_DIALOG_DESTROY_WITH_PARENT,
        L(app, "Later", "بعداً"), GTK_RESPONSE_CANCEL, NULL);
    GtkWidget *download = gtk_dialog_add_button(GTK_DIALOG(dialog),
        L(app, "Download and install", "دانلود و نصب"), GTK_RESPONSE_ACCEPT);
    gtk_widget_set_name(download, "primary-button");
    gtk_window_set_default_size(GTK_WINDOW(dialog), 540, 430);
    GtkWidget *area = gtk_dialog_get_content_area(GTK_DIALOG(dialog));
    gtk_container_set_border_width(GTK_CONTAINER(area), 16);
    char *heading = g_strdup_printf("CODEPULSE %s %s", app->update.latest,
        L(app, "is available", "موجود است"));
    GtkWidget *title = gtk_label_new(heading);
    g_free(heading);
    gtk_label_set_xalign(GTK_LABEL(title), 0.0f);
    gtk_widget_set_name(title, "dialog-title");
    gtk_box_pack_start(GTK_BOX(area), title, FALSE, FALSE, 0);
    char *meta = g_strdup_printf("%s %s%s%s", L(app, "You have version", "نسخهٔ شما"), CP_VERSION,
        app->update.date != NULL && *app->update.date != '\0' ? L(app, ". Released ", ". انتشار ") : "",
        app->update.date != NULL ? app->update.date : "");
    GtkWidget *meta_label = gtk_label_new(meta);
    g_free(meta);
    gtk_label_set_xalign(GTK_LABEL(meta_label), 0.0f);
    gtk_widget_set_name(meta_label, "muted-label");
    gtk_box_pack_start(GTK_BOX(area), meta_label, FALSE, FALSE, 6);
    if (app->update.mandatory) {
        GtkWidget *required = gtk_label_new(L(app, "This update is required to keep using CODEPULSE.",
            "این به‌روزرسانی برای ادامهٔ استفاده از کدپالس لازم است."));
        gtk_label_set_xalign(GTK_LABEL(required), 0.0f);
        gtk_widget_set_name(required, "warning-label");
        gtk_box_pack_start(GTK_BOX(area), required, FALSE, FALSE, 4);
    }
    GtkWidget *notes_title = gtk_label_new(L(app, "Release notes", "یادداشت انتشار"));
    gtk_label_set_xalign(GTK_LABEL(notes_title), 0.0f);
    gtk_widget_set_name(notes_title, "section-heading");
    gtk_box_pack_start(GTK_BOX(area), notes_title, FALSE, FALSE, 12);
    GtkWidget *scroller = gtk_scrolled_window_new(NULL, NULL);
    gtk_widget_set_size_request(scroller, -1, 150);
    GtkWidget *view = gtk_text_view_new();
    gtk_text_view_set_editable(GTK_TEXT_VIEW(view), FALSE);
    gtk_text_view_set_wrap_mode(GTK_TEXT_VIEW(view), GTK_WRAP_WORD_CHAR);
    gtk_text_view_set_left_margin(GTK_TEXT_VIEW(view), 8);
    gtk_text_view_set_top_margin(GTK_TEXT_VIEW(view), 8);
    GtkTextBuffer *buffer = gtk_text_view_get_buffer(GTK_TEXT_VIEW(view));
    gtk_text_buffer_set_text(buffer, app->update.notes != NULL && *app->update.notes != '\0'
        ? app->update.notes : L(app, "No release notes were given.", "یادداشت انتشار داده نشده است."), -1);
    gtk_container_add(GTK_CONTAINER(scroller), view);
    gtk_box_pack_start(GTK_BOX(area), scroller, TRUE, TRUE, 4);
    char *size_text = g_strdup_printf("%s %.1f MB. %s", L(app, "Size:", "اندازه:"), app->update.size / 1048576.0,
        L(app, "The app checks the SHA-256 checksum before it offers the package.",
          "برنامه پیش از پیشنهاد بسته، بررسی SHA-256 را انجام می‌دهد."));
    GtkWidget *size_label = gtk_label_new(size_text);
    g_free(size_text);
    gtk_label_set_xalign(GTK_LABEL(size_label), 0.0f);
    gtk_widget_set_name(size_label, "muted-label");
    gtk_box_pack_start(GTK_BOX(area), size_label, FALSE, FALSE, 8);
    gtk_widget_show_all(dialog);
    int response = gtk_dialog_run(GTK_DIALOG(dialog));
    gtk_widget_destroy(dialog);
    app->update_dialog_open = FALSE;
    if (response == GTK_RESPONSE_ACCEPT) {
        update_download_start(app);
    } else if (app->update.mandatory) {
        app->exiting = TRUE;
        gtk_widget_destroy(app->window);
    }
}

static gboolean on_download_progress(gpointer data)
{
    ProgressUpdate *update = data;
    App *app = update->app;
    if (app->progress_dialog != NULL) {
        double fraction = update->total > 0 ? (double)update->done / (double)update->total : 0.0;
        gtk_progress_bar_set_fraction(GTK_PROGRESS_BAR(app->progress_bar), fraction);
        char *text = g_strdup_printf("%s %.0f%% (%" G_GINT64_FORMAT " / %" G_GINT64_FORMAT " bytes)",
            L(app, "Downloading update...", "در حال دانلود به‌روزرسانی..."), fraction * 100.0, update->done, update->total);
        gtk_label_set_text(GTK_LABEL(app->progress_label), text);
        g_free(text);
    }
    app->update.progress = update->total > 0 ? (double)update->done * 100.0 / (double)update->total : 0.0;
    g_free(update);
    return G_SOURCE_REMOVE;
}

static gboolean on_download_done(gpointer data)
{
    DownloadResult *result = data;
    App *app = result->app;
    if (app->progress_dialog != NULL) {
        gtk_widget_destroy(app->progress_dialog);
        app->progress_dialog = NULL;
        app->progress_bar = NULL;
        app->progress_label = NULL;
    }
    app->update.downloading = FALSE;
    if (result->ok) {
        app->update.downloaded = TRUE;
        app->update.verified = TRUE;
        app->update.progress = 100.0;
        g_free(app->update.error);
        app->update.error = NULL;
        show_install_dialog(app);
    } else {
        app->update.downloaded = FALSE;
        app->update.verified = FALSE;
        g_free(app->update.error);
        app->update.error = g_strdup(result->error != NULL ? result->error : "The update failed.");
        GtkWidget *dialog = gtk_message_dialog_new(GTK_WINDOW(app->window), GTK_DIALOG_MODAL,
            GTK_MESSAGE_WARNING, GTK_BUTTONS_CLOSE, "%s", L(app, "The update failed.", "به‌روزرسانی ناموفق بود."));
        gtk_message_dialog_format_secondary_text(GTK_MESSAGE_DIALOG(dialog),
            "%s\n\n%s", result->error != NULL ? result->error : "",
            L(app, "Your current CODEPULSE is unchanged. Check your internet connection and try again, or download the package from the CODEPULSE website.",
              "کدپالس فعلی تو تغییر نکرد. اتصال اینترنت را بررسی کن و دوباره تلاش کن، یا بسته را از وب‌سایت کدپالس دانلود کن."));
        gtk_dialog_run(GTK_DIALOG(dialog));
        gtk_widget_destroy(dialog);
    }
    g_free(result->error);
    g_free(result->path);
    g_free(result);
    return G_SOURCE_REMOVE;
}

static gpointer update_download_thread(gpointer data)
{
    App *app = data;
    char *url = g_strdup(app->update.url);
    char *sha_expected = g_strdup(app->update.sha256);
    guint64 size_expected = app->update.size;
    DownloadResult *result = g_new0(DownloadResult, 1);
    result->app = app;
    char *dir = g_build_filename(g_get_user_data_dir(), "codepulse", "updates", NULL);
    g_mkdir_with_parents(dir, 0700);
    char *filename = g_strdup_printf("CODEPULSE-linux-x64-%s.deb", app->update.latest);
    char *path = g_build_filename(dir, filename, NULL);
    g_free(filename);
    g_free(dir);

    SoupSession *session = soup_session_new();
    SoupMessage *msg = soup_message_new("GET", url);
    GError *error = NULL;
    GInputStream *input = NULL;
    GFileOutputStream *output = NULL;
    GChecksum *checksum = g_checksum_new(G_CHECKSUM_SHA256);
    guint64 total = 0;
    gboolean ok = FALSE;
    if (msg == NULL) {
        result->error = g_strdup("Could not build the download request.");
        goto done;
    }
    soup_message_headers_replace(soup_message_get_request_headers(msg), "Cache-Control", "no-cache");
    input = soup_session_send(session, msg, NULL, &error);
    if (input == NULL) {
        result->error = g_strdup_printf("Download failed: %s", error != NULL ? error->message : "no response");
        goto done;
    }
    if (soup_message_get_status(msg) != 200) {
        result->error = g_strdup_printf("The download server answered with status %u.", soup_message_get_status(msg));
        goto done;
    }
    GFile *file = g_file_new_for_path(path);
    output = g_file_replace(file, NULL, FALSE, G_FILE_CREATE_REPLACE_DESTINATION, NULL, &error);
    g_object_unref(file);
    if (output == NULL) {
        result->error = g_strdup_printf("Could not write the update file: %s", error != NULL ? error->message : "");
        goto done;
    }
    guint8 buffer[65536];
    while (TRUE) {
        gssize read = g_input_stream_read(input, buffer, sizeof(buffer), NULL, &error);
        if (read < 0) {
            result->error = g_strdup_printf("The download was interrupted: %s", error != NULL ? error->message : "");
            goto done;
        }
        if (read == 0) break;
        total += (guint64)read;
        if (total > size_expected) {
            result->error = g_strdup("The download is larger than the manifest states.");
            goto done;
        }
        if (!g_output_stream_write_all(G_OUTPUT_STREAM(output), buffer, (gsize)read, NULL, NULL, &error)) {
            result->error = g_strdup_printf("Could not save the update file: %s", error != NULL ? error->message : "");
            goto done;
        }
        g_checksum_update(checksum, buffer, read);
        ProgressUpdate *progress = g_new0(ProgressUpdate, 1);
        progress->app = app;
        progress->done = (gint64)total;
        progress->total = (gint64)size_expected;
        g_idle_add(on_download_progress, progress);
    }
    if (total != size_expected) {
        result->error = g_strdup("The download is incomplete.");
        goto done;
    }
    const char *actual = g_checksum_get_string(checksum);
    if (g_ascii_strcasecmp(actual, sha_expected) != 0) {
        result->error = g_strdup("The SHA-256 checksum does not match. The file was deleted and was not offered for install.");
        goto done;
    }
    ok = TRUE;

done:
    if (error != NULL) g_error_free(error);
    if (output != NULL) { g_output_stream_close(G_OUTPUT_STREAM(output), NULL, NULL); g_object_unref(output); }
    if (input != NULL) g_object_unref(input);
    if (msg != NULL) g_object_unref(msg);
    g_object_unref(session);
    if (checksum != NULL) g_checksum_free(checksum);
    if (!ok) {
        g_unlink(path);
    }
    result->ok = ok;
    result->path = ok ? g_strdup(path) : NULL;
    g_free(path);
    g_free(url);
    g_free(sha_expected);
    g_idle_add(on_download_done, result);
    return NULL;
}

void update_download_start(App *app)
{
    if (!app->update.available) return;
    if (app->update.downloaded && app->update.verified) {
        show_install_dialog(app);
        return;
    }
    if (app->update.downloading) return;
    app->update.downloading = TRUE;
    app->update.downloaded = FALSE;
    app->update.verified = FALSE;
    app->update.progress = 0.0;
    g_free(app->update.error);
    app->update.error = NULL;
    GtkWidget *dialog = gtk_dialog_new();
    gtk_window_set_title(GTK_WINDOW(dialog), L(app, "CODEPULSE update", "به‌روزرسانی کدپالس"));
    gtk_window_set_transient_for(GTK_WINDOW(dialog), GTK_WINDOW(app->window));
    gtk_window_set_destroy_with_parent(GTK_WINDOW(dialog), TRUE);
    gtk_window_set_default_size(GTK_WINDOW(dialog), 430, 150);
    GtkWidget *area = gtk_dialog_get_content_area(GTK_DIALOG(dialog));
    gtk_container_set_border_width(GTK_CONTAINER(area), 16);
    GtkWidget *label = gtk_label_new(L(app, "Preparing download...", "در حال آماده‌سازی دانلود..."));
    gtk_label_set_xalign(GTK_LABEL(label), 0.0f);
    GtkWidget *bar = gtk_progress_bar_new();
    gtk_box_pack_start(GTK_BOX(area), label, FALSE, FALSE, 4);
    gtk_box_pack_start(GTK_BOX(area), bar, FALSE, FALSE, 8);
    app->progress_dialog = dialog;
    app->progress_bar = bar;
    app->progress_label = label;
    gtk_widget_show_all(dialog);
    g_thread_unref(g_thread_new("codepulse-update-download", update_download_thread, app));
}

static void copy_install_command(GtkButton *button, gpointer data)
{
    (void)button;
    const char *command = g_object_get_data(G_OBJECT(data), "install-command");
    if (command == NULL) return;
    GtkClipboard *clipboard = gtk_clipboard_get(GDK_SELECTION_CLIPBOARD);
    gtk_clipboard_set_text(clipboard, command, -1);
}

static void open_install_package(GtkButton *button, gpointer data)
{
    (void)button;
    const char *path = g_object_get_data(G_OBJECT(data), "install-path");
    if (path == NULL) return;
    char *uri = g_filename_to_uri(path, NULL, NULL);
    if (uri != NULL) {
        g_app_info_launch_default_for_uri(uri, NULL, NULL);
        g_free(uri);
    }
}

void show_install_dialog(App *app)
{
    if (!app->update.downloaded || !app->update.verified) return;
    char *dir = g_build_filename(g_get_user_data_dir(), "codepulse", "updates", NULL);
    char *filename = g_strdup_printf("CODEPULSE-linux-x64-%s.deb", app->update.latest);
    char *path = g_build_filename(dir, filename, NULL);
    g_free(filename);
    g_free(dir);
    if (!g_file_test(path, G_FILE_TEST_IS_REGULAR)) {
        g_free(path);
        return;
    }
    char *command = g_strdup_printf("sudo apt install \"%s\"", path);
    GtkWidget *dialog = gtk_dialog_new_with_buttons(L(app, "Install CODEPULSE update", "نصب به‌روزرسانی کدپالس"),
        GTK_WINDOW(app->window), GTK_DIALOG_MODAL | GTK_DIALOG_DESTROY_WITH_PARENT,
        L(app, "Close", "بستن"), GTK_RESPONSE_CLOSE, NULL);
    GtkWidget *copy = gtk_dialog_add_button(GTK_DIALOG(dialog), L(app, "Copy command", "کپی فرمان"), GTK_RESPONSE_APPLY);
    GtkWidget *open = gtk_dialog_add_button(GTK_DIALOG(dialog), L(app, "Open package", "باز کردن بسته"), GTK_RESPONSE_YES);
    g_object_set_data_full(G_OBJECT(dialog), "install-path", g_strdup(path), g_free);
    g_object_set_data_full(G_OBJECT(dialog), "install-command", g_strdup(command), g_free);
    g_signal_connect(copy, "clicked", G_CALLBACK(copy_install_command), dialog);
    g_signal_connect(open, "clicked", G_CALLBACK(open_install_package), dialog);
    gtk_window_set_default_size(GTK_WINDOW(dialog), 600, 280);
    GtkWidget *area = gtk_dialog_get_content_area(GTK_DIALOG(dialog));
    gtk_container_set_border_width(GTK_CONTAINER(area), 16);
    GtkWidget *title = gtk_label_new(L(app, "The update file passed the SHA-256 check.",
        "فایل به‌روزرسانی بررسی SHA-256 را گذراند."));
    gtk_label_set_xalign(GTK_LABEL(title), 0.0f);
    gtk_widget_set_name(title, "dialog-title");
    GtkWidget *note = gtk_label_new(L(app,
        "Installing a Debian package needs administrator permission. CODEPULSE never runs administrator commands by itself. Use your software centre, or run the command below in a terminal.",
        "نصب بستهٔ دبیان به اجازهٔ مدیر نیاز دارد. کدپالس هرگز خودش فرمان مدیر را اجرا نمی‌کند. از مرکز نرم‌افزار استفاده کن یا فرمان زیر را در پایانه اجرا کن."));
    gtk_label_set_xalign(GTK_LABEL(note), 0.0f);
    gtk_label_set_line_wrap(GTK_LABEL(note), TRUE);
    gtk_widget_set_name(note, "muted-label");
    GtkWidget *entry = gtk_entry_new();
    gtk_entry_set_text(GTK_ENTRY(entry), command);
    gtk_editable_set_editable(GTK_EDITABLE(entry), FALSE);
    GtkWidget *recovery = gtk_label_new(L(app,
        "If the install fails, your current version stays installed. Open the package again or run the command as an administrator.",
        "اگر نصب ناموفق بود، نسخهٔ فعلی نصب‌شده می‌ماند. بسته را دوباره باز کن یا فرمان را با دسترسی مدیر اجرا کن."));
    gtk_label_set_xalign(GTK_LABEL(recovery), 0.0f);
    gtk_label_set_line_wrap(GTK_LABEL(recovery), TRUE);
    gtk_widget_set_name(recovery, "muted-label");
    gtk_box_pack_start(GTK_BOX(area), title, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(area), note, FALSE, FALSE, 8);
    gtk_box_pack_start(GTK_BOX(area), entry, FALSE, FALSE, 8);
    gtk_box_pack_start(GTK_BOX(area), recovery, FALSE, FALSE, 8);
    gtk_widget_show_all(dialog);
    gtk_dialog_run(GTK_DIALOG(dialog));
    gtk_widget_destroy(dialog);
    g_free(command);
    g_free(path);
}
