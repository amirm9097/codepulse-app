export function cn(...values: (string | false | null | undefined)[]): string {
  return values.filter(Boolean).join(" ");
}

export function clampPercent(value: number): number {
  return Math.max(0, Math.min(100, value));
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export function platformLabel(platform: string): string {
  const labels: Record<string, string> = {
    codeforces: "Codeforces",
    codechef: "CodeChef",
    atcoder: "AtCoder",
    leetcode: "LeetCode",
    quera: "Quera",
    custom: "Custom",
  };
  return labels[platform] ?? platform;
}

export function platformColor(platform: string): string {
  const colors: Record<string, string> = {
    codeforces: "#4d94ff",
    codechef: "#c98a5b",
    atcoder: "#9aa3ad",
    leetcode: "#e8a33d",
    quera: "#4fc3a1",
    custom: "#7f8c83",
  };
  return colors[platform] ?? "#7f8c83";
}

// Colors follow the public Codeforces rank bands.
export function ratingColor(rating: number | null | undefined): string {
  if (!rating) return "var(--muted)";
  if (rating < 1200) return "#9aa3ad";
  if (rating < 1400) return "#38c98a";
  if (rating < 1600) return "#38bdf8";
  if (rating < 1900) return "#5b8cff";
  if (rating < 2100) return "#a78bfa";
  if (rating < 2400) return "#f0a44b";
  return "#f16c72";
}

export function debounce<T extends (...args: never[]) => void>(fn: T, delay = 300) {
  let timer: ReturnType<typeof setTimeout> | null = null;
  return (...args: Parameters<T>) => {
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => fn(...args), delay);
  };
}
