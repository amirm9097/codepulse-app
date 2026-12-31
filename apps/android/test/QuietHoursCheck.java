package app.codepulse.mobile;

/** Reusable JVM check for the Android local quiet-hours logic. */
public final class QuietHoursCheck {
    private static int checks = 0;

    private static void check(boolean actual, boolean expected, String label) {
        checks++;
        if (actual != expected) {
            throw new AssertionError(label + ": expected " + expected + ", got " + actual);
        }
    }

    public static void main(String[] args) {
        check(QuietHours.validTime("00:00"), true, "valid midnight");
        check(QuietHours.validTime("23:59"), true, "valid end of day");
        check(QuietHours.validTime("24:00"), false, "invalid hour");
        check(QuietHours.validTime("22:60"), false, "invalid minute");
        check(QuietHours.validTime("9:00"), false, "short hour");
        check(QuietHours.validTime(null), false, "null time");

        check(QuietHours.minutes("22:30", 0) == 22 * 60 + 30, true, "parse minutes");
        check(QuietHours.minutes("bad", 77) == 77, true, "fallback minutes");

        // Disabled never quiet.
        check(QuietHours.active(false, "22:00", "07:00", 23 * 60), false, "disabled");

        // Same start and end is not a range.
        check(QuietHours.active(true, "22:00", "22:00", 22 * 60), false, "equal range");

        // Daytime range.
        check(QuietHours.active(true, "09:00", "17:00", 8 * 60 + 59), false, "before daytime range");
        check(QuietHours.active(true, "09:00", "17:00", 9 * 60), true, "start of daytime range");
        check(QuietHours.active(true, "09:00", "17:00", 16 * 60 + 59), true, "inside daytime range");
        check(QuietHours.active(true, "09:00", "17:00", 17 * 60), false, "end of daytime range is excluded");

        // Overnight range.
        check(QuietHours.active(true, "22:00", "07:00", 21 * 60 + 59), false, "before overnight range");
        check(QuietHours.active(true, "22:00", "07:00", 22 * 60), true, "start of overnight range");
        check(QuietHours.active(true, "22:00", "07:00", 23 * 60 + 59), true, "late night");
        check(QuietHours.active(true, "22:00", "07:00", 0), true, "midnight");
        check(QuietHours.active(true, "22:00", "07:00", 6 * 60 + 59), true, "just before overnight end");
        check(QuietHours.active(true, "22:00", "07:00", 7 * 60), false, "overnight end is excluded");

        // Half-hour boundaries.
        check(QuietHours.active(true, "21:30", "06:45", 21 * 60 + 29), false, "before half-hour start");
        check(QuietHours.active(true, "21:30", "06:45", 21 * 60 + 30), true, "at half-hour start");
        check(QuietHours.active(true, "21:30", "06:45", 6 * 60 + 44), true, "inside half-hour range");
        check(QuietHours.active(true, "21:30", "06:45", 6 * 60 + 45), false, "at half-hour end");

        // Invalid stored values do not make quiet hours active.
        check(QuietHours.active(true, "bad", "07:00", 23 * 60), false, "invalid start");
        check(QuietHours.active(true, "22:00", "99:99", 23 * 60), false, "invalid end");

        System.out.println("Android quiet-hours checks passed: " + checks);
    }
}
