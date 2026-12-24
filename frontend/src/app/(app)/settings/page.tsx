"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  ChevronRight,
  Copy,
  Download,
  ExternalLink,
  Loader2,
  LogOut,
  Moon,
  Monitor,
  Sun,
  Trash2,
  Upload,
  UserRound,
} from "lucide-react";
import { NotificationPreferencesCard } from "@/components/settings/NotificationPreferencesCard";
import { NativeAppSettings } from "@/components/settings/NativeAppSettings";
import { Badge } from "@/components/ui/Badge";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Field } from "@/components/ui/Field";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { Toggle } from "@/components/ui/Toggle";
import { ApiError, api, downloadExport, logout as clearSession } from "@/lib/api";
import { hasNativeBridge } from "@/lib/native";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { useModules } from "@/lib/modules";
import { useTheme } from "@/lib/theme";
import { useToast } from "@/lib/toast";
import { useApiResource } from "@/lib/useApi";
import { formatDate } from "@/lib/format";
import { initials } from "@/lib/utils";
import type { Integration, Page, Profile, Theme } from "@/lib/types";

const TABS = ["profile", "appearance", "notifications", "application", "privacy", "account", "data"] as const;
type Tab = (typeof TABS)[number];

export default function SettingsPage() {
  const { t, language, setLanguage } = useI18n();
  const { user, saveProfile, uploadAvatar, deleteAvatar, setUser } = useAuth();
  const { isEnabled } = useModules();
  const { setTheme } = useTheme();
  const { toast } = useToast();
  const router = useRouter();
  const [tab, setTab] = useState<Tab>("profile");
  const [form, setForm] = useState<Partial<Profile>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [passwords, setPasswords] = useState({ current: "", next: "", confirm: "" });
  const [passwordError, setPasswordError] = useState("");
  const [passwordBusy, setPasswordBusy] = useState(false);
  const [deletePassword, setDeletePassword] = useState("");
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [origin, setOrigin] = useState("");
  const [nativeApp, setNativeApp] = useState(false);
  const accounts = useApiResource<Page<Integration>>(isEnabled("integrations") ? "/integrations/?page_size=20" : null);

  useEffect(() => {
    if (user) setForm(user.profile);
  }, [user]);

  useEffect(() => {
    setNativeApp(hasNativeBridge());
    const requested = new URLSearchParams(window.location.search).get("tab");
    if (requested && (TABS as readonly string[]).includes(requested)) {
      if (requested !== "application" || hasNativeBridge()) setTab(requested as Tab);
    }
  }, []);

  useEffect(() => {
    setOrigin(window.location.origin);
  }, []);

  if (!user) return <div className="page-container"><PageSkeleton /></div>;

  async function save(event?: React.FormEvent) {
    event?.preventDefault();
    setBusy(true);
    setError("");
    try {
      await saveProfile({
        display_name: form.display_name ?? "",
        bio: form.bio ?? "",
        country: form.country ?? "",
        timezone: form.timezone ?? "UTC",
      });
      toast(t("settings.profileSaved"));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("settings.savedFailed"));
    } finally {
      setBusy(false);
    }
  }

  async function updatePreference(payload: Partial<Profile>) {
    setForm((current) => ({ ...current, ...payload }));
    try {
      await saveProfile(payload);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("settings.savedFailed"), "error");
    }
  }

  async function chooseTheme(theme: Theme) {
    setTheme(theme);
    setForm((current) => ({ ...current, theme }));
    await updatePreference({ theme });
  }

  async function chooseLanguage(next: "en" | "fa") {
    setLanguage(next);
    setForm((current) => ({ ...current, preferred_language: next }));
    await updatePreference({ preferred_language: next });
  }

  async function changePassword(event: React.FormEvent) {
    event.preventDefault();
    setPasswordError("");
    if (passwords.next.length < 10) { setPasswordError(t("errors.passwordLength")); return; }
    if (passwords.next !== passwords.confirm) { setPasswordError(t("errors.passwordMismatch")); return; }
    setPasswordBusy(true);
    try {
      await api("/auth/change-password/", {
        method: "POST",
        body: JSON.stringify({ current_password: passwords.current, new_password: passwords.next }),
      });
      setPasswords({ current: "", next: "", confirm: "" });
      toast(t("settings.passwordChanged"));
    } catch (err) {
      setPasswordError(err instanceof Error ? err.message : t("errors.generic"));
    } finally {
      setPasswordBusy(false);
    }
  }

  async function deleteAccount() {
    setDeleteBusy(true);
    try {
      await api("/auth/profile/", { method: "DELETE", body: JSON.stringify({ password: deletePassword }) });
      setUser(null);
      await clearSession();
      router.replace("/login");
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
      setDeleteOpen(false);
    } finally {
      setDeleteBusy(false);
    }
  }

  async function exportData() {
    try {
      const blob = await downloadExport();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `codepulse-export-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      toast(t("settings.exported"));
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    }
  }

  function toggleRow(label: string, description: string, checked: boolean, onChange: (value: boolean) => void) {
    return (
      <div className="flex items-center justify-between gap-4 border-b py-4 last:border-0" style={{ borderColor: "var(--line)" }}>
        <div>
          <p className="text-xs font-semibold">{label}</p>
          <p className="muted mt-1 text-[11px] leading-5">{description}</p>
        </div>
        <Toggle checked={checked} onChange={onChange} label={label} />
      </div>
    );
  }

  return (
    <div className="page-container">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">{t("nav.account")}</p>
          <h1 className="page-title mt-2">{t("settings.title")}</h1>
          <p className="text2 mt-1.5 max-w-2xl text-sm">{t("settings.subtitle")}</p>
        </div>
        {isEnabled("integrations") && (
          <Link href="/integrations" className="btn btn-outline">
            {t("settings.managePlatforms")} <ChevronRight size={14} className="rtl-flip" />
          </Link>
        )}
      </div>

      <div className="mt-6 grid gap-5 lg:grid-cols-[200px_1fr]">
        <nav className="flex gap-1 overflow-x-auto lg:flex-col" aria-label={t("settings.title")}>
          {TABS.filter((value) => value !== "application" || nativeApp).map((value) => (
            <button
              key={value}
              onClick={() => setTab(value)}
              className={`shrink-0 rounded-lg px-3 py-2 text-start text-xs font-medium transition-colors ${tab === value ? "active-nav" : ""}`}
              style={tab === value ? { background: "var(--green-soft)", color: "var(--text)" } : { color: "var(--muted)" }}
            >
              {t(`settings.${value}`)}
            </button>
          ))}
        </nav>

        <div className="min-w-0 space-y-4">
          {tab === "profile" && (
            <form onSubmit={(event) => void save(event)} className="card p-5">
              <div className="flex flex-wrap items-center gap-4">
                {user.profile.avatar_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={user.profile.avatar_url} alt="" className="h-16 w-16 rounded-2xl object-cover" />
                ) : (
                  <span className="grid h-16 w-16 place-items-center rounded-2xl text-lg font-bold text-white" style={{ background: "linear-gradient(140deg, var(--accent), var(--green))" }}>
                    {initials(user.profile.display_name || user.username)}
                  </span>
                )}
                <div>
                  <p className="text-sm font-semibold">{user.profile.display_name || user.username}</p>
                  <p className="muted text-[11px]">{user.email}</p>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <label className="btn btn-outline btn-sm cursor-pointer">
                      <Upload size={12} /> {t("settings.uploadAvatar")}
                      <input
                        type="file"
                        accept="image/png,image/jpeg"
                        className="hidden"
                        onChange={async (event) => {
                          const file = event.target.files?.[0];
                          if (!file) return;
                          try {
                            await uploadAvatar(file);
                            toast(t("settings.avatarUpdated"));
                          } catch (err) {
                            toast(err instanceof Error ? err.message : t("settings.photoFailed"), "error");
                          }
                        }}
                      />
                    </label>
                    {user.profile.avatar_url && (
                      <button
                        type="button"
                        className="btn btn-danger btn-sm"
                        onClick={async () => {
                          try {
                            await deleteAvatar();
                            toast(t("settings.avatarRemoved"));
                          } catch (err) {
                            toast(err instanceof Error ? err.message : t("settings.photoFailed"), "error");
                          }
                        }}
                      >
                        <Trash2 size={12} /> {t("settings.removeAvatar")}
                      </button>
                    )}
                  </div>
                </div>
              </div>

              <div className="mt-6 grid gap-4 sm:grid-cols-2">
                <Field label={t("settings.displayName")} htmlFor="display-name">
                  <input id="display-name" className="input" value={form.display_name ?? ""} onChange={(event) => setForm((current) => ({ ...current, display_name: event.target.value }))} maxLength={100} />
                </Field>
                <Field label={t("settings.country")} htmlFor="country">
                  <input id="country" className="input" value={form.country ?? ""} onChange={(event) => setForm((current) => ({ ...current, country: event.target.value }))} maxLength={80} />
                </Field>
                <Field label={t("settings.timezone")} htmlFor="timezone">
                  <input id="timezone" className="input" value={form.timezone ?? "UTC"} onChange={(event) => setForm((current) => ({ ...current, timezone: event.target.value }))} maxLength={64} />
                </Field>
                <Field label={t("settings.email")} htmlFor="email-readonly">
                  <input id="email-readonly" className="input opacity-70" value={user.email} readOnly />
                </Field>
                <Field label={t("settings.bio")} className="sm:col-span-2" htmlFor="bio">
                  <textarea id="bio" className="textarea" maxLength={280} value={form.bio ?? ""} onChange={(event) => setForm((current) => ({ ...current, bio: event.target.value }))} />
                </Field>
              </div>
              {error && <p className="field-error mt-2">{error}</p>}
              <button className="btn btn-primary mt-5" disabled={busy}>
                {busy ? <Loader2 size={14} className="spin" /> : null} {t("settings.saveChanges")}
              </button>
            </form>
          )}

          {tab === "appearance" && (
            <div className="card p-5">
              <h2 className="section-title">{t("settings.theme")}</h2>
              <p className="muted mt-1 text-[11px]">{t("settings.themeSub")}</p>
              <div className="mt-4 grid grid-cols-3 gap-3">
                {([
                  { value: "dark", label: "settings.dark", icon: Moon, bg: "#0a100d", fg: "#00c878" },
                  { value: "light", label: "settings.light", icon: Sun, bg: "#f7fbf7", fg: "#16834c" },
                  { value: "system", label: "settings.system", icon: Monitor, bg: "linear-gradient(135deg,#0a100d 50%,#f7fbf7 50%)", fg: "var(--accent)" },
                ] as const).map((option) => (
                  <button
                    key={option.value}
                    onClick={() => void chooseTheme(option.value)}
                    className="rounded-xl border p-3 text-center"
                    style={{ borderColor: form.theme === option.value ? "var(--accent)" : "var(--line)", background: "var(--bg2)" }}
                    aria-pressed={form.theme === option.value}
                  >
                    <span className="mx-auto grid h-14 w-full place-items-center rounded-lg" style={{ background: option.bg }}>
                      <option.icon size={18} style={{ color: option.value === "light" ? option.fg : option.value === "dark" ? option.fg : "var(--accent)" }} />
                    </span>
                    <span className="mt-2 block text-[11px] font-medium">{t(option.label)}</span>
                  </button>
                ))}
              </div>

              <h2 className="section-title mt-7">{t("settings.language")}</h2>
              <p className="muted mt-1 text-[11px]">{t("settings.languageSub")}</p>
              <div className="mt-3 grid grid-cols-2 gap-3">
                {([{ value: "en", label: "settings.english" }, { value: "fa", label: "settings.persian" }] as const).map((option) => (
                  <button
                    key={option.value}
                    onClick={() => void chooseLanguage(option.value)}
                    className="rounded-xl border p-3 text-start text-xs font-medium"
                    style={{ borderColor: language === option.value ? "var(--accent)" : "var(--line)", background: "var(--bg2)" }}
                    aria-pressed={language === option.value}
                  >
                    {t(option.label)}
                    <span className="muted mt-1 block text-[10px]">{option.value === "en" ? "LTR" : "RTL"}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {tab === "application" && nativeApp && <NativeAppSettings />}

          {tab === "notifications" && (
            <div>
              <div className="card p-5">
                {toggleRow(t("settings.notificationReviews"), t("settings.notificationReviewsSub"), Boolean(form.notify_reviews), (value) => void updatePreference({ notify_reviews: value }))}
                {toggleRow(t("settings.notificationGoals"), t("settings.notificationGoalsSub"), Boolean(form.notify_goals), (value) => void updatePreference({ notify_goals: value }))}
                {toggleRow(t("settings.notificationContests"), t("settings.notificationContestsSub"), Boolean(form.notify_contests), (value) => void updatePreference({ notify_contests: value }))}
                {toggleRow(t("settings.notificationEmail"), t("settings.notificationEmailSub"), Boolean(form.notify_email), (value) => void updatePreference({ notify_email: value }))}
              </div>
              {isEnabled("notifications") && <NotificationPreferencesCard />}
            </div>
          )}

          {tab === "privacy" && (
            <div className="card p-5">
              {toggleRow(t("settings.privacyProfile"), t("settings.privacyProfileSub"), Boolean(form.privacy_show_profile), (value) => void updatePreference({ privacy_show_profile: value }))}
              {toggleRow(t("settings.privacyStats"), t("settings.privacyStatsSub"), Boolean(form.privacy_show_stats), (value) => void updatePreference({ privacy_show_stats: value }))}
              {toggleRow(t("settings.publicPage"), t("settings.publicPageSub"), Boolean(form.is_public), (value) => void updatePreference({ is_public: value }))}
              {form.is_public && user.profile.public_path && (
                <div className="surface-inset mt-4 p-3">
                  <p className="muted text-[10px]">{t("settings.publicLink")}</p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2">
                    <code className="break-all text-[11px]" style={{ color: "var(--accent)" }}>
                      {origin}{user.profile.public_path}
                    </code>
                    <button
                      className="btn btn-outline btn-sm"
                      onClick={async () => {
                        try {
                          await navigator.clipboard.writeText(`${origin}${user.profile.public_path}`);
                          toast(t("settings.linkCopied"));
                        } catch {
                          toast(t("errors.generic"), "error");
                        }
                      }}
                    >
                      <Copy size={12} /> {t("settings.copyLink")}
                    </button>
                    <Link href={user.profile.public_path} target="_blank" className="btn btn-ghost btn-sm">
                      <ExternalLink size={12} /> {t("common.detail")}
                    </Link>
                  </div>
                  <p className="muted mt-2 text-[10.5px] leading-5">{t("settings.publicHint")}</p>
                </div>
              )}
            </div>
          )}

          {tab === "account" && (
            <>
              <div className="card p-5">
                <h2 className="section-title flex items-center gap-2"><UserRound size={15} /> {t("settings.accountInfo")}</h2>
                <dl className="mt-4 grid gap-3 text-xs sm:grid-cols-3">
                  <div className="surface-inset p-3"><dt className="muted text-[10px]">{t("settings.username")}</dt><dd className="mt-1 font-medium">{user.username}</dd></div>
                  <div className="surface-inset p-3"><dt className="muted text-[10px]">{t("settings.email")}</dt><dd className="mt-1 break-all font-medium">{user.email}</dd></div>
                  <div className="surface-inset p-3"><dt className="muted text-[10px]">{t("settings.joined")}</dt><dd className="mt-1 font-medium">{formatDate(user.date_joined, language)}</dd></div>
                </dl>
              </div>

              <form onSubmit={(event) => void changePassword(event)} className="card p-5">
                <h2 className="section-title">{t("settings.changePassword")}</h2>
                <div className="mt-4 grid gap-4 sm:grid-cols-3">
                  <Field label={t("settings.currentPassword")} htmlFor="current-password">
                    <input id="current-password" className="input" type="password" autoComplete="current-password" value={passwords.current} onChange={(event) => setPasswords((current) => ({ ...current, current: event.target.value }))} required />
                  </Field>
                  <Field label={t("settings.newPassword")} htmlFor="new-password">
                    <input id="new-password" className="input" type="password" autoComplete="new-password" value={passwords.next} onChange={(event) => setPasswords((current) => ({ ...current, next: event.target.value }))} required />
                  </Field>
                  <Field label={t("common.confirm")} htmlFor="confirm-password">
                    <input id="confirm-password" className="input" type="password" autoComplete="new-password" value={passwords.confirm} onChange={(event) => setPasswords((current) => ({ ...current, confirm: event.target.value }))} required />
                  </Field>
                </div>
                {passwordError && <p className="field-error mt-2">{passwordError}</p>}
                <button className="btn btn-secondary mt-4" disabled={passwordBusy}>
                  {passwordBusy ? <Loader2 size={14} className="spin" /> : null} {t("settings.changePassword")}
                </button>
              </form>

              <div className="card border p-5" style={{ borderColor: "rgba(241,108,114,.25)" }}>
                <h2 className="section-title" style={{ color: "var(--error)" }}>{t("settings.dangerZone")}</h2>
                <p className="muted mt-2 text-[11px] leading-5">{t("settings.deleteWarning")}</p>
                <div className="mt-3 flex flex-wrap items-end gap-2">
                  <Field label={t("auth.password")} htmlFor="delete-password" className="min-w-[200px] flex-1">
                    <input id="delete-password" className="input" type="password" value={deletePassword} onChange={(event) => setDeletePassword(event.target.value)} />
                  </Field>
                  <button className="btn btn-danger" onClick={() => setDeleteOpen(true)} disabled={!deletePassword}>
                    <Trash2 size={14} /> {t("settings.deleteButton")}
                  </button>
                </div>
              </div>
            </>
          )}

          {tab === "data" && (
            <>
              <div className="card p-5">
                <h2 className="section-title">{t("settings.export")}</h2>
                <p className="muted mt-1 text-[11px] leading-5">{t("settings.exportHint")}</p>
                <button className="btn btn-primary mt-4" onClick={() => void exportData()}>
                  <Download size={14} /> {t("settings.downloadData")}
                </button>
              </div>
              {isEnabled("integrations") && (
                <div className="card p-5">
                  <h2 className="section-title">{t("settings.connectedAccounts")}</h2>
                  <div className="mt-3 space-y-2">
                    {(accounts.data?.results ?? []).length === 0 && <p className="muted text-xs">{t("settings.noConnectedAccounts")}</p>}
                    {accounts.data?.results.map((account) => (
                      <div key={account.id} className="surface-inset flex items-center justify-between gap-3 p-3 text-xs">
                        <span className="font-medium">{account.platform_label}</span>
                        <span className="muted">{account.handle}</span>
                        <Badge tone={account.status === "connected" ? "green" : account.status === "error" ? "red" : "amber"}>{t(`integrations.status.${account.status}`)}</Badge>
                      </div>
                    ))}
                  </div>
                  <Link href="/integrations" className="link-green mt-3 inline-block text-[11px]">{t("settings.managePlatforms")}</Link>
                </div>
              )}
              <button
                className="btn btn-ghost"
                onClick={async () => { await clearSession(); setUser(null); router.replace("/login"); }}
              >
                <LogOut size={14} /> {t("nav.signOut")}
              </button>
            </>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={deleteOpen}
        title={t("settings.deleteAccount")}
        message={t("settings.deleteWarning")}
        confirmLabel={t("settings.deleteButton")}
        onCancel={() => setDeleteOpen(false)}
        onConfirm={() => void deleteAccount()}
        busy={deleteBusy}
      />
    </div>
  );
}
