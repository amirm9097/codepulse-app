#include "app.h"
#include <string.h>
#include <stdlib.h>

static void on_eval_done(GObject *source, GAsyncResult *res, gpointer data)
{
    (void)data;
    GError *error = NULL;
    JSCValue *value = webkit_web_view_evaluate_javascript_finish(WEBKIT_WEB_VIEW(source), res, &error);
    if (value != NULL) g_object_unref(value);
    if (error != NULL) g_error_free(error);
}

void js_eval(App *app, const char *script)
{
    if (app->web == NULL || script == NULL) return;
    webkit_web_view_evaluate_javascript(WEBKIT_WEB_VIEW(app->web), script, -1, NULL, NULL, NULL, on_eval_done, NULL);
}

static char *pending_add(App *app, AsyncResultFn fn, gpointer data)
{
    char *id = g_strdup_printf("js%u", ++app->js_seq);
    JsPending *pending = g_new0(JsPending, 1);
    pending->id = g_strdup(id);
    pending->fn = fn;
    pending->data = data;
    g_hash_table_insert(app->js_pending, g_strdup(id), pending);
    return id;
}

void js_call_api(App *app, const char *method, const char *path, const char *body_json, AsyncResultFn fn, gpointer data)
{
    if (app->web == NULL) return;
    char *id = pending_add(app, fn, data);
    char *qid = json_quote(id);
    char *qm = json_quote(method);
    char *qp = json_quote(path);
    char *qb = json_quote(body_json != NULL ? body_json : "");
    char *script = g_strdup_printf("window.__cpApiCall && window.__cpApiCall(%s,%s,%s,%s);", qid, qm, qp, qb);
    js_eval(app, script);
    g_free(script); g_free(qid); g_free(qm); g_free(qp); g_free(qb); g_free(id);
}

void js_call_collect(App *app, AsyncResultFn fn, gpointer data)
{
    if (app->web == NULL) return;
    char *id = pending_add(app, fn, data);
    char *qid = json_quote(id);
    char *script = g_strdup_printf("window.__cpCollectCall && window.__cpCollectCall(%s);", qid);
    js_eval(app, script);
    g_free(script); g_free(qid); g_free(id);
}

void js_call_poll(App *app, gboolean need_contests, AsyncResultFn fn, gpointer data)
{
    if (app->web == NULL) return;
    char *id = pending_add(app, fn, data);
    char *qid = json_quote(id);
    char *script = g_strdup_printf("window.__cpPollCall && window.__cpPollCall(%s,%d);", qid, need_contests ? 1 : 0);
    js_eval(app, script);
    g_free(script); g_free(qid); g_free(id);
}

void respond_bridge(App *app, const char *id, gboolean ok, const char *data_json, const char *error)
{
    if (id == NULL || *id == '\0' || app->web == NULL) return;
    char *result;
    if (ok) result = g_strdup_printf("{\"ok\":true,\"data\":%s}", data_json != NULL ? data_json : "null");
    else result = g_strdup_printf("{\"ok\":false,\"error\":%s}", json_quote(error != NULL ? error : "Action failed."));
    char *qid = json_quote(id);
    char *qres = json_quote(result);
    char *script = g_strdup_printf("window.__codepulseNativeResolve && window.__codepulseNativeResolve(%s,%s);", qid, qres);
    js_eval(app, script);
    g_free(script); g_free(qid); g_free(qres); g_free(result);
}

static void append_string_array(GString *out, GPtrArray *items)
{
    g_string_append_c(out, '[');
    if (items != NULL) {
        for (guint i = 0; i < items->len; i++) {
            if (i > 0) g_string_append_c(out, ',');
            char *quoted = json_quote((const char *)items->pdata[i]);
            g_string_append(out, quoted);
            g_free(quoted);
        }
    }
    g_string_append_c(out, ']');
}

char *build_state_json(App *app)
{
    GString *out = g_string_new(NULL);
    g_string_append_printf(out, "{\"platform\":\"linux\",\"version\":\"%s\",\"settings\":{", CP_VERSION);
    g_string_append_printf(out, "\"notifications\":%s,", settings_bool(app, "notifications", TRUE) ? "true" : "false");
    g_string_append_printf(out, "\"contestReminders\":%s,", settings_bool(app, "contest_reminders", TRUE) ? "true" : "false");
    g_string_append_printf(out, "\"dailyReminders\":%s,", settings_bool(app, "daily_reminders", TRUE) ? "true" : "false");
    char *time = settings_string(app, "daily_reminder_time", "19:00");
    char *qtime = json_quote(time);
    g_string_append_printf(out, "\"dailyReminderTime\":%s,", qtime);
    g_free(qtime); g_free(time);
    g_string_append_printf(out, "\"quietHours\":%s,", settings_bool(app, "quiet_hours", FALSE) ? "true" : "false");
    char *quiet_start = settings_string(app, "quiet_start", "22:00");
    char *qquiet_start = json_quote(quiet_start);
    g_string_append_printf(out, "\"quietStart\":%s,", qquiet_start);
    g_free(qquiet_start); g_free(quiet_start);
    char *quiet_end = settings_string(app, "quiet_end", "07:00");
    char *qquiet_end = json_quote(quiet_end);
    g_string_append_printf(out, "\"quietEnd\":%s,", qquiet_end);
    g_free(qquiet_end); g_free(quiet_end);
    g_string_append_printf(out, "\"autoUpdateChecks\":%s,", settings_bool(app, "auto_update", TRUE) ? "true" : "false");
    g_string_append_printf(out, "\"offlineSync\":%s,", settings_bool(app, "offline_sync", TRUE) ? "true" : "false");
    g_string_append(out, "\"appLock\":false,\"closedReminders\":false,");
    g_string_append_printf(out, "\"startupOnLogin\":%s,", settings_bool(app, "startup_on_login", FALSE) ? "true" : "false");
    g_string_append(out, "\"startupMinimized\":false,");
    g_string_append_printf(out, "\"minimizeToTray\":%s,", settings_bool(app, "minimize_tray", FALSE) ? "true" : "false");
    g_string_append(out, ",\"widgetContent\":\"all\",\"widgetSize\":\"medium\"");
    g_string_append(out, "},\"status\":{");
    g_string_append_printf(out, "\"online\":%s,", app->online ? "true" : "false");
    char *last_sync = cache_last_sync(app);
    if (last_sync != NULL && *last_sync != '\0') {
        char *q = json_quote(last_sync);
        g_string_append_printf(out, "\"lastSyncAt\":%s,", q);
        g_free(q);
    } else {
        g_string_append(out, "\"lastSyncAt\":null,");
    }
    g_free(last_sync);
    g_string_append_printf(out, "\"pendingActions\":%d,", queue_count(app));
    g_string_append(out, "\"conflicts\":");
    append_string_array(out, app->conflicts);
    g_string_append_printf(out, ",\"trayAvailable\":%s,\"traySupported\":true,\"startupSupported\":true,\"appLockSupported\":false,\"closedRemindersSupported\":false,",
        app->tray_available ? "true" : "false");
    g_string_append_printf(out, "\"notificationPermission\":\"%s\",", app->dbus != NULL ? "granted" : "unsupported");
    if (app->update.checked) {
        g_string_append(out, "\"update\":{\"available\":");
        g_string_append(out, app->update.available ? "true" : "false");
        g_string_append(out, ",\"latest\":");
        if (app->update.available && app->update.latest != NULL) {
            char *q = json_quote(app->update.latest); g_string_append(out, q); g_free(q);
        } else g_string_append(out, "null");
        g_string_append_printf(out, ",\"mandatory\":%s,\"notes\":", app->update.mandatory ? "true" : "false");
        char *q = json_quote(app->update.notes != NULL ? app->update.notes : ""); g_string_append(out, q); g_free(q);
        g_string_append(out, ",\"releaseDate\":");
        q = json_quote(app->update.date != NULL ? app->update.date : ""); g_string_append(out, q); g_free(q);
        g_string_append_printf(out, ",\"downloading\":%s,\"progress\":%.1f,\"downloaded\":%s,\"verified\":%s,\"error\":",
            app->update.downloading ? "true" : "false", app->update.progress,
            app->update.downloaded ? "true" : "false", app->update.verified ? "true" : "false");
        if (app->update.error != NULL && *app->update.error != '\0') {
            q = json_quote(app->update.error); g_string_append(out, q); g_free(q);
        } else g_string_append(out, "null");
        g_string_append(out, "}");
    } else {
        g_string_append(out, "\"update\":null");
    }
    g_string_append(out, ",\"lastUpdateCheckAt\":");
    if (app->last_update_check != NULL && *app->last_update_check != '\0') {
        char *q = json_quote(app->last_update_check); g_string_append(out, q); g_free(q);
    } else g_string_append(out, "null");
    g_string_append(out, ",\"lastSyncError\":");
    if (app->last_sync_error != NULL && *app->last_sync_error != '\0') {
        char *q = json_quote(app->last_sync_error); g_string_append(out, q); g_free(q);
    } else g_string_append(out, "null");
    g_string_append(out, "}}");
    return g_string_free(out, FALSE);
}

static void handle_bridge(App *app, const char *id, const char *method, JVal *args)
{
    if (strcmp(method, "state") == 0) {
        char *state = build_state_json(app);
        respond_bridge(app, id, TRUE, state, NULL);
        g_free(state);
    } else if (strcmp(method, "setSetting") == 0) {
        const char *key = j_str(args, "key", "");
        JVal *value = j_get(args, "value");
        if (!setting_from_bridge(app, key, value)) {
            respond_bridge(app, id, FALSE, NULL, "Unknown setting or invalid value.");
            return;
        }
        if (app->tray_startup_item != NULL) {
            gtk_check_menu_item_set_active(GTK_CHECK_MENU_ITEM(app->tray_startup_item), settings_bool(app, "startup_on_login", FALSE));
        }
        char *state = build_state_json(app);
        respond_bridge(app, id, TRUE, state, NULL);
        g_free(state);
    } else if (strcmp(method, "checkUpdate") == 0) {
        update_check_start(app, TRUE, id);
    } else if (strcmp(method, "syncNow") == 0) {
        sync_start(app, id);
    } else if (strcmp(method, "installUpdate") == 0) {
        if (app->update.available) {
            if (app->update.downloaded && app->update.verified) show_install_dialog(app);
            else update_download_start(app);
        }
        char *state = build_state_json(app);
        respond_bridge(app, id, TRUE, state, NULL);
        g_free(state);
    } else if (strcmp(method, "clearCache") == 0) {
        cache_clear(app);
        g_ptr_array_set_size(app->conflicts, 0);
        g_free(app->last_sync_error);
        app->last_sync_error = g_strdup("");
        js_eval(app, "try{localStorage.removeItem('codepulse_api_cache_v1');}catch(e){}");
        char *state = build_state_json(app);
        respond_bridge(app, id, TRUE, state, NULL);
        g_free(state);
    } else if (strcmp(method, "requestNotificationPermission") == 0) {
        char *state = build_state_json(app);
        respond_bridge(app, id, TRUE, state, NULL);
        g_free(state);
    } else if (strcmp(method, "share") == 0) {
        GtkClipboard *clipboard = gtk_clipboard_get(GDK_SELECTION_CLIPBOARD);
        char *link = g_strconcat(app->site_root, "/", NULL);
        gtk_clipboard_set_text(clipboard, link, -1);
        g_free(link);
        show_notice_bar(app, "CODEPULSE", L(app, "Link copied to the clipboard.", "پیوند در کلیپ‌بورد کپی شد."), "");
        char *state = build_state_json(app);
        respond_bridge(app, id, TRUE, state, NULL);
        g_free(state);
    } else if (strcmp(method, "goOnline") == 0) {
        if (!app->network_available) {
            respond_bridge(app, id, FALSE, NULL, "No internet connection yet. The app will sync when it returns.");
            return;
        }
        app->offline_by_failure = FALSE;
        navigate_to(app, app->site_root);
        respond_bridge(app, id, TRUE, "{\"navigating\":true}", NULL);
    } else if (strcmp(method, "shareText") == 0) {
        const char *text = j_str(args, "text", "");
        if (*text == '\0') {
            respond_bridge(app, id, FALSE, NULL, "Nothing to share.");
            return;
        }
        GtkClipboard *clipboard = gtk_clipboard_get(GDK_SELECTION_CLIPBOARD);
        gtk_clipboard_set_text(clipboard, text, -1);
        show_notice_bar(app, "CODEPULSE", L(app, "Summary copied to the clipboard.", "خلاصه در کلیپ‌بورد کپی شد."), "");
        char *state = build_state_json(app);
        respond_bridge(app, id, TRUE, state, NULL);
        g_free(state);
    } else if (strcmp(method, "queueAction") == 0) {
        const char *type = j_str(args, "type", "");
        JVal *payload = j_get(args, "payload");
        gboolean known = strcmp(type, "problem_notes") == 0 || strcmp(type, "problem_bookmark") == 0
                || strcmp(type, "problem_status") == 0 || strcmp(type, "review_complete") == 0
                || strcmp(type, "goal_progress") == 0;
        if (!known || payload == NULL || payload->type != J_OBJ) {
            respond_bridge(app, id, FALSE, NULL, "Unknown offline action or invalid payload.");
            return;
        }
        char *payload_json = j_to_json(payload);
        queue_raw_upsert(app, type, j_str(args, "title", "Offline change"), payload_json);
        g_free(payload_json);
        char *data = g_strdup_printf("{\"queued\":true,\"pending\":%d}", queue_count(app));
        respond_bridge(app, id, TRUE, data, NULL);
        g_free(data);
    } else if (strcmp(method, "queueNote") == 0 || strcmp(method, "queueBookmark") == 0) {
        int problem_id = j_int(args, "problemId", 0);
        if (problem_id <= 0) {
            respond_bridge(app, id, FALSE, NULL, "Invalid problem.");
            return;
        }
        char *label = g_strdup_printf("Problem #%d", problem_id);
        if (strcmp(method, "queueNote") == 0) {
            queue_upsert(app, "problem_notes", problem_id, label, j_str(args, "notes", ""), FALSE, j_str(args, "baseUpdatedAt", ""));
        } else {
            queue_upsert(app, "problem_bookmark", problem_id, label, "", j_bool(args, "bookmarked", FALSE), j_str(args, "baseUpdatedAt", ""));
        }
        g_free(label);
        char *data = g_strdup_printf("{\"queued\":true,\"pending\":%d}", queue_count(app));
        respond_bridge(app, id, TRUE, data, NULL);
        g_free(data);
    } else if (strcmp(method, "shortcut") == 0) {
        handle_shortcut(app, j_str(args, "name", ""));
        if (id != NULL && *id != '\0') respond_bridge(app, id, TRUE, "{\"ok\":true}", NULL);
    } else {
        respond_bridge(app, id, FALSE, NULL, "Unknown application method.");
    }
}

void bridge_on_script_message(WebKitUserContentManager *manager, WebKitJavascriptResult *result, gpointer data)
{
    (void)manager;
    App *app = data;
    JSCValue *js = webkit_javascript_result_get_js_value(result);
    char *json = jsc_value_to_json(js, 0);
    if (json == NULL) return;
    JVal *msg = j_parse(json);
    g_free(json);
    if (msg == NULL || msg->type != J_OBJ) { j_free(msg); return; }
    char *id = g_strdup(j_str(msg, "id", ""));
    const char *method = j_str(msg, "method", "");
    JVal *args = j_get(msg, "args");
    if (strcmp(method, "apiResult") == 0) {
        const char *raw = j_str(args, "result", "");
        JsPending *pending = g_hash_table_lookup(app->js_pending, id);
        if (pending != NULL) {
            AsyncResultFn fn = pending->fn;
            gpointer user_data = pending->data;
            // Copy the text before removing the pending entry.
            char *copy = g_strdup(raw);
            g_hash_table_remove(app->js_pending, id);
            if (fn != NULL) fn(app, copy, user_data);
            g_free(copy);
        }
    } else {
        handle_bridge(app, id, method, args);
    }
    g_free(id);
    j_free(msg);
}

char *build_cache_script(App *app)
{
    char *last = cache_last_sync(app);
    if (last == NULL || *last == '\0') {
        g_free(last);
        return g_strdup("");
    }
    const char *keys[] = { "overview", "plan", "daily", "problems", "learning_paths", "learning_progress", "profile", "prefs", "weak_topics", "streak", "weekly_summary" };
    const char *paths[] = {
        "/overview/", "/plan/", "/daily/", "/problems/?is_bookmarked=true&page_size=100&ordering=-updated_at",
        "/learning/paths/", "/learning/progress/", "/auth/profile/", "/notifications/preferences/",
        "/analytics/weak-topics/", "/analytics/streak/", "/analytics/weekly-summary/"
    };
    GString *incoming = g_string_new("{");
    int count = 0;
    for (guint i = 0; i < G_N_ELEMENTS(keys); i++) {
        char *raw = cache_get(app, keys[i]);
        if (raw == NULL || *raw == '\0') {
            g_free(raw);
            continue;
        }
        char *qpath = json_quote(paths[i]);
        char *qstamp = json_quote(last);
        if (count > 0) g_string_append_c(incoming, ',');
        g_string_append_printf(incoming, "%s:{\"data\":%s,\"savedAt\":%s}", qpath, raw, qstamp);
        g_free(qpath);
        g_free(qstamp);
        g_free(raw);
        count++;
    }
    g_string_append_c(incoming, '}');
    if (count == 0) {
        g_free(last);
        g_string_free(incoming, TRUE);
        return g_strdup("");
    }
    char *qstamp = json_quote(last);
    char *script = g_strdup_printf(
        "(function(){try{var incoming=%s;var cache={};try{cache=JSON.parse(localStorage.getItem('codepulse_api_cache_v1')||'{}')||{};}catch(e){}for(var k in incoming){if(Object.prototype.hasOwnProperty.call(incoming,k))cache[k]=incoming[k];}localStorage.setItem('codepulse_api_cache_v1',JSON.stringify(cache));if(navigator.onLine===false){window.dispatchEvent(new CustomEvent('codepulse:offline-change',{detail:{offline:true,lastSyncAt:%s}}));}}catch(e){}})();",
        incoming->str, qstamp);
    g_free(qstamp);
    g_free(last);
    g_string_free(incoming, TRUE);
    return script;
}

char *build_user_script(App *app)
{
    char *api = json_quote(app->api_base);
    char *ver = json_quote(CP_VERSION);
    GString *s = g_string_new("(function(){\n");
    g_string_append(s, "if (window.CodePulseNative) return;\n");
    g_string_append(s, "var seq=0, pending={};\n");
    g_string_append(s, "window.__codepulseNativeResolve = function(id, payload){ var res; try { res = typeof payload === 'string' ? JSON.parse(payload) : payload; } catch(e) { res = {ok:false,error:'Invalid native response'}; } var done = pending[id]; if (done) { delete pending[id]; done(res); } };\n");
    g_string_append_printf(s, "window.CodePulseNative = { platform:'linux', version:%s, invoke:function(method, args){ return new Promise(function(resolve){ var id='cp'+(++seq); pending[id]=resolve; window.webkit.messageHandlers.cpNative.postMessage({id:id, method:method, args:args||{}}); }); } };\n", ver);
    g_string_append_printf(s, "var API = %s;\n", api);
    g_string_append(s,
        "function readTokens(){ try { return JSON.parse(localStorage.getItem('codepulse_tokens') || 'null'); } catch(e) { return null; } }\n"
        "async function doFetch(method, path, bodyText, token){\n"
        "  var headers = {'Cache-Control':'no-store'};\n"
        "  if (token) headers['Authorization'] = 'Bearer ' + token;\n"
        "  if (bodyText) headers['Content-Type'] = 'application/json';\n"
        "  var res = await fetch(API + path, {method:method, headers:headers, body:bodyText ? bodyText : undefined, cache:'no-store'});\n"
        "  var text = await res.text();\n"
        "  return {status:res.status, body:text};\n"
        "}\n"
        "window.__cpApi = async function(method, path, bodyText){\n"
        "  try {\n"
        "    var t = readTokens();\n"
        "    if (!t || !t.access) return JSON.stringify({status:401, body:'', noSession:true});\n"
        "    var out = await doFetch(method, path, bodyText, t.access);\n"
        "    if (out.status === 401 && t.refresh) {\n"
        "      try {\n"
        "        var rr = await fetch(API + '/token/refresh/', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({refresh:t.refresh})});\n"
        "        var data = await rr.json();\n"
        "        if (rr.ok && data.access) { t.access = data.access; if (data.refresh) t.refresh = data.refresh; localStorage.setItem('codepulse_tokens', JSON.stringify(t)); out = await doFetch(method, path, bodyText, t.access); }\n"
        "        else { localStorage.removeItem('codepulse_tokens'); out.noSession = true; }\n"
        "      } catch(e) {}\n"
        "    }\n"
        "    return JSON.stringify(out);\n"
        "  } catch(e) { return JSON.stringify({status:0, error:String(e && e.message || e)}); }\n"
        "};\n"
        "window.__cpApiResult = function(id, text){ window.webkit.messageHandlers.cpNative.postMessage({id:id, method:'apiResult', args:{result:text}}); };\n"
        "window.__cpApiCall = function(id, method, path, body){ window.__cpApi(method, path, body || '').then(function(r){ window.__cpApiResult(id, r); }).catch(function(e){ window.__cpApiResult(id, JSON.stringify({status:0, error:String(e && e.message || e)})); }); };\n"
        "window.__cpCollect = async function(){\n"
        "  var defs = [['overview','/overview/'],['plan','/plan/'],['daily','/daily/'],['problems','/problems/?is_bookmarked=true&page_size=100&ordering=-updated_at'],['learning_paths','/learning/paths/'],['learning_progress','/learning/progress/'],['profile','/auth/profile/'],['prefs','/notifications/preferences/'],['weak_topics','/analytics/weak-topics/'],['streak','/analytics/streak/'],['weekly_summary','/analytics/weekly-summary/']];\n"
        "  var out = {status:200, data:{}};\n"
        "  for (var i = 0; i < defs.length; i++) {\n"
        "    var raw = JSON.parse(await window.__cpApi('GET', defs[i][1], ''));\n"
        "    if (raw.noSession) out.noSession = true;\n"
        "    if (raw.status !== 200) { out.status = raw.status; out.error = raw.error || ('HTTP ' + raw.status); return JSON.stringify(out); }\n"
        "    out.data[defs[i][0]] = raw.body;\n"
        "  }\n"
        "  return JSON.stringify(out);\n"
        "};\n"
        "window.__cpCollectCall = function(id){ window.__cpCollect().then(function(r){ window.__cpApiResult(id, r); }).catch(function(e){ window.__cpApiResult(id, JSON.stringify({status:0, error:String(e && e.message || e)})); }); };\n"
        "window.__cpPollData = async function(needContests){\n"
        "  var prefs = JSON.parse(await window.__cpApi('GET', '/notifications/preferences/', ''));\n"
        "  if (prefs.status !== 200) return JSON.stringify({ok:false, status:prefs.status, noSession:!!prefs.noSession, error:prefs.error || ''});\n"
        "  var list = JSON.parse(await window.__cpApi('GET', '/notifications/?page_size=20&ordering=-created_at', ''));\n"
        "  if (list.status !== 200) return JSON.stringify({ok:false, status:list.status, noSession:!!list.noSession, error:list.error || ''});\n"
        "  var contestsBody = '[]';\n"
        "  if (needContests) {\n"
        "    var merged = [];\n"
        "    var saved = JSON.parse(await window.__cpApi('GET', '/contests/upcoming/', ''));\n"
        "    if (saved.status === 200) { var a = JSON.parse(saved.body) || []; for (var i = 0; i < a.length; i++) { a[i].__cpSource = 'saved'; merged.push(a[i]); } }\n"
        "    var shared = JSON.parse(await window.__cpApi('GET', '/contests/platform-upcoming/', ''));\n"
        "    if (shared.status === 200) { var b = JSON.parse(shared.body) || []; for (var j = 0; j < b.length; j++) { b[j].__cpSource = 'platform'; merged.push(b[j]); } }\n"
        "    contestsBody = JSON.stringify(merged);\n"
        "  }\n"
        "  return JSON.stringify({ok:true, prefs:prefs.body, notifications:list.body, contests: contestsBody});\n"
        "};\n"
        "window.__cpPollCall = function(id, needContests){ window.__cpPollData(!!needContests).then(function(r){ window.__cpApiResult(id, r); }).catch(function(e){ window.__cpApiResult(id, JSON.stringify({ok:false, status:0, error:String(e && e.message || e)})); }); };\n"
        "document.addEventListener('keydown', function(event){\n"
        "  var key = event.key; var ctrl = event.ctrlKey || event.metaKey; var name = null;\n"
        "  if (key === 'F5' || (ctrl && !event.shiftKey && key.toLowerCase() === 'r')) name = 'reload';\n"
        "  else if (key === 'F11') name = 'fullscreen';\n"
        "  else if (ctrl && (key === '+' || key === '=')) name = 'zoom-in';\n"
        "  else if (ctrl && key === '-') name = 'zoom-out';\n"
        "  else if (ctrl && key === '0') name = 'zoom-reset';\n"
        "  else if (event.altKey && key === 'ArrowLeft') name = 'back';\n"
        "  else if (event.altKey && key === 'ArrowRight') name = 'forward';\n"
        "  else if (ctrl && event.shiftKey && key.toLowerCase() === 'c') name = 'copy-link';\n"
        "  if (name) { event.preventDefault(); window.webkit.messageHandlers.cpNative.postMessage({id:'', method:'shortcut', args:{name:name}}); }\n"
        "}, true);\n"
        "})();\n");
    g_free(api);
    g_free(ver);
    char *base = g_string_free(s, FALSE);
    char *cache_script = build_cache_script(app);
    if (cache_script == NULL || *cache_script == '\0') {
        g_free(cache_script);
        return base;
    }
    char *combined = g_strconcat(base, "\n", cache_script, NULL);
    g_free(base);
    g_free(cache_script);
    return combined;
}
