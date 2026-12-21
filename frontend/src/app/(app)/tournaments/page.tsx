"use client";

import { useState } from "react";
import Link from "next/link";
import { CalendarClock, Swords, Trophy } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { api } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatDateTime, formatNumber } from "@/lib/format";
import type { TournamentSummary } from "@/lib/types";

type Response = { tournaments: TournamentSummary[] };

const TONE: Record<string, "green" | "amber" | "purple" | "gray"> = {
  registration: "green",
  qualification: "amber",
  knockout: "purple",
  finished: "gray",
  draft: "gray",
};

export default function TournamentsPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const { data, error, loading, reload } = useApiResource<Response>("/tournaments/");
  const [busy, setBusy] = useState<number | null>(null);

  async function act(tournament: TournamentSummary, action: "register" | "withdraw") {
    setBusy(tournament.id);
    try {
      await api(`/tournaments/${tournament.slug}/${action}/`, { method: "POST" });
      toast(t(action === "register" ? "tournaments.registerDone" : "tournaments.withdrawDone"));
      void reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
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

  return (
    <div className="page-container">
      <div>
        <p className="eyebrow">{t("nav.compete")}</p>
        <h1 className="page-title mt-2">{t("tournaments.title")}</h1>
        <p className="text2 mt-1.5 max-w-2xl text-sm">{t("tournaments.subtitle")}</p>
      </div>

      <div className="card mt-5 flex items-start gap-2.5 p-4">
        <Trophy size={15} className="mt-0.5 shrink-0" style={{ color: "var(--accent)" }} />
        <p className="text2 text-[11px] leading-5">{t("tournaments.rules")}</p>
      </div>

      {(data?.tournaments.length ?? 0) === 0 ? (
        <div className="card mt-6"><EmptyState title={t("tournaments.noTournaments")} icon={<Swords size={18} />} /></div>
      ) : (
        <div className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {data?.tournaments.map((tournament) => (
            <article key={tournament.slug} className="card flex flex-col p-5">
              <div className="flex items-start justify-between gap-2">
                <Badge tone={TONE[tournament.status] ?? "gray"}>
                  {tournament.format === "ranked" && tournament.status === "qualification"
                    ? t("tournaments.status.ranked")
                    : t(`tournaments.status.${tournament.status}`)}
                </Badge>
                <span className="muted text-[10px]">
                  {tournament.format && tournament.format !== "standard" && `${t(`tournaments.format.${tournament.format}`)} · `}
                  {formatNumber(tournament.max_players, language)} {t("leaderboard.player")}
                </span>
              </div>
              <h2 className="mt-3 text-sm font-semibold">{tournament.name}</h2>
              <p className="text2 mt-1 line-clamp-2 text-[11px] leading-5">{tournament.description}</p>
              <p className="muted mt-2 flex flex-wrap items-center gap-2 text-[10px]">
                <span className="flex items-center gap-1"><CalendarClock size={10} /> {formatDateTime(tournament.starts_at, language)}</span>
              </p>
              <p className="muted mt-1 text-[10px]">
                {tournament.format === "elimination"
                  ? t("tournaments.format.eliminationMeta")
                  : tournament.format === "ranked"
                    ? t("tournaments.format.rankedMeta", { rounds: tournament.qualification_rounds })
                    : `${t("tournaments.round", { round: tournament.current_round })} · ${tournament.qualification_rounds}× ${t("tournaments.stage.qualification")} · ${tournament.qualifiers} ${t("tournaments.stage.knockout")}`}
              </p>
              <div className="mt-auto flex flex-wrap gap-1.5 pt-4">
                <Link href={`/tournaments/${tournament.slug}`} className="btn btn-primary btn-sm">{t("common.detail")}</Link>
                {tournament.status === "registration" && (
                  tournament.registered ? (
                    <button className="btn btn-outline btn-sm" disabled={busy === tournament.id} onClick={() => void act(tournament, "withdraw")}>
                      {t("tournaments.withdraw")}
                    </button>
                  ) : (
                    <button className="btn btn-secondary btn-sm" disabled={busy === tournament.id} onClick={() => void act(tournament, "register")}>
                      {t("tournaments.register")}
                    </button>
                  )
                )}
                {tournament.registered && <Badge tone="green">{t("tournaments.registered")}</Badge>}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
