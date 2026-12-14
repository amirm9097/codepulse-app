"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { AuthError, AuthShell } from "@/components/auth/AuthShell";
import { ApiError, register } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function RegisterPage() {
  const { t } = useI18n();
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    if (!username.trim() || !email.trim()) {
      setError(t("errors.required"));
      return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError(t("errors.invalidEmail"));
      return;
    }
    if (password.length < 10) {
      setError(t("errors.passwordLength"));
      return;
    }
    if (password !== confirm) {
      setError(t("errors.passwordMismatch"));
      return;
    }
    setBusy(true);
    try {
      await register(username.trim(), email.trim().toLowerCase(), password);
      router.push(`/login?registered=1&email=${encodeURIComponent(email.trim().toLowerCase())}`);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(Object.values(err.fields)[0]?.[0] ?? err.message);
      } else {
        setError(err instanceof Error ? err.message : t("errors.generic"));
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell>
      <div>
        <p className="eyebrow">{t("auth.signUp")}</p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight">{t("auth.createTitle")}</h1>
        <p className="text2 mt-2 text-sm">{t("auth.createSubtitle")}</p>

        <form onSubmit={submit} className="mt-7 space-y-4" noValidate>
          <div>
            <label className="label" htmlFor="username">{t("auth.username")}</label>
            <input id="username" className="input" required minLength={3} value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="username" />
          </div>
          <div>
            <label className="label" htmlFor="email">{t("auth.email")}</label>
            <input id="email" className="input" type="email" required value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="password">{t("auth.password")}</label>
              <input id="password" className="input" type="password" required minLength={10} value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="new-password" />
            </div>
            <div>
              <label className="label" htmlFor="confirm">{t("common.confirm")}</label>
              <input id="confirm" className="input" type="password" required minLength={10} value={confirm} onChange={(event) => setConfirm(event.target.value)} autoComplete="new-password" />
            </div>
          </div>
          <p className="muted text-[10px]">{t("auth.passwordHint")}</p>
          <AuthError message={error} />
          <button className="btn btn-primary btn-lg w-full" disabled={busy}>
            {busy ? <><Loader2 size={16} className="spin" /> {t("common.loading")}</> : t("auth.signUp")}
          </button>
        </form>

        <p className="muted mt-6 text-center text-xs">
          {t("auth.haveAccount")} <Link href="/login" className="link-green">{t("auth.signIn")}</Link>
        </p>
      </div>
    </AuthShell>
  );
}
