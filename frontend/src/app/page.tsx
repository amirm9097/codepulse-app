"use client";

import Link from "next/link";
import {
  Activity,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Goal,
  Languages,
  ListChecks,
  Moon,
  Plug,
  Sun,
  Swords,
} from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { useTheme } from "@/lib/theme";
import { LanguageSwitcher } from "@/components/shell/LanguageSwitcher";
import { DownloadSection } from "@/components/DownloadSection";

const FEATURES = [
  { icon: Plug, title: "landing.f1.title", body: "landing.f1.body" },
  { icon: BarChart3, title: "landing.f2.title", body: "landing.f2.body" },
  { icon: ListChecks, title: "landing.f3.title", body: "landing.f3.body" },
  { icon: Swords, title: "landing.f4.title", body: "landing.f4.body" },
  { icon: Goal, title: "landing.f5.title", body: "landing.f5.body" },
  { icon: Languages, title: "landing.f6.title", body: "landing.f6.body" },
];

export default function HomePage() {
  const { t } = useI18n();
  const { resolved, toggle } = useTheme();

  return (
    <div className="app-bg" style={{ background: "var(--hero-grad), var(--bg)" }}>
      <header className="sticky top-0 z-30 border-b backdrop-blur-xl" style={{ borderColor: "var(--line)", background: "color-mix(in srgb, var(--bg) 82%, transparent)" }}>
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-2 px-5 md:px-8">
          <Link href="/" aria-label={t("app.name")} className="flex items-center gap-2.5">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl text-white" style={{ background: "linear-gradient(140deg, var(--accent), var(--green))" }}>
              <Activity size={18} />
            </span>
            <span className="hidden text-sm font-bold tracking-tight sm:inline">{t("app.name")}</span>
          </Link>
          <div className="flex items-center gap-1.5">
            <LanguageSwitcher compact />
            <button className="icon-btn" onClick={toggle} aria-label={t("theme.toggle")}>
              {resolved === "dark" ? <Sun size={15} /> : <Moon size={15} />}
            </button>
            <div className="hidden sm:block">
              <Link href="/login" className="btn btn-ghost">{t("auth.signIn")}</Link>
            </div>
            <Link href="/register" className="btn btn-primary">{t("auth.signUp")}</Link>
          </div>
        </div>
      </header>

      <main>
        <section className="mx-auto grid max-w-7xl items-center gap-12 px-5 pb-16 pt-14 md:px-8 md:pb-24 md:pt-20 lg:grid-cols-[1.05fr_0.95fr]">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border px-3.5 py-1.5 text-[11px]" style={{ borderColor: "var(--green-border)", background: "var(--green-soft)", color: "var(--accent)" }}>
              <span className="h-1.5 w-1.5 rounded-full" style={{ background: "var(--accent)" }} />
              {t("landing.badge")}
            </div>
            <h1 className="mt-6 text-[2.6rem] font-bold leading-[1.06] tracking-[-0.035em] sm:text-6xl lg:text-[4.1rem]">
              {t("landing.headline")}
              <br />
              <span style={{ color: "var(--accent)" }}>{t("landing.headlineAccent")}</span>
            </h1>
            <p className="text2 mt-6 max-w-xl text-[15px] leading-7">{t("landing.subtitle")}</p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link href="/register" className="btn btn-primary btn-lg">
                {t("landing.cta")} <ArrowRight size={16} className="rtl-flip" />
              </Link>
              <Link href="/login" className="btn btn-outline btn-lg">{t("landing.secondary")}</Link>
            </div>
            <div className="muted mt-8 flex flex-wrap gap-x-6 gap-y-2 text-xs">
              {[t("landing.point1"), t("landing.point2"), t("landing.point3")].map((item) => (
                <span key={item} className="flex items-center gap-1.5"><CheckCircle2 size={13} style={{ color: "var(--accent)" }} /> {item}</span>
              ))}
            </div>
          </div>

          <div className="relative">
            <div className="card glow p-5 shadow-2xl md:p-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="eyebrow">{t("overview.heatmap")}</p>
                  <p className="mt-1 text-sm font-semibold">{t("overview.weekly")}</p>
                </div>
                <span className="badge badge-green">{t("landing.liveData")}</span>
              </div>
              <div className="mt-5 grid grid-cols-3 gap-3">
                {[
                  { label: t("overview.solved"), value: "312" },
                  { label: t("overview.rating"), value: "1483" },
                  { label: t("overview.streak"), value: "17" },
                ].map((item) => (
                  <div key={item.label} className="surface-inset p-3">
                    <p className="muted text-[9px]">{item.label}</p>
                    <p className="mt-1 text-lg font-bold tracking-tight">{item.value}</p>
                  </div>
                ))}
              </div>
              <div className="surface-inset mt-3 p-4">
                <div className="flex items-center justify-between text-[10px]">
                  <span className="muted">{t("overview.ratingProgression")}</span>
                  <span style={{ color: "var(--accent)" }}>▲ 12.4%</span>
                </div>
                <div className="mt-4 flex h-24 items-end gap-1.5" aria-hidden="true">
                  {[28, 42, 36, 52, 46, 61, 57, 70, 65, 78, 84, 96].map((height, index) => (
                    <div key={index} className="flex-1 rounded-t-sm" style={{ height: `${height}%`, background: index > 8 ? "var(--accent)" : "var(--green-soft2)" }} />
                  ))}
                </div>
              </div>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <div className="surface-inset p-3.5">
                  <p className="muted text-[9px]">{t("overview.topicMastery")}</p>
                  <div className="mt-3 space-y-2">
                    {[["DP", 72], ["Graphs", 54], ["Greedy", 81]].map(([topic, width]) => (
                      <div key={String(topic)}>
                        <div className="flex justify-between text-[9px]"><span>{topic}</span><span className="muted">{width}%</span></div>
                        <div className="progress mt-1 h-1.5"><span style={{ width: `${width}%` }} /></div>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="surface-inset p-3.5">
                  <p className="muted text-[9px]">{t("overview.upcoming")}</p>
                  <div className="mt-3 flex items-center gap-2.5">
                    <span className="grid h-8 w-8 place-items-center rounded-lg text-[9px] font-bold" style={{ background: "var(--green-soft)", color: "var(--accent)" }}>CF</span>
                    <div>
                      <p className="text-[10px] font-semibold">Codeforces Round</p>
                      <p className="muted text-[9px]">{t("contests.countdown")} {t("landing.sampleCountdown")}</p>
                    </div>
                  </div>
                </div>
              </div>
              <p className="muted mt-4 text-center text-[9px]">{t("landing.illustration")}</p>
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-5 py-16 md:px-8">
          <div className="max-w-2xl">
            <p className="eyebrow">{t("landing.featuresTitle")}</p>
            <h2 className="mt-3 text-3xl font-bold tracking-tight md:text-4xl">{t("landing.featuresSubtitle")}</h2>
          </div>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feature) => (
              <article key={feature.title} className="card card-hover p-6">
                <span className="grid h-10 w-10 place-items-center rounded-xl" style={{ background: "var(--green-soft)", color: "var(--accent)" }}>
                  <feature.icon size={19} />
                </span>
                <h3 className="mt-4 text-sm font-semibold">{t(feature.title)}</h3>
                <p className="text2 mt-2 text-xs leading-6">{t(feature.body)}</p>
              </article>
            ))}
          </div>
        </section>

        <DownloadSection />

        <section className="mx-auto max-w-7xl px-5 pb-20 md:px-8">
          <div className="card glow flex flex-col items-center justify-between gap-6 p-8 text-center md:flex-row md:text-start">
            <div>
              <h2 className="text-2xl font-bold tracking-tight">{t("app.tagline")}</h2>
              <p className="text2 mt-2 text-sm">{t("landing.subtitle")}</p>
            </div>
            <Link href="/register" className="btn btn-primary btn-lg shrink-0">
              {t("landing.cta")} <ArrowRight size={16} className="rtl-flip" />
            </Link>
          </div>
        </section>
      </main>

      <footer className="border-t py-7" style={{ borderColor: "var(--line)" }}>
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-3 px-5 text-[11px] md:flex-row md:px-8">
          <p className="muted">{t("landing.footer")}</p>
          <p className="muted">© {new Date().getFullYear()} CODEPULSE</p>
        </div>
      </footer>
    </div>
  );
}
