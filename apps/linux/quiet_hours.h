#ifndef CODEPULSE_QUIET_HOURS_H
#define CODEPULSE_QUIET_HOURS_H

/* Pure quiet-hours window logic shared by Linux sync and the standalone check. */
int quiet_hours_valid_time(const char *value);
int quiet_hours_minutes(const char *value, int fallback);
int quiet_hours_active(int enabled, const char *start, const char *end, int now_minutes);

#endif
