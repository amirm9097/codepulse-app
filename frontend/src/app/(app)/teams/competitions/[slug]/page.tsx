"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, ExternalLink, RefreshCw } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Countdown } from "@/components/ui/Countdown";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { api } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatDateTime, formatNumber } from "@/lib/format";
import type { ScoreRow, TeamCompetition } from "@/lib/types";

type Detail = {
  competition: TeamCompetition;
  scoreboard: ScoreRow[];
  registered: { team_id: number; team__name: string; team__slug: string }[];
};

export default function TeamCompetitionPage() {
  const params = useParams<{ slug: string }>();
  const { t, language } = useI18n();
  const { toast } = useToast();
  const { data, error, loading, reload } = useApiResource<Detail>(
    params?.slug ? `/team-competitions/${params.slug}/` : null,
  );
  const [busy, setBusy] = useState(false);

  async function verify() {
    if (!params?.slug) return;
    setBusy(true);
    try {
      await api(`/team-competitions/${params.slug}/verify/`, { method: "POST" });
      toast(t("teams.resultsChecked"));
      void reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <div className="page-container"><PageSkeleton /></div>;
  if (error || !data) {
    return (
      <div className="page-container">
        <div className="card mx-auto max-w-xl p-8 text-center">
          <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
          <p className="muted mt-2 text-xs">{error}</p>
          <Link href="/teams" className="btn btn-primary mt-4">{t("common.back")}</Link>
        </div>
      </div>
    );
  }

  const competition = data.competition;

  return (
    <div className="page-container">
      <Link href="/teams" className="link-green inline-flex items-center gap-1 text-[11px]">
        <ArrowLeft size={12} className="rtl-flip" /> {t("teams.title")}
      </Link>

      <div className="mt-3 flex flex-wrap items-end justify-between gap-3">
        <div>
          <Badge tone={competition.status === "running" ? "green" : competition.status === "finished" ? "gray" : "amber"}>{t(`teams.status.${competition.status}`)}</Badge>
          <h1 className="page-title mt-2">{competition.name}</h1>
          <p className="text2 mt-1.5 max-w-2xl text-sm">{competition.description}</p>
          <p className="muted mt-2 text-[10px]">
            {formatDateTime(competition.starts_at, language)} — {formatDateTime(competition.ends_at, language)} · {competition.registered_teams}/{competition.max_teams} {t("leaderboard.teams")}
          </p>
          {competition.status === "registration" && (
            <Countdown
              target={competition.starts_at}
              label={t("common.startsIn")}
              expiredLabel={t("common.timeUp")}
              className="mt-2"
            />
          )}
          {competition.status === "running" && (
            <Countdown
              target={competition.ends_at}
              label={t("common.endsIn")}
              expiredLabel={t("common.timeUp")}
              className="mt-2"
            />
          )}
        </div>
        {competition.status === "running" && (
          <button className="btn btn-primary" disabled={busy} onClick={() => void verify()}>
            <RefreshCw size={13} className={busy ? "spin" : ""} /> {t("tournaments.verify")}
          </button>
        )}
      </div>

      <section className="card mt-5 p-5">
        <h2 className="section-title">{t("teams.problems")}</h2>
        <ul className="mt-3 grid gap-2 sm:grid-cols-2">
          {(competition.problem_set ?? []).map((problem) => (
            <li key={problem.external_id} className="surface-inset flex items-center gap-2 p-2.5 text-[11px]">
              <a href={problem.url} target="_blank" rel="noreferrer noopener" className="link-green flex min-w-0 flex-1 items-center gap-1 truncate">
                {problem.title} <ExternalLink size={9} />
              </a>
              <span className="muted shrink-0">{problem.rating ?? "—"}</span>
            </li>
          ))}
          {(competition.problem_set ?? []).length === 0 && <li className="muted text-xs">{t("teams.noProblems")}</li>}
        </ul>
      </section>

      <section className="card mt-5 p-5">
        <h2 className="section-title">{t("teams.scoreboard")}</h2>
        <div className="table-wrap mt-3">
        <table className="cp-table">
          <thead>
            <tr>
              <th>{t("leaderboard.rank")}</th>
              <th>{t("leaderboard.teamName")}</th>
              <th>{t("teams.score")}</th>
              <th>{t("recaps.solved")}</th>
              <th>{t("teams.penalty")}</th>
            </tr>
          </thead>
          <tbody>
            {data.scoreboard.map((row) => (
              <tr key={row.team_id}>
                <td className="font-mono text-[11px]">{row.rank}</td>
                <td className="text-xs font-medium">{row.team_name}</td>
                <td className="text-xs font-semibold">{formatNumber(row.score, language)}</td>
                <td className="text-xs">{formatNumber(row.solved, language)}</td>
                <td className="muted text-[10px]">{t("tournaments.penaltyMinutes", { minutes: formatNumber(Math.round(row.penalty_seconds / 60), language) })}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
        {data.scoreboard.length === 0 && <p className="muted mt-3 text-xs">{t("teams.noScores")}</p>}
      </section>
    </div>
  );
}
