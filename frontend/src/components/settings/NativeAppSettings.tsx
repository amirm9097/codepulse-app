"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Bell,
  CloudOff,
  DownloadCloud,
  HardDrive,
  Info,
  Loader2,
  Lock,
  RefreshCw,
  Share2,
  Trash2,
} from "lucide-react";
import { Toggle } from "@/components/ui/Toggle";
import { formatDateTime, formatRelative } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { nativeInvoke, type NativeSettings, type NativeState } from "@/lib/native";

export function NativeAppSettings() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const [state, setState] = useState<NativeState | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<string>("");
  const [checking, setChecking] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const next = await nativeInvoke<NativeState>("state");
      setState(next);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : t("appSettings.loadFailed"));
    }
  }, [t]);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible" && !busy) void refresh();
    }, 4000);
    return () => window.clearInterval(timer);
  }, [refresh, busy]);

  async function run(label: string, method: string, args: Record<string, unknown> = {}) {
    setBusy(label);
    try {
      const next = await nativeInvoke<NativeState>(method, args);
      setState(next);
      setError("");
      return next;
    } catch (err) {
      const message = err instanceof Error ? err.message : t("errors.generic");
      setError(message);
      return null;
    } finally {
      setBusy("");
    }
  }

  async function setSetting(key: keyof NativeSettings, value: boolean | string) {
    await run(`setting:${key}`, "setSetting", { key, value });
  }

  if (!state && !error) {
    return (
      <div className="card p-5">
        <p className="muted flex items-center gap-1.5 text-xs">
          <Loader2 size={12} className="spin" /> {t("common.loading")}
        </p>
      </div>
    );
  }

  if (!state) {
    return (
      <div className="card p-5">
        <p className="field-error text-xs">{error || t("appSettings.loadFailed")}</p>
        <button className="btn btn-outline btn-sm mt-3" onClick={() => void refresh()}>
          <RefreshCw size={12} /> {t("common.retry")}
        </button>
      </div>
    );
  }

  const { settings, status, platform, version } = state;
  const isDesktop = platform === "windows" || platform === "linux";
  const update = status.update;
  const permissionLabel = {
    granted: "appSettings.permissionGranted",
    denied: "appSettings.permissionDenied",
    prompt: "appSettings.permissionPrompt",
    unsupported: "appSettings.permissionUnsupported",
  }[status.notificationPermission];

  function toggleRow(key: keyof NativeSettings, label: string, description: string, disabled = false) {
    return (
      <div className="flex items-center justify-between gap-4 border-b py-4 last:border-0" style={{ borderColor: "var(--line)" }}>
        <div>
          <p className="text-xs font-semibold">{label}</p>
          <p className="muted mt-1 text-[11px] leading-5">{description}</p>
        </div>
        <Toggle
          checked={Boolean(settings[key])}
          label={label}
          onChange={(value) => void setSetting(key, value)}
          disabled={Boolean(busy) || disabled}
        />
      </div>
    );
  }

  async function syncNow() {
    const next = await run("sync", "syncNow");
    if (next) toast(t("appSettings.synced"));
  }

  async function clearCache() {
    const next = await run("clear", "clearCache");
    if (next) toast(t("appSettings.cacheCleared"));
  }

  async function checkUpdates() {
    setChecking(true);
    const next = await run("check-update", "checkUpdate");
    setChecking(false);
    if (next && next.status.update && !next.status.update.available) toast(t("appSettings.upToDate"));
  }

  return (
    <div className="space-y-4">
      <div className="card p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="section-title">{t("appSettings.title")}</h2>
            <p className="muted mt-1 text-[11px] leading-5">{t("appSettings.subtitle")}</p>
          </div>
          <span className="surface-inset px-2.5 py-1 text-[10px] font-semibold" style={{ color: "var(--accent)" }}>
            {platform} · v{version}
          </span>
        </div>
      </div>

      <div className="card p-5">
        <h2 className="section-title flex items-center gap-2"><Bell size={15} /> {t("appSettings.notifications")}</h2>
        <div className="mt-2">
          {toggleRow("notifications", t("appSettings.notifications"), t("appSettings.notificationsSub"))}
          {(platform === "android" || platform === "windows") &&
            toggleRow(
              "backgroundNotifications",
              t("appSettings.background"),
              platform === "android" ? t("appSettings.backgroundAndroidSub") : t("appSettings.backgroundWindowsSub"),
            )}
          {status.closedRemindersSupported &&
            toggleRow(
              "closedReminders",
              t("appSettings.closedReminders"),
              t("appSettings.closedRemindersSub"),
              !settings.notifications,
            )}
          {toggleRow("contestReminders", t("appSettings.contestReminders"), t("appSettings.contestRemindersSub"))}
          <p className="muted border-b py-3 text-[11px] leading-5" style={{ borderColor: "var(--line)" }}>
            {t("appSettings.companionHint")}
          </p>
          {toggleRow("dailyReminders", t("appSettings.dailyReminders"), t("appSettings.dailyRemindersSub"))}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b py-4" style={{ borderColor: "var(--line)" }}>
            <div>
              <p className="text-xs font-semibold">{t("appSettings.reminderTime")}</p>
              <p className="muted mt-1 text-[11px]">{t("appSettings.reminderTimeSub")}</p>
            </div>
            <input
              type="time"
              className="input w-32"
              value={settings.dailyReminderTime || "19:00"}
              disabled={Boolean(busy)}
              onChange={(event) => void setSetting("dailyReminderTime", event.target.value)}
              aria-label={t("appSettings.reminderTime")}
            />
          </div>
          {toggleRow("quietHours", t("appSettings.quietHours"), t("appSettings.quietHoursSub"))}
          {settings.quietHours && (
            <div className="flex flex-wrap items-end justify-between gap-3 border-b py-4" style={{ borderColor: "var(--line)" }}>
              <div>
                <p className="text-xs font-semibold">{t("appSettings.quietHoursRange")}</p>
                <p className="muted mt-1 text-[11px] leading-5">{t("appSettings.quietHoursRangeSub")}</p>
              </div>
              <div className="flex flex-wrap items-end gap-3">
                <label className="block">
                  <span className="mini-label mb-1 block">{t("appSettings.quietFrom")}</span>
                  <input
                    type="time"
                    className="input w-32"
                    value={settings.quietStart || "22:00"}
                    disabled={Boolean(busy)}
                    onChange={(event) => void setSetting("quietStart", event.target.value)}
                    aria-label={t("appSettings.quietFrom")}
                  />
                </label>
                <label className="block">
                  <span className="mini-label mb-1 block">{t("appSettings.quietTo")}</span>
                  <input
                    type="time"
                    className="input w-32"
                    value={settings.quietEnd || "07:00"}
                    disabled={Boolean(busy)}
                    onChange={(event) => void setSetting("quietEnd", event.target.value)}
                    aria-label={t("appSettings.quietTo")}
                  />
                </label>
              </div>
            </div>
          )}
          <div className="flex flex-wrap items-center justify-between gap-3 py-4">
            <div>
              <p className="text-xs font-semibold">{t("appSettings.permission")}</p>
              <p className="muted mt-1 text-[11px]">{t(permissionLabel)}</p>
            </div>
            {status.notificationPermission !== "granted" && status.notificationPermission !== "unsupported" && (
              <button className="btn btn-outline btn-sm" disabled={Boolean(busy)} onClick={() => void run("permission", "requestNotificationPermission")}>
                {t("appSettings.allowNotifications")}
              </button>
            )}
          </div>
        </div>
      </div>

      <div className="card p-5">
        <h2 className="section-title flex items-center gap-2"><DownloadCloud size={15} /> {t("appSettings.updates")}</h2>
        <div className="mt-2">
          {toggleRow("autoUpdateChecks", t("appSettings.autoUpdate"), t("appSettings.autoUpdateSub"))}
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <button className="btn btn-outline btn-sm" disabled={checking || Boolean(busy)} onClick={() => void checkUpdates()}>
            {checking ? <Loader2 size={12} className="spin" /> : <RefreshCw size={12} />}
            {checking ? t("appSettings.checking") : t("appSettings.checkUpdates")}
          </button>
          {status.lastUpdateCheckAt && (
            <span className="muted text-[10px]">
              {t("appSettings.lastChecked", { time: formatRelative(status.lastUpdateCheckAt, language) })}
            </span>
          )}
        </div>

        {update?.error && !update.available && (
          <p className="field-error mt-3 text-[11px]">{t("appSettings.updateFailed", { error: update.error })}</p>
        )}

        {update?.available && (
          <div className="surface-inset mt-4 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-semibold" style={{ color: "var(--accent)" }}>
                {t("appSettings.updateAvailable", { version: update.latest ?? "" })}
              </p>
              {update.mandatory && <span className="badge badge-amber">{t("appSettings.mandatory")}</span>}
            </div>
            {update.mandatory && <p className="muted mt-1 text-[11px] leading-5">{t("appSettings.updateMandatory")}</p>}
            {update.releaseDate && (
              <p className="muted mt-2 text-[10.5px]">
                {t("appSettings.releaseDate")}: {formatDateTime(update.releaseDate, language)}
              </p>
            )}
            {update.notes && (
              <>
                <p className="mini-label mt-3">{t("appSettings.releaseNotes")}</p>
                <p className="text2 mt-1 whitespace-pre-wrap text-[11px] leading-5">{update.notes}</p>
              </>
            )}
            {update.downloading && (
              <div className="mt-3">
                <p className="text-[11px]" style={{ color: "var(--accent)" }}>
                  {t("appSettings.downloading", { percent: String(Math.round(update.progress)) })}
                </p>
                <div className="mt-2 h-2 w-full overflow-hidden rounded-full" style={{ background: "var(--elev)" }}>
                  <div className="h-full rounded-full transition-all" style={{ width: `${Math.max(0, Math.min(100, update.progress))}%`, background: "var(--accent)" }} />
                </div>
              </div>
            )}
            {update.downloaded && update.verified && !update.downloading && (
              <p className="mt-3 text-[11px] leading-5" style={{ color: "var(--accent)" }}>
                {platform === "android" ? t("appSettings.downloadedAndroid") : t("appSettings.downloaded")}
              </p>
            )}
            {update.error && <p className="field-error mt-3 text-[11px]">{t("appSettings.updateFailed", { error: update.error })}</p>}
            {!update.downloading && (
              <button
                className="btn btn-primary mt-4"
                disabled={Boolean(busy) || update.downloading}
                onClick={() => void run("install-update", "installUpdate")}
              >
                <DownloadCloud size={14} /> {t("appSettings.downloadInstall")}
              </button>
            )}
          </div>
        )}
      </div>

      <div className="card p-5">
        <h2 className="section-title flex items-center gap-2"><CloudOff size={15} /> {t("appSettings.offline")}</h2>
        <div className="mt-2">
          {toggleRow("offlineSync", t("appSettings.offlineEnabled"), t("appSettings.offlineEnabledSub"))}
        </div>
        <div className="mt-2 grid gap-2 text-[11px] sm:grid-cols-2">
          <div className="surface-inset p-3">
            <p className="muted text-[10px]">{t("appSettings.connection")}</p>
            <p className="mt-1 font-semibold" style={{ color: status.online ? "var(--accent)" : "var(--warning, #d8a23a)" }}>
              {status.online ? t("appSettings.online") : t("appSettings.offlineStatus")}
            </p>
          </div>
          <div className="surface-inset p-3">
            <p className="muted text-[10px]">{t("appSettings.lastSync")}</p>
            <p className="mt-1 font-semibold">
              {status.lastSyncAt ? formatDateTime(status.lastSyncAt, language) : t("appSettings.neverSynced")}
            </p>
          </div>
        </div>
        {status.pendingActions > 0 && (
          <p className="mt-3 text-[11px] leading-5" style={{ color: "var(--warning, #d8a23a)" }}>
            {t("appSettings.pendingActions", { count: String(status.pendingActions) })}
          </p>
        )}
        {status.conflicts.length > 0 && (
          <p className="mt-2 text-[11px] leading-5" style={{ color: "var(--error)" }}>
            {t("appSettings.conflicts", { list: status.conflicts.join(", ") })}
          </p>
        )}
        {status.lastSyncError && (
          <p className="field-error mt-2 text-[11px]">{t("appSettings.lastSyncError", { error: status.lastSyncError })}</p>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          <button className="btn btn-primary btn-sm" disabled={Boolean(busy) || !status.online} onClick={() => void syncNow()}>
            {busy === "sync" ? <Loader2 size={12} className="spin" /> : <RefreshCw size={12} />} {t("appSettings.syncNow")}
          </button>
          <button className="btn btn-outline btn-sm" disabled={Boolean(busy)} onClick={() => void clearCache()}>
            <Trash2 size={12} /> {t("appSettings.clearCache")}
          </button>
        </div>
      </div>

      {isDesktop && (
        <div className="card p-5">
          <h2 className="section-title flex items-center gap-2"><HardDrive size={15} /> {t("appSettings.desktop")}</h2>
          <div className="mt-2">
            {status.startupSupported && toggleRow("startupOnLogin", t("appSettings.startup"), t("appSettings.startupSub"))}
            {platform === "windows" && status.startupSupported &&
              toggleRow("startupMinimized", t("appSettings.startupMinimized"), t("appSettings.startupMinimizedSub"))}
            {toggleRow("minimizeToTray", t("appSettings.minimizeToTray"), t("appSettings.minimizeToTraySub"))}
          </div>
          {status.traySupported && !status.trayAvailable && (
            <p className="muted mt-3 flex items-start gap-1.5 text-[10.5px] leading-5">
              <Info size={12} className="mt-0.5 shrink-0" /> {t("appSettings.trayUnavailable")}
            </p>
          )}
        </div>
      )}

      <div className="card p-5">
        <h2 className="section-title flex items-center gap-2"><Lock size={15} /> {t("appSettings.appLock")}</h2>
        <div className="mt-2">
          {toggleRow(
            "appLock",
            t("appSettings.appLock"),
            t("appSettings.appLockSub"),
            !status.appLockSupported,
          )}
        </div>
        {!status.appLockSupported && (
          <p className="muted mt-3 flex items-start gap-1.5 text-[10.5px] leading-5">
            <Info size={12} className="mt-0.5 shrink-0" /> {t("appSettings.appLockUnsupported")}
          </p>
        )}
      </div>

      {platform === "android" && (
        <div className="card p-5">
          <h2 className="section-title flex items-center gap-2"><Share2 size={15} /> {t("appSettings.quickActions")}</h2>
          <p className="muted mt-1 text-[11px] leading-5">{t("appSettings.androidQuickSub")}</p>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-b pb-4" style={{ borderColor: "var(--line)" }}>
            <div>
              <p className="text-xs font-semibold">{t("appSettings.widgetShows")}</p>
              <p className="muted mt-1 text-[11px] leading-5">{t("appSettings.widgetShowsSub")}</p>
            </div>
            <select
              className="input w-44"
              value={settings.widgetContent || "all"}
              disabled={Boolean(busy)}
              onChange={(event) => void setSetting("widgetContent", event.target.value)}
              aria-label={t("appSettings.widgetShows")}
            >
              <option value="all">{t("appSettings.widgetAll")}</option>
              <option value="plan">{t("appSettings.widgetPlan")}</option>
              <option value="streak">{t("appSettings.widgetStreak")}</option>
              <option value="solved">{t("appSettings.widgetSolved")}</option>
              <option value="contest">{t("appSettings.widgetContest")}</option>
            </select>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 border-b py-4" style={{ borderColor: "var(--line)" }}>
            <div>
              <p className="text-xs font-semibold">{t("appSettings.widgetSize")}</p>
              <p className="muted mt-1 text-[11px] leading-5">{t("appSettings.widgetSizeSub")}</p>
            </div>
            <select
              className="input w-44"
              value={settings.widgetSize || "medium"}
              disabled={Boolean(busy)}
              onChange={(event) => void setSetting("widgetSize", event.target.value)}
              aria-label={t("appSettings.widgetSize")}
            >
              <option value="small">{t("appSettings.widgetSmall")}</option>
              <option value="medium">{t("appSettings.widgetMedium")}</option>
              <option value="large">{t("appSettings.widgetLarge")}</option>
            </select>
          </div>
          <p className="muted mt-3 text-[11px] leading-5">{t("appSettings.widgetHint")}</p>
          <p className="muted mt-2 text-[11px] leading-5">{t("appSettings.shareAddHint")}</p>
          <button className="btn btn-outline btn-sm mt-3" disabled={Boolean(busy)} onClick={() => void run("share", "share")}>
            <Share2 size={12} /> {t("appSettings.shareApp")}
          </button>
        </div>
      )}

      {error && <p className="field-error text-[11px]">{t("appSettings.actionFailed", { error })}</p>}
    </div>
  );
}
