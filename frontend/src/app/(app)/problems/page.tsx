"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Bookmark,
  BookmarkCheck,
  ExternalLink,
  Pencil,
  Plus,
  Search,
  Trash2,
} from "lucide-react";
import { Badge, DifficultyBadge, StatusBadge } from "@/components/ui/Badge";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Drawer } from "@/components/ui/Drawer";
import { EmptyState } from "@/components/ui/EmptyState";
import { Field } from "@/components/ui/Field";
import { Pagination } from "@/components/ui/Pagination";
import { Skeleton } from "@/components/ui/Skeleton";
import { ProblemForm, type ProblemPrefill } from "@/components/problems/ProblemForm";
import { ApiError, api, buildQuery } from "@/lib/api";
import { hasNativeBridge, queueOfflineAction } from "@/lib/native";
import { useI18n } from "@/lib/i18n";
import { useApiResource } from "@/lib/useApi";
import { formatDate, formatDuration, formatNumber } from "@/lib/format";
import { platformColor, platformLabel, ratingColor } from "@/lib/utils";
import { useToast } from "@/lib/toast";
import type { Page, Problem } from "@/lib/types";

const STATUSES = ["solved", "attempted", "unsolved", "needs_review"];
const PLATFORMS = ["codeforces", "codechef", "atcoder", "leetcode", "quera", "custom"];
const DIFFICULTIES = ["easy", "medium", "hard", "unknown"];
const RATING_OPTIONS = Array.from({ length: 28 }, (_, index) => 800 + index * 100);

/** Build add-form values from a shared problem link (for example a Codeforces problem URL). */
function prefillFromLink(rawUrl: string): ProblemPrefill {
  const url = rawUrl.trim();
  const match = url.match(/codeforces\.com\/(?:problemset\/problem|contest|gym)\/(\d+)\/(?:problem\/)?([A-Za-z0-9]+)/i);
  if (match) {
    const externalId = `${match[1]}${match[2]}`;
    return {
      title: `Codeforces ${externalId}`,
      platform: "codeforces",
      external_id: externalId,
      url: `https://codeforces.com/problemset/problem/${match[1]}/${match[2]}`,
    };
  }
  return { url };
}

export default function ProblemsPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [status, setStatus] = useState("");
  const [platform, setPlatform] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [rating, setRating] = useState("");
  const [ordering, setOrdering] = useState("-updated_at");
  const [selected, setSelected] = useState<number[]>([]);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Problem | null>(null);
  const [prefill, setPrefill] = useState<ProblemPrefill | null>(null);
  const [detail, setDetail] = useState<Problem | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Problem | null>(null);
  const [bulkDelete, setBulkDelete] = useState(false);
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState({ outcome: "solved", duration: "", note: "" });
  const [attemptError, setAttemptError] = useState("");

  useEffect(() => {
    const timer = window.setTimeout(() => { setDebouncedSearch(search); setPage(1); }, 320);
    return () => window.clearTimeout(timer);
  }, [search]);

  const path = useMemo(() => `/problems/${buildQuery({
    page,
    page_size: 20,
    search: debouncedSearch,
    status,
    platform,
    difficulty,
    rating,
    ordering,
  })}`, [page, debouncedSearch, status, platform, difficulty, rating, ordering]);

  const { data, error, loading, reload } = useApiResource<Page<Problem>>(path);

  const refresh = useCallback(() => { void reload(true); }, [reload]);

  // Deep links: ?new=1 opens the form, ?open=ID opens the drawer, ?add=URL is share-to-add.
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const sharedLink = hasNativeBridge() ? params.get("add") : null;
    if (sharedLink) {
      setEditing(null);
      setPrefill(prefillFromLink(sharedLink));
      setFormOpen(true);
    } else if (params.get("new") === "1") {
      setFormOpen(true);
    }
    const openId = params.get("open");
    if (openId) {
      api<Problem>(`/problems/${openId}/`)
        .then((problem) => setDetail(problem))
        .catch(() => undefined);
    }
  }, []);

  async function toggleBookmark(problem: Problem) {
    const nextBookmarked = !problem.is_bookmarked;
    try {
      const updated = await api<Problem>(`/problems/${problem.id}/`, {
        method: "PATCH",
        body: JSON.stringify({ is_bookmarked: nextBookmarked }),
      });
      if (detail?.id === updated.id) setDetail(updated);
      refresh();
      toast(t(updated.is_bookmarked ? "problems.bookmarked" : "problems.bookmarkRemoved"));
    } catch (err) {
      if (err instanceof ApiError && err.status === 0) {
        const queued = await queueOfflineAction(
          "problem_bookmark",
          { problem_id: problem.id, base_updated_at: problem.updated_at, is_bookmarked: nextBookmarked },
          problem.title,
        );
        if (queued) {
          if (detail?.id === problem.id) setDetail({ ...problem, is_bookmarked: nextBookmarked });
          toast(t("offline.queued"));
          return;
        }
      }
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    }
  }

  async function setProblemStatus(problem: Problem, nextStatus: string) {
    try {
      const updated = await api<Problem>(`/problems/${problem.id}/`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      });
      if (detail?.id === updated.id) setDetail(updated);
      refresh();
      toast(t("problems.saved"));
    } catch (err) {
      if (err instanceof ApiError && err.status === 0) {
        const queued = await queueOfflineAction(
          "problem_status",
          { problem_id: problem.id, base_updated_at: problem.updated_at, status: nextStatus },
          problem.title,
        );
        if (queued) {
          if (detail?.id === problem.id) setDetail({ ...problem, status: nextStatus as Problem["status"] });
          toast(t("offline.queued"));
          return;
        }
      }
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    }
  }

  async function removeProblem() {
    if (!deleteTarget) return;
    setBusy(true);
    try {
      await api(`/problems/${deleteTarget.id}/`, { method: "DELETE" });
      setDeleteTarget(null);
      if (detail?.id === deleteTarget.id) setDetail(null);
      toast(t("problems.deleted"));
      refresh();
    } catch (err) {
      toast(err instanceof Error ? err.message : t("problems.deleteFailed"), "error");
    } finally {
      setBusy(false);
    }
  }

  async function runBulk(operation: string, body: Record<string, unknown> = {}) {
    if (selected.length === 0) return;
    setBusy(true);
    try {
      const result = await api<{ deleted?: number; updated?: number }>("/problems/bulk/", {
        method: "POST",
        body: JSON.stringify({ ids: selected, operation, ...body }),
      });
      const doneKey = operation === "delete" ? "problems.bulkDeleted" : operation === "bookmark" ? "problems.bulkBookmarked" : "problems.bulkStatusUpdated";
      toast(t(doneKey, { count: result.updated ?? result.deleted ?? selected.length }));
      setSelected([]);
      setBulkDelete(false);
      refresh();
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(false);
    }
  }

  async function addToReview(problem: Problem) {
    try {
      await api("/reviews/", {
        method: "POST",
        body: JSON.stringify({ problem: problem.id, priority: "medium" }),
      });
      toast(t("problems.addedToReview"));
    } catch (err) {
      if (err instanceof ApiError && (err.status === 400 || err.status === 409)) {
        toast(t("problems.reviewDuplicate"), "info");
      } else {
        toast(err instanceof Error ? err.message : t("errors.generic"), "error");
      }
    }
  }

  async function recordAttempt(event: React.FormEvent) {
    event.preventDefault();
    if (!detail) return;
    setAttemptError("");
    setBusy(true);
    try {
      const updated = await api<Problem>(`/problems/${detail.id}/attempts/`, {
        method: "POST",
        body: JSON.stringify({
          outcome: attempt.outcome,
          duration_minutes: attempt.duration ? Number(attempt.duration) : null,
          note: attempt.note,
        }),
      });
      void updated;
      const fresh = await api<Problem>(`/problems/${detail.id}/`);
      setDetail(fresh);
      setAttempt({ outcome: "solved", duration: "", note: "" });
      toast(t("problems.attemptSaved"));
      refresh();
    } catch (err) {
      setAttemptError(err instanceof Error ? err.message : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  const allChecked = Boolean(data && data.results.length > 0 && selected.length === data.results.length);

  return (
    <div className="page-container">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">{t("nav.workspace")}</p>
          <h1 className="page-title mt-2">{t("problems.title")}</h1>
          <p className="text2 mt-1.5 max-w-2xl text-sm">{t("problems.subtitle")}</p>
        </div>
        <button className="btn btn-primary" onClick={() => { setEditing(null); setFormOpen(true); }}>
          <Plus size={15} /> {t("problems.add")}
        </button>
      </div>

      <div className="card mt-6 p-4">
        <div className="flex flex-col gap-2.5 lg:flex-row lg:items-center">
          <div className="relative flex-1">
            <span className="search-icon" aria-hidden="true">
              <Search size={14} />
            </span>
            <input
              className="input ps-11"
              placeholder={t("problems.searchPlaceholder")}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              aria-label={t("common.search")}
            />
          </div>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-5">
            <select className="select" value={status} onChange={(event) => { setStatus(event.target.value); setPage(1); }} aria-label={t("common.status")}>
              <option value="">{t("problems.allStatuses")}</option>
              {STATUSES.map((value) => <option key={value} value={value}>{t(`status.${value}`)}</option>)}
            </select>
            <select className="select" value={platform} onChange={(event) => { setPlatform(event.target.value); setPage(1); }} aria-label={t("common.platform")}>
              <option value="">{t("problems.allPlatforms")}</option>
              {PLATFORMS.map((value) => <option key={value} value={value}>{platformLabel(value)}</option>)}
            </select>
            <select className="select" value={difficulty} onChange={(event) => { setDifficulty(event.target.value); setPage(1); }} aria-label={t("common.difficulty")}>
              <option value="">{t("problems.allDifficulties")}</option>
              {DIFFICULTIES.map((value) => <option key={value} value={value}>{t(`difficulty.${value}`)}</option>)}
            </select>
            <select className="select" value={rating} onChange={(event) => { setRating(event.target.value); setPage(1); }} aria-label={t("common.rating")}>
              <option value="">{t("problems.allRatings")}</option>
              {RATING_OPTIONS.map((value) => <option key={value} value={value}>{formatNumber(value, language)}</option>)}
            </select>
            <select className="select" value={ordering} onChange={(event) => setOrdering(event.target.value)} aria-label={t("common.sort")}>
              <option value="-updated_at">{t("problems.newest")}</option>
              <option value="updated_at">{t("problems.oldest")}</option>
              <option value="title">{t("problems.titleAZ")}</option>
              <option value="difficulty">{t("problems.difficultySort")}</option>
              <option value="-rating">{t("problems.ratingSortHigh")}</option>
              <option value="rating">{t("problems.ratingSortLow")}</option>
            </select>
          </div>
        </div>
        {(search || status || platform || difficulty || rating) && (
          <button
            className="link-green mt-3 text-[11px]"
            onClick={() => { setSearch(""); setStatus(""); setPlatform(""); setDifficulty(""); setRating(""); setPage(1); }}
          >
            {t("common.reset")}
          </button>
        )}
      </div>

      {selected.length > 0 && (
        <div className="card mt-3 flex flex-wrap items-center gap-2 p-3">
          <span className="text-xs font-semibold">{t("problems.selectedCount", { count: selected.length })}</span>
          <div className="ms-auto flex flex-wrap items-center gap-2">
            <select
              className="select h-8 w-auto py-1 text-xs"
              value=""
              onChange={(event) => { if (event.target.value) void runBulk("status", { status: event.target.value }); }}
              aria-label={t("problems.bulkStatus")}
            >
              <option value="">{t("problems.bulkStatus")}</option>
              {STATUSES.map((value) => <option key={value} value={value}>{t(`status.${value}`)}</option>)}
            </select>
            <button className="btn btn-secondary btn-sm" onClick={() => void runBulk("bookmark", { value: true })} disabled={busy}>
              <Bookmark size={12} /> {t("problems.bulkBookmark")}
            </button>
            <button className="btn btn-danger btn-sm" onClick={() => setBulkDelete(true)} disabled={busy}>
              <Trash2 size={12} /> {t("problems.bulkDelete")}
            </button>
            <button className="btn btn-ghost btn-sm" onClick={() => setSelected([])}>{t("problems.clearSelection")}</button>
          </div>
        </div>
      )}

      <div className="card mt-4 overflow-hidden">
        {loading ? (
          <div className="space-y-2 p-4">
            {[0, 1, 2, 3, 4, 5].map((item) => <Skeleton key={item} className="h-11 w-full" />)}
          </div>
        ) : error ? (
          <div className="p-8 text-center">
            <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
            <p className="muted mt-2 text-xs">{error}</p>
            <button className="btn btn-primary mt-4" onClick={() => void reload()}>{t("common.retry")}</button>
          </div>
        ) : !data || data.results.length === 0 ? (
          <EmptyState
            title={t("problems.emptyTitle")}
            body={t("problems.emptyBody")}
            icon={<Plus size={20} />}
            action={<button className="btn btn-primary" onClick={() => { setEditing(null); setFormOpen(true); }}>{t("problems.add")}</button>}
          />
        ) : (
          <>
            <div className="table-wrap">
              <table className="cp-table">
                <thead>
                  <tr>
                    <th className="w-9">
                      <input
                        type="checkbox"
                        checked={allChecked}
                        onChange={(event) => setSelected(event.target.checked ? data.results.map((item) => item.id) : [])}
                        aria-label={t("common.select")}
                        className="accent-[var(--green)]"
                      />
                    </th>
                    <th>{t("common.title")}</th>
                    <th className="hidden md:table-cell">{t("common.status")}</th>
                    <th className="hidden sm:table-cell">{t("common.rating")}</th>
                    <th className="hidden lg:table-cell">{t("common.difficulty")}</th>
                    <th className="hidden xl:table-cell">{t("common.topics")}</th>
                    <th className="hidden lg:table-cell">{t("common.date")}</th>
                    <th className="w-24 text-end">{t("common.actions")}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((problem) => (
                    <tr key={problem.id} className="cursor-pointer" onClick={() => setDetail(problem)}>
                      <td onClick={(event) => event.stopPropagation()}>
                        <input
                          type="checkbox"
                          checked={selected.includes(problem.id)}
                          onChange={(event) => setSelected((current) => event.target.checked ? [...current, problem.id] : current.filter((id) => id !== problem.id))}
                          aria-label={problem.title}
                          className="accent-[var(--green)]"
                        />
                      </td>
                      <td>
                        <div className="flex items-center gap-2">
                          <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: platformColor(problem.platform) }} />
                          <div className="min-w-0">
                            <p className="truncate font-medium">{problem.title}</p>
                            <p className="muted mt-0.5 text-[10px]">{platformLabel(problem.platform)}{problem.external_id ? ` · ${problem.external_id}` : ""}</p>
                          </div>
                          {problem.source !== "manual" && <Badge tone="gray">{t(`problems.source.${problem.source}`)}</Badge>}
                        </div>
                      </td>
                      <td className="hidden md:table-cell"><StatusBadge status={problem.status} /></td>
                      <td className="hidden sm:table-cell">
                        {problem.rating ? (
                          <span
                            className="badge font-mono"
                            style={{
                              color: ratingColor(problem.rating),
                              borderColor: `color-mix(in srgb, ${ratingColor(problem.rating)} 35%, transparent)`,
                              background: `color-mix(in srgb, ${ratingColor(problem.rating)} 12%, transparent)`,
                            }}
                          >
                            {formatNumber(problem.rating, language)}
                          </span>
                        ) : (
                          <span className="text-[11px] text-[var(--muted)]">—</span>
                        )}
                      </td>
                      <td className="hidden lg:table-cell"><DifficultyBadge difficulty={problem.difficulty} /></td>
                      <td className="hidden xl:table-cell">
                        <div className="flex max-w-[220px] flex-wrap gap-1">
                          {problem.topics.slice(0, 3).map((topic) => <span key={topic} className="chip px-2 py-0.5 text-[10px]">{topic}</span>)}
                          {problem.topics.length > 3 && <span className="muted text-[10px]">+{problem.topics.length - 3}</span>}
                        </div>
                      </td>
                      <td className="muted hidden whitespace-nowrap text-[11px] lg:table-cell">{formatDate(problem.updated_at, language, { month: "short", day: "numeric" })}</td>
                      <td onClick={(event) => event.stopPropagation()}>
                        <div className="flex items-center justify-end gap-1">
                          <button className="icon-btn h-7 w-7 border-0 bg-transparent" onClick={() => void toggleBookmark(problem)} aria-label={t("problems.bookmark")}>
                            {problem.is_bookmarked ? <BookmarkCheck size={14} style={{ color: "var(--accent)" }} /> : <Bookmark size={14} />}
                          </button>
                          <button className="icon-btn h-7 w-7 border-0 bg-transparent" onClick={() => { setEditing(problem); setFormOpen(true); }} aria-label={t("common.edit")}>
                            <Pencil size={13} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="border-t px-3" style={{ borderColor: "var(--line)" }}>
              <Pagination page={page} pageSize={20} count={data.count} onChange={setPage} />
            </div>
          </>
        )}
      </div>

      <ProblemForm
        open={formOpen}
        problem={editing}
        prefill={prefill}
        onClose={() => { setFormOpen(false); if (hasNativeBridge()) setPrefill(null); }}
        onSaved={() => { setPrefill(null); toast(t("problems.saved")); refresh(); }}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title={t("common.delete")}
        message={t("problems.confirmDelete")}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void removeProblem()}
        busy={busy}
      />
      <ConfirmDialog
        open={bulkDelete}
        title={t("problems.bulkDelete")}
        message={t("problems.confirmBulkDelete", { count: selected.length })}
        onCancel={() => setBulkDelete(false)}
        onConfirm={() => void runBulk("delete")}
        busy={busy}
      />

      <Drawer
        open={Boolean(detail)}
        onClose={() => setDetail(null)}
        title={detail?.title ?? ""}
        footer={detail ? (
          <>
            <button className="btn btn-outline" onClick={() => { setEditing(detail); setDetail(null); setFormOpen(true); }}>
              <Pencil size={14} /> {t("common.edit")}
            </button>
            <button className="btn btn-secondary" onClick={() => void addToReview(detail)}>{t("problems.addToReview")}</button>
            <button
              className="btn btn-outline"
              onClick={() => void setProblemStatus(detail, detail.status === "solved" ? "unsolved" : "solved")}
            >
              {detail.status === "solved" ? t("problems.markUnsolved") : t("problems.markSolved")}
            </button>
            <button className="btn btn-danger" onClick={() => setDeleteTarget(detail)}><Trash2 size={14} /> {t("common.delete")}</button>
          </>
        ) : null}
      >
        {detail && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={detail.status} />
              <DifficultyBadge difficulty={detail.difficulty} />
              {detail.rating && (
                <span
                  className="badge font-mono"
                  style={{
                    color: ratingColor(detail.rating),
                    borderColor: `color-mix(in srgb, ${ratingColor(detail.rating)} 35%, transparent)`,
                    background: `color-mix(in srgb, ${ratingColor(detail.rating)} 12%, transparent)`,
                  }}
                >
                  {formatNumber(detail.rating, language)}
                </span>
              )}
              <Badge tone="purple">{platformLabel(detail.platform)}</Badge>
              <button className="chip ms-auto" onClick={() => void toggleBookmark(detail)} data-active={detail.is_bookmarked}>
                {detail.is_bookmarked ? <BookmarkCheck size={12} /> : <Bookmark size={12} />} {t("problems.bookmark")}
              </button>
            </div>

            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div className="surface-inset p-3">
                <dt className="muted text-[10px]">{t("problems.externalId")}</dt>
                <dd className="mt-1 font-medium">{detail.external_id || "—"}</dd>
              </div>
              <div className="surface-inset p-3">
                <dt className="muted text-[10px]">{t("common.rating")}</dt>
                <dd className="mt-1 font-mono font-medium" style={{ color: detail.rating ? ratingColor(detail.rating) : undefined }}>
                  {detail.rating ? formatNumber(detail.rating, language) : "—"}
                </dd>
              </div>
              <div className="surface-inset p-3">
                <dt className="muted text-[10px]">{t("problems.solvingTime")}</dt>
                <dd className="mt-1 font-medium">{formatDuration(detail.solving_time_minutes, language)}</dd>
              </div>
              <div className="surface-inset p-3">
                <dt className="muted text-[10px]">{t("problems.solvedAt")}</dt>
                <dd className="mt-1 font-medium">{detail.solved_at ? formatDate(detail.solved_at, language, { dateStyle: "medium" }) : "—"}</dd>
              </div>
              <div className="surface-inset p-3">
                <dt className="muted text-[10px]">{t("common.topics")}</dt>
                <dd className="mt-1 flex flex-wrap gap-1">{detail.topics.length ? detail.topics.map((topic) => <span key={topic} className="chip px-1.5 py-0 text-[9px]">{topic}</span>) : "—"}</dd>
              </div>
            </dl>

            {detail.url && (
              <a href={detail.url} target="_blank" rel="noreferrer noopener" className="link-green flex items-center gap-1.5 text-xs">
                <ExternalLink size={13} /> {t("problems.url")}
              </a>
            )}

            <div>
              <h3 className="text-xs font-semibold">{t("problems.personalNotes")}</h3>
              <p className="text2 mt-2 whitespace-pre-wrap rounded-lg p-3 text-xs leading-6" style={{ background: "var(--bg2)", border: "1px solid var(--line)" }}>
                {detail.personal_notes || t("reviews.notesEmpty")}
              </p>
            </div>

            <div>
              <h3 className="text-xs font-semibold">{t("problems.attemptHistory")}</h3>
              {detail.attempts.length === 0 ? (
                <p className="muted mt-2 text-xs">{t("problems.noAttempts")}</p>
              ) : (
                <ul className="mt-2 space-y-2">
                  {detail.attempts.map((item) => (
                    <li key={item.id} className="surface-inset flex items-center justify-between gap-3 p-2.5 text-xs">
                      <span className="flex items-center gap-2">
                        <span className="badge badge-gray">{t(`problems.outcome.${item.outcome}`)}</span>
                        {item.duration_minutes ? <span className="muted">{formatDuration(item.duration_minutes, language)}</span> : null}
                      </span>
                      <span className="muted text-[10px]">{formatDate(item.created_at, language, { month: "short", day: "numeric" })}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <form onSubmit={(event) => void recordAttempt(event)} className="surface-inset space-y-3 p-3.5">
              <h3 className="text-xs font-semibold">{t("problems.addAttempt")}</h3>
              <div className="grid grid-cols-2 gap-2.5">
                <Field label={t("problems.attemptOutcome")} htmlFor="attempt-outcome">
                  <select id="attempt-outcome" className="select" value={attempt.outcome} onChange={(event) => setAttempt((current) => ({ ...current, outcome: event.target.value }))}>
                    <option value="solved">{t("problems.outcome.solved")}</option>
                    <option value="partial">{t("problems.outcome.partial")}</option>
                    <option value="failed">{t("problems.outcome.failed")}</option>
                  </select>
                </Field>
                <Field label={t("problems.attemptDuration")} htmlFor="attempt-duration">
                  <input id="attempt-duration" className="input" type="number" min={1} value={attempt.duration} onChange={(event) => setAttempt((current) => ({ ...current, duration: event.target.value }))} />
                </Field>
              </div>
              <Field label={t("problems.attemptNote")} htmlFor="attempt-note">
                <input id="attempt-note" className="input" value={attempt.note} onChange={(event) => setAttempt((current) => ({ ...current, note: event.target.value }))} maxLength={400} />
              </Field>
              {attemptError && <p className="field-error">{attemptError}</p>}
              <button className="btn btn-secondary btn-sm" disabled={busy}>+ {t("problems.addAttempt")}</button>
            </form>

            <p className="muted text-[10px]">{formatNumber(detail.attempts_count, language)} {t("problems.attemptHistory")}</p>
          </div>
        )}
      </Drawer>
    </div>
  );
}
