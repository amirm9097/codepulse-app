"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2, Copy, ExternalLink, Loader2, ShieldCheck } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Field } from "@/components/ui/Field";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { api } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatDateTime } from "@/lib/format";
import {
  clearVerificationCode,
  readVerificationCode,
  saveVerificationCode,
} from "@/lib/verification";
import type { VerificationChallenge, VerificationStatus } from "@/lib/types";

type StartResponse = {
  code: string;
  challenge: VerificationChallenge;
  expires_at: string;
  instructions: string[];
  profile_url: string;
};

type ConfirmResponse = {
  status: "verified" | "mismatch";
  challenge: VerificationChallenge;
  attempts_left: number | null;
  detail?: string;
  account?: { id: number };
  sync_pending?: boolean;
};

export default function VerifyPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const status = useApiResource<VerificationStatus>("/integrations/verification/");
  const [handle, setHandle] = useState("");
  const [code, setCode] = useState<string | null>(null);
  const [challenge, setChallenge] = useState<VerificationChallenge | null>(null);
  const [profileUrl, setProfileUrl] = useState("");
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!challenge || challenge.state !== "pending") return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [challenge]);

  useEffect(() => {
    const data = status.data;
    if (!data) return;
    const pending = data.challenge;
    if (pending?.state === "pending") {
      setHandle((current) => current || pending.handle);
    }
    const saved = readVerificationCode();
    if (!saved) return;
    if (pending && pending.state === "pending" && pending.id === saved.challengeId) {
      setCode(saved.code);
      setChallenge(pending);
      setHandle(pending.handle);
      setProfileUrl(saved.profileUrl);
    } else {
      clearVerificationCode();
    }
  }, [status.data]);

  const account = status.data?.account ?? null;
  const verified = Boolean(status.data?.verified || account?.metadata?.verified_at);
  const activeChallenge = challenge ?? status.data?.challenge ?? null;

  const secondsLeft = activeChallenge ? Math.max(0, Math.floor((new Date(activeChallenge.expires_at).getTime() - now) / 1000)) : 0;
  const countdown = `${String(Math.floor(secondsLeft / 60)).padStart(2, "0")}:${String(secondsLeft % 60).padStart(2, "0")}`;

  async function start(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFormError("");
    try {
      const response = await api<StartResponse>("/integrations/verification/start/", {
        method: "POST",
        body: JSON.stringify({ handle }),
      });
      setCode(response.code);
      setChallenge(response.challenge);
      setProfileUrl(response.profile_url);
      saveVerificationCode({
        challengeId: response.challenge.id,
        code: response.code,
        handle: response.challenge.handle,
        profileUrl: response.profile_url,
        expiresAt: response.expires_at || response.challenge.expires_at,
      });
      toast(t("verify.codeCreated"));
    } catch (err) {
      setFormError(err instanceof Error ? err.message : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  async function confirm() {
    if (!activeChallenge) return;
    setBusy(true);
    setFormError("");
    try {
      const response = await api<ConfirmResponse>("/integrations/verification/confirm/", {
        method: "POST",
        body: JSON.stringify({ challenge_id: activeChallenge.id }),
      });
      setChallenge(response.challenge);
      if (response.status === "verified") {
        clearVerificationCode();
        setCode(null);
        toast(t("verify.success"));
        if (response.account?.id) {
          setSyncing(true);
          api(`/integrations/${response.account.id}/sync/`, { method: "POST" })
            .catch(() => undefined)
            .finally(() => setSyncing(false));
        }
        void status.reload(true);
      } else {
        setFormError(response.detail ?? t("verify.mismatch"));
      }
    } catch (err) {
      setFormError(err instanceof Error ? err.message : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  async function restore() {
    if (!activeChallenge) return;
    try {
      await api("/integrations/verification/restored/", {
        method: "POST",
        body: JSON.stringify({ challenge_id: activeChallenge.id }),
      });
      toast(t("verify.restoredNow"));
      void status.reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    }
  }

  async function disconnect() {
    if (!account) return;
    setBusy(true);
    try {
      await api(`/integrations/${account.id}/`, { method: "DELETE" });
      toast(t("integrations.accountRemoved"));
      clearVerificationCode();
      setCode(null);
      setChallenge(null);
      void status.reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(false);
    }
  }

  async function copy() {
    if (!code) return;
    try {
      await navigator.clipboard.writeText(code);
      toast(t("verify.codeCopied"));
    } catch {
      toast(t("errors.generic"), "error");
    }
  }

  if (status.loading && !status.data) return <div className="page-container"><PageSkeleton /></div>;

  const hasPendingChallenge = activeChallenge?.state === "pending";

  return (
    <div className="page-container max-w-3xl">
      <Link href="/integrations" className="link-green text-[11px]">{t("nav.integrations")}</Link>
      <div className="mt-3">
        <p className="eyebrow">{t("nav.account")}</p>
        <h1 className="page-title mt-2">{t("verify.title")}</h1>
        <p className="text2 mt-1.5 text-sm">{t("verify.subtitle")}</p>
      </div>

      {verified && account && (
        <div className="card mt-5 flex flex-wrap items-center gap-2 p-4" style={{ borderColor: "var(--green-border)", background: "var(--green-soft)" }}>
          <ShieldCheck size={16} style={{ color: "var(--accent)" }} />
          <span className="text-xs font-semibold">{account.handle}</span>
          <Badge tone="green">{t("verify.verified")}</Badge>
          {account.metadata?.verified_at && (
            <span className="muted ms-auto text-[10px]">
              {t("verify.verifiedOn", { date: formatDateTime(String(account.metadata.verified_at), language) })}
            </span>
          )}
          {syncing && <span className="muted flex items-center gap-1 text-[10px]"><Loader2 size={10} className="spin" /> {t("integrations.syncing")}</span>}
        </div>
      )}

      {!code && !verified && (
        <form onSubmit={(event) => void start(event)} className="card mt-5 space-y-4 p-5">
          <Field
            label={t("verify.handle")}
            error={formError}
            htmlFor="cf-handle"
            hint={hasPendingChallenge ? t("verify.pendingNote") : t("integrations.handleHint")}
          >
            <input id="cf-handle" className="input" value={handle} onChange={(event) => setHandle(event.target.value)} placeholder="your-handle" required />
          </Field>
          {activeChallenge && (activeChallenge.state === "failed" || activeChallenge.state === "expired") && (
            <p className="field-error flex items-start gap-1.5">
              <AlertTriangle size={12} className="mt-0.5" /> {t(`verify.${activeChallenge.state}`)}
            </p>
          )}
          <button className="btn btn-primary" disabled={busy}>
            {busy ? <Loader2 size={14} className="spin" /> : <ShieldCheck size={14} />} {hasPendingChallenge ? t("verify.newCode") : t("verify.start")}
          </button>
        </form>
      )}

      {code && activeChallenge && (
        <section className="card mt-5 p-5">
          <p className="mini-label">{t("verify.code")}</p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <code className="surface-inset px-3 py-2 text-base font-bold tracking-widest" dir="ltr">{code}</code>
            <button className="btn btn-secondary btn-sm" onClick={() => void copy()}><Copy size={12} /> {t("verify.copy")}</button>
          </div>
          <p className="mt-3 text-[11px] leading-6">{t("verify.instructions")}</p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            {profileUrl && (
              <a href={profileUrl} target="_blank" rel="noreferrer noopener" className="btn btn-outline btn-sm">
                <ExternalLink size={12} /> {t("verify.openProfile")}
              </a>
            )}
            <span className="badge badge-amber">{t("verify.expires", { time: countdown })}</span>
          </div>
          {formError && <p className="field-error mt-3 flex items-start gap-1.5"><AlertTriangle size={12} className="mt-0.5" /> {formError}</p>}
          <div className="mt-4 flex flex-wrap gap-2">
            <button className="btn btn-primary" disabled={busy || secondsLeft === 0} onClick={() => void confirm()}>
              {busy ? <Loader2 size={14} className="spin" /> : <CheckCircle2 size={14} />} {t("verify.confirm")}
            </button>
            <button
              className="btn btn-ghost"
              disabled={busy}
              onClick={() => {
                clearVerificationCode();
                setCode(null);
                setChallenge(null);
                setFormError("");
                setHandle(activeChallenge.handle);
              }}
            >
              {t("common.cancel")}
            </button>
          </div>
        </section>
      )}

      {activeChallenge?.state === "verified" && (
        <section className="card mt-5 p-5">
          <p className="text-xs font-semibold">{t("verify.success")}</p>
          <p className="text2 mt-1.5 text-[11px] leading-5">{t("verify.restore")}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {!activeChallenge.first_name_restored && (
              <button className="btn btn-outline btn-sm" onClick={() => void restore()}>{t("verify.restored")}</button>
            )}
            {activeChallenge.first_name_restored && <Badge tone="green">{t("verify.restored")}</Badge>}
            {account && <button className="btn btn-ghost btn-sm" onClick={() => void disconnect()}>{t("verify.disconnect")}</button>}
          </div>
        </section>
      )}
    </div>
  );
}
