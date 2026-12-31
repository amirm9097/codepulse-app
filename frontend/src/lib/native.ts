export type NativePlatform = "windows" | "linux" | "android";

export type NativeUpdateStatus = {
  available: boolean;
  latest: string | null;
  mandatory: boolean;
  notes: string;
  releaseDate: string | null;
  downloading: boolean;
  progress: number;
  downloaded: boolean;
  verified: boolean;
  error: string | null;
};

export type NativeSettings = {
  notifications: boolean;
  contestReminders: boolean;
  dailyReminders: boolean;
  dailyReminderTime: string;
  quietHours: boolean;
  quietStart: string;
  quietEnd: string;
  autoUpdateChecks: boolean;
  offlineSync: boolean;
  backgroundNotifications: boolean;
  appLock: boolean;
  closedReminders: boolean;
  startupOnLogin: boolean;
  startupMinimized: boolean;
  minimizeToTray: boolean;
  widgetContent: string;
  widgetSize: string;
};

export type NativeStatus = {
  online: boolean;
  lastSyncAt: string | null;
  pendingActions: number;
  conflicts: string[];
  trayAvailable: boolean;
  traySupported: boolean;
  startupSupported: boolean;
  appLockSupported: boolean;
  closedRemindersSupported: boolean;
  notificationPermission: "granted" | "denied" | "prompt" | "unsupported";
  update: NativeUpdateStatus | null;
  lastUpdateCheckAt: string | null;
  lastSyncError: string | null;
};

export type NativeState = {
  platform: NativePlatform;
  version: string;
  settings: NativeSettings;
  status: NativeStatus;
};

type Bridge = {
  platform: NativePlatform;
  version: string;
  invoke: (method: string, args?: Record<string, unknown>) => Promise<unknown>;
};

type NativeResult = { ok: boolean; data?: unknown; error?: string };

declare global {
  interface Window {
    CodePulseNative?: Bridge;
  }
}

export function hasNativeBridge(): boolean {
  return typeof window !== "undefined" && Boolean(window.CodePulseNative);
}

export async function nativeInvoke<T>(method: string, args: Record<string, unknown> = {}): Promise<T> {
  const bridge = typeof window !== "undefined" ? window.CodePulseNative : undefined;
  if (!bridge) throw new Error("Application settings are available only in the installed CODEPULSE apps.");
  const result = (await bridge.invoke(method, args)) as NativeResult;
  if (!result || !result.ok) {
    throw new Error(result && typeof result.error === "string" ? result.error : "The application did not answer.");
  }
  return result.data as T;
}

/** Queue one offline action in the installed app. Returns false outside the apps. */
export async function queueOfflineAction(
  type: string,
  payload: Record<string, unknown>,
  title: string,
): Promise<boolean> {
  if (!hasNativeBridge()) return false;
  try {
    const data = await nativeInvoke<{ queued?: boolean }>("queueAction", { type, payload, title });
    return Boolean(data?.queued);
  } catch {
    return false;
  }
}

/** Ask the operating system share sheet to share plain text (Android shares, desktop copies). */
export async function shareText(text: string): Promise<boolean> {
  if (!hasNativeBridge()) return false;
  try {
    await nativeInvoke("shareText", { text });
    return true;
  } catch {
    return false;
  }
}
