#include "quiet_hours.h"
#include <stdio.h>
#include <stdlib.h>

static int checks = 0;

static void check(int actual, int expected, const char *label)
{
    checks++;
    if (actual != expected) {
        fprintf(stderr, "FAIL %s: expected %d, got %d\n", label, expected, actual);
        exit(1);
    }
}

int main(void)
{
    check(quiet_hours_valid_time("00:00"), 1, "valid midnight");
    check(quiet_hours_valid_time("23:59"), 1, "valid end of day");
    check(quiet_hours_valid_time("24:00"), 0, "invalid hour");
    check(quiet_hours_valid_time("22:60"), 0, "invalid minute");
    check(quiet_hours_valid_time("9:00"), 0, "short hour");
    check(quiet_hours_valid_time(NULL), 0, "null time");

    check(quiet_hours_minutes("22:30", 0) == 22 * 60 + 30, 1, "parse minutes");
    check(quiet_hours_minutes("bad", 77) == 77, 1, "fallback minutes");

    check(quiet_hours_active(0, "22:00", "07:00", 23 * 60), 0, "disabled");
    check(quiet_hours_active(1, "22:00", "22:00", 22 * 60), 0, "equal range");

    check(quiet_hours_active(1, "09:00", "17:00", 8 * 60 + 59), 0, "before daytime range");
    check(quiet_hours_active(1, "09:00", "17:00", 9 * 60), 1, "start of daytime range");
    check(quiet_hours_active(1, "09:00", "17:00", 16 * 60 + 59), 1, "inside daytime range");
    check(quiet_hours_active(1, "09:00", "17:00", 17 * 60), 0, "end of daytime range is excluded");

    check(quiet_hours_active(1, "22:00", "07:00", 21 * 60 + 59), 0, "before overnight range");
    check(quiet_hours_active(1, "22:00", "07:00", 22 * 60), 1, "start of overnight range");
    check(quiet_hours_active(1, "22:00", "07:00", 23 * 60 + 59), 1, "late night");
    check(quiet_hours_active(1, "22:00", "07:00", 0), 1, "midnight");
    check(quiet_hours_active(1, "22:00", "07:00", 6 * 60 + 59), 1, "just before overnight end");
    check(quiet_hours_active(1, "22:00", "07:00", 7 * 60), 0, "overnight end is excluded");

    check(quiet_hours_active(1, "21:30", "06:45", 21 * 60 + 29), 0, "before half-hour start");
    check(quiet_hours_active(1, "21:30", "06:45", 21 * 60 + 30), 1, "at half-hour start");
    check(quiet_hours_active(1, "21:30", "06:45", 6 * 60 + 44), 1, "inside half-hour range");
    check(quiet_hours_active(1, "21:30", "06:45", 6 * 60 + 45), 0, "at half-hour end");

    check(quiet_hours_active(1, "bad", "07:00", 23 * 60), 0, "invalid start");
    check(quiet_hours_active(1, "22:00", "99:99", 23 * 60), 0, "invalid end");

    printf("Linux quiet-hours checks passed: %d\n", checks);
    return 0;
}
