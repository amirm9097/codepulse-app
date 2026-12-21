import { afterEach, describe, expect, it } from "vitest";
import { clearVerificationCode, readVerificationCode, saveVerificationCode } from "./verification";

const sample = {
  challengeId: 12,
  code: "CPABC123",
  handle: "tourist",
  profileUrl: "https://codeforces.com/profile/tourist",
  expiresAt: "2026-12-21T10:00:00Z",
};

describe("verification code storage", () => {
  afterEach(() => {
    clearVerificationCode();
  });

  it("keeps a code for the current browser tab", () => {
    saveVerificationCode(sample);
    expect(readVerificationCode()).toEqual(sample);
  });

  it("ignores broken stored data", () => {
    sessionStorage.setItem("codepulse_verification", "{broken");
    expect(readVerificationCode()).toBeNull();
  });

  it("clears a saved code", () => {
    saveVerificationCode(sample);
    clearVerificationCode();
    expect(readVerificationCode()).toBeNull();
  });
});
