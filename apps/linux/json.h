#ifndef CP_JSON_H
#define CP_JSON_H

#include <glib.h>

typedef enum { J_NULL, J_BOOL, J_NUM, J_STR, J_ARR, J_OBJ } JType;

typedef struct JVal JVal;
struct JVal {
    JType type;
    union {
        gboolean b;
        double n;
        char *s;
        struct { JVal **items; int len; } arr;
        struct { char **keys; JVal **vals; int len; } obj;
    } u;
};

JVal *j_parse(const char *text);
void j_free(JVal *v);
JVal *j_get(const JVal *obj, const char *key);
const char *j_string(const JVal *v);
const char *j_str(const JVal *obj, const char *key, const char *fallback);
gboolean j_bool(const JVal *obj, const char *key, gboolean fallback);
int j_int(const JVal *obj, const char *key, int fallback);
gint64 j_i64(const JVal *obj, const char *key, gint64 fallback);
double j_double(const JVal *obj, const char *key, double fallback);
int j_len(const JVal *v);
JVal *j_at(const JVal *v, int i);
const char *j_key_at(const JVal *v, int i);
JVal *j_val_at(const JVal *v, int i);
gboolean j_is_null(const JVal *obj, const char *key);
char *json_quote(const char *s);
char *j_to_json(const JVal *v);

#endif
