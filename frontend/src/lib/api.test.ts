import { beforeEach, describe, expect, it } from "vitest";
import { TOKEN_KEY, buildQuery, clearTokens, readTokens, saveTokens } from "./api";

describe("buildQuery", () => {
  it("skips empty values and encodes search", () => {
    expect(buildQuery({ page: 1, search: "two sum", status: "", platform: null })).toBe("?page=1&search=two+sum");
  });

  it("returns an empty string when no params are set", () => {
    expect(buildQuery({ a: "", b: undefined })).toBe("");
  });
});

describe("token storage", () => {
  beforeEach(() => localStorage.clear());

  it("saves and reads tokens", () => {
    saveTokens({ access: "a", refresh: "r" });
    expect(readTokens()).toEqual({ access: "a", refresh: "r" });
    expect(localStorage.getItem(TOKEN_KEY)).toContain("access");
  });

  it("ignores invalid token payloads", () => {
    localStorage.setItem(TOKEN_KEY, "not-json");
    expect(readTokens()).toBeNull();
    localStorage.setItem(TOKEN_KEY, JSON.stringify({ access: 1 }));
    expect(readTokens()).toBeNull();
  });

  it("clears tokens", () => {
    saveTokens({ access: "a", refresh: "r" });
    clearTokens();
    expect(readTokens()).toBeNull();
  });
});
