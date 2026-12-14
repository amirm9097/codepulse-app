"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowLeft, Loader2 } from "lucide-react";
import { AuthError, AuthShell } from "@/components/auth/AuthShell";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function ForgotPasswordPage() {
  const { t } = useI18n();
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const response = await api<{ detail: string }>("/auth/password-reset/", {
        method: "POST",
        body: JSON.stringify({ email: email.trim() }),
      });
      setMessage(response.detail || t("auth.resetSent"));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell>
      <div>
        <Link href="/login" className="muted flex items-center gap-1.5 text-xs hover:text-[var(--text)]">
          <ArrowLeft size={13} className="rtl-flip" /> {t("auth.signIn")}
        </Link>
        <h1 className="mt-6 text-3xl font-bold tracking-tight">{t("auth.resetTitle")}</h1>
        <p className="text2 mt-2 text-sm leading-6">{t("auth.resetSubtitle")}</p>
        <form onSubmit={submit} className="mt-7 space-y-4">
          <div>
            <label className="label" htmlFor="email">{t("auth.email")}</label>
            <input id="email" className="input" type="email" required value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" />
          </div>
          {message && <p className="rounded-lg px-3 py-2 text-xs leading-5" style={{ background: "var(--green-soft)", color: "var(--green)" }}>{message}</p>}
          <AuthError message={error} />
          <button className="btn btn-primary btn-lg w-full" disabled={busy}>
            {busy ? <Loader2 size={16} className="spin" /> : null} {t("auth.sendReset")}
          </button>
        </form>
      </div>
    </AuthShell>
  );
}
