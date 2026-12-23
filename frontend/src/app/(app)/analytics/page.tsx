"use client";

import Link from "next/link";
import { Activity, BarChart3, Clock, Flame, Target, TrendingUp } from "lucide-react";
import { ActivityChart, DifficultyPie, Heatmap, MonthlyChart, RatingChart, TopicBars } from "@/components/lazyCharts";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { formatNumber, formatDuration } from "@/lib/format";
import type { Analytics } from "@/lib/types";

export default function AnalyticsPage() {
  const { t, language } = useI18n();
  const { data, error, loading, reload } = useApiResource<Analytics>("/analytics/");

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

  if (data.totals.tracked === 0) {
    return (
      <div className="page-container">
        <div>
          <p className="eyebrow">{t("nav.insights")}</p>
          <h1 className="page-title mt-2">{t("analytics.title")}</h1>
          <p className="text2 mt-1.5 text-sm">{t("analytics.subtitle")}</p>
        </div>
        <div className="card mt-6">
          <EmptyState
            title={t("analytics.empty")}
            body={t("overview.emptyBody")}
            icon={<BarChart3 size={22} />}
            action={<Link href="/problems?new=1" className="btn btn-primary">{t("problems.add")}</Link>}
          />
        </div>
      </div>
    );
  }

  const kpis = [
    { label: t("analytics.acceptance"), value: data.acceptance_rate !== null ? `${formatNumber(data.acceptance_rate, language)}%` : "—", icon: Target },
    { label: t("analytics.solvedTotal"), value: formatNumber(data.totals.solved, language), icon: TrendingUp },
    { label: t("analytics.attempts"), value: formatNumber(data.totals.solved + data.totals.attempted, language), icon: Activity },
    { label: t("analytics.avgTime"), value: formatDuration(data.solving_time.average, language), icon: Clock },
    { label: t("analytics.medianTime"), value: formatDuration(data.solving_time.median, language), icon: Clock },
    { label: t("analytics.reviewsCompleted"), value: formatNumber(data.totals.reviews_completed, language), icon: Flame },
  ];

  function insightText(insight: Analytics["insights"][number]): string {
    if (insight.kind === "average_time") return t("analytics.averageTimeText", { minutes: formatNumber(insight.minutes, language) });
    if (insight.kind === "reviews_due") return t("analytics.reviewsDueText", { count: formatNumber(insight.count, language) });
    return t(insight.kind === "strength" ? "analytics.strengthText" : "analytics.weaknessText", {
      topic: insight.topic,
      rate: formatNumber(insight.rate, language),
      total: formatNumber(insight.total, language),
    });
  }

  return (
    <div className="page-container">
      <div>
        <p className="eyebrow">{t("nav.insights")}</p>
        <h1 className="page-title mt-2">{t("analytics.title")}</h1>
        <p className="text2 mt-1.5 max-w-2xl text-sm">{t("analytics.subtitle")}</p>
      </div>

      <section className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        {kpis.map((kpi) => (
          <article key={kpi.label} className="card p-4">
            <div className="flex items-center justify-between gap-2">
              <p className="mini-label truncate">{kpi.label}</p>
              <kpi.icon size={15} style={{ color: "var(--accent)" }} className="shrink-0" />
            </div>
            <p className="stat-value mt-2.5 text-2xl">{kpi.value}</p>
          </article>
        ))}
      </section>

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <section className="card p-5">
          <div className="flex items-center justify-between">
            <h2 className="section-title">{t("analytics.weekly")}</h2>
            <span className="muted text-[10px]">{t("common.thisWeek")}</span>
          </div>
          <div className="mt-4"><ActivityChart data={data.weekly_activity} height={220} /></div>
        </section>
        <section className="card p-5">
          <div className="flex items-center justify-between">
            <h2 className="section-title">{t("analytics.monthly")}</h2>
            <span className="muted text-[10px]">{formatNumber(data.totals.solved, language)} {t("common.total")}</span>
          </div>
          <div className="mt-4"><MonthlyChart data={data.monthly_progress} height={220} /></div>
        </section>
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <section className="card p-5">
          <h2 className="section-title">{t("analytics.difficultyDist")}</h2>
          <div className="mt-4"><DifficultyPie data={data.difficulty} /></div>
          <div className="mt-4 space-y-2.5 border-t pt-4" style={{ borderColor: "var(--line)" }}>
            <p className="mini-label">{t("analytics.byDifficulty")}</p>
            {data.difficulty.map((row) => (
              <div key={row.difficulty} className="flex items-center gap-3 text-xs">
                <span className="w-16 shrink-0">{t(`difficulty.${row.difficulty}`)}</span>
                <div className="progress flex-1"><span style={{ width: `${row.rate}%` }} /></div>
                <span className="muted w-16 text-end text-[10px]">{formatNumber(row.solved, language)}/{formatNumber(row.total, language)}</span>
              </div>
            ))}
          </div>
        </section>
        <section className="card p-5">
          <h2 className="section-title">{t("analytics.topicPerf")}</h2>
          <div className="mt-4">
            {data.topics.length > 0 ? <TopicBars data={data.topics} height={280} /> : <EmptyState title={t("overview.noTopics")} icon={<Target size={18} />} />}
          </div>
        </section>
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-[1.4fr_1fr]">
        <section className="card p-5">
          <h2 className="section-title">{t("analytics.ratingProg")}</h2>
          <div className="mt-4">
            {data.rating_history.length > 0 ? (
              <RatingChart data={data.rating_history} height={250} />
            ) : (
              <EmptyState title={t("overview.noRating")} body={t("overview.noRatingSub")} icon={<TrendingUp size={18} />} />
            )}
          </div>
        </section>

        <section className="card p-5">
          <h2 className="section-title">{t("analytics.insights")}</h2>
          <p className="muted mt-0.5 text-[10px]">{t("analytics.insightsSub")}</p>
          <ul className="mt-4 space-y-2.5">
            {data.insights.length === 0 && <li className="muted text-xs">{t("analytics.noInsights")}</li>}
            {data.insights.map((insight, index) => {
              const kind = insight.kind;
              return (
                <li key={`${kind}-${index}`} className="surface-inset flex items-start gap-2.5 p-3">
                  <span className="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-md" style={{
                    background: kind === "weakness" ? "rgba(232,183,90,.12)" : "var(--green-soft)",
                    color: kind === "weakness" ? "var(--warning)" : "var(--accent)",
                  }}>
                    {kind === "strength" ? <TrendingUp size={12} /> : kind === "weakness" ? <Target size={12} /> : kind === "average_time" ? <Clock size={12} /> : <Flame size={12} />}
                  </span>
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-wide" style={{ color: "var(--muted)" }}>
                      {kind === "strength" ? t("analytics.strength") : kind === "weakness" ? t("analytics.weakness") : t("analytics.insights")}
                    </p>
                    <p className="text2 mt-0.5 text-xs leading-5">{insightText(insight)}</p>
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
      </div>

      <section className="card mt-5 p-5">
        <h2 className="section-title">{t("overview.heatmap")}</h2>
        <div className="mt-4"><Heatmap data={data.heatmap} /></div>
      </section>

      <section className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          { label: t("analytics.totalTracked"), value: formatNumber(data.totals.tracked, language) },
          { label: t("analytics.contests"), value: formatNumber(data.totals.contests, language) },
          { label: t("analytics.avgRatingChange"), value: data.average_rating_change === null ? "—" : `${data.average_rating_change >= 0 ? "+" : ""}${formatNumber(data.average_rating_change, language)}` },
          { label: t("analytics.timedSamples"), value: formatNumber(data.solving_time.samples, language) },
        ].map((item) => (
          <div key={item.label} className="card p-4">
            <p className="mini-label">{item.label}</p>
            <p className="mt-2 text-xl font-bold">{item.value}</p>
          </div>
        ))}
      </section>
      <p className="muted mt-4 text-[10px]">{t("analytics.samples", { count: formatNumber(data.solving_time.samples, language) })}</p>
    </div>
  );
}
