"use client";

import { useParams } from "next/navigation";
import { useState } from "react";
import Link from "next/link";
import { ArrowLeft, ExternalLink, Medal, Swords } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Countdown } from "@/components/ui/Countdown";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatDateTime, formatNumber } from "@/lib/format";
import type { TournamentDetail } from "@/lib/types";

export default function TournamentDetailPage() {
  const params = useParams<{ slug: string }>();
  const { t, language } = useI18n();
  const { user } = useAuth();
  const { toast } = useToast();
  const { data, error, loading, reload } = useApiResource<TournamentDetail>(
    params?.slug ? `/tournaments/${params.slug}/` : null,
  );
  const [busy, setBusy] = useState<string | null>(null);

  async function act(action: "register" | "withdraw") {
    if (!params?.slug) return;
    setBusy(action);
    try {
      await api(`/tournaments/${params.slug}/${action}/`, { method: "POST" });
      toast(t(action === "register" ? "tournaments.registerDone" : "tournaments.withdrawDone"));
      void reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(null);
    }
  }

  async function verify(matchId: number) {
    if (!params?.slug) return;
    setBusy(String(matchId));
    try {
      await api(`/tournaments/${params.slug}/matches/${matchId}/verify/`, { method: "POST" });
      toast(t("tournaments.matchChecked"));
      void reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(null);
    }
  }

  if (loading) return <div className="page-container"><PageSkeleton /></div>;
  if (error || !data) {
    return (
      <div className="page-container">
        <div className="card mx-auto max-w-xl p-8 text-center">
          <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
          <p className="muted mt-2 text-xs">{error}</p>
          <Link href="/tournaments" className="btn btn-primary mt-4">{t("common.back")}</Link>
        </div>
      </div>
    );
  }

  const tournament = data.tournament;
  const stages: Array<"qualification" | "knockout" | "third_place"> = ["qualification", "knockout", "third_place"];

  return (
    <div className="page-container">
      <Link href="/tournaments" className="link-green inline-flex items-center gap-1 text-[11px]">
        <ArrowLeft size={12} className="rtl-flip" /> {t("tournaments.title")}
      </Link>

      <div className="mt-3 flex flex-wrap items-end justify-between gap-3">
        <div>
          <Badge tone={tournament.status === "registration" ? "green" : tournament.status === "finished" ? "gray" : "amber"}>
            {tournament.format === "ranked" && tournament.status === "qualification"
              ? t("tournaments.status.ranked")
              : t(`tournaments.status.${tournament.status}`)}
          </Badge>
          <h1 className="page-title mt-2">{tournament.name}</h1>
          <p className="text2 mt-1.5 max-w-2xl text-sm">{tournament.description}</p>
          <p className="muted mt-2 text-[10px]">
            {formatDateTime(tournament.starts_at, language)} · {tournament.format === "elimination"
              ? t("tournaments.format.eliminationMeta")
              : tournament.format === "ranked"
                ? t("tournaments.format.rankedMeta", { rounds: tournament.qualification_rounds })
                : `${tournament.qualification_rounds}× ${t("tournaments.stage.qualification")} · ${tournament.qualifiers} ${t("tournaments.stage.knockout")}`}
          </p>
          {tournament.status === "registration" && (
            <div className="mt-2 flex flex-wrap items-center gap-3">
              <Countdown
                target={tournament.registration_deadline}
                label={t("tournaments.registrationCloses")}
                expiredLabel={t("tournaments.registrationClosed")}
              />
              <Countdown
                target={tournament.starts_at}
                label={t("common.startsIn")}
                expiredLabel={t("common.timeUp")}
              />
            </div>
          )}
        </div>
        {tournament.status === "registration" && (
          data.my_registration?.status === "registered" ? (
            <button className="btn btn-outline" disabled={busy !== null} onClick={() => void act("withdraw")}>{t("tournaments.withdraw")}</button>
          ) : (
            <button className="btn btn-primary" disabled={busy !== null} onClick={() => void act("register")}>{t("tournaments.register")}</button>
          )
        )}
      </div>

      {data.my_registration && (
        <div className="card mt-5 grid grid-cols-2 gap-3 p-4 md:grid-cols-4">
          {[
            ...(tournament.format === "elimination"
              ? []
              : [{ label: t("tournaments.points"), value: data.my_registration.points }]),
            { label: t("leaderboard.battles"), value: data.my_registration.wins },
            { label: t("tournaments.losses"), value: data.my_registration.losses },
            { label: t("battles.draw"), value: data.my_registration.draws },
          ].map((row) => (
            <div key={row.label}>
              <p className="mini-label">{row.label}</p>
              <p className="mt-1 text-lg font-bold">{formatNumber(Number(row.value), language)}</p>
            </div>
          ))}
        </div>
      )}

      <div className="mt-5 grid gap-5 xl:grid-cols-[1fr_1.6fr]">
        <section className="card p-5">
          <h2 className="section-title">{t("tournaments.standings")}</h2>
          <div className="table-wrap mt-3">
          <table className="cp-table">
            <thead>
              <tr>
                <th>{t("leaderboard.rank")}</th>
                <th>{t("leaderboard.player")}</th>
                {tournament.format !== "elimination" && <th>{t("tournaments.points")}</th>}
                <th>{t("tournaments.wld")}</th>
                {tournament.format !== "elimination" && <th>{t("tournaments.buchholz")}</th>}
                {tournament.format === "ranked" && <th>{t("tournaments.ratingChange")}</th>}
              </tr>
            </thead>
            <tbody>
              {data.standings.map((row) => (
                <tr key={row.user_id}>
                  <td className="font-mono text-[11px]">{row.rank}</td>
                  <td className="text-xs">{row.display_name}</td>
                  {tournament.format !== "elimination" && (
                    <td className="text-xs font-semibold">{formatNumber(row.points, language)}</td>
                  )}
                  <td className="text-xs">{row.wins}/{row.losses}/{row.draws}</td>
                  {tournament.format !== "elimination" && (
                    <td className="text-xs">{formatNumber(row.buchholz, language)}</td>
                  )}
                  {tournament.format === "ranked" && (
                    <td
                      className="font-mono text-[11px] font-semibold"
                      style={{
                        color:
                          tournament.status !== "finished"
                            ? "var(--muted)"
                            : row.rating_delta > 0
                              ? "var(--accent)"
                              : row.rating_delta < 0
                                ? "var(--error)"
                                : "var(--muted)",
                      }}
                    >
                      {tournament.status !== "finished"
                        ? "—"
                        : `${row.rating_delta > 0 ? "+" : ""}${formatNumber(row.rating_delta, language)}`}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
          </div>
          {data.standings.length === 0 && <p className="muted mt-3 text-xs">{t("tournaments.noStandings")}</p>}
        </section>

        <section className="space-y-4">
          <h2 className="section-title">{t("tournaments.matches")}</h2>
          {stages.map((stage) => {
            const rows = data.matches.filter((match) => match.stage === stage);
            if (rows.length === 0) return null;
            return (
              <div key={stage} className="card p-4">
                <h3 className="text-xs font-semibold">{t(`tournaments.stage.${stage}`)}</h3>
                <ul className="mt-2 space-y-2">
                  {rows.map((match) => (
                    <li key={match.id} className="surface-inset flex flex-wrap items-center gap-2 p-2.5 text-[11px]">
                      <span className="muted w-14 shrink-0 text-[9px]">R{match.round}.{match.position}</span>
                      <span className="min-w-0 flex-1 truncate">
                        {match.player1_name || "—"} <span className="muted">{t("tournaments.vs")}</span> {match.player2_name || "—"}
                      </span>
                      {match.problem_title && (
                        <a href={match.problem_url} target="_blank" rel="noreferrer noopener" className="link-green flex items-center gap-1 text-[10px]">
                          {match.problem_title} <ExternalLink size={9} />
                        </a>
                      )}
                      {match.status === "running" && (
                        <Countdown
                          target={match.ends_at}
                          label={t("common.timeLeft")}
                          expiredLabel={t("common.timeUp")}
                        />
                      )}
                      <Badge tone={match.status === "running" ? "green" : match.status === "finished" ? "gray" : "amber"}>
                        {t(`tournaments.matchStatus.${match.status}`)}
                      </Badge>
                      {match.status === "running" &&
                        (user?.id === match.player1 || user?.id === match.player2) && (
                        <button className="btn btn-outline btn-sm" disabled={busy === String(match.id)} onClick={() => void verify(match.id)}>
                          {t("tournaments.verify")}
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
          {data.matches.length === 0 && (
            <div className="card p-5 text-center">
              <Swords size={18} className="mx-auto" style={{ color: "var(--accent)" }} />
              <p className="muted mt-2 text-xs">{t("tournaments.noMatches")}</p>
            </div>
          )}
        </section>
      </div>

      {data.trophies.length > 0 && (
        <section className="card mt-5 p-5">
          <h2 className="section-title flex items-center gap-1.5"><Medal size={14} /> {t("trophies.title")}</h2>
          <ul className="mt-3 flex flex-wrap gap-2">
            {data.trophies.map((trophy) => (
              <li key={trophy.id} className="surface-inset px-3 py-2 text-[11px]">
                <span className="font-semibold">{t(`trophies.${trophy.kind}`)}</span>
                <span className="muted"> · {formatNumber(trophy.points, language)} {t("leaderboard.points")}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
