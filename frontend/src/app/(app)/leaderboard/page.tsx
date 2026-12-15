"use client";

import { useState } from "react";
import { Crown, Info, Medal, Trophy } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { formatNumber } from "@/lib/format";
import { initials } from "@/lib/utils";
import type { Leaderboard, LeaderboardEntry } from "@/lib/types";

const KINDS = ["global", "weekly", "monthly", "season", "verified", "friends"] as const;

type TeamBoard = { rows: { rank: number; team_id: number; name: string; rating: number; wins: number; losses: number; members: number }[] };

const MEDALS = ["#f5c451", "#c7ccd6", "#c98a58"];

function Avatar({ name, url }: { name: string; url?: string | null }) {
  if (url) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={url} alt="" className="h-9 w-9 shrink-0 rounded-full object-cover" />;
  }
  return (
    <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full text-[11px] font-semibold" style={{ background: "var(--elev)", color: "var(--text2)" }}>
      {initials(name)}
    </span>
  );
}

function Podium({ rows }: { rows: LeaderboardEntry[] }) {
  const { t, language } = useI18n();
  const order = [1, 0, 2]; // second, first, third
  return (
    <div className="mt-5 grid grid-cols-3 items-end gap-2 sm:gap-3">
      {order.map((index) => {
        const row = rows[index];
        if (!row) return <div key={index} />;
        const first = index === 0;
        return (
          <article
            key={`${index}-${row.user_id}`}
            className="card flex flex-col items-center p-3 text-center sm:p-4"
            style={{
              borderColor: first ? MEDALS[0] : "var(--line)",
              boxShadow: first ? "0 0 0 1px rgba(245,196,81,0.35)" : undefined,
              paddingBottom: first ? 26 : 16,
            }}
          >
            <span className="mb-1 text-[10px] font-bold" style={{ color: MEDALS[index] }}>
              {first ? <Crown size={16} /> : <Medal size={15} />}
            </span>
            <Avatar name={row.display_name} url={row.avatar_url} />
            <p className="mt-1.5 w-full truncate text-[11.5px] font-semibold">{row.display_name}</p>
            <p className="text-[17px] font-bold leading-6" style={{ color: "var(--accent)" }}>{formatNumber(row.achievement_points, language)}</p>
            <p className="muted text-[9px] uppercase tracking-wide">{t("leaderboard.points")}</p>
            <p className="muted mt-1 text-[9.5px]">
              {formatNumber(row.solved, language)} {t("leaderboard.solved")} · {formatNumber(row.competitive_rating, language)}
            </p>
            {row.is_me && <span className="badge badge-green mt-1.5">{t("common.you")}</span>}
          </article>
        );
      })}
    </div>
  );
}

export default function LeaderboardPage() {
  const { t, language } = useI18n();
  const [kind, setKind] = useState<(typeof KINDS)[number] | "teams">("global");
  const isTeams = kind === "teams";
  const { data, error, loading, reload } = useApiResource<Leaderboard | TeamBoard>(`/leaderboard/?kind=${kind}`);

  return (
    <div className="page-container">
      <div>
        <p className="eyebrow">{t("nav.compete")}</p>
        <h1 className="page-title mt-2">{t("leaderboard.title")}</h1>
        <p className="text2 mt-1.5 max-w-2xl text-sm">{t("leaderboard.subtitle")}</p>
      </div>

      <div className="mt-5 grid grid-cols-3 gap-1 rounded-xl border p-1 sm:inline-grid sm:grid-cols-7" style={{ borderColor: "var(--line)", background: "var(--card)" }}>
        {[...KINDS, "teams"].map((value) => (
          <button
            key={value}
            className={`rounded-lg px-2.5 py-1.5 text-[11px] font-medium transition-colors ${kind === value ? "btn-primary" : "text-[var(--muted)] hover:text-[var(--text)]"}`}
            onClick={() => setKind(value as typeof kind)}
          >
            {t(`leaderboard.${value}`)}
          </button>
        ))}
      </div>

      {loading && <div className="mt-6"><PageSkeleton /></div>}
      {error && (
        <div className="card mt-6 p-6 text-center">
          <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
          <p className="muted mt-2 text-xs">{error}</p>
          <button className="btn btn-primary mt-4" onClick={() => void reload()}>{t("common.retry")}</button>
        </div>
      )}

      {data && !loading && (
        isTeams ? (
          <section className="card mt-5 p-2 sm:p-3">
            <div className="table-wrap">
              <table className="cp-table">
                <thead>
                  <tr>
                    <th>{t("leaderboard.rank")}</th>
                    <th>{t("leaderboard.teamName")}</th>
                    <th>{t("teams.rating")}</th>
                    <th>{t("leaderboard.wins")}</th>
                    <th>{t("leaderboard.members")}</th>
                  </tr>
                </thead>
                <tbody>
                  {(data as TeamBoard).rows.map((row, index) => (
                    <tr key={`${row.team_id}-${index}`}>
                      <td className="font-mono text-[11px]">
                        <span className="inline-flex h-6 min-w-6 items-center justify-center rounded-md px-1.5 text-[11px] font-semibold" style={{ background: index < 3 ? "var(--green-soft)" : "var(--bg2)", color: index < 3 ? "var(--accent)" : "var(--muted)" }}>
                          {row.rank}
                        </span>
                      </td>
                      <td className="text-xs font-medium">{row.name}</td>
                      <td className="text-xs">{formatNumber(row.rating, language)}</td>
                      <td className="text-xs">{row.wins}–{row.losses}</td>
                      <td className="text-xs">{formatNumber(row.members, language)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {(data as TeamBoard).rows.length === 0 && <div className="p-6"><EmptyState title={t("leaderboard.empty")} icon={<Trophy size={18} />} /></div>}
          </section>
        ) : (
          (() => {
            const board = data as Leaderboard;
            const me = board.rows.find((row) => row.is_me);
            return (
              <>
                {me && (
                  <div className="card mt-4 flex flex-wrap items-center justify-between gap-2 p-4">
                    <span className="text-[11px] font-medium">{t("leaderboard.yourRank")}</span>
                    <span className="flex items-center gap-3 text-[11px]">
                      <Badge tone="green">#{me.rank}</Badge>
                      <span className="font-semibold">{formatNumber(me.achievement_points, language)} {t("leaderboard.points")}</span>
                      <span className="muted">{formatNumber(me.competitive_rating, language)} {t("leaderboard.rating")}</span>
                    </span>
                  </div>
                )}

                {board.rows.length === 0 ? (
                  <div className="card mt-5 p-6"><EmptyState title={t("leaderboard.empty")} icon={<Trophy size={18} />} /></div>
                ) : (
                  <>
                    <Podium rows={board.rows.slice(0, 3)} />
                    {board.rows.length > 3 && (
                      <section className="card mt-4 p-2 sm:p-3">
                        <div className="table-wrap">
                        <table className="cp-table">
                          <thead>
                            <tr>
                              <th>{t("leaderboard.rank")}</th>
                              <th>{t("leaderboard.player")}</th>
                              <th>{t("leaderboard.points")}</th>
                              <th className="hidden sm:table-cell">{t("leaderboard.rating")}</th>
                              <th className="hidden sm:table-cell">{t("leaderboard.solved")}</th>
                              <th className="hidden md:table-cell">{t("leaderboard.trophies")}</th>
                              <th className="hidden md:table-cell">{t("leaderboard.battles")}</th>
                            </tr>
                          </thead>
                          <tbody>
                            {board.rows.slice(3).map((row) => (
                              <tr key={row.user_id} style={row.is_me ? { background: "var(--green-soft)" } : undefined}>
                                <td className="font-mono text-[11px]">{row.rank}</td>
                                <td>
                                  <span className="flex items-center gap-2 text-xs font-medium">
                                    <Avatar name={row.display_name} url={row.avatar_url} />
                                    <span className="min-w-0">
                                      <span className="flex items-center gap-1.5">
                                        <span className="truncate">{row.display_name}</span>
                                        {row.is_me && <span className="badge badge-green">{t("common.you")}</span>}
                                        {row.verified && <span className="text-[9px]" style={{ color: "var(--accent)" }} title={t("verify.verified")}>✓</span>}
                                      </span>
                                    </span>
                                  </span>
                                </td>
                                <td className="text-xs font-semibold">{formatNumber(row.achievement_points, language)}</td>
                                <td className="hidden text-xs sm:table-cell">{formatNumber(row.competitive_rating, language)}</td>
                                <td className="hidden text-xs sm:table-cell">{formatNumber(row.solved, language)}</td>
                                <td className="hidden text-xs md:table-cell">{formatNumber(row.trophies, language)}</td>
                                <td className="hidden text-xs md:table-cell">{formatNumber(row.battles_won, language)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                        </div>
                      </section>
                    )}
                  </>
                )}

                <section className="card mt-4 flex items-start gap-2.5 p-4">
                  <Info size={14} className="mt-0.5 shrink-0" style={{ color: "var(--accent)" }} />
                  <div>
                    <p className="text-[11px] font-semibold">{t("leaderboard.formula")}</p>
                    <p className="muted mt-1 text-[10.5px] leading-5">{board.formula}</p>
                  </div>
                </section>
              </>
            );
          })()
        )
      )}
    </div>
  );
}
