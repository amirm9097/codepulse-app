export type StoredVerification = {
  challengeId: number;
  code: string;
  handle: string;
  profileUrl: string;
  expiresAt: string;
};

const STORAGE_KEY = "codepulse_verification";

export function saveVerificationCode(value: StoredVerification): void {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(value));
  } catch {
    // Storage can be blocked by browser privacy settings. The code stays visible on the page.
  }
}

export function readVerificationCode(): StoredVerification | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<StoredVerification>;
    if (
      typeof parsed.challengeId !== "number" ||
      typeof parsed.code !== "string" ||
      !parsed.code ||
      typeof parsed.handle !== "string" ||
      typeof parsed.profileUrl !== "string" ||
      typeof parsed.expiresAt !== "string"
    ) {
      return null;
    }
    return {
      challengeId: parsed.challengeId,
      code: parsed.code,
      handle: parsed.handle,
      profileUrl: parsed.profileUrl,
      expiresAt: parsed.expiresAt,
    };
  } catch {
    return null;
  }
}

export function clearVerificationCode(): void {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Nothing to clear when storage is blocked.
  }
}
