"use client";

import { useState } from "react";
import Link from "next/link";
import { CalendarClock, CheckCircle2, ExternalLink, Flag, Target, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { ApiError, api } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatCountdown, formatDate, formatNumber } from "@/lib/format";
import type { DailyStageItem, DailyToday } from "@/lib/types";

const STAGE_TONE = { workout: "green", challenger: "amber", bonus: "purple" } as const;

export default function DailyPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const { data, error, loading, reload } = useApiResource<DailyToday>("/daily/");
  const [busy, setBusy] = useState<number | null>(null);

  async function act(stage: DailyStageItem, action: "complete" | "skip") {
    setBusy(stage.id);
    try {
      const result = await api<{ already_completed: boolean; points_awarded: number }>(
        `/daily/${stage.id}/${action}/`,
        { method: "POST" },
      );
      if (action === "skip") {
        toast(t("daily.feedbackSaved"));
      } else if (result.already_completed) {
        toast(t("daily.alreadyComplete"));
      } else {
        toast(t("daily.verified", { points: formatNumber(result.points_awarded, language) }));
      }
      void reload(true);
    } catch (err) {
      toast(err instanceof ApiError ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(null);
    }
  }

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

  const progress = data.progress;
  const percent = Math.round((progress.required_completed / Math.max(1, progress.required_total)) * 100);
  const historyByDate = new Map(data.history.map((day) => [day.date, day]));
  const todayDate = new Date(`${data.date}T00:00:00Z`);
  const historyDays = Array.from({ length: 14 }, (_, index) => {
    const date = new Date(todayDate);
    date.setUTCDate(date.getUTCDate() - (13 - index));
    const iso = date.toISOString().slice(0, 10);
    return historyByDate.get(iso) ?? {
      date: iso,
      required_completed: 0,
      required_total: progress.required_total,
      bonus_completed: false,
    };
  });

  return (
    <div className="page-container">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">{t("nav.workspace")}</p>
          <h1 className="page-title mt-2">{t("daily.title")}</h1>
          <p className="text2 mt-1.5 max-w-2xl text-sm">{t("daily.subtitle")}</p>
          <p className="muted mt-1 text-[10px]">{t("daily.ratingHint")}</p>
        </div>
        <Badge tone={data.rating ? "green" : "gray"}>
          {data.rating ? `${t("common.rating")} ${formatNumber(data.rating, language)}` : t("daily.verify")}
        </Badge>
      </div>

      <section className="card mt-6 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="font-medium">{t("daily.progress", { done: progress.required_completed, total: progress.required_total })}</span>
          <span className="muted">{t("daily.solvedToday")}: {formatNumber(data.solved_today, language)}</span>
        </div>
        <div className="progress mt-3"><span style={{ width: `${percent}%` }} /></div>
      </section>

      <div className="mt-5 grid grid-cols-1 gap-4 lg:grid-cols-3">
        {data.stages.map((stage) => (
          <article key={stage.id} className="card flex flex-col p-5">
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-sm font-semibold">{t(`daily.${stage.stage}`)}</p>
                <p className="muted mt-0.5 text-[11px]">{t(`daily.${stage.stage}Purpose`)}</p>
              </div>
              <div className="flex flex-col items-end gap-1.5">
                <Badge tone={STAGE_TONE[stage.stage]}>{t(`daily.${stage.stage}`)}</Badge>
                {stage.stage === "bonus" && <span className="text-[9px] uppercase tracking-wide text-[var(--muted)]">{t("daily.optional")}</span>}
              </div>
            </div>

            <div className="mt-4 flex-1">
              <p className="text-[13px] font-semibold leading-5">{stage.title}</p>
              <p className="muted mt-1 text-[10.5px]">
                {stage.rating ? `${t("common.rating")} ${formatNumber(stage.rating, language)} · ` : ""}
                {stage.topics.slice(0, 3).join(", ") || stage.topic}
              </p>
              <div className="surface-inset mt-3 p-3">
                <p className="mini-label flex items-center gap-1"><Target size={10} /> {t("daily.reason")}</p>
                <p className="text2 mt-1 text-[10.5px] leading-5">{stage.reason_text}</p>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap gap-1.5">
              {stage.url && (
                <a href={stage.url} target="_blank" rel="noreferrer noopener" className="btn btn-primary btn-sm">
                  <ExternalLink size={12} /> {t("daily.open")}
                </a>
              )}
              {stage.status === "completed" ? (
                <span className="badge badge-green flex items-center gap-1"><CheckCircle2 size={11} /> {t("daily.completed")}{stage.points > 0 ? ` · +${formatNumber(stage.points, language)}` : ""}</span>
              ) : stage.status === "skipped" ? (
                <span className="badge badge-gray">{t("daily.skip")}</span>
              ) : (
                <>
                  <button className="btn btn-secondary btn-sm" disabled={busy === stage.id || !stage.url} onClick={() => void act(stage, "complete")}>
                    <CheckCircle2 size={12} /> {t("daily.check")}
                  </button>
                  <button className="btn btn-ghost btn-sm" disabled={busy === stage.id} onClick={() => void act(stage, "skip")}>
                    <XCircle size={12} /> {t("daily.skip")}
                  </button>
                </>
              )}
              {stage.problem_id && (
                <Link href={`/problems?open=${stage.problem_id}`} className="btn btn-outline btn-sm">{t("common.detail")}</Link>
              )}
            </div>
          </article>
        ))}
      </div>

      <div className="mt-5 grid grid-cols-1 items-start gap-5 lg:grid-cols-[1.4fr_1fr]">
        <section className="card p-5">
          <h2 className="section-title">{t("daily.history")}</h2>
          <div className="mt-4 grid grid-cols-7 gap-1.5">
            {historyDays.map((day) => (
              <div
                key={day.date}
                className="surface-inset flex flex-col items-center gap-1 p-2 text-[9px]"
                style={day.date === data.date ? { borderColor: "var(--accent)" } : undefined}
              >
                <span className="muted">{formatDate(`${day.date}T00:00:00Z`, language, { day: "numeric", month: "short", timeZone: "UTC" })}</span>
                <span className="text-[13px] font-semibold">{formatNumber(day.required_completed, language)}/{formatNumber(day.required_total, language)}</span>
                {day.bonus_completed ? <span className="badge badge-purple">+1</span> : <span className="muted">—</span>}
              </div>
            ))}
          </div>
        </section>

        <div className="min-w-0 space-y-5">
          <section className="card p-5">
            <h2 className="section-title">{t("daily.goals")}</h2>
            <ul className="mt-3 space-y-3">
              {data.practice_goals.length === 0 && <li className="muted text-xs">{t("overview.noGoals")}</li>}
              {data.practice_goals.map((goal) => (
                <li key={goal.id}>
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="truncate">{goal.title}</span>
                    <span className="muted shrink-0">{goal.current_value}/{goal.target_value}</span>
                  </div>
                  <div className="progress mt-1.5"><span style={{ width: `${Math.min(100, (goal.current_value / Math.max(1, goal.target_value)) * 100)}%` }} /></div>
                </li>
              ))}
            </ul>
          </section>
          <section className="card p-5">
            <h2 className="section-title">{t("daily.contests")}</h2>
            <ul className="mt-3 space-y-2.5">
              {data.upcoming_contests.length === 0 && <li className="muted text-xs">{t("daily.noContests")}</li>}
              {data.upcoming_contests.map((contest) => (
                <li key={contest.id} className="surface-inset flex items-center gap-2 p-2.5">
                  <CalendarClock size={12} className="shrink-0" style={{ color: "var(--accent)" }} />
                  <span className="min-w-0 flex-1 truncate text-[11px]">{contest.name}</span>
                  <span className="muted shrink-0 text-[10px]">{formatCountdown(contest.start_at, language)}</span>
                </li>
              ))}
            </ul>
          </section>
          <EmptyState title={t("daily.verify")} body={t("daily.verifyBody")} icon={<Flag size={16} />} />
        </div>
      </div>
    </div>
  );
}
