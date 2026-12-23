"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  CalendarClock,
  CalendarDays,
  Check,
  ExternalLink,
  Plus,
  RefreshCw,
  Swords,
  Trash2,
  Trophy,
} from "lucide-react";
import { RatingChart } from "@/components/lazyCharts";
import { Badge, StatusBadge } from "@/components/ui/Badge";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Drawer } from "@/components/ui/Drawer";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { api, buildQuery, downloadCalendar } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatCountdown, formatDate, formatDateTime, formatNumber } from "@/lib/format";
import { platformColor, platformLabel } from "@/lib/utils";
import type { Contest, Page, RatingPoint } from "@/lib/types";

type ContestStats = {
  total: number;
  completed: number;
  upcoming: number;
  best_rank: number | null;
  current_rating: number | null;
  max_rating: number | null;
  participated: number;
};

type PlatformContest = {
  id: number;
  external_id: string;
  name: string;
  url: string;
  register_url?: string;
  start_at: string;
  duration_minutes: number;
  kind: string;
  registered?: boolean;
};

export default function ContestsPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const [tab, setTab] = useState<"upcoming" | "history">("upcoming");
  const [detail, setDetail] = useState<Contest | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Contest | null>(null);
  const [busy, setBusy] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [newProblem, setNewProblem] = useState("");
  const [nowTick, setNowTick] = useState(0);
  const [now, setNow] = useState(Date.now());
  const [registeredIds, setRegisteredIds] = useState<Set<string>>(new Set());
  const syncedOnce = useRef(false);

  const contests = useApiResource<Page<Contest>>(`/contests/${buildQuery({ page_size: 60, ordering: "-start_at" })}`);
  const stats = useApiResource<ContestStats>("/contests/stats/");
  const ratings = useApiResource<RatingPoint[]>("/contests/rating_history/");
  const platform = useApiResource<PlatformContest[]>("/contests/platform-upcoming/");

  useEffect(() => {
    setNow(Date.now());
    const timer = window.setInterval(() => {
      setNowTick((value) => value + 1);
      setNow(Date.now());
    }, 60_000);
    return () => window.clearInterval(timer);
  }, []);

  // Pull the user's rated Codeforces contests into the history tab once per visit.
  useEffect(() => {
    if (syncedOnce.current) return;
    syncedOnce.current = true;
    api<{ needs_verification?: boolean }>("/contests/sync-history/", { method: "POST" })
      .then((result) => {
        if (result.needs_verification) return;
        void contests.reload(true);
        void ratings.reload(true);
        void stats.reload(true);
      })
      .catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const upcoming = useMemo(
    () =>
      [...(platform.data ?? [])]
        .filter((contest) => new Date(contest.start_at).getTime() > now)
        .sort((a, b) => new Date(a.start_at).getTime() - new Date(b.start_at).getTime()),
    [platform.data, now],
  );

  const history = useMemo(() => {
    const results = contests.data?.results ?? [];
    return results
      .filter((contest) => contest.status === "completed" || new Date(contest.start_at).getTime() <= now)
      .sort((a, b) => new Date(b.start_at).getTime() - new Date(a.start_at).getTime());
  }, [contests.data, now]);

  async function markRegistered(contest: PlatformContest) {
    try {
      await api("/contests/platform-register/", {
        method: "POST",
        body: JSON.stringify({ external_id: contest.external_id }),
      });
      setRegisteredIds((current) => new Set(current).add(contest.external_id));
    } catch {
      // The registration link still opens even if local tracking fails.
    }
  }

  async function saveCalendar() {
    try {
      const blob = await downloadCalendar();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "codepulse-contests.ics";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      toast(t("contests.calendarSaved"));
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    }
  }

  async function syncHistory() {
    setSyncing(true);
    try {
      const result = await api<{ synced: number; needs_verification?: boolean }>("/contests/sync-history/", { method: "POST" });
      if (result.needs_verification) {
        toast(t("contests.verifyToSync"), "error");
      } else {
        toast(t("contests.synced", { count: result.synced }));
      }
      refreshAll();
      void platform.reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setSyncing(false);
    }
  }

  function refreshAll() {
    void contests.reload(true);
    void stats.reload(true);
    void ratings.reload(true);
    if (detail) {
      api<Contest>(`/contests/${detail.id}/`).then(setDetail).catch(() => undefined);
    }
  }

  async function deleteContest() {
    if (!deleteTarget) return;
    setBusy(true);
    try {
      await api(`/contests/${deleteTarget.id}/`, { method: "DELETE" });
      toast(t("contests.deleted"));
      setDeleteTarget(null);
      if (detail?.id === deleteTarget.id) setDetail(null);
      refreshAll();
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(false);
    }
  }

  async function addContestProblem(event: React.FormEvent) {
    event.preventDefault();
    if (!detail || !newProblem.trim()) return;
    try {
      await api(`/contests/${detail.id}/problems/`, {
        method: "POST",
        body: JSON.stringify({ name: newProblem.trim() }),
      });
      setNewProblem("");
      const fresh = await api<Contest>(`/contests/${detail.id}/`);
      setDetail(fresh);
      contests.reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    }
  }

  async function toggleSolved(problemId: number, solved: boolean) {
    if (!detail) return;
    try {
      await api(`/contests/${detail.id}/problems/`, {
        method: "POST",
        body: JSON.stringify({ problem_id: problemId, solved }),
      });
      const fresh = await api<Contest>(`/contests/${detail.id}/`);
      setDetail(fresh);
      contests.reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    }
  }

  if (contests.loading && !contests.data && platform.loading && !platform.data) return <div className="page-container"><PageSkeleton /></div>;

  if (contests.error && !contests.data) {
    return (
      <div className="page-container">
        <div className="card mx-auto max-w-xl p-8 text-center">
          <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
          <p className="muted mt-2 text-xs">{contests.error}</p>
          <button className="btn btn-primary mt-4" onClick={() => void contests.reload()}>{t("common.retry")}</button>
        </div>
      </div>
    );
  }

  const stat = stats.data;
  const statCards = [
    { label: t("contests.participated"), value: formatNumber(stat?.completed ?? 0, language), icon: Swords },
    { label: t("contests.bestRank"), value: stat?.best_rank ? formatNumber(stat.best_rank, language) : "—", icon: Trophy },
    { label: t("contests.currentRating"), value: stat?.current_rating ? formatNumber(stat.current_rating, language) : "—", icon: Trophy },
    { label: t("contests.maxRating"), value: stat?.max_rating ? formatNumber(stat.max_rating, language) : "—", icon: Trophy },
  ];

  return (
    <div className="page-container">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">{t("nav.workspace")}</p>
          <h1 className="page-title mt-2">{t("contests.title")}</h1>
          <p className="text2 mt-1.5 max-w-2xl text-sm">{t("contests.subtitle")}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button className="btn btn-outline" onClick={() => void saveCalendar()}>
            <CalendarDays size={14} /> {t("contests.calendar")}
          </button>
          <button className="btn btn-outline" onClick={() => void syncHistory()} disabled={syncing}>
            <RefreshCw size={14} className={syncing ? "spin" : ""} /> {t("contests.syncHistory")}
          </button>
        </div>
      </div>

      <div className="mt-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {statCards.map((card) => (
          <article key={card.label} className="card p-4">
            <div className="flex items-center justify-between">
              <p className="mini-label truncate">{card.label}</p>
              <card.icon size={15} style={{ color: "var(--accent)" }} />
            </div>
            <p className="stat-value mt-2.5 text-2xl">{card.value}</p>
          </article>
        ))}
      </div>

      <div className="mt-5 flex items-center gap-2">
        <div className="flex rounded-lg border p-0.5" style={{ borderColor: "var(--line)", background: "var(--card)" }}>
          {(["upcoming", "history"] as const).map((value) => (
            <button
              key={value}
              onClick={() => setTab(value)}
              className="rounded-md px-3 py-1.5 text-xs font-medium transition-colors"
              style={tab === value ? { background: "var(--green-soft)", color: "var(--text)" } : { color: "var(--muted)" }}
            >
              {t(`contests.${value}`)} ({value === "upcoming" ? upcoming.length : history.length})
            </button>
          ))}
        </div>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <div className="min-w-0 space-y-3">
          {tab === "upcoming" ? (
            platform.loading && !platform.data ? (
              <div className="card p-4"><PageSkeleton /></div>
            ) : upcoming.length === 0 ? (
              <div className="card">
                <EmptyState title={t("contests.noUpcoming")} body={t("contests.upcomingEmpty")} icon={<CalendarClock size={20} />} />
              </div>
            ) : upcoming.map((contest) => (
              <article key={contest.external_id} className="card card-hover flex flex-wrap items-center gap-3 p-4">
                <div className="grid h-11 w-11 shrink-0 place-items-center rounded-xl text-[10px] font-bold" style={{ background: "var(--green-soft)", color: "var(--accent)" }}>
                  CF
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold">{contest.name}</p>
                  <p className="muted mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[10px]">
                    <span className="flex items-center gap-1"><span className="h-1.5 w-1.5 rounded-full" style={{ background: platformColor("codeforces") }} /> {platformLabel("codeforces")}</span>
                    <span>·</span>
                    <span>{formatDateTime(contest.start_at, language)}</span>
                    {contest.duration_minutes > 0 && (
                      <>
                        <span>·</span>
                        <span>{formatNumber(contest.duration_minutes, language)} {t("common.minutes")}</span>
                      </>
                    )}
                  </p>
                </div>
                <div className="text-end">
                  <p className="mini-label">{t("contests.countdown")}</p>
                  <p className="mt-0.5 text-xs font-bold" style={{ color: "var(--accent)" }} key={nowTick}>{formatCountdown(contest.start_at, language)}</p>
                </div>
                <div className="flex items-center gap-1.5">
                  {contest.registered || registeredIds.has(contest.external_id) ? (
                    <button type="button" className="btn btn-outline btn-sm" disabled>
                      <Check size={12} /> {t("contests.registered")}
                    </button>
                  ) : (
                    <a
                      href={contest.register_url ?? `https://codeforces.com/contestRegistration/${contest.external_id}`}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="btn btn-primary btn-sm"
                      onClick={() => void markRegistered(contest)}
                    >
                      {t("contests.register")} <ExternalLink size={12} />
                    </a>
                  )}
                  <a href={contest.url} target="_blank" rel="noreferrer noopener" className="icon-btn h-8 w-8" aria-label={t("problems.url")}>
                    <ExternalLink size={13} />
                  </a>
                </div>
              </article>
            ))
          ) : history.length === 0 ? (
            <div className="card"><EmptyState title={t("contests.noHistory")} body={t("contests.subtitle")} icon={<Trophy size={20} />} /></div>
          ) : (
            <div className="card overflow-hidden">
              <div className="table-wrap">
                <table className="cp-table">
                  <thead>
                    <tr>
                      <th>{t("contests.name")}</th>
                      <th className="hidden sm:table-cell">{t("common.date")}</th>
                      <th>{t("contests.rank")}</th>
                      <th>{t("contests.ratingChange")}</th>
                      <th className="hidden md:table-cell">{t("contests.solved")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {history.map((contest) => (
                      <tr key={contest.id} className="cursor-pointer" onClick={() => setDetail(contest)}>
                        <td>
                          <div className="flex items-center gap-2">
                            <span className="h-2 w-2 rounded-full" style={{ background: platformColor(contest.platform) }} />
                            <div>
                              <p className="font-medium">{contest.name}</p>
                              <p className="muted text-[10px]">{platformLabel(contest.platform)}</p>
                            </div>
                          </div>
                        </td>
                        <td className="muted hidden text-[11px] sm:table-cell">{formatDate(contest.start_at, language)}</td>
                        <td className="text-xs">{contest.rank ? formatNumber(contest.rank, language) : "—"}</td>
                        <td>
                          {contest.rating_change !== null ? (
                            <span className="text-xs font-semibold" style={{ color: contest.rating_change >= 0 ? "var(--success)" : "var(--error)" }}>
                              {contest.rating_change >= 0 ? "+" : ""}{formatNumber(contest.rating_change, language)}
                            </span>
                          ) : <span className="muted">—</span>}
                        </td>
                        <td className="muted hidden text-xs md:table-cell">
                          {formatNumber(contest.solved_count, language)}
                          {contest.total_problems ? `/${formatNumber(contest.total_problems, language)}` : ""} {t("contests.solved").toLowerCase()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        <div className="min-w-0 space-y-4">
          <section className="card p-5">
            <h2 className="section-title">{t("overview.ratingProgression")}</h2>
            <div className="mt-4">
              {ratings.data && ratings.data.length > 0 ? (
                <RatingChart data={ratings.data.map((point) => ({ date: point.recorded_at.slice(0, 10), rating: point.rating, platform: point.platform }))} height={230} />
              ) : (
                <EmptyState title={t("overview.noRating")} body={t("overview.noRatingSub")} icon={<Trophy size={18} />} />
              )}
            </div>
          </section>
          <section className="card p-5">
            <h2 className="section-title">{t("contests.performance")}</h2>
            <div className="mt-4 space-y-3">
              {history.slice(0, 5).map((contest) => (
                <div key={contest.id} className="flex items-center justify-between gap-3 text-xs">
                  <span className="truncate">{contest.name}</span>
                  <span className="muted shrink-0">{contest.rank ? `#${formatNumber(contest.rank, language)}` : "—"}</span>
                </div>
              ))}
              {history.length === 0 && <p className="muted text-xs">{t("contests.noHistory")}</p>}
            </div>
          </section>
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title={t("common.delete")}
        message={t("contests.confirmDelete")}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void deleteContest()}
        busy={busy}
      />

      <Drawer
        open={Boolean(detail)}
        onClose={() => setDetail(null)}
        title={detail?.name ?? ""}
        footer={detail ? (
          <button className="btn btn-danger" onClick={() => setDeleteTarget(detail)}><Trash2 size={14} /> {t("common.delete")}</button>
        ) : null}
      >
        {detail && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="purple">{platformLabel(detail.platform)}</Badge>
              <StatusBadge status={detail.status} />
              {detail.reminder && <Badge tone="amber">{t("contests.reminder")}</Badge>}
            </div>
            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div className="surface-inset p-3"><dt className="muted text-[10px]">{t("contests.start")}</dt><dd className="mt-1 font-medium">{formatDateTime(detail.start_at, language)}</dd></div>
              <div className="surface-inset p-3"><dt className="muted text-[10px]">{t("contests.rank")}</dt><dd className="mt-1 font-medium">{detail.rank ? `#${formatNumber(detail.rank, language)}` : "—"}</dd></div>
              <div className="surface-inset p-3"><dt className="muted text-[10px]">{t("contests.ratingBefore")}</dt><dd className="mt-1 font-medium">{formatNumber(detail.rating_before, language)}</dd></div>
              <div className="surface-inset p-3"><dt className="muted text-[10px]">{t("contests.ratingAfter")}</dt><dd className="mt-1 font-medium">{formatNumber(detail.rating_after, language)}</dd></div>
              <div className="surface-inset p-3"><dt className="muted text-[10px]">{t("contests.solved")}</dt><dd className="mt-1 font-medium">
                {formatNumber(detail.solved_count, language)}
                {detail.total_problems ? `/${formatNumber(detail.total_problems, language)}` : ""}
              </dd></div>
              <div className="surface-inset p-3"><dt className="muted text-[10px]">{t("contests.ratingChange")}</dt><dd className="mt-1 font-medium" style={{ color: (detail.rating_change ?? 0) >= 0 ? "var(--success)" : "var(--error)" }}>{detail.rating_change === null ? "—" : `${detail.rating_change >= 0 ? "+" : ""}${detail.rating_change}`}</dd></div>
            </dl>
            {detail.url && <a href={detail.url} target="_blank" rel="noreferrer noopener" className="link-green flex items-center gap-1.5 text-xs"><ExternalLink size={13} /> {t("problems.url")}</a>}
            <div>
              <h3 className="text-xs font-semibold">{t("problems.attemptHistory")}</h3>
              <ul className="mt-2 space-y-2">
                {detail.problems.map((problem) => (
                  <li key={problem.id} className="surface-inset flex items-center gap-2 p-2.5 text-xs">
                    <input type="checkbox" checked={problem.solved} onChange={(event) => void toggleSolved(problem.id, event.target.checked)} className="accent-[var(--green)]" />
                    <span className={problem.solved ? "line-through opacity-70" : ""}>{problem.name}</span>
                    <button
                      className="ms-auto text-[var(--muted)] hover:text-[var(--error)]"
                      aria-label={t("common.delete")}
                      onClick={async () => {
                        await api(`/contests/${detail.id}/problems/?problem_id=${problem.id}`, { method: "DELETE" }).catch(() => undefined);
                        const fresh = await api<Contest>(`/contests/${detail.id}/`);
                        setDetail(fresh);
                        contests.reload(true);
                      }}
                    >
                      <Trash2 size={12} />
                    </button>
                  </li>
                ))}
                {detail.problems.length === 0 && <li className="muted text-xs">{t("common.noData")}</li>}
              </ul>
              <form onSubmit={(event) => void addContestProblem(event)} className="mt-2 flex gap-2">
                <input className="input" value={newProblem} onChange={(event) => setNewProblem(event.target.value)} placeholder="A, B, Two Sum…" />
                <button className="btn btn-secondary btn-sm shrink-0"><Plus size={12} /></button>
              </form>
            </div>
            <div>
              <h3 className="text-xs font-semibold">{t("common.notes")}</h3>
              <p className="text2 mt-2 whitespace-pre-wrap rounded-lg p-3 text-xs leading-6" style={{ background: "var(--bg2)", border: "1px solid var(--line)" }}>{detail.notes || t("common.noData")}</p>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}
