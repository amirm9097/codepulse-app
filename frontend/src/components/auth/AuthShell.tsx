"use client";

import Link from "next/link";
import { Activity, BarChart3, ListChecks, Moon, Sun } from "lucide-react";
import type { ReactNode } from "react";
import { useI18n } from "@/lib/i18n";
import { useTheme } from "@/lib/theme";
import { LanguageSwitcher } from "@/components/shell/LanguageSwitcher";

export function AuthShell({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  const { resolved, toggle } = useTheme();
  return (
    <div className="grid min-h-screen lg:grid-cols-[1fr_0.9fr]" style={{ background: "var(--bg)" }}>
      <div className="flex flex-col px-5 py-6 sm:px-10">
        <div className="flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="grid h-9 w-9 place-items-center rounded-xl text-white" style={{ background: "linear-gradient(140deg, var(--accent), var(--green))" }}>
              <Activity size={18} />
            </span>
            <span className="text-sm font-bold tracking-tight">{t("app.name")}</span>
          </Link>
          <div className="flex items-center gap-1.5">
            <LanguageSwitcher compact />
            <button className="icon-btn" onClick={toggle} aria-label={t("theme.toggle")}>
              {resolved === "dark" ? <Sun size={15} /> : <Moon size={15} />}
            </button>
          </div>
        </div>
        <div className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-[390px]">{children}</div>
        </div>
        <p className="muted text-center text-[10px]">{t("app.tagline")}</p>
      </div>

      <div className="relative hidden overflow-hidden border-s lg:block" style={{ borderColor: "var(--line)", background: "var(--hero-grad), var(--bg2)" }}>
        <div className="relative flex h-full flex-col justify-center px-14">
          <p className="eyebrow">{t("landing.badge")}</p>
          <h2 className="mt-4 max-w-md text-4xl font-bold leading-[1.15] tracking-tight">
            {t("landing.headline")} <span style={{ color: "var(--accent)" }}>{t("landing.headlineAccent")}</span>
          </h2>
          <p className="text2 mt-4 max-w-md text-sm leading-7">{t("landing.subtitle")}</p>

          <div className="card glow mt-10 max-w-md p-5">
            <div className="flex items-center justify-between">
              <p className="text-xs font-semibold">{t("overview.ratingProgression")}</p>
              <span className="badge badge-green">▲</span>
            </div>
            <div className="mt-5 flex h-28 items-end gap-2" aria-hidden="true">
              {[22, 34, 28, 46, 41, 58, 52, 66, 74, 69, 82, 91].map((height, index) => (
                <div
                  key={index}
                  className="flex-1 rounded-t"
                  style={{ height: `${height}%`, background: index > 8 ? "var(--accent)" : "var(--green-soft2)" }}
                />
              ))}
            </div>
            <div className="mt-5 grid grid-cols-3 gap-3 border-t pt-4 text-center" style={{ borderColor: "var(--line)" }}>
              {[
                { icon: BarChart3, label: t("auth.feature1") },
                { icon: Activity, label: t("auth.feature2") },
                { icon: ListChecks, label: t("auth.feature3") },
              ].map((item) => (
                <div key={item.label} className="flex flex-col items-center gap-1.5">
                  <item.icon size={14} style={{ color: "var(--accent)" }} />
                  <span className="muted text-[9px] leading-3">{item.label}</span>
                </div>
              ))}
            </div>
          </div>
          <p className="muted mt-8 text-[11px]">{t("landing.footer")}</p>
        </div>
      </div>
    </div>
  );
}

export function AuthError({ message }: { message: string }) {
  if (!message) return null;
  return (
    <p role="alert" className="mt-4 rounded-lg border px-3 py-2 text-xs leading-5" style={{ borderColor: "rgba(241,108,114,.3)", background: "rgba(241,108,114,.08)", color: "var(--error)" }}>
      {message}
    </p>
  );
}
