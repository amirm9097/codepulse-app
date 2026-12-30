"use client";

import { useEffect, useMemo, useState } from "react";
import {
  CalendarClock,
  CheckCheck,
  Flame,
  ListChecks,
  Loader2,
  Play,
  Plus,
  RotateCcw,
  Trash2,
} from "lucide-react";
import { DifficultyBadge, PriorityBadge } from "@/components/ui/Badge";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { EmptyState } from "@/components/ui/EmptyState";
import { Modal } from "@/components/ui/Modal";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { ApiError, api } from "@/lib/api";
import { queueOfflineAction } from "@/lib/native";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatDate, formatNumber, formatRelative } from "@/lib/format";
import type { Page, Problem, Review } from "@/lib/types";

type ReviewStats = {
  total: number;
  due: number;
  overdue: number;
  scheduled: number;
  reviewed_30d: number;
  retention_rate: number | null;
  ratings: Record<string, number>;
};

const RATINGS = [
  { value: "again", key: "reviews.again", tone: "red" },
  { value: "hard", key: "reviews.hard", tone: "amber" },
  { value: "good", key: "reviews.good", tone: "green" },
  { value: "easy", key: "reviews.easy", tone: "blue" },
] as const;

export default function ReviewsPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const [addOpen, setAddOpen] = useState(false);
  const [problemId, setProblemId] = useState("");
  const [priority, setPriority] = useState("medium");
  const [addBusy, setAddBusy] = useState(false);
  const [addError, setAddError] = useState("");
  const [removeTarget, setRemoveTarget] = useState<Review | null>(null);
  const [removeBusy, setRemoveBusy] = useState(false);
  const [focusOpen, setFocusOpen] = useState(false);
  const [focusList, setFocusList] = useState<Review[]>([]);
  const [focusIndex, setFocusIndex] = useState(0);
  const [focusNotes, setFocusNotes] = useState("");
  const [showNotes, setShowNotes] = useState(false);
  const [completing, setCompleting] = useState(false);
  const [focusDone, setFocusDone] = useState(false);
  const [now, setNow] = useState(0);

  useEffect(() => {
    setNow(Date.now());
    const timer = window.setInterval(() => setNow(Date.now()), 60_000);
    return () => window.clearInterval(timer);
  }, []);

  const reviews = useApiResource<Page<Review>>("/reviews/?page_size=100&ordering=due_at");
  const stats = useApiResource<ReviewStats>("/reviews/stats/");
  const problems = useApiResource<Page<Problem>>(addOpen ? "/problems/?page_size=100&ordering=title" : null);

  const due = useMemo(() => (reviews.data?.results ?? []).filter((review) => new Date(review.due_at).getTime() <= now), [reviews.data, now]);
  const scheduled = useMemo(() => (reviews.data?.results ?? []).filter((review) => new Date(review.due_at).getTime() > now), [reviews.data, now]);
  const queuedProblemIds = useMemo(() => new Set((reviews.data?.results ?? []).map((review) => review.problem)), [reviews.data]);
  const availableProblems = (problems.data?.results ?? []).filter((problem) => !queuedProblemIds.has(problem.id));

  const activeReview = focusList[focusIndex];

  useEffect(() => {
    if (!focusOpen || !activeReview) return;
    setShowNotes(false);
    setFocusNotes("");
    api<Problem>(`/problems/${activeReview.problem}/`)
      .then((problem) => setFocusNotes(problem.personal_notes))
      .catch(() => setFocusNotes(""));
  }, [focusOpen, activeReview]);

  function refresh() {
    void reviews.reload(true);
    void stats.reload(true);
  }

  function startFocus(list: Review[]) {
    if (list.length === 0) return;
    setFocusList(list);
    setFocusIndex(0);
    setFocusDone(false);
    setFocusOpen(true);
  }

  async function addReview(event: React.FormEvent) {
    event.preventDefault();
    if (!problemId) { setAddError(t("reviews.selectProblem")); return; }
    setAddBusy(true);
    setAddError("");
    try {
      await api("/reviews/", {
        method: "POST",
        body: JSON.stringify({ problem: Number(problemId), priority }),
      });
      toast(t("problems.addedToReview"));
      setAddOpen(false);
      setProblemId("");
      setPriority("medium");
      refresh();
    } catch (err) {
      setAddError(err instanceof Error ? err.message : t("errors.generic"));
    } finally {
      setAddBusy(false);
    }
  }

  async function removeReview() {
    if (!removeTarget) return;
    setRemoveBusy(true);
    try {
      await api(`/reviews/${removeTarget.id}/`, { method: "DELETE" });
      toast(t("reviews.removed"));
      setRemoveTarget(null);
      refresh();
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setRemoveBusy(false);
    }
  }

  async function rate(value: string) {
    if (!activeReview) return;
    setCompleting(true);
    try {
      await api(`/reviews/${activeReview.id}/complete/`, {
        method: "POST",
        body: JSON.stringify({ rating: value }),
      });
      toast(t("reviews.completed"));
      advanceFocus();
      refresh();
    } catch (err) {
      if (err instanceof ApiError && err.status === 0) {
        const queued = await queueOfflineAction(
          "review_complete",
          { review_id: activeReview.id, rating: value },
          activeReview.problem_title,
        );
        if (queued) {
          toast(t("offline.queued"));
          advanceFocus();
          return;
        }
      }
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setCompleting(false);
    }
  }

  function advanceFocus() {
    if (focusIndex >= focusList.length - 1) {
      setFocusDone(true);
    } else {
      setFocusIndex((index) => index + 1);
    }
  }

  if (reviews.loading) return <div className="page-container"><PageSkeleton /></div>;

  const statCards = [
    { label: t("reviews.dueNow"), value: stats.data?.due ?? due.length, icon: CalendarClock },
    { label: t("reviews.scheduled"), value: stats.data?.scheduled ?? scheduled.length, icon: ListChecks },
    { label: t("reviews.reviewed30"), value: stats.data?.reviewed_30d ?? 0, icon: CheckCheck },
    { label: t("reviews.retention"), value: stats.data?.retention_rate !== null && stats.data?.retention_rate !== undefined ? `${formatNumber(stats.data.retention_rate, language)}%` : "—", icon: Flame },
  ];

  return (
    <div className="page-container">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">{t("nav.insights")}</p>
          <h1 className="page-title mt-2">{t("reviews.title")}</h1>
          <p className="text2 mt-1.5 max-w-2xl text-sm">{t("reviews.subtitle")}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button className="btn btn-primary" onClick={() => startFocus(due)} disabled={due.length === 0}>
            <Play size={14} /> {t("reviews.startFocus")}
          </button>
          <button className="btn btn-outline" onClick={() => setAddOpen(true)}>
            <Plus size={15} /> {t("reviews.addProblem")}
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
            <p className="stat-value mt-2.5 text-2xl">{typeof card.value === "number" ? formatNumber(card.value, language) : card.value}</p>
          </article>
        ))}
      </div>

      <section className="card mt-5 overflow-hidden">
        <div className="flex items-center justify-between border-b p-4" style={{ borderColor: "var(--line)" }}>
          <div>
            <h2 className="section-title">{t("reviews.dueNow")}</h2>
            <p className="muted mt-0.5 text-[10px]">{t("reviews.focusHint")}</p>
          </div>
          <span className="badge badge-green">{formatNumber(due.length, language)}</span>
        </div>
        {due.length === 0 ? (
          <EmptyState title={t("reviews.noDue")} body={t("reviews.subtitle")} icon={<CheckCheck size={20} />} />
        ) : (
          <ul className="divide-y" style={{ borderColor: "var(--line)" }}>
            {due.map((review) => (
              <li key={review.id} className="flex flex-wrap items-center gap-3 p-4">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg" style={{ background: "var(--green-soft)", color: "var(--accent)" }}>
                  <RotateCcw size={15} />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{review.problem_title}</p>
                  <p className="muted mt-0.5 flex flex-wrap items-center gap-1.5 text-[10px]">
                    <DifficultyBadge difficulty={review.problem_difficulty} />
                    <PriorityBadge priority={review.priority} />
                    <span>· {formatRelative(review.due_at, language)}</span>
                  </p>
                </div>
                <button className="btn btn-secondary btn-sm" onClick={() => startFocus([review])}><Play size={12} /> {t("reviews.focusMode")}</button>
                <button className="icon-btn h-8 w-8" onClick={() => setRemoveTarget(review)} aria-label={t("common.delete")}><Trash2 size={13} /></button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card mt-5 overflow-hidden">
        <div className="flex items-center justify-between border-b p-4" style={{ borderColor: "var(--line)" }}>
          <h2 className="section-title">{t("reviews.scheduled")}</h2>
          <span className="badge badge-gray">{formatNumber(scheduled.length, language)}</span>
        </div>
        {scheduled.length === 0 ? (
          <EmptyState title={t("reviews.noReviews")} body={t("reviews.noProblems")} icon={<ListChecks size={20} />} action={<button className="btn btn-primary" onClick={() => setAddOpen(true)}>{t("reviews.addProblem")}</button>} />
        ) : (
          <div className="table-wrap">
            <table className="cp-table">
              <thead>
                <tr>
                  <th>{t("reviews.problem")}</th>
                  <th className="hidden sm:table-cell">{t("reviews.priority")}</th>
                  <th>{t("reviews.dueDate")}</th>
                  <th className="hidden md:table-cell">{t("reviews.interval")}</th>
                  <th className="hidden lg:table-cell">{t("reviews.repetitions")}</th>
                  <th className="w-10" />
                </tr>
              </thead>
              <tbody>
                {scheduled.map((review) => (
                  <tr key={review.id}>
                    <td>
                      <p className="font-medium">{review.problem_title}</p>
                      <p className="muted text-[10px]">{review.problem_topics.slice(0, 2).join(" · ")}</p>
                    </td>
                    <td className="hidden sm:table-cell"><PriorityBadge priority={review.priority} /></td>
                    <td className="muted text-[11px]">{formatDate(review.due_at, language)}</td>
                    <td className="muted hidden text-[11px] md:table-cell">{formatNumber(review.interval_days, language)} {t("common.days")}</td>
                    <td className="muted hidden text-[11px] lg:table-cell">{formatNumber(review.repetitions, language)}</td>
                    <td>
                      <button className="icon-btn h-7 w-7 border-0 bg-transparent" onClick={() => setRemoveTarget(review)} aria-label={t("common.delete")}><Trash2 size={12} /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <Modal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        title={t("reviews.addProblem")}
        footer={
          <>
            <button className="btn btn-outline" onClick={() => setAddOpen(false)} type="button">{t("common.cancel")}</button>
            <button className="btn btn-primary" form="add-review-form" disabled={addBusy}>
              {addBusy ? <Loader2 size={14} className="spin" /> : null} {t("common.add")}
            </button>
          </>
        }
      >
        <form id="add-review-form" onSubmit={(event) => void addReview(event)} className="space-y-4">
          <div>
            <label className="label" htmlFor="review-problem">{t("reviews.selectProblem")}</label>
            <select id="review-problem" className="select" value={problemId} onChange={(event) => setProblemId(event.target.value)} required>
              <option value="">—</option>
              {availableProblems.map((problem) => <option key={problem.id} value={problem.id}>{problem.title}</option>)}
            </select>
            {availableProblems.length === 0 && problems.data && <p className="muted mt-2 text-[10px]">{t("reviews.noProblems")}</p>}
          </div>
          <div>
            <label className="label" htmlFor="review-priority">{t("reviews.priority")}</label>
            <select id="review-priority" className="select" value={priority} onChange={(event) => setPriority(event.target.value)}>
              {["low", "medium", "high"].map((value) => <option key={value} value={value}>{t(`priority.${value}`)}</option>)}
            </select>
          </div>
          {addError && <p className="field-error">{addError}</p>}
        </form>
      </Modal>

      <Modal
        open={focusOpen}
        onClose={() => setFocusOpen(false)}
        title={t("reviews.focusMode")}
        description={t("reviews.focusHint")}
        size="md"
        footer={
          <button className="btn btn-outline" onClick={() => setFocusOpen(false)}>{t("common.close")}</button>
        }
      >
        {focusDone ? (
          <div className="py-8 text-center">
            <span className="mx-auto grid h-14 w-14 place-items-center rounded-2xl" style={{ background: "var(--green-soft)", color: "var(--accent)" }}>
              <CheckCheck size={26} />
            </span>
            <p className="mt-4 text-sm font-semibold">{t("reviews.focusDone")}</p>
            <p className="muted mt-1 text-xs">{t("reviews.focusProgress", { done: formatNumber(focusList.length, language), total: formatNumber(focusList.length, language) })}</p>
          </div>
        ) : activeReview ? (
          <div>
            <div className="flex items-center justify-between text-[10px]">
              <span className="muted">{t("reviews.focusProgress", { done: formatNumber(focusIndex + 1, language), total: formatNumber(focusList.length, language) })}</span>
              <PriorityBadge priority={activeReview.priority} />
            </div>
            <div className="progress mt-2"><span style={{ width: `${((focusIndex + 1) / focusList.length) * 100}%` }} /></div>

            <div className="mt-6 rounded-xl p-5" style={{ background: "var(--bg2)", border: "1px solid var(--line)" }}>
              <DifficultyBadge difficulty={activeReview.problem_difficulty} />
              <h3 className="mt-3 text-lg font-semibold leading-6">{activeReview.problem_title}</h3>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {activeReview.problem_topics.map((topic) => <span key={topic} className="chip px-2 py-0.5 text-[10px]">{topic}</span>)}
              </div>
              <button className="link-green mt-4 text-[11px]" onClick={() => setShowNotes((value) => !value)}>
                {showNotes ? t("reviews.hideNotes") : t("reviews.showNotes")}
              </button>
              {showNotes && (
                <p className="text2 mt-2 whitespace-pre-wrap border-t pt-3 text-xs leading-6" style={{ borderColor: "var(--line)" }}>
                  {focusNotes || t("reviews.notesEmpty")}
                </p>
              )}
            </div>

            <p className="muted mt-5 text-center text-[11px]">{t("reviews.focusHint")}</p>
            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {RATINGS.map((rating) => (
                <button
                  key={rating.value}
                  className="btn btn-outline"
                  style={{
                    color: rating.tone === "red" ? "var(--error)" : rating.tone === "amber" ? "var(--warning)" : rating.tone === "blue" ? "var(--text)" : "var(--success)",
                  }}
                  disabled={completing}
                  onClick={() => void rate(rating.value)}
                >
                  {t(rating.key)}
                </button>
              ))}
            </div>
            {completing && <p className="muted mt-3 flex items-center justify-center gap-1.5 text-[10px]"><Loader2 size={11} className="spin" /> {t("common.loading")}</p>}
          </div>
        ) : null}
      </Modal>

      <ConfirmDialog
        open={Boolean(removeTarget)}
        title={t("common.delete")}
        message={t("reviews.confirmRemove")}
        onCancel={() => setRemoveTarget(null)}
        onConfirm={() => void removeReview()}
        busy={removeBusy}
      />
    </div>
  );
}
