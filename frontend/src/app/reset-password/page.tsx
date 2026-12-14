"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { AuthError, AuthShell } from "@/components/auth/AuthShell";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function ResetPasswordPage() {
  const { t } = useI18n();
  const [uid, setUid] = useState("");
  const [token, setToken] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    setUid(params.get("uid") ?? "");
    setToken(params.get("token") ?? "");
  }, []);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    if (password.length < 10) { setError(t("errors.passwordLength")); return; }
    if (password !== confirm) { setError(t("errors.passwordMismatch")); return; }
    setBusy(true);
    try {
      const response = await api<{ detail: string }>("/auth/password-reset/confirm/", {
        method: "POST",
        body: JSON.stringify({ uid, token, new_password: password }),
      });
      setMessage(response.detail || t("auth.resetDone"));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  const invalid = !uid || !token;

  return (
    <AuthShell>
      <div>
        <h1 className="text-3xl font-bold tracking-tight">{t("auth.resetTitle")}</h1>
        {invalid ? (
          <div className="mt-5">
            <AuthError message={t("errors.generic")} />
            <Link href="/forgot-password" className="link-green mt-4 inline-block text-sm">{t("auth.sendReset")}</Link>
          </div>
        ) : message ? (
          <div className="mt-5 space-y-4">
            <p className="rounded-lg px-3 py-2 text-xs leading-5" style={{ background: "var(--green-soft)", color: "var(--green)" }}>{message}</p>
            <Link href="/login" className="btn btn-primary w-full">{t("auth.signIn")}</Link>
          </div>
        ) : (
          <form onSubmit={submit} className="mt-7 space-y-4">
            <div>
              <label className="label" htmlFor="password">{t("auth.newPassword")}</label>
              <input id="password" className="input" type="password" required minLength={10} value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="new-password" />
            </div>
            <div>
              <label className="label" htmlFor="confirm">{t("common.confirm")}</label>
              <input id="confirm" className="input" type="password" required minLength={10} value={confirm} onChange={(event) => setConfirm(event.target.value)} autoComplete="new-password" />
            </div>
            <AuthError message={error} />
            <button className="btn btn-primary btn-lg w-full" disabled={busy}>
              {busy ? <Loader2 size={16} className="spin" /> : null} {t("auth.resetSubmit")}
            </button>
          </form>
        )}
      </div>
    </AuthShell>
  );
}
