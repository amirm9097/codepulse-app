#include "quiet_hours.h"
#include <stddef.h>

int quiet_hours_valid_time(const char *value)
{
    if (value == NULL || value[0] == '\0' || value[1] == '\0' || value[2] != ':'
        || value[3] == '\0' || value[4] == '\0' || value[5] != '\0') return 0;
    if (value[0] < '0' || value[0] > '9' || value[1] < '0' || value[1] > '9') return 0;
    if (value[3] < '0' || value[3] > '9' || value[4] < '0' || value[4] > '9') return 0;
    int hour = (value[0] - '0') * 10 + (value[1] - '0');
    int minute = (value[3] - '0') * 10 + (value[4] - '0');
    return hour >= 0 && hour <= 23 && minute >= 0 && minute <= 59;
}

int quiet_hours_minutes(const char *value, int fallback)
{
    if (!quiet_hours_valid_time(value)) return fallback;
    return (value[0] - '0') * 600 + (value[1] - '0') * 60
        + (value[3] - '0') * 10 + (value[4] - '0');
}

int quiet_hours_active(int enabled, const char *start, const char *end, int now_minutes)
{
    if (!enabled) return 0;
    if (!quiet_hours_valid_time(start) || !quiet_hours_valid_time(end)) return 0;
    int start_minutes = quiet_hours_minutes(start, 0);
    int end_minutes = quiet_hours_minutes(end, 0);
    if (start_minutes == end_minutes) return 0;
    if (start_minutes < end_minutes) return now_minutes >= start_minutes && now_minutes < end_minutes;
    return now_minutes >= start_minutes || now_minutes < end_minutes;
}
