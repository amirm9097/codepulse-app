export function localeFor(language: "en" | "fa"): string {
  return language === "fa" ? "fa-IR" : "en-US";
}

export function formatNumber(value: number | null | undefined, language: "en" | "fa"): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat(localeFor(language)).format(value);
}

export function formatDate(
  value: string | Date | null | undefined,
  language: "en" | "fa",
  options: Intl.DateTimeFormatOptions = { year: "numeric", month: "short", day: "numeric" },
): string {
  if (!value) return "—";
  // Calendar-only values must show the same day in every timezone.
  const isDateOnly = typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value);
  const date = typeof value === "string" ? new Date(isDateOnly ? `${value}T00:00:00Z` : value) : value;
  if (Number.isNaN(date.getTime())) return "—";
  const resolvedOptions = isDateOnly && !options.timeZone ? { ...options, timeZone: "UTC" } : options;
  return new Intl.DateTimeFormat(localeFor(language), resolvedOptions).format(date);
}

export function formatTime(value: string | Date | null | undefined, language: "en" | "fa"): string {
  return formatDate(value, language, { hour: "2-digit", minute: "2-digit" });
}

export function formatDateTime(
  value: string | Date | null | undefined,
  language: "en" | "fa",
): string {
  return formatDate(value, language, {
    year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
  });
}

export function formatRelative(value: string | Date | null | undefined, language: "en" | "fa"): string {
  if (!value) return "—";
  const date = typeof value === "string" ? new Date(value) : value;
  if (Number.isNaN(date.getTime())) return "—";
  const diffMs = date.getTime() - Date.now();
  const abs = Math.abs(diffMs);
  const formatter = new Intl.RelativeTimeFormat(localeFor(language), { numeric: "auto" });
  const units: [Intl.RelativeTimeFormatUnit, number][] = [
    ["year", 365 * 24 * 3600_000],
    ["month", 30 * 24 * 3600_000],
    ["week", 7 * 24 * 3600_000],
    ["day", 24 * 3600_000],
    ["hour", 3600_000],
    ["minute", 60_000],
  ];
  for (const [unit, size] of units) {
    if (abs >= size) return formatter.format(Math.round(diffMs / size), unit);
  }
  return formatter.format(Math.round(diffMs / 1000), "second");
}

export function formatCountdown(value: string, language: "en" | "fa"): string {
  const diff = new Date(value).getTime() - Date.now();
  if (diff <= 0) return language === "fa" ? "شروع شده" : "Started";
  const days = Math.floor(diff / 86_400_000);
  const hours = Math.floor((diff % 86_400_000) / 3_600_000);
  const minutes = Math.floor((diff % 3_600_000) / 60_000);
  if (language === "fa") {
    if (days > 0) return `${formatNumber(days, language)} روز و ${formatNumber(hours, language)} ساعت`;
    if (hours > 0) return `${formatNumber(hours, language)} ساعت و ${formatNumber(minutes, language)} دقیقه`;
    return `${formatNumber(minutes, language)} دقیقه`;
  }
  if (days > 0) return `${days}d ${hours}h`;
  if (hours > 0) return `${hours}h ${minutes}m`;
  return `${minutes}m`;
}

export function formatClock(milliseconds: number, language: "en" | "fa"): string {
  const total = Math.max(0, Math.floor(milliseconds / 1000));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  const parts = hours > 0 ? [hours, minutes, seconds] : [minutes, seconds];
  const formatter = new Intl.NumberFormat(localeFor(language), {
    minimumIntegerDigits: 2,
    useGrouping: false,
  });
  return parts.map((part) => formatter.format(part)).join(":");
}

export function formatDuration(minutes: number | null | undefined, language: "en" | "fa"): string {
  if (minutes === null || minutes === undefined) return "—";
  if (minutes < 60) return language === "fa" ? `${formatNumber(minutes, language)} دقیقه` : `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (language === "fa") return rest ? `${formatNumber(hours, language)} ساعت و ${formatNumber(rest, language)} دقیقه` : `${formatNumber(hours, language)} ساعت`;
  return rest ? `${hours}h ${rest}m` : `${hours}h`;
}
