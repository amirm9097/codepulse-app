#include "json.h"
#include <string.h>
#include <stdlib.h>
#include <stdio.h>

typedef struct {
    const char *p;
    int depth;
} Parser;

static void skip_ws(Parser *ps)
{
    while (*ps->p == ' ' || *ps->p == '\t' || *ps->p == '\n' || *ps->p == '\r') ps->p++;
}

static JVal *parse_value(Parser *ps);

static void append_utf8(GString *out, guint code)
{
    if (code <= 0x7F) g_string_append_c(out, (gchar)code);
    else if (code <= 0x7FF) {
        g_string_append_c(out, (gchar)(0xC0 | (code >> 6)));
        g_string_append_c(out, (gchar)(0x80 | (code & 0x3F)));
    } else {
        g_string_append_c(out, (gchar)(0xE0 | (code >> 12)));
        g_string_append_c(out, (gchar)(0x80 | ((code >> 6) & 0x3F)));
        g_string_append_c(out, (gchar)(0x80 | (code & 0x3F)));
    }
}

static char *parse_string_raw(Parser *ps)
{
    if (*ps->p != '"') return NULL;
    ps->p++;
    GString *out = g_string_new(NULL);
    while (*ps->p && *ps->p != '"') {
        unsigned char c = (unsigned char)*ps->p++;
        if (c == '\\') {
            char esc = *ps->p++;
            switch (esc) {
            case '"': g_string_append_c(out, '"'); break;
            case '\\': g_string_append_c(out, '\\'); break;
            case '/': g_string_append_c(out, '/'); break;
            case 'b': g_string_append_c(out, '\b'); break;
            case 'f': g_string_append_c(out, '\f'); break;
            case 'n': g_string_append_c(out, '\n'); break;
            case 'r': g_string_append_c(out, '\r'); break;
            case 't': g_string_append_c(out, '\t'); break;
            case 'u': {
                guint code = 0;
                for (int i = 0; i < 4; i++) {
                    char h = *ps->p++;
                    code <<= 4;
                    if (h >= '0' && h <= '9') code |= (guint)(h - '0');
                    else if (h >= 'a' && h <= 'f') code |= (guint)(h - 'a' + 10);
                    else if (h >= 'A' && h <= 'F') code |= (guint)(h - 'A' + 10);
                    else { g_string_free(out, TRUE); return NULL; }
                }
                append_utf8(out, code);
                break;
            }
            default: g_string_free(out, TRUE); return NULL;
            }
        } else {
            g_string_append_c(out, (gchar)c);
        }
    }
    if (*ps->p != '"') { g_string_free(out, TRUE); return NULL; }
    ps->p++;
    return g_string_free(out, FALSE);
}

static JVal *new_val(JType type)
{
    JVal *v = g_new0(JVal, 1);
    v->type = type;
    return v;
}

static JVal *parse_value(Parser *ps)
{
    skip_ws(ps);
    if (++ps->depth > 80) return NULL;
    char c = *ps->p;
    JVal *result = NULL;
    if (c == '{') {
        ps->p++;
        result = new_val(J_OBJ);
        skip_ws(ps);
        if (*ps->p == '}') { ps->p++; ps->depth--; return result; }
        while (TRUE) {
            skip_ws(ps);
            char *key = parse_string_raw(ps);
            if (key == NULL) { j_free(result); return NULL; }
            skip_ws(ps);
            if (*ps->p != ':') { g_free(key); j_free(result); return NULL; }
            ps->p++;
            JVal *value = parse_value(ps);
            if (value == NULL) { g_free(key); j_free(result); return NULL; }
            result->u.obj.keys = g_renew(char *, result->u.obj.keys, result->u.obj.len + 1);
            result->u.obj.vals = g_renew(JVal *, result->u.obj.vals, result->u.obj.len + 1);
            result->u.obj.keys[result->u.obj.len] = key;
            result->u.obj.vals[result->u.obj.len] = value;
            result->u.obj.len++;
            skip_ws(ps);
            if (*ps->p == ',') { ps->p++; continue; }
            if (*ps->p == '}') { ps->p++; break; }
            j_free(result);
            return NULL;
        }
    } else if (c == '[') {
        ps->p++;
        result = new_val(J_ARR);
        skip_ws(ps);
        if (*ps->p == ']') { ps->p++; ps->depth--; return result; }
        while (TRUE) {
            JVal *item = parse_value(ps);
            if (item == NULL) { j_free(result); return NULL; }
            result->u.arr.items = g_renew(JVal *, result->u.arr.items, result->u.arr.len + 1);
            result->u.arr.items[result->u.arr.len] = item;
            result->u.arr.len++;
            skip_ws(ps);
            if (*ps->p == ',') { ps->p++; continue; }
            if (*ps->p == ']') { ps->p++; break; }
            j_free(result);
            return NULL;
        }
    } else if (c == '"') {
        char *text = parse_string_raw(ps);
        if (text == NULL) return NULL;
        result = new_val(J_STR);
        result->u.s = text;
    } else if (g_str_has_prefix(ps->p, "true")) {
        ps->p += 4;
        result = new_val(J_BOOL);
        result->u.b = TRUE;
    } else if (g_str_has_prefix(ps->p, "false")) {
        ps->p += 5;
        result = new_val(J_BOOL);
        result->u.b = FALSE;
    } else if (g_str_has_prefix(ps->p, "null")) {
        ps->p += 4;
        result = new_val(J_NULL);
    } else if (c == '-' || (c >= '0' && c <= '9')) {
        char *end = NULL;
        double number = g_ascii_strtod(ps->p, &end);
        if (end == ps->p) return NULL;
        ps->p = end;
        result = new_val(J_NUM);
        result->u.n = number;
    }
    ps->depth--;
    return result;
}

JVal *j_parse(const char *text)
{
    if (text == NULL) return NULL;
    Parser ps = { text, 0 };
    JVal *v = parse_value(&ps);
    if (v == NULL) return NULL;
    skip_ws(&ps);
    if (*ps.p != '\0') { j_free(v); return NULL; }
    return v;
}

void j_free(JVal *v)
{
    if (v == NULL) return;
    if (v->type == J_STR) g_free(v->u.s);
    else if (v->type == J_ARR) {
        for (int i = 0; i < v->u.arr.len; i++) j_free(v->u.arr.items[i]);
        g_free(v->u.arr.items);
    } else if (v->type == J_OBJ) {
        for (int i = 0; i < v->u.obj.len; i++) {
            g_free(v->u.obj.keys[i]);
            j_free(v->u.obj.vals[i]);
        }
        g_free(v->u.obj.keys);
        g_free(v->u.obj.vals);
    }
    g_free(v);
}

JVal *j_get(const JVal *obj, const char *key)
{
    if (obj == NULL || obj->type != J_OBJ || key == NULL) return NULL;
    for (int i = 0; i < obj->u.obj.len; i++) {
        if (strcmp(obj->u.obj.keys[i], key) == 0) return obj->u.obj.vals[i];
    }
    return NULL;
}

const char *j_string(const JVal *v)
{
    if (v == NULL || v->type != J_STR) return NULL;
    return v->u.s;
}

const char *j_str(const JVal *obj, const char *key, const char *fallback)
{
    JVal *v = j_get(obj, key);
    if (v == NULL || v->type != J_STR) return fallback;
    return v->u.s;
}

gboolean j_bool(const JVal *obj, const char *key, gboolean fallback)
{
    JVal *v = j_get(obj, key);
    if (v == NULL || v->type != J_BOOL) return fallback;
    return v->u.b;
}

int j_int(const JVal *obj, const char *key, int fallback)
{
    JVal *v = j_get(obj, key);
    if (v == NULL || v->type != J_NUM) return fallback;
    return (int)v->u.n;
}

gint64 j_i64(const JVal *obj, const char *key, gint64 fallback)
{
    JVal *v = j_get(obj, key);
    if (v == NULL || v->type != J_NUM) return fallback;
    return (gint64)v->u.n;
}

double j_double(const JVal *obj, const char *key, double fallback)
{
    JVal *v = j_get(obj, key);
    if (v == NULL || v->type != J_NUM) return fallback;
    return v->u.n;
}

int j_len(const JVal *v)
{
    if (v == NULL) return 0;
    if (v->type == J_ARR) return v->u.arr.len;
    if (v->type == J_OBJ) return v->u.obj.len;
    return 0;
}

JVal *j_at(const JVal *v, int i)
{
    if (v == NULL || v->type != J_ARR || i < 0 || i >= v->u.arr.len) return NULL;
    return v->u.arr.items[i];
}

const char *j_key_at(const JVal *v, int i)
{
    if (v == NULL || v->type != J_OBJ || i < 0 || i >= v->u.obj.len) return NULL;
    return v->u.obj.keys[i];
}

JVal *j_val_at(const JVal *v, int i)
{
    if (v == NULL || v->type != J_OBJ || i < 0 || i >= v->u.obj.len) return NULL;
    return v->u.obj.vals[i];
}

gboolean j_is_null(const JVal *obj, const char *key)
{
    JVal *v = j_get(obj, key);
    return v == NULL || v->type == J_NULL;
}

static void json_append_value(GString *out, const JVal *v)
{
    if (v == NULL || v->type == J_NULL) { g_string_append(out, "null"); return; }
    switch (v->type) {
    case J_BOOL: g_string_append(out, v->u.b ? "true" : "false"); break;
    case J_NUM: {
        char buf[G_ASCII_DTOSTR_BUF_SIZE];
        g_ascii_dtostr(buf, sizeof(buf), v->u.n);
        g_string_append(out, buf);
        break;
    }
    case J_STR: {
        char *quoted = json_quote(v->u.s);
        g_string_append(out, quoted);
        g_free(quoted);
        break;
    }
    case J_ARR:
        g_string_append_c(out, '[');
        for (int i = 0; i < v->u.arr.len; i++) {
            if (i > 0) g_string_append_c(out, ',');
            json_append_value(out, v->u.arr.items[i]);
        }
        g_string_append_c(out, ']');
        break;
    case J_OBJ:
        g_string_append_c(out, '{');
        for (int i = 0; i < v->u.obj.len; i++) {
            if (i > 0) g_string_append_c(out, ',');
            char *key = json_quote(v->u.obj.keys[i]);
            g_string_append(out, key);
            g_free(key);
            g_string_append_c(out, ':');
            json_append_value(out, v->u.obj.vals[i]);
        }
        g_string_append_c(out, '}');
        break;
    default: g_string_append(out, "null"); break;
    }
}

char *j_to_json(const JVal *v)
{
    GString *out = g_string_new(NULL);
    json_append_value(out, v);
    return g_string_free(out, FALSE);
}

char *json_quote(const char *s)
{
    GString *out = g_string_new("\"");
    if (s != NULL) {
        for (const unsigned char *p = (const unsigned char *)s; *p; p++) {
            switch (*p) {
            case '"': g_string_append(out, "\\\""); break;
            case '\\': g_string_append(out, "\\\\"); break;
            case '\n': g_string_append(out, "\\n"); break;
            case '\r': g_string_append(out, "\\r"); break;
            case '\t': g_string_append(out, "\\t"); break;
            default:
                if (*p < 0x20) g_string_append_printf(out, "\\u%04x", *p);
                else g_string_append_c(out, (gchar)*p);
            }
        }
    }
    g_string_append_c(out, '"');
    return g_string_free(out, FALSE);
}
