"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ExternalLink, Loader2, Swords, Trophy, Zap } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Countdown } from "@/components/ui/Countdown";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { api } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatDateTime, formatNumber } from "@/lib/format";
import type { Battle } from "@/lib/types";

type BattleList = {
  battles: Battle[];
  competitive: { rating: number; wins: number; losses: number; draws: number };
  verified: boolean;
};
type Opponent = { id: number; display_name: string; competitive_rating: number; verified: boolean; in_battle: boolean };
type Matchmaking = { waiting: boolean; queued_players: number; enabled: boolean };

const ACTIVE = new Set(["pending", "accepted", "ready", "running"]);
const POLL_MS = 5000;

export default function BattlesPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const { user } = useAuth();
  const list = useApiResource<BattleList>("/battles/");
  const opponents = useApiResource<Opponent[]>("/battles/opponents/");
  const queue = useApiResource<Matchmaking>("/matchmaking/");
  const [busy, setBusy] = useState<string | null>(null);
  const ticks = useRef(0);
  const reloadList = list.reload;
  const reloadOpponents = opponents.reload;
  const reloadQueue = queue.reload;

  const active = (list.data?.battles ?? []).filter((battle) => ACTIVE.has(battle.status));
  const history = (list.data?.battles ?? []).filter((battle) => !ACTIVE.has(battle.status));
  const verified = list.data?.verified;

  useEffect(() => {
    if (verified !== true) return;
    ticks.current = 0;
    const tick = () => {
      // Do not poll while the tab is in the background.
      if (document.visibilityState === "hidden") return;
      ticks.current += 1;
      void reloadList(true);
      void reloadQueue(true);
      if (ticks.current % 3 === 0) void reloadOpponents(true);
    };
    const timer = window.setInterval(tick, POLL_MS);
    const onVisibilityChange = () => {
      if (document.visibilityState === "visible") tick();
    };
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, [verified, reloadList, reloadQueue, reloadOpponents]);

  async function call(path: string, message: string, method = "POST", body?: unknown) {
    setBusy(path);
    try {
      await api(path, {
        method,
        ...(body === undefined ? {} : { body: JSON.stringify(body) }),
      });
      toast(message);
      void list.reload(true);
      void queue.reload(true);
      void opponents.reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(null);
    }
  }

  if (list.loading && !list.data) return <div className="page-container"><PageSkeleton /></div>;
  if (list.error) {
    return (
      <div className="page-container">
        <div className="card mx-auto max-w-xl p-8 text-center">
          <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
          <p className="muted mt-2 text-xs">{list.error}</p>
          <button className="btn btn-primary mt-4" onClick={() => void list.reload()}>{t("common.retry")}</button>
        </div>
      </div>
    );
  }

  const competitive = list.data?.competitive;

  return (
    <div className="page-container">
      <div>
        <p className="eyebrow">{t("nav.compete")}</p>
        <h1 className="page-title mt-2">{t("battles.title")}</h1>
        <p className="text2 mt-1.5 max-w-2xl text-sm">{t("battles.subtitle")}</p>
      </div>

      {!verified && (
        <div className="card mt-5 flex flex-wrap items-center gap-2 p-4" style={{ borderColor: "var(--green-border)", background: "var(--green-soft)" }}>
          <Zap size={15} style={{ color: "var(--accent)" }} />
          <p className="text2 flex-1 text-[11px] leading-5">{t("battles.verify")}</p>
          <Link href="/integrations/verify" className="btn btn-primary btn-sm">{t("verify.title")}</Link>
        </div>
      )}

      <div className="mt-5 grid gap-4 md:grid-cols-3">
        <article className="card p-4">
          <p className="mini-label">{t("battles.rating")}</p>
          <p className="mt-2 text-2xl font-bold">{formatNumber(competitive?.rating ?? 1200, language)}</p>
        </article>
        <article className="card p-4">
          <p className="mini-label">{t("battles.record", { wins: competitive?.wins ?? 0, losses: competitive?.losses ?? 0, draws: competitive?.draws ?? 0 })}</p>
          <p className="mt-2 text-2xl font-bold">{competitive?.wins ?? 0} / {(competitive?.wins ?? 0) + (competitive?.losses ?? 0) + (competitive?.draws ?? 0)}</p>
        </article>
        <article className="card flex flex-col justify-between p-4">
          <p className="mini-label">{t("battles.queue")}</p>
          {queue.data?.enabled === false ? (
            <p className="muted mt-2 text-[11px]">{t("battles.randomOff")}</p>
          ) : queue.data?.waiting ? (
            <div className="mt-2 flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 text-[11px]"><Loader2 size={12} className="spin" /> {t("battles.waiting")}</span>
              <button className="btn btn-outline btn-sm" disabled={busy !== null} onClick={() => void call("/matchmaking/", t("battles.leftQueue"), "DELETE")}>{t("battles.leaveQueue")}</button>
            </div>
          ) : (
            <button className="btn btn-primary btn-sm mt-2" disabled={!verified || busy !== null} onClick={() => void call("/matchmaking/", t("battles.queueJoined"))}>
              <Swords size={12} /> {t("battles.queue")}
            </button>
          )}
        </article>
      </div>

      <section className="mt-6">
        <h2 className="section-title">{t("battles.active")}</h2>
        {active.length === 0 ? (
          <p className="muted mt-3 text-xs">{t("battles.empty")}</p>
        ) : (
          <div className="mt-3 grid gap-4 lg:grid-cols-2">
            {active.map((battle) => {
              const meFirst = battle.player1.id === user?.id;
              const opponent = meFirst ? battle.player2 : battle.player1;
              const isP1 = meFirst;
              return (
                <article key={battle.id} className="card p-5">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="text-[10px] uppercase tracking-wide text-[var(--muted)]">{t("battles.opponent")}</p>
                      <p className="text-sm font-semibold">{opponent.display_name}</p>
                      <p className="muted text-[10px]">{t("leaderboard.rating")}: {formatNumber(opponent.competitive_rating, language)}</p>
                    </div>
                    <Badge tone={battle.status === "running" ? "green" : "amber"}>{t(`battles.status.${battle.status}`)}</Badge>
                  </div>

                  {battle.problem_title && (
                    <div className="surface-inset mt-3 p-3">
                      <p className="mini-label">{t("battles.problem")}</p>
                      <a href={battle.problem_url} target="_blank" rel="noreferrer noopener" className="link-green mt-1 flex items-center gap-1 text-xs">
                        {battle.problem_title} {battle.problem_rating ? `· ${battle.problem_rating}` : ""} <ExternalLink size={10} />
                      </a>
                      {battle.status === "running" && (
                        <Countdown
                          target={battle.ends_at}
                          label={t("common.timeLeft")}
                          expiredLabel={t("common.timeUp")}
                          className="mt-1.5"
                        />
                      )}
                    </div>
                  )}

                  {battle.status === "pending" && (
                    <Countdown
                      target={battle.expires_at}
                      label={t("battles.inviteExpires")}
                      expiredLabel={t("battles.inviteExpired")}
                      className="mt-3"
                    />
                  )}

                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {battle.status === "pending" && (isP1 ? (
                      <button className="btn btn-outline btn-sm" disabled={busy !== null} onClick={() => void call(`/battles/${battle.id}/cancel/`, t("battles.cancelled"))}>{t("battles.cancel")}</button>
                    ) : (
                      <>
                        <button className="btn btn-primary btn-sm" disabled={busy !== null} onClick={() => void call(`/battles/${battle.id}/accept/`, t("battles.accepted"))}>{t("battles.accept")}</button>
                        <button className="btn btn-ghost btn-sm" disabled={busy !== null} onClick={() => void call(`/battles/${battle.id}/decline/`, t("battles.declined"))}>{t("battles.decline")}</button>
                      </>
                    ))}
                    {(battle.status === "accepted" || battle.status === "ready") && (
                      <button className="btn btn-primary btn-sm" disabled={busy !== null} onClick={() => void call(`/battles/${battle.id}/ready/`, t("battles.readySet"))}>{t("battles.ready")}</button>
                    )}
                    {battle.status === "running" && (
                      <>
                        <button className="btn btn-primary btn-sm" disabled={busy !== null} onClick={() => void call(`/battles/${battle.id}/verify/`, t("battles.resultChecked"))}>{t("battles.check")}</button>
                        <button className="btn btn-ghost btn-sm" disabled={busy !== null} onClick={() => void call(`/battles/${battle.id}/forfeit/`, t("battles.forfeited"))}>{t("battles.forfeit")}</button>
                      </>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      <section className="card mt-6 p-5">
        <h2 className="section-title">{t("battles.opponents")}</h2>
        {opponents.data && opponents.data.length === 0 && <p className="muted mt-3 text-xs">{t("battles.noOpponents")}</p>}
        <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {(opponents.data ?? []).map((player) => (
            <div key={player.id} className="surface-inset flex items-center gap-2 p-2.5">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-[11.5px] font-medium">{player.display_name}</span>
                <span className="muted text-[10px]">{formatNumber(player.competitive_rating, language)}</span>
              </span>
              <button
                className="btn btn-outline btn-sm"
                disabled={player.in_battle || !verified || busy !== null}
                onClick={() => void call("/battles/", t("battles.challengeSent", { name: player.display_name }), "POST", { opponent_id: player.id })}
              >
                {player.in_battle ? t("battles.inBattle") : t("battles.invite")}
              </button>
            </div>
          ))}
        </div>
      </section>

      <section className="card mt-5 p-5">
        <h2 className="section-title">{t("battles.history")}</h2>
        {history.length === 0 ? (
          <EmptyState title={t("battles.empty")} icon={<Trophy size={18} />} />
        ) : (
          <ul className="mt-3 divide-y" style={{ borderColor: "var(--line)" }}>
            {history.map((battle) => {
              const meFirst = battle.player1.id === user?.id;
              const opponent = meFirst ? battle.player2 : battle.player1;
              const delta = meFirst ? battle.p1_delta : battle.p2_delta;
              const won = battle.winner_id === user?.id;
              return (
                <li key={battle.id} className="flex flex-wrap items-center gap-2 py-2.5 text-[11px]">
                  <span className={battle.status === "finished" ? (battle.winner_id === null ? "badge badge-gray" : won ? "badge badge-green" : "badge badge-red") : "badge badge-gray"}>
                    {battle.status === "finished" ? (battle.winner_id === null ? t("battles.draw") : won ? t("battles.winner") : t("battles.opponent")) : t(`battles.status.${battle.status}`)}
                  </span>
                  <span className="flex-1 truncate">{opponent.display_name} · {battle.problem_title || "—"}</span>
                  {battle.status === "finished" && <span className="font-mono" style={{ color: delta > 0 ? "var(--accent)" : delta < 0 ? "var(--error)" : "var(--muted)" }}>{delta > 0 ? "+" : ""}{delta}</span>}
                  <span className="muted">{formatDateTime(battle.created_at, language)}</span>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}
