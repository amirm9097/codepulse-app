"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { Toggle } from "@/components/ui/Toggle";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import type { NotificationPreferences } from "@/lib/types";

const CATEGORIES = [
  ["daily", "prefs.daily"],
  ["learning", "prefs.learning"],
  ["competition", "prefs.competition"],
  ["team", "prefs.team"],
  ["account", "prefs.account"],
  ["achievements", "prefs.achievements"],
] as const;

export function NotificationPreferencesCard() {
  const { t } = useI18n();
  const { toast } = useToast();
  const [prefs, setPrefs] = useState<NotificationPreferences | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api<NotificationPreferences>("/notifications/preferences/")
      .then(setPrefs)
      .catch((err: Error) => setError(err.message));
  }, []);

  async function update(patch: Partial<NotificationPreferences>) {
    if (!prefs) return;
    const next = { ...prefs, ...patch };
    setPrefs(next);
    setBusy(true);
    try {
      const saved = await api<NotificationPreferences>("/notifications/preferences/", {
        method: "PATCH",
        body: JSON.stringify(patch),
      });
      setPrefs(saved);
      toast(t("prefs.saved"));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  if (error && !prefs) return <p className="field-error text-[11px]">{error}</p>;
  if (!prefs) return <p className="muted flex items-center gap-1.5 text-[11px]"><Loader2 size={12} className="spin" /> {t("common.loading")}</p>;

  return (
    <div className="mt-5 space-y-4">
      <div className="card p-5">
        <div className="flex items-center justify-between gap-2">
          <h3 className="section-title">{t("prefs.categories")}</h3>
          {busy && <Loader2 size={13} className="spin" />}
        </div>
        <div className="mt-2 divide-y" style={{ borderColor: "var(--line)" }}>
          {CATEGORIES.map(([field, label]) => (
            <div key={field} className="flex items-center justify-between gap-3 py-2.5">
              <span className="text-xs">{t(label)}</span>
              <Toggle
                checked={prefs[field]}
                label={t(label)}
                onChange={(value) => void update({ [field]: value } as Partial<NotificationPreferences>)}
              />
            </div>
          ))}
        </div>
      </div>

      <div className="card p-5">
        <h3 className="section-title">{t("prefs.channels")}</h3>
        <div className="mt-2 flex items-center justify-between gap-3 py-2.5">
          <span className="text-xs">{t("prefs.inApp")}</span>
          <Toggle checked={prefs.in_app} label={t("prefs.inApp")} onChange={(value) => void update({ in_app: value })} />
        </div>
        <p className="muted mt-2 text-[10.5px] leading-5">{t("prefs.emailUnavailable")}</p>
        <p className="muted text-[10.5px] leading-5">{t("prefs.pushUnavailable")}</p>
      </div>

      <div className="card p-5">
        <h3 className="section-title">{t("prefs.quiet")}</h3>
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <label className="text-[11px]">
            <span className="mini-label block">{t("prefs.from")}</span>
            <select
              className="input mt-1 w-24"
              value={prefs.quiet_start ?? ""}
              onChange={(event) => void update({
                quiet_start: event.target.value === "" ? null : Number(event.target.value),
                quiet_end: event.target.value === "" ? null : prefs.quiet_end ?? 7,
              })}
            >
              <option value="">—</option>
              {Array.from({ length: 24 }, (_, hour) => <option key={hour} value={hour}>{hour}:00</option>)}
            </select>
          </label>
          <label className="text-[11px]">
            <span className="mini-label block">{t("prefs.to")}</span>
            <select
              className="input mt-1 w-24"
              value={prefs.quiet_end ?? ""}
              onChange={(event) => void update({
                quiet_end: event.target.value === "" ? null : Number(event.target.value),
                quiet_start: event.target.value === "" ? null : prefs.quiet_start ?? 22,
              })}
            >
              <option value="">—</option>
              {Array.from({ length: 24 }, (_, hour) => <option key={hour} value={hour}>{hour}:00</option>)}
            </select>
          </label>
        </div>
      </div>

      <div className="card p-5">
        <h3 className="section-title">{t("prefs.digests")}</h3>
        <div className="mt-2 divide-y" style={{ borderColor: "var(--line)" }}>
          {([
            ["weekly_digest", "prefs.weekly"],
            ["monthly_digest", "prefs.monthly"],
          ] as const).map(([field, label]) => (
            <div key={field} className="flex items-center justify-between gap-3 py-2.5">
              <span className="text-xs">{t(label)}</span>
              <Toggle checked={prefs[field]} label={t(label)} onChange={(value) => void update({ [field]: value })} />
            </div>
          ))}
        </div>
      </div>

      {error && <p className="field-error text-[11px]">{error}</p>}
    </div>
  );
}
