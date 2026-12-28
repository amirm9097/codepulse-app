"use client";

import { useMemo, useState, type CSSProperties } from "react";
import { Flame, Snowflake, Trophy } from "lucide-react";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { api } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatDate, formatNumber } from "@/lib/format";
import type { StreakCalendar, StreakDay } from "@/lib/types";

function dayCellClass(day: StreakDay): string {
  const base = "grid h-4 w-4 place-items-center rounded-[4px] border text-[9px] sm:h-5 sm:w-5";
  if (day.frozen) return `${base} border-transparent`;
  if (day.count > 0) return `${base} border-transparent text-[#06301f]`;
  if (day.future) return `${base} opacity-40`;
  if (day.freezeable) return `${base} cursor-pointer border-dashed hover:border-[var(--accent)]`;
  return base;
}

function dayCellStyle(day: StreakDay): CSSProperties {
  if (day.frozen) {
    return {
      background: "color-mix(in srgb, var(--cyan, #38bdf8) 30%, transparent)",
      borderColor: "var(--cyan, #38bdf8)",
      color: "var(--cyan, #38bdf8)",
    };
  }
  if (day.count > 0) {
    const amount = day.count <= 2 ? 35 : day.count <= 5 ? 60 : 88;
    return { background: `color-mix(in srgb, var(--accent) ${amount}%, transparent)` };
  }
  return { background: "var(--elev)", borderColor: "var(--line)" };
}

export default function StreakPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const { data, error, loading, reload, setData } = useApiResource<StreakCalendar>("/analytics/streak/");
  const [busy, setBusy] = useState<string | null>(null);

  const weeks = useMemo(() => {
    if (!data) return [];
    const groups: StreakDay[][] = [];
    for (let index = 0; index < data.days.length; index += 7) {
      groups.push(data.days.slice(index, index + 7));
    }
    return groups;
  }, [data]);

  if (loading) return <div className="page-container"><PageSkeleton /></div>;

  if (error) {
    return (
      <div className="page-container">
        <div className="card mx-auto max-w-xl p-8 text-center">
          <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
          <p className="muted mt-2 text-xs">{error}</p>
          <button className="btn btn-primary mt-4" onClick={() => void reload()}>{t("common.retry")}</button>
        </div>
      </div>
    );
  }

  if (!data) return null;

  const weekdayLabels = weeks[0]?.map((day) => formatDate(day.date, language, { weekday: "short" })) ?? [];

  async function freeze(day: StreakDay) {
    if (!day.freezeable || busy) return;
    setBusy(day.date);
    try {
      const next = await api<StreakCalendar>("/analytics/streak/freeze/", {
        method: "POST",
        body: JSON.stringify({ date: day.date }),
      });
      setData(next);
      toast(t("streak.freezeSuccess", { date: formatDate(day.date, language, { month: "short", day: "numeric" }) }));
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="page-container">
      <div>
        <p className="eyebrow">{t("nav.insights")}</p>
        <h1 className="page-title mt-2">{t("streak.title")}</h1>
        <p className="text2 mt-1.5 max-w-2xl text-sm">{t("streak.subtitle")}</p>
      </div>

      <section className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <article className="card p-4">
          <div className="flex items-center justify-between gap-2">
            <p className="mini-label">{t("streak.current")}</p>
            <Flame size={15} style={{ color: "var(--amber, #e8b75a)" }} />
          </div>
          <p className="stat-value mt-2.5 text-2xl">
            {formatNumber(data.current_streak, language)}{" "}
            <span className="text-xs font-normal text-[var(--muted)]">{data.current_streak === 1 ? t("streak.day") : t("streak.days")}</span>
          </p>
        </article>
        <article className="card p-4">
          <div className="flex items-center justify-between gap-2">
            <p className="mini-label">{t("streak.longest")}</p>
            <Trophy size={15} style={{ color: "var(--accent)" }} />
          </div>
          <p className="stat-value mt-2.5 text-2xl">
            {formatNumber(data.longest_streak, language)}{" "}
            <span className="text-xs font-normal text-[var(--muted)]">{data.longest_streak === 1 ? t("streak.day") : t("streak.days")}</span>
          </p>
        </article>
        <article className="card p-4">
          <div className="flex items-center justify-between gap-2">
            <p className="mini-label">{t("streak.freezesLeft")}</p>
            <Snowflake size={15} style={{ color: "var(--cyan, #38bdf8)" }} />
          </div>
          <p className="stat-value mt-2.5 text-2xl">
            {formatNumber(data.freezes_left, language)} / {formatNumber(data.max_freezes, language)}
          </p>
          <p className="muted mt-1 text-[10px]">{t("streak.maxFreezes", { count: formatNumber(data.max_freezes, language), days: formatNumber(data.freeze_limit_days, language) })}</p>
        </article>
      </section>

      <section className="card mt-5 p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="section-title">{t("streak.gridTitle")}</h2>
            <p className="muted mt-1 text-[11px]">
              {t("streak.freezeHint", { days: formatNumber(data.freeze_window_days, language), count: formatNumber(data.freezes_left, language) })}
            </p>
          </div>
        </div>

        <div className="scroll-thin mt-5 overflow-x-auto pb-1" dir="ltr">
          <div className="inline-flex gap-2">
            <div className="grid grid-rows-7 gap-1">
              {weekdayLabels.map((label, index) => (
                <span key={`${label}-${index}`} className="flex h-4 items-center justify-end pe-1 text-[9px] text-[var(--muted)] sm:h-5">
                  {label}
                </span>
              ))}
            </div>
            <div
              className="grid gap-1"
              style={{
                gridAutoFlow: "column",
                gridTemplateRows: "repeat(7, auto)",
                gridTemplateColumns: `repeat(${weeks.length}, auto)`,
              }}
            >
              {weeks.map((week, weekIndex) =>
                week.map((day) => {
                  const title = day.future
                    ? day.date
                    : day.frozen
                      ? `${day.date} · ${t("streak.frozen")}`
                      : day.count > 0
                        ? `${day.date} · ${t("streak.solvedCount", { count: formatNumber(day.count, language) })}`
                        : day.freezeable
                          ? `${day.date} · ${t("streak.canFreeze")}`
                          : `${day.date} · ${t("streak.legendZero")}`;
                  if (day.freezeable) {
                    return (
                      <button
                        key={`${weekIndex}-${day.date}`}
                        type="button"
                        className={dayCellClass(day)}
                        style={dayCellStyle(day)}
                        title={title}
                        aria-label={title}
                        disabled={busy === day.date}
                        onClick={() => void freeze(day)}
                      />
                    );
                  }
                  return (
                    <span
                      key={`${weekIndex}-${day.date}`}
                      className={dayCellClass(day)}
                      style={dayCellStyle(day)}
                      title={title}
                    >
                      {day.frozen ? <Snowflake size={9} /> : null}
                    </span>
                  );
                }),
              )}
            </div>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3 border-t pt-3 text-[10px] text-[var(--muted)]" style={{ borderColor: "var(--line)" }}>
          <span className="flex items-center gap-1.5">
            <span className="inline-block h-3 w-3 rounded-[3px] border" style={{ background: "var(--elev)", borderColor: "var(--line)" }} />
            {t("streak.legendZero")}
          </span>
          <span className="flex items-center gap-1.5">
            <span className="inline-block h-3 w-3 rounded-[3px]" style={{ background: "color-mix(in srgb, var(--accent) 35%, transparent)" }} />
            {t("streak.legendLow")}
          </span>
          <span className="flex items-center gap-1.5">
            <span className="inline-block h-3 w-3 rounded-[3px]" style={{ background: "color-mix(in srgb, var(--accent) 60%, transparent)" }} />
            {t("streak.legendMid")}
          </span>
          <span className="flex items-center gap-1.5">
            <span className="inline-block h-3 w-3 rounded-[3px]" style={{ background: "color-mix(in srgb, var(--accent) 88%, transparent)" }} />
            {t("streak.legendHigh")}
          </span>
          <span className="flex items-center gap-1.5">
            <span className="inline-block h-3 w-3 rounded-[3px]" style={{ background: "color-mix(in srgb, var(--cyan, #38bdf8) 30%, transparent)", border: "1px solid var(--cyan, #38bdf8)" }} />
            {t("streak.legendFrozen")}
          </span>
        </div>
      </section>
    </div>
  );
}
