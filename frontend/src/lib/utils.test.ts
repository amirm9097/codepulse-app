import { describe, expect, it } from "vitest";
import { clampPercent, initials, platformColor, platformLabel } from "./utils";

describe("utils", () => {
  it("builds initials from a name", () => {
    expect(initials("Ada Lovelace")).toBe("AL");
    expect(initials("Buffy")).toBe("B");
  });

  it("clamps percentages", () => {
    expect(clampPercent(-5)).toBe(0);
    expect(clampPercent(140)).toBe(100);
    expect(clampPercent(42)).toBe(42);
  });

  it("labels platforms", () => {
    expect(platformLabel("codeforces")).toBe("Codeforces");
    expect(platformLabel("quera")).toBe("Quera");
    expect(platformColor("codeforces")).toMatch(/^#/);
  });
});
