"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Eye, EyeOff, Loader2 } from "lucide-react";
import { AuthError, AuthShell } from "@/components/auth/AuthShell";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { useModules } from "@/lib/modules";

export default function LoginPage() {
  const { t } = useI18n();
  const { user, login } = useAuth();
  const { loading: modulesLoading, defaultRoute } = useModules();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (user && !modulesLoading) router.replace(defaultRoute);
  }, [user, modulesLoading, defaultRoute, router]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("registered") === "1") setNotice(t("auth.registered"));
    const registeredEmail = params.get("email");
    if (registeredEmail) setEmail(registeredEmail);
  }, [t]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await login(email.trim().toLowerCase(), password);
      router.replace(defaultRoute);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell>
      <div>
        <p className="eyebrow">{t("auth.signIn")}</p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight">{t("auth.welcomeBack")}</h1>
        <p className="text2 mt-2 text-sm">{t("auth.signInSubtitle")}</p>

        <form onSubmit={submit} className="mt-7 space-y-4" noValidate>
          <div>
            <label className="label" htmlFor="email">{t("auth.email")}</label>
            <input id="email" className="input" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" />
          </div>
          <div>
            <div className="flex items-center justify-between">
              <label className="label" htmlFor="password">{t("auth.password")}</label>
              <Link href="/forgot-password" className="link-green mb-1.5 text-[11px]">{t("auth.forgot")}</Link>
            </div>
            <div className="relative">
              <input id="password" className="input pe-10" type={showPassword ? "text" : "password"} autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} placeholder="••••••••••" />
              <button type="button" className="absolute end-2 top-1/2 -translate-y-1/2 p-1.5 text-[var(--muted)]" onClick={() => setShowPassword((value) => !value)} aria-label={showPassword ? "Hide password" : "Show password"}>
                {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
            </div>
          </div>
          {notice && <p className="rounded-lg px-3 py-2 text-xs" style={{ background: "var(--green-soft)", color: "var(--green)" }}>{notice}</p>}
          <AuthError message={error} />
          <button className="btn btn-primary btn-lg w-full" disabled={busy}>
            {busy ? <><Loader2 size={16} className="spin" /> {t("auth.signingIn")}</> : t("auth.signIn")}
          </button>
        </form>

        <p className="muted mt-6 text-center text-xs">
          {t("auth.noAccount")} <Link href="/register" className="link-green">{t("auth.signUp")}</Link>
        </p>
      </div>
    </AuthShell>
  );
}
