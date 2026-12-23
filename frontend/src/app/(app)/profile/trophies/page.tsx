"use client";

import Link from "next/link";
import { Medal, Trophy } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { formatDate, formatNumber } from "@/lib/format";
import type { Trophy as TrophyType } from "@/lib/types";

type Response = { trophies: TrophyType[]; points: number };

const TONE = { diamond: "purple", silver: "gray", bronze: "amber" } as const;

export default function TrophiesPage() {
  const { t, language } = useI18n();
  const { data, error, loading, reload } = useApiResource<Response>("/trophies/");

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
        <p className="eyebrow">{t("nav.account")}</p>
        <h1 className="page-title mt-2">{t("trophies.title")}</h1>
        <p className="text2 mt-1.5 max-w-2xl text-sm">{t("trophies.subtitle")}</p>
      </div>

      <div className="card mt-5 flex flex-wrap items-center gap-3 p-4">
        <Trophy size={18} style={{ color: "var(--accent)" }} />
        <span className="text-xs font-semibold">{formatNumber(data?.trophies.length ?? 0, language)} {t("leaderboard.trophies")}</span>
        <Badge tone="green">{formatNumber(data?.points ?? 0, language)} {t("leaderboard.points")}</Badge>
        <Link href="/tournaments" className="btn btn-outline btn-sm ms-auto">{t("tournaments.title")}</Link>
      </div>

      {(data?.trophies.length ?? 0) === 0 ? (
        <div className="card mt-5"><EmptyState title={t("trophies.empty")} icon={<Medal size={18} />} /></div>
      ) : (
        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data?.trophies.map((trophy) => (
            <article key={trophy.id} className="card p-5">
              <div className="flex items-start justify-between gap-2">
                <Medal size={22} style={{ color: trophy.kind === "diamond" ? "var(--violet)" : trophy.kind === "silver" ? "var(--text2)" : "var(--amber)" }} />
                <Badge tone={TONE[trophy.kind]}>{t(`trophies.${trophy.kind}`)}</Badge>
              </div>
              <h2 className="mt-3 text-sm font-semibold">{trophy.tournament_name}</h2>
              <p className="muted mt-1 text-[11px]">{t("trophies.placement", { place: formatNumber(trophy.placement, language) })} · {formatDate(trophy.awarded_at, language)}</p>
              <p className="mt-2 text-[11px]" style={{ color: "var(--accent)" }}>{t("trophies.points", { points: formatNumber(trophy.points, language) })}</p>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
