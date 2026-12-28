"use client";

import Link from "next/link";
import { useMemo } from "react";
import {
  Activity,
  ArrowRight,
  BookOpen,
  CalendarClock,
  Flame,
  Goal,
  ListChecks,
  Plus,
  Sparkles,
  Star,
  Target,
  TrendingUp,
} from "lucide-react";
import { ActivityChart, Heatmap, RatingChart, RatingDistribution, TopicBars } from "@/components/lazyCharts";
import { DailyPlanCard } from "@/components/dashboard/DailyPlanCard";
import { WeeklySummaryCard } from "@/components/dashboard/WeeklySummaryCard";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { useApiResource } from "@/lib/useApi";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { useModules } from "@/lib/modules";
import { formatCountdown, formatDate, formatNumber, formatRelative } from "@/lib/format";
import type { Overview } from "@/lib/types";
import { platformLabel } from "@/lib/utils";

export default function DashboardPage() {
  const { t, language } = useI18n();
  const { user } = useAuth();
  const { isEnabled } = useModules();
  const { data, error, loading, reload } = useApiResource<Overview>("/overview/");

  const greeting = useMemo(() => {
    const hour = new Date().getHours();
    const name = user?.profile.display_name || user?.username || "";
    return { hour, text: t("overview.hello", { name }) };
  }, [t, user]);

  if (loading) return <div className="page-container"><PageSkeleton /></div>;

  if (error) {
    return (
      <div className="page-container">
        <div className="card mx-auto max-w-xl p-8 text-center">
          <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
          <p className="muted mt-2 text-xs leading-5">{error}</p>
          <button className="btn btn-primary mt-5" onClick={() => void reload()}>{t("common.retry")}</button>
        </div>
      </div>
    );
  }

  if (!data) return null;
  const stats = data.stats;

  const kpis = [
    {
      label: t("overview.solved"),
      value: formatNumber(stats.profile_solved ?? stats.solved, language),
      hint: stats.profile_solved !== null
        ? t("overview.fromCodeforces")
        : `${formatNumber(stats.tracked, language)} ${t("analytics.totalTracked")}`,
      icon: BookOpen,
      tone: "var(--cyan)",
    },
    { label: t("overview.rating"), value: stats.current_rating ? formatNumber(stats.current_rating, language) : t("overview.noRating"), hint: stats.rating_platform ? platformLabel(stats.rating_platform) : t("overview.noRatedContests"), icon: TrendingUp, tone: "var(--accent)" },
    { label: t("overview.maxRating"), value: stats.max_rating ? formatNumber(stats.max_rating, language) : "—", hint: stats.rating_platform ? platformLabel(stats.rating_platform) : t("overview.noRatedContests"), icon: Star, tone: "var(--violet)" },
    { label: t("overview.streak"), value: formatNumber(stats.streak, language), hint: t("overview.days"), icon: Flame, tone: "var(--amber)" },
    { label: t("overview.week"), value: formatNumber(stats.solved_this_week, language), hint: t("common.thisWeek"), icon: Activity, tone: "var(--blue)" },
    { label: t("overview.reviewsDue"), value: formatNumber(stats.reviews_due, language), hint: t("nav.reviews"), icon: ListChecks, tone: "var(--rose)" },
  ];
  const ratedSolved = data.solved_by_rating.reduce((sum, row) => sum + row.count, 0);

  return (
    <div className="page-container">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-[0.06em] text-[var(--muted)]">
            {formatDate(new Date(), language, { weekday: "long", month: "long", day: "numeric" })}
          </p>
          <h1 className="page-title mt-1.5">{greeting.text}</h1>
          <p className="mt-1 text-[13px] text-[var(--text2)]">{t("overview.subtitle")}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {isEnabled("daily") && <Link href="/daily" className="btn btn-primary"><Target size={15} /> {t("nav.daily")}</Link>}
          {isEnabled("problems") && <Link href="/problems?new=1" className="btn btn-outline"><Plus size={15} /> {t("overview.emptyProblem")}</Link>}
          {isEnabled("reviews") && <Link href="/reviews" className="btn btn-outline"><ListChecks size={15} /> {t("nav.reviews")}</Link>}
        </div>
      </div>

      {!data.has_data && (
        <div className="card glow mt-6 p-6">
          <div className="flex flex-col gap-5 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-lg font-semibold">{t("overview.emptyTitle")}</h2>
              <p className="text2 mt-1.5 max-w-xl text-xs leading-5">{t("overview.emptyBody")}</p>
              <ol className="muted mt-4 space-y-1.5 text-[11px]">
                <li>{t("overview.onboarding1")}</li>
                <li>{t("overview.onboarding2")}</li>
                <li>{t("overview.onboarding3")}</li>
              </ol>
            </div>
            <div className="flex shrink-0 flex-wrap gap-2">
              {isEnabled("problems") && <Link href="/problems?new=1" className="btn btn-primary">{t("overview.emptyProblem")}</Link>}
              {isEnabled("integrations") && <Link href="/integrations" className="btn btn-outline">{t("overview.emptyPlatform")}</Link>}
            </div>
          </div>
        </div>
      )}

      <section
        className="stat-strip mt-7 grid grid-cols-2 gap-px overflow-hidden rounded-[14px] border sm:grid-cols-3 xl:grid-cols-6"
        style={{ background: "var(--line)" }}
      >
        {kpis.map((kpi) => (
          <div
            key={kpi.label}
            className="p-4 lg:p-5"
            style={{ background: "var(--card)", boxShadow: `inset 0 2px 0 color-mix(in srgb, ${kpi.tone} 65%, transparent)` }}
          >
            <div className="flex items-center gap-2 text-[var(--muted)]">
              <span
                className="grid h-6 w-6 shrink-0 place-items-center rounded-md"
                style={{ background: `color-mix(in srgb, ${kpi.tone} 18%, transparent)`, color: kpi.tone }}
              >
                <kpi.icon size={12} />
              </span>
              <p className="truncate text-[11px] font-medium">{kpi.label}</p>
            </div>
            <p className="mt-2 break-words text-[1.45rem] font-semibold leading-none tracking-[-0.02em]">{kpi.value}</p>
            {kpi.hint && <p className="mt-1.5 truncate text-[10.5px] text-[var(--muted)]">{kpi.hint}</p>}
          </div>
        ))}
      </section>

      {isEnabled("daily") && <DailyPlanCard />}

      {isEnabled("analytics") && <WeeklySummaryCard />}

      {(data.solved_by_rating.length > 0 || data.unrated_solved > 0) && (
        <section className="card mt-5 p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="section-title">{t("overview.solvedByRating")}</h2>
              <p className="mt-0.5 text-[11.5px] text-[var(--muted)]">{t("overview.solvedByRatingSub")}</p>
            </div>
            <span className="font-mono text-[11px] text-[var(--text2)]">
              {formatNumber(ratedSolved, language)} {t("overview.ratedProblems")}
            </span>
          </div>
          <div className="mt-4">
            <RatingDistribution data={data.solved_by_rating} unrated={data.unrated_solved} />
          </div>
        </section>
      )}

      <div className="mt-5 grid gap-5 xl:grid-cols-[1.5fr_1fr]">
        <section className="card p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="section-title">{t("overview.heatmap")}</h2>
              <p className="mt-0.5 text-[11.5px] text-[var(--muted)]">{t("overview.heatmapSub")}</p>
            </div>
            <span className="text-[11px] text-[var(--muted)]">{t("overview.withDates")}</span>
          </div>
          <div className="mt-5"><Heatmap data={data.heatmap} /></div>
        </section>
        <section className="card p-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="section-title">{t("overview.weekly")}</h2>
            <span className="text-[10.5px] text-[var(--muted)]">{t("common.thisWeek")}</span>
          </div>
          <div className="mt-4">
            {data.weekly_activity.some((day) => day.count > 0) ? (
              <ActivityChart data={data.weekly_activity} height={190} />
            ) : (
              <EmptyState title={t("overview.noActivity")} body={t("overview.emptyBody")} icon={<Activity size={20} />} />
            )}
          </div>
        </section>
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <section className="card p-5">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="section-title">{t("overview.ratingProgression")}</h2>
              <p className="muted mt-0.5 text-[11px]">{t("overview.ratingSub")}</p>
            </div>
            {isEnabled("contests") && <Link href="/contests" className="link-green flex items-center gap-1 text-[11px]">{t("common.viewAll")} <ArrowRight size={11} className="rtl-flip" /></Link>}
          </div>
          <div className="mt-4">
            {data.rating_history.length > 0 ? (
              <RatingChart data={data.rating_history} height={240} />
            ) : (
              <EmptyState title={t("overview.noRating")} body={t("overview.noRatingSub")} icon={<TrendingUp size={20} />} />
            )}
          </div>
        </section>
        <section className="card p-5">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="section-title">{t("overview.topicMastery")}</h2>
              <p className="muted mt-0.5 text-[11px]">{t("overview.topicSub")}</p>
            </div>
            {isEnabled("analytics") && <Link href="/analytics" className="link-green flex items-center gap-1 text-[11px]">{t("common.viewAll")} <ArrowRight size={11} className="rtl-flip" /></Link>}
          </div>
          <div className="mt-4">
            {data.topics.length > 0 ? (
              <TopicBars data={data.topics} height={240} />
            ) : (
              <EmptyState title={t("overview.noTopics")} body={t("overview.emptyBody")} icon={<Target size={20} />} />
            )}
          </div>
        </section>
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-3">
        <section className="card p-5">
          <h2 className="section-title">{t("overview.recent")}</h2>
          <ul className="mt-4 space-y-3">
            {data.recent_activity.length === 0 && <p className="muted py-6 text-center text-xs">{t("overview.noActivity")}</p>}
            {data.recent_activity.slice(0, 7).map((item, index) => (
              <li key={`${item.type}-${index}`} className="flex items-start gap-2.5">
                <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg" style={{ background: "var(--green-soft)", color: "var(--accent)" }}>
                  {item.type === "solved" ? <BookOpen size={13} /> : item.type === "goal" ? <Goal size={13} /> : item.type === "review" ? <ListChecks size={13} /> : <Activity size={13} />}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[12.5px] font-medium">{item.title}</p>
                  <p className="mt-0.5 text-[10.5px] text-[var(--muted)]">
                    {t(`overview.activity.${item.type}`)} · {formatRelative(item.at, language)}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </section>

        {isEnabled("contests") && <section className="card p-5">
          <div className="flex items-center justify-between">
            <h2 className="section-title">{t("overview.upcoming")}</h2>
            <Link href="/contests" className="link-green text-[10px]">{t("common.viewAll")}</Link>
          </div>
          <ul className="mt-4 space-y-3">
            {data.upcoming_contests.length === 0 && <p className="muted py-6 text-center text-xs">{t("overview.noContests")}</p>}
            {data.upcoming_contests.map((contest) => (
              <li key={contest.id} className="surface-inset flex items-center gap-3 p-3">
                <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg text-[9px] font-bold uppercase" style={{ background: "var(--green-soft)", color: "var(--accent)" }}>
                  {contest.platform.slice(0, 2)}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-medium">{contest.name}</p>
                  <p className="muted mt-0.5 flex items-center gap-1 text-[10px]"><CalendarClock size={10} /> {formatCountdown(contest.start_at, language)}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>}

        {isEnabled("goals") && <section className="card p-5">
          <div className="flex items-center justify-between">
            <h2 className="section-title">{t("overview.goals")}</h2>
            <Link href="/goals" className="link-green text-[10px]">{t("common.viewAll")}</Link>
          </div>
          <ul className="mt-4 space-y-4">
            {data.active_goals.length === 0 && <p className="muted py-6 text-center text-xs">{t("overview.noGoals")}</p>}
            {data.active_goals.map((goal) => (
              <li key={goal.id}>
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="truncate font-medium">{goal.title}</span>
                  <span className="shrink-0 text-[10.5px] text-[var(--muted)]">
                    {formatNumber(goal.current_value, language)} / {formatNumber(goal.target_value, language)}
                  </span>
                </div>
                <div className="progress mt-2"><span style={{ width: `${goal.progress_percent}%` }} /></div>
              </li>
            ))}
          </ul>
        </section>}
      </div>

      {isEnabled("problems") && <section className="card mt-5 p-5">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="section-title">{t("overview.recommendations")}</h2>
            <p className="muted mt-0.5 text-[11px]">{t("overview.recommendationsSub")}</p>
          </div>
          <Sparkles size={16} style={{ color: "var(--accent)" }} />
        </div>
        {data.recommendations.length === 0 ? (
          <p className="muted py-6 text-center text-xs">{t("overview.noRecommendations")}</p>
        ) : (
          <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {data.recommendations.map((item) => (
              <Link key={item.id} href={`/problems?open=${item.id}`} className="surface-inset group p-3.5 transition-colors hover:border-[var(--line-strong)]">
                <div className="flex items-center justify-between gap-2">
                  <span className="badge badge-gray">{t(`difficulty.${item.difficulty}`)}</span>
                  <ArrowRight size={12} className="muted rtl-flip transition-transform group-hover:translate-x-0.5" />
                </div>
                <p className="mt-2.5 line-clamp-2 text-xs font-medium">{item.title}</p>
                <p className="muted mt-1 text-[10px]">{item.topic} · {item.topic_rate === null ? "—" : `${formatNumber(item.topic_rate, language)}%`}</p>
              </Link>
            ))}
          </div>
        )}
      </section>}
    </div>
  );
}
