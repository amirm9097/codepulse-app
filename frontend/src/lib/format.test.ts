import { describe, expect, it } from "vitest";
import { formatCountdown, formatDate, formatDuration, formatNumber } from "./format";

describe("formatNumber", () => {
  it("formats English numbers", () => {
    expect(formatNumber(1234, "en")).toBe("1,234");
  });

  it("formats Persian numbers with Persian digits", () => {
    const value = formatNumber(1234, "fa");
    expect(value).not.toContain("1");
    expect(value).toContain("٬");
  });

  it("returns a dash for empty values", () => {
    expect(formatNumber(null, "en")).toBe("—");
  });
});

describe("formatDate", () => {
  it("formats ISO dates", () => {
    expect(formatDate("2026-03-15T10:00:00Z", "en", { year: "numeric", month: "short", day: "numeric" })).toContain("2026");
  });

  it("returns a dash for invalid values", () => {
    expect(formatDate("not-a-date", "en")).toBe("—");
  });
});

describe("formatDuration", () => {
  it("formats minutes and hours", () => {
    expect(formatDuration(45, "en")).toBe("45 min");
    expect(formatDuration(90, "en")).toBe("1h 30m");
    expect(formatDuration(120, "en")).toBe("2h");
  });
});

describe("formatCountdown", () => {
  it("returns started for past dates", () => {
    expect(formatCountdown("2020-01-01T00:00:00Z", "en")).toBe("Started");
  });

  it("counts days for future dates", () => {
    const future = new Date(Date.now() + 2 * 86_400_000 + 3 * 3_600_000).toISOString();
    expect(formatCountdown(future, "en")).toContain("d");
  });
});
