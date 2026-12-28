"use client";

import Link from "next/link";
import { ArrowRight, CalendarClock, Flame, Goal, TrendingUp } from "lucide-react";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useModules } from "@/lib/modules";
import { formatDate, formatNumber } from "@/lib/format";
import type { WeeklySummary } from "@/lib/types";

function signed(value: number, language: "en" | "fa"): string {
  const formatted = formatNumber(Math.abs(value), language);
  if (value > 0) return `+${formatted}`;
  if (value < 0) return `−${formatted}`;
  return formatted;
}

export function WeeklySummaryCard() {
  const { t, language } = useI18n();
  const { isEnabled } = useModules();
  const { data, error, loading, reload } = useApiResource<WeeklySummary>("/analytics/weekly-summary/");

  if (loading) return null;

  if (error) {
    return (
      <section className="card mt-5 p-5">
        <div className="flex items-center justify-between gap-2">
          <h2 className="section-title">{t("summary.title")}</h2>
          <button className="link-green text-[10px]" onClick={() => void reload()}>{t("common.retry")}</button>
        </div>
        <p className="muted mt-2 text-xs">{error}</p>
      </section>
    );
  }

  if (!data) return null;

  const ratingChange = data.rating.change;
  const stats = [
    {
      label: t("summary.solved"),
      value: formatNumber(data.solved, language),
      hint: data.change === 0
        ? t("summary.sameAsLast")
        : t("summary.changeVsLast", { count: signed(data.change, language) }),
      icon: Flame,
      tone: "var(--accent)",
    },
    {
      label: t("summary.ratingChange"),
      value: ratingChange === null ? "—" : signed(ratingChange, language),
      hint: data.rating.end !== null ? t("summary.ratingNow", { rating: formatNumber(data.rating.end, language) }) : "",
      icon: TrendingUp,
      tone: "var(--violet)",
    },
    {
      label: t("summary.contests"),
      value: formatNumber(data.contests.count, language),
      hint: data.contests.best_rank ? `#${formatNumber(data.contests.best_rank, language)}` : "",
      icon: CalendarClock,
      tone: "var(--cyan)",
    },
    {
      label: t("summary.activeDays"),
      value: formatNumber(data.active_days, language),
      hint: data.acceptance !== null ? `${formatNumber(data.acceptance, language)}%` : "",
      icon: Goal,
      tone: "var(--amber)",
    },
  ];

  return (
    <section className="card mt-5 p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="section-title">{t("summary.title")}</h2>
          <p className="muted mt-0.5 text-[11px]">
            {t("summary.weekOf", {
              start: formatDate(data.start, language, { month: "short", day: "numeric" }),
              end: formatDate(data.end, language, { month: "short", day: "numeric" }),
            })}
          </p>
        </div>
        {isEnabled("recaps") && (
          <Link href="/recaps" className="link-green flex items-center gap-1 text-[11px]">
            {t("summary.openRecaps")} <ArrowRight size={11} className="rtl-flip" />
          </Link>
        )}
      </div>

      <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {stats.map((item) => (
          <div key={item.label} className="surface-inset p-3">
            <div className="flex items-center gap-2 text-[var(--muted)]">
              <span
                className="grid h-6 w-6 shrink-0 place-items-center rounded-md"
                style={{ background: `color-mix(in srgb, ${item.tone} 18%, transparent)`, color: item.tone }}
              >
                <item.icon size={12} />
              </span>
              <p className="truncate text-[10.5px] font-medium">{item.label}</p>
            </div>
            <p className="mt-2 text-xl font-semibold leading-none tracking-[-0.02em]">{item.value}</p>
            {item.hint && <p className="mt-1.5 truncate text-[10px] text-[var(--muted)]">{item.hint}</p>}
          </div>
        ))}
      </div>

      {!data.has_data && <p className="muted mt-3 text-[11px]">{t("summary.noActivity")}</p>}

      <div className="mt-4 border-t pt-3" style={{ borderColor: "var(--line)" }}>
        <p className="mini-label">{t("summary.goals")}</p>
        {data.goals.length === 0 ? (
          <p className="muted mt-2 text-[11px]">{t("summary.noGoals")}</p>
        ) : (
          <ul className="mt-2.5 space-y-3">
            {data.goals.map((goal) => (
              <li key={goal.id}>
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="truncate font-medium">{goal.title}</span>
                  <span className="shrink-0 text-[10.5px] text-[var(--muted)]">
                    {goal.week_delta !== 0 && (
                      <span className="me-2" style={{ color: goal.week_delta > 0 ? "var(--accent)" : "var(--warning, #e8b75a)" }}>
                        {t("summary.weekGain", { count: signed(goal.week_delta, language) })}
                      </span>
                    )}
                    {formatNumber(goal.current_value, language)} / {formatNumber(goal.target_value, language)}
                  </span>
                </div>
                <div className="progress mt-1.5"><span style={{ width: `${goal.progress_percent}%` }} /></div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
