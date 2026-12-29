"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  CheckCircle2,
  CloudDownload,
  ExternalLink,
  Loader2,
  Plug,
  RefreshCw,
  Settings2,
  ShieldCheck,
  Unplug,
  Upload,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { EmptyState } from "@/components/ui/EmptyState";
import { Field } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { ApiError, api } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatDateTime, formatNumber, formatRelative } from "@/lib/format";
import { saveVerificationCode } from "@/lib/verification";
import type { CatalogItem, Integration, Page, SyncRecord } from "@/lib/types";

export default function IntegrationsPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const router = useRouter();
  const accounts = useApiResource<Page<Integration>>("/integrations/?page_size=20");
  const catalog = useApiResource<CatalogItem[]>("/integrations/catalog/");
  const [connectPlatform, setConnectPlatform] = useState<CatalogItem | null>(null);
  const [editingAccount, setEditingAccount] = useState<Integration | null>(null);
  const [handle, setHandle] = useState("");
  const [profileTotal, setProfileTotal] = useState("");
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const [syncing, setSyncing] = useState<number | null>(null);
  const [removeTarget, setRemoveTarget] = useState<Integration | null>(null);
  const [removeBusy, setRemoveBusy] = useState(false);
  const [importAccount, setImportAccount] = useState<Integration | null>(null);
  const [importText, setImportText] = useState("");
  const [importError, setImportError] = useState("");
  const [recordsAccount, setRecordsAccount] = useState<Integration | null>(null);

  const byPlatform = new Map((accounts.data?.results ?? []).map((account) => [account.platform, account]));

  function refresh() {
    void accounts.reload(true);
    void catalog.reload(true);
  }

  function openConnect(item: CatalogItem) {
    setConnectPlatform(item);
    const existing = byPlatform.get(item.platform);
    setEditingAccount(existing ?? null);
    setHandle(existing?.handle ?? "");
    const storedTotal = existing?.metadata?.manual_solved_total;
    setProfileTotal(typeof storedTotal === "number" ? String(storedTotal) : "");
    setFormError("");
  }

  async function saveAccount(event: React.FormEvent) {
    event.preventDefault();
    if (!handle.trim()) { setFormError(t("integrations.handleRequired")); return; }
    const totalText = profileTotal.trim();
    if (totalText && !/^\d+$/.test(totalText)) {
      setFormError(t("integrations.profileSolvedTotalError"));
      return;
    }
    setBusy(true);
    setFormError("");
    try {
      if (editingAccount) {
        await api(`/integrations/${editingAccount.id}/`, {
          method: "PATCH",
          body: JSON.stringify({ handle: handle.trim() }),
        });
        if (editingAccount.platform === "codeforces") {
          await api(`/integrations/${editingAccount.id}/profile-total/`, {
            method: "POST",
            body: JSON.stringify({ value: totalText ? Number(totalText) : null }),
          });
        }
      } else {
        const response = await api<Integration & { verification?: { challenge_id: number; code: string; handle: string; profile_url: string; expires_at: string } }>(
          "/integrations/",
          {
            method: "POST",
            body: JSON.stringify({ platform: connectPlatform?.platform, handle: handle.trim() }),
          },
        );
        if (response.verification) {
          saveVerificationCode({
            challengeId: response.verification.challenge_id,
            code: response.verification.code,
            handle: response.verification.handle,
            profileUrl: response.verification.profile_url,
            expiresAt: response.verification.expires_at,
          });
          setConnectPlatform(null);
          router.push("/integrations/verify");
          return;
        }
      }
      toast(t("integrations.accountSaved"));
      setConnectPlatform(null);
      refresh();
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(Object.values(err.fields)[0]?.[0] ?? err.message);
      } else {
        setFormError(t("errors.generic"));
      }
    } finally {
      setBusy(false);
    }
  }

  async function syncAccount(account: Integration) {
    setSyncing(account.id);
    try {
      const response = await api<{ record: SyncRecord; account: Integration }>(`/integrations/${account.id}/sync/`, { method: "POST" });
      toast(t("integrations.syncSuccess", { created: response.record.problems_created, updated: response.record.problems_updated }));
      refresh();
    } catch (err) {
      toast(err instanceof Error ? err.message : t("integrations.syncFailed"), "error");
      refresh();
    } finally {
      setSyncing(null);
    }
  }

  async function disconnect() {
    if (!removeTarget) return;
    setRemoveBusy(true);
    try {
      await api(`/integrations/${removeTarget.id}/`, { method: "DELETE" });
      toast(t("integrations.accountRemoved"));
      setRemoveTarget(null);
      refresh();
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setRemoveBusy(false);
    }
  }

  async function runImport(event: React.FormEvent) {
    event.preventDefault();
    if (!importAccount) return;
    setImportError("");
    let parsed: unknown;
    try {
      parsed = JSON.parse(importText);
    } catch {
      setImportError(t("errors.invalidJson"));
      return;
    }
    const items = Array.isArray(parsed) ? parsed : (parsed as { items?: unknown }).items;
    if (!Array.isArray(items) || items.length === 0) {
      setImportError(t("errors.invalidJson"));
      return;
    }
    setBusy(true);
    try {
      const response = await api<{ result: { created: number; updated: number } }>(`/integrations/${importAccount.id}/import_data/`, {
        method: "POST",
        body: JSON.stringify({ items }),
      });
      toast(t("integrations.importSuccess", { created: response.result.created, updated: response.result.updated }));
      setImportAccount(null);
      setImportText("");
      refresh();
    } catch (err) {
      setImportError(err instanceof Error ? err.message : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  if (accounts.loading && catalog.loading) return <div className="page-container"><PageSkeleton /></div>;

  if (accounts.error && !accounts.data) {
    return (
      <div className="page-container">
        <div className="card mx-auto max-w-xl p-8 text-center">
          <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
          <p className="muted mt-2 text-xs">{accounts.error}</p>
          <button className="btn btn-primary mt-4" onClick={() => void accounts.reload()}>{t("common.retry")}</button>
        </div>
      </div>
    );
  }

  const items = catalog.data ?? [];
  const statusTone = { connected: "green", pending: "amber", error: "red", disconnected: "gray" } as const;

  return (
    <div className="page-container">
      <div>
        <p className="eyebrow">{t("nav.account")}</p>
        <h1 className="page-title mt-2">{t("integrations.title")}</h1>
        <p className="text2 mt-1.5 max-w-2xl text-sm">{t("integrations.subtitle")}</p>
      </div>

      <div className="card mt-6 border p-4" style={{ borderColor: "var(--green-border)", background: "var(--green-soft)" }}>
        <div className="flex items-start gap-2.5">
          <CheckCircle2 size={16} className="mt-0.5 shrink-0" style={{ color: "var(--accent)" }} />
          <div>
            <p className="text-xs font-semibold">{t("integrations.supportedTitle")}</p>
            <p className="text2 mt-1 text-[11px] leading-5">{t("integrations.codeforcesNote")}</p>
            <p className="text2 mt-1 text-[11px] leading-5">{t("integrations.manualNote")}</p>
          </div>
        </div>
      </div>

      <div className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {items.map((item) => {
          const account = byPlatform.get(item.platform);
          return (
            <article key={item.platform} className="card card-hover flex h-full flex-col p-5">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-3">
                  <span className="grid h-10 w-10 place-items-center rounded-xl text-xs font-bold" style={{ background: "var(--green-soft)", color: item.color }}>
                    {item.label.slice(0, 2).toUpperCase()}
                  </span>
                  <div>
                    <h2 className="text-sm font-semibold">{item.label}</h2>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {item.official_api ? <Badge tone="green">{t("integrations.officialApi")}</Badge> : <Badge tone="gray">{t("integrations.noOfficialApi")}</Badge>}
                    </div>
                  </div>
                </div>
                {account && (
                  <span className="flex items-center gap-1">
                    {account.verified && <Badge tone="green">{t("verify.verified")}</Badge>}
                    <Badge tone={statusTone[account.status]}>{t(`integrations.status.${account.status}`)}</Badge>
                  </span>
                )}
              </div>

              <p className="muted mt-3 text-[11px] leading-5">{t(`integrations.note.${item.platform}`)}</p>

              {account ? (
                <div className="mt-4 flex flex-1 flex-col gap-3">
                  <div className="surface-inset p-3 text-[11px]">
                    <div className="flex items-center justify-between gap-2">
                      <span className="muted">{t("integrations.handle")}</span>
                      <span className="font-semibold">{account.handle}</span>
                    </div>
                    <div className="mt-1.5 flex items-center justify-between gap-2">
                      <span className="muted">{t("integrations.lastSync")}</span>
                      <span>{account.last_synced_at ? formatRelative(account.last_synced_at, language) : t("integrations.never")}</span>
                    </div>
                    {account.metadata.rating ? (
                      <div className="mt-1.5 flex items-center justify-between gap-2">
                        <span className="muted">{t("integrations.stats.rating")}</span>
                        <span>{formatNumber(Number(account.metadata.rating), language)}{account.metadata.max_rating ? ` / ${formatNumber(Number(account.metadata.max_rating), language)}` : ""}</span>
                      </div>
                    ) : null}
                    {typeof account.metadata.manual_solved_total === "number" ? (
                      <div className="mt-1.5 flex items-center justify-between gap-2">
                        <span className="muted">{t("integrations.profileSolvedTotal")}</span>
                        <span>{formatNumber(account.metadata.manual_solved_total, language)}</span>
                      </div>
                    ) : null}
                    {item.platform === "codeforces" && !account.verified && (
                      <p className="mt-2 flex items-start gap-1.5 text-[10px]" style={{ color: "var(--warning, #d8a23a)" }}>
                        <AlertTriangle size={11} className="mt-0.5 shrink-0" /> {t("integrations.unverifiedWarning")}
                      </p>
                    )}
                    {account.last_error && (
                      <p className="mt-2 flex items-start gap-1.5 text-[10px]" style={{ color: "var(--error)" }}>
                        <AlertTriangle size={11} className="mt-0.5 shrink-0" /> {account.last_error}
                      </p>
                    )}
                  </div>

                  <div className="mt-auto flex flex-wrap gap-1.5 pt-1">
                    {item.sync && (
                      <button className="btn btn-secondary btn-sm" onClick={() => void syncAccount(account)} disabled={syncing === account.id}>
                        <RefreshCw size={12} className={syncing === account.id ? "spin" : ""} /> {syncing === account.id ? t("integrations.syncing") : t("integrations.syncNow")}
                      </button>
                    )}
                    <button className="btn btn-outline btn-sm" onClick={() => { setImportAccount(account); setImportText(""); setImportError(""); }} disabled={!item.manual_import}>
                      <Upload size={12} /> {t("integrations.manualImport")}
                    </button>
                    <button className="btn btn-ghost btn-sm" onClick={() => openConnect(item)}><Settings2 size={12} /> {t("common.edit")}</button>
                    {item.platform === "codeforces" && (
                      <Link href="/integrations/verify" className="btn btn-outline btn-sm">
                        <ShieldCheck size={12} /> {account.verified ? t("verify.verified") : t("verify.title")}
                      </Link>
                    )}
                    <button className="btn btn-ghost btn-sm" onClick={() => setRemoveTarget(account)} aria-label={t("integrations.confirmDisconnect")}><Unplug size={12} /></button>
                  </div>
                </div>
              ) : (
                <div className="mt-auto pt-5">
                  <button className="btn btn-primary w-full" onClick={() => openConnect(item)}>
                    <Plug size={14} /> {t("integrations.connect")}
                  </button>
                </div>
              )}
            </article>
          );
        })}
      </div>

      {(accounts.data?.results.length ?? 0) > 0 && (
        <section className="card mt-5 p-5">
          <h2 className="section-title">{t("integrations.records")}</h2>
          <div className="mt-3 space-y-3">
            {accounts.data?.results.map((account) => (
              <div key={account.id} className="flex flex-wrap items-center gap-2 border-b pb-3 text-xs last:border-0 last:pb-0" style={{ borderColor: "var(--line)" }}>
                <span className="font-medium">{account.platform_label}</span>
                <span className="muted">· {account.last_sync ? formatDateTime(account.last_sync.created_at, language) : t("integrations.never")}</span>
                {account.last_sync && (
                  <>
                    <span className={account.last_sync.status === "success" ? "badge badge-green" : "badge badge-red"}>{t(`integrations.syncStatus.${account.last_sync.status}`)}</span>
                    <span className="muted">{account.last_sync.message}</span>
                  </>
                )}
                <button className="link-green ms-auto text-[10px]" onClick={() => setRecordsAccount(account)}>{t("common.detail")}</button>
              </div>
            ))}
          </div>
        </section>
      )}

      <Modal
        open={Boolean(connectPlatform)}
        onClose={() => setConnectPlatform(null)}
        title={`${t("integrations.connect")} · ${connectPlatform?.label ?? ""}`}
        description={connectPlatform?.note}
        size="sm"
        footer={
          <>
            <button className="btn btn-outline" onClick={() => setConnectPlatform(null)} type="button">{t("common.cancel")}</button>
            <button className="btn btn-primary" form="integration-form" disabled={busy}>
              {busy ? <Loader2 size={14} className="spin" /> : null} {editingAccount ? t("common.save") : t("integrations.connect")}
            </button>
          </>
        }
      >
        <form id="integration-form" onSubmit={(event) => void saveAccount(event)} className="space-y-4">
          <Field label={t("integrations.handle")} hint={t("integrations.handleHint")} error={formError} htmlFor="platform-handle">
            <input id="platform-handle" className="input" value={handle} onChange={(event) => setHandle(event.target.value)} placeholder="your-handle" required />
          </Field>
          {editingAccount?.platform === "codeforces" && (
            <Field label={t("integrations.profileSolvedTotal")} hint={t("integrations.profileSolvedTotalHint")} htmlFor="profile-solved-total">
              <input
                id="profile-solved-total"
                className="input"
                type="number"
                min={0}
                max={100000}
                inputMode="numeric"
                value={profileTotal}
                onChange={(event) => setProfileTotal(event.target.value)}
                placeholder="535"
              />
            </Field>
          )}
          {connectPlatform?.platform === "codeforces" && !editingAccount && (
            <p className="text-[10.5px] leading-5" style={{ color: "var(--warning, #d8a23a)" }}>
              {t("integrations.unverifiedWarning")}
            </p>
          )}
          {connectPlatform?.docs && (
            <a href={connectPlatform.docs} target="_blank" rel="noreferrer noopener" className="link-green flex items-center gap-1.5 text-[11px]">
              <ExternalLink size={12} /> {connectPlatform.label}
            </a>
          )}
        </form>
      </Modal>

      <Modal
        open={Boolean(importAccount)}
        onClose={() => setImportAccount(null)}
        title={`${t("integrations.manualImport")} · ${importAccount?.platform_label ?? ""}`}
        description={t("integrations.importHint")}
        size="lg"
        footer={
          <>
            <button className="btn btn-outline" onClick={() => setImportAccount(null)} type="button">{t("common.cancel")}</button>
            <button className="btn btn-primary" form="import-form" disabled={busy}>
              {busy ? <Loader2 size={14} className="spin" /> : null} {t("integrations.import")}
            </button>
          </>
        }
      >
        <form id="import-form" onSubmit={(event) => void runImport(event)} className="space-y-3">
          <textarea
            className="textarea font-mono text-[11px]"
            style={{ minHeight: 220 }}
            value={importText}
            onChange={(event) => setImportText(event.target.value)}
            placeholder={t("integrations.importPlaceholder")}
            required
          />
          {importError && <p className="field-error">{importError}</p>}
        </form>
      </Modal>

      <Modal
        open={Boolean(recordsAccount)}
        onClose={() => setRecordsAccount(null)}
        title={t("integrations.records")}
        size="md"
        footer={<button className="btn btn-outline" onClick={() => setRecordsAccount(null)}>{t("common.close")}</button>}
      >
        <SyncRecords account={recordsAccount} />
      </Modal>

      <ConfirmDialog
        open={Boolean(removeTarget)}
        title={t("common.delete")}
        message={t("integrations.confirmDisconnect")}
        onCancel={() => setRemoveTarget(null)}
        onConfirm={() => void disconnect()}
        busy={removeBusy}
      />
    </div>
  );
}

function SyncRecords({ account }: { account: Integration | null }) {
  const { t, language } = useI18n();
  const records = useApiResource<SyncRecord[]>(account ? `/integrations/${account.id}/records/` : null);
  if (!account) return null;
  if (records.loading) return <p className="muted text-xs">{t("common.loading")}</p>;
  if (!records.data || records.data.length === 0) {
    return (
      <EmptyState title={t("integrations.noRecords")} body={t("integrations.autoSyncHint")} icon={<CloudDownload size={18} />} />
    );
  }
  return (
    <ul className="space-y-2">
      {records.data.map((record) => (
        <li key={record.id} className="surface-inset flex flex-wrap items-center gap-2 p-3 text-[11px]">
          <span className={record.status === "success" ? "badge badge-green" : record.status === "failed" ? "badge badge-red" : "badge badge-amber"}>{t(`integrations.syncStatus.${record.status}`)}</span>
          <span className="text2 flex-1">{record.message}</span>
          <span className="muted">{formatDateTime(record.created_at, language)}</span>
          <span className="muted">
            +{formatNumber(record.problems_created, language)} / ~{formatNumber(record.problems_updated, language)}
            {record.contests_synced ? ` · ${formatNumber(record.contests_synced, language)} ${t("nav.contests").toLowerCase()}` : ""}
          </span>
        </li>
      ))}
    </ul>
  );
}
