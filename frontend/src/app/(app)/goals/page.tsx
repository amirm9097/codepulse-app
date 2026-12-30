"use client";

import { useMemo, useState } from "react";
import { Archive, CheckCircle2, Goal as GoalIcon, Loader2, Pencil, Plus, Target, Trash2, TrendingUp } from "lucide-react";
import { GoalForm } from "@/components/goals/GoalForm";
import { Badge, StatusBadge } from "@/components/ui/Badge";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { EmptyState } from "@/components/ui/EmptyState";
import { Field } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { ApiError, api } from "@/lib/api";
import { queueOfflineAction } from "@/lib/native";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatDate, formatNumber } from "@/lib/format";
import type { Goal, Page } from "@/lib/types";

type GoalStats = { total: number; active: number; completed: number; archived: number; overdue: number };

const FILTERS = ["active", "completed", "archived", "all"] as const;

export default function GoalsPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("active");
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Goal | null>(null);
  const [progressGoal, setProgressGoal] = useState<Goal | null>(null);
  const [increment, setIncrement] = useState("1");
  const [progressNote, setProgressNote] = useState("");
  const [progressBusy, setProgressBusy] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Goal | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState("");

  const goals = useApiResource<Page<Goal>>("/goals/?page_size=100&ordering=deadline");
  const stats = useApiResource<GoalStats>("/goals/stats/");

  const visible = useMemo(() => {
    const results = goals.data?.results ?? [];
    return filter === "all" ? results : results.filter((goal) => goal.status === filter);
  }, [goals.data, filter]);

  function refresh() {
    void goals.reload(true);
    void stats.reload(true);
  }

  async function logProgress(event: React.FormEvent) {
    event.preventDefault();
    if (!progressGoal) return;
    setProgressBusy(true);
    setActionError("");
    try {
      await api(`/goals/${progressGoal.id}/progress/`, {
        method: "POST",
        body: JSON.stringify({ increment: Number(increment), note: progressNote }),
      });
      toast(t("goals.progressSaved"));
      setProgressGoal(null);
      setProgressNote("");
      setIncrement("1");
      refresh();
    } catch (err) {
      if (err instanceof ApiError && err.status === 0) {
        const queued = await queueOfflineAction(
          "goal_progress",
          {
            goal_id: progressGoal.id,
            increment: Number(increment),
            note: progressNote,
            base_updated_at: progressGoal.updated_at,
          },
          progressGoal.title,
        );
        if (queued) {
          toast(t("offline.queued"));
          setProgressGoal(null);
          setProgressNote("");
          setIncrement("1");
          setProgressBusy(false);
          return;
        }
      }
      setActionError(err instanceof Error ? err.message : t("errors.goalProgress"));
    } finally {
      setProgressBusy(false);
    }
  }

  async function completeGoal(goal: Goal) {
    try {
      await api(`/goals/${goal.id}/complete/`, { method: "POST" });
      toast(t("goals.completedNow"));
      refresh();
    } catch (err) {
      if (err instanceof ApiError && err.status === 0 && goal.target_value > goal.current_value) {
        const queued = await queueOfflineAction(
          "goal_progress",
          {
            goal_id: goal.id,
            increment: goal.target_value - goal.current_value,
            note: "",
            base_updated_at: goal.updated_at,
          },
          goal.title,
        );
        if (queued) {
          toast(t("offline.queued"));
          return;
        }
      }
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    }
  }

  async function archiveGoal(goal: Goal) {
    try {
      await api(`/goals/${goal.id}/archive/`, { method: "POST" });
      refresh();
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    }
  }

  async function removeGoal() {
    if (!deleteTarget) return;
    setBusy(true);
    try {
      await api(`/goals/${deleteTarget.id}/`, { method: "DELETE" });
      toast(t("goals.deleted"));
      setDeleteTarget(null);
      refresh();
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(false);
    }
  }

  if (goals.loading) return <div className="page-container"><PageSkeleton /></div>;

  const cards = [
    { label: t("goals.active"), value: stats.data?.active ?? 0 },
    { label: t("goals.completed"), value: stats.data?.completed ?? 0 },
    { label: t("goals.archived"), value: stats.data?.archived ?? 0 },
    { label: t("goals.overdue"), value: stats.data?.overdue ?? 0 },
  ];

  return (
    <div className="page-container">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">{t("nav.insights")}</p>
          <h1 className="page-title mt-2">{t("goals.title")}</h1>
          <p className="text2 mt-1.5 max-w-2xl text-sm">{t("goals.subtitle")}</p>
        </div>
        <button className="btn btn-primary" onClick={() => { setEditing(null); setFormOpen(true); }}>
          <Plus size={15} /> {t("goals.add")}
        </button>
      </div>

      <div className="mt-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {cards.map((card) => (
          <article key={card.label} className="card p-4">
            <p className="mini-label">{card.label}</p>
            <p className="stat-value mt-2 text-2xl">{formatNumber(card.value, language)}</p>
          </article>
        ))}
      </div>

      <div className="mt-5 flex flex-wrap gap-1.5">
        {FILTERS.map((value) => (
          <button key={value} onClick={() => setFilter(value)} className="chip" data-active={filter === value}>
            {value === "all" ? t("goals.all") : t(`goals.${value}`)}
          </button>
        ))}
      </div>

      {visible.length === 0 ? (
        <div className="card mt-4">
          <EmptyState
            title={t("goals.empty")}
            body={t("goals.examples")}
            icon={<GoalIcon size={22} />}
            action={<button className="btn btn-primary" onClick={() => { setEditing(null); setFormOpen(true); }}>{t("goals.add")}</button>}
          />
        </div>
      ) : (
        <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {visible.map((goal) => {
            const overdue = goal.status === "active" && goal.days_left !== null && goal.days_left < 0;
            return (
              <article key={goal.id} className="card card-hover flex flex-col p-5">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <StatusBadge status={goal.status} />
                    <Badge tone="purple">{t(`goals.category.${goal.category}`)}</Badge>
                    {goal.track_solved_total && <Badge tone="green">{t("goals.autoBadge")}</Badge>}
                    {overdue && <Badge tone="red">{t("goals.overdue")}</Badge>}
                  </div>
                  <div className="flex gap-1">
                    <button className="icon-btn h-7 w-7 border-0 bg-transparent" onClick={() => { setEditing(goal); setFormOpen(true); }} aria-label={t("common.edit")}><Pencil size={13} /></button>
                    <button className="icon-btn h-7 w-7 border-0 bg-transparent" onClick={() => setDeleteTarget(goal)} aria-label={t("common.delete")}><Trash2 size={13} /></button>
                  </div>
                </div>
                <h2 className="mt-3 text-sm font-semibold leading-5">{goal.title}</h2>
                {goal.description && <p className="muted mt-1.5 line-clamp-2 text-[11px] leading-5">{goal.description}</p>}

                <div className="mt-auto pt-4">
                  <div className="flex items-end justify-between">
                    <p className="text-lg font-bold">{formatNumber(goal.current_value, language)}<span className="muted text-xs"> / {formatNumber(goal.target_value, language)}</span></p>
                    <span className="text-[11px] font-semibold" style={{ color: "var(--accent)" }}>{formatNumber(goal.progress_percent, language)}%</span>
                  </div>
                  <div className="progress mt-2"><span style={{ width: `${Math.min(100, goal.progress_percent)}%` }} /></div>
                  <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-[10px]">
                    <span className="muted flex items-center gap-1"><Target size={10} /> {goal.deadline ? formatDate(goal.deadline, language) : t("goals.noDeadline")}</span>
                    {goal.days_left !== null && goal.days_left >= 0 && <span className="muted">{t("goals.dueIn", { days: formatNumber(goal.days_left, language) })}</span>}
                  </div>
                </div>

                <div className="mt-4 flex flex-wrap gap-2">
                  {goal.status === "active" && goal.track_solved_total && (
                    <>
                      <p className="muted flex-1 text-[10.5px] leading-5">{t("goals.autoHint")}</p>
                      <button className="btn btn-ghost btn-sm" onClick={() => void archiveGoal(goal)} title={t("goals.archive")}>
                        <Archive size={13} />
                      </button>
                    </>
                  )}
                  {goal.status === "active" && !goal.track_solved_total && (
                    <>
                      <button className="btn btn-secondary btn-sm flex-1" onClick={() => { setProgressGoal(goal); setActionError(""); }}>
                        <TrendingUp size={13} /> {t("goals.addProgress")}
                      </button>
                      <button className="btn btn-outline btn-sm" onClick={() => void completeGoal(goal)} disabled={goal.current_value < goal.target_value} title={t("goals.complete")}>
                        <CheckCircle2 size={13} />
                      </button>
                      <button className="btn btn-ghost btn-sm" onClick={() => void archiveGoal(goal)} title={t("goals.archive")}>
                        <Archive size={13} />
                      </button>
                    </>
                  )}
                  {goal.status !== "active" && (
                    <button className="btn btn-ghost btn-sm" onClick={() => void archiveGoal(goal)}>{t("goals.archive")}</button>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}

      <GoalForm open={formOpen} goal={editing} onClose={() => setFormOpen(false)} onSaved={() => { toast(t("goals.saved")); refresh(); }} />

      <Modal
        open={Boolean(progressGoal)}
        onClose={() => setProgressGoal(null)}
        title={t("goals.updateProgress")}
        description={progressGoal?.title}
        size="sm"
        footer={
          <>
            <button className="btn btn-outline" onClick={() => setProgressGoal(null)} type="button">{t("common.cancel")}</button>
            <button className="btn btn-primary" form="goal-progress-form" disabled={progressBusy}>
              {progressBusy ? <Loader2 size={14} className="spin" /> : null} {t("common.save")}
            </button>
          </>
        }
      >
        <form id="goal-progress-form" onSubmit={(event) => void logProgress(event)} className="space-y-4">
          <Field label={t("goals.increment")} htmlFor="goal-increment">
            <input id="goal-increment" className="input" type="number" min={1} max={progressGoal ? progressGoal.target_value - progressGoal.current_value : undefined} value={increment} onChange={(event) => setIncrement(event.target.value)} required />
          </Field>
          <Field label={t("goals.progressNote")} htmlFor="goal-note">
            <input id="goal-note" className="input" value={progressNote} onChange={(event) => setProgressNote(event.target.value)} maxLength={300} />
          </Field>
          {progressGoal && <p className="muted text-[11px]">{progressGoal.current_value} / {progressGoal.target_value}</p>}
          {actionError && <p className="field-error">{actionError}</p>}
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title={t("common.delete")}
        message={t("goals.confirmDelete")}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void removeGoal()}
        busy={busy}
      />
    </div>
  );
}
