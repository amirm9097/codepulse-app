package app.codepulse.mobile;

/** Pure quiet-hours window logic. No Android APIs, so a JVM check can run it. */
public final class QuietHours {
    private QuietHours() {}

    public static boolean validTime(String value) {
        if (value == null || value.length() != 5 || value.charAt(2) != ':') return false;
        char h1 = value.charAt(0);
        char h2 = value.charAt(1);
        char m1 = value.charAt(3);
        char m2 = value.charAt(4);
        if (h1 < '0' || h1 > '9' || h2 < '0' || h2 > '9') return false;
        if (m1 < '0' || m1 > '9' || m2 < '0' || m2 > '9') return false;
        int hour = (h1 - '0') * 10 + (h2 - '0');
        int minute = (m1 - '0') * 10 + (m2 - '0');
        return hour >= 0 && hour <= 23 && minute >= 0 && minute <= 59;
    }

    public static int minutes(String value, int fallback) {
        if (!validTime(value)) return fallback;
        return (value.charAt(0) - '0') * 600 + (value.charAt(1) - '0') * 60
                + (value.charAt(3) - '0') * 10 + (value.charAt(4) - '0');
    }

    /** Returns true when enabled and nowMinutes is inside [start, end), including overnight ranges. */
    public static boolean active(boolean enabled, String start, String end, int nowMinutes) {
        if (!enabled) return false;
        if (!validTime(start) || !validTime(end)) return false;
        int startMin = minutes(start, 0);
        int endMin = minutes(end, 0);
        if (startMin == endMin) return false;
        if (startMin < endMin) return nowMinutes >= startMin && nowMinutes < endMin;
        return nowMinutes >= startMin || nowMinutes < endMin;
    }
}
