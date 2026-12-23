"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import { Field } from "@/components/ui/Field";
import { ApiError, api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Goal } from "@/lib/types";

const CATEGORIES = ["practice", "rating", "topic", "contest", "review", "general"];

function initial(goal?: Goal | null) {
  return {
    title: goal?.title ?? "",
    description: goal?.description ?? "",
    category: goal?.category ?? "practice",
    topic: goal?.topic ?? "",
    target_value: goal ? String(goal.target_value) : "30",
    current_value: goal ? String(goal.current_value) : "0",
    track_solved_total: goal?.track_solved_total ?? false,
    deadline: goal?.deadline ?? "",
    reminder: goal?.reminder ?? false,
  };
}

export function GoalForm({
  open,
  goal,
  onClose,
  onSaved,
}: {
  open: boolean;
  goal?: Goal | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useI18n();
  const [form, setForm] = useState(() => initial(goal));
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open) return;
    setForm(initial(goal));
    setErrors({});
    setMessage("");
  }, [open, goal]);

  function update(field: string, value: string | boolean) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!form.title.trim()) { setErrors({ title: [t("errors.required")] }); return; }
    if (form.category === "topic" && !form.topic.trim()) { setErrors({ topic: [t("errors.required")] }); return; }
    if (Number(form.target_value) < 1) { setErrors({ target_value: [t("errors.required")] }); return; }
    if (!form.track_solved_total && Number(form.current_value) > Number(form.target_value)) {
      setErrors({ current_value: [t("common.target")] });
      return;
    }
    setBusy(true);
    setMessage("");
    const payload = {
      title: form.title.trim(),
      description: form.description,
      category: form.category,
      topic: form.topic.trim(),
      target_value: Number(form.target_value),
      track_solved_total: form.track_solved_total,
      ...(form.track_solved_total ? {} : { current_value: Number(form.current_value) }),
      deadline: form.deadline || null,
      reminder: form.reminder,
    };
    try {
      if (goal) {
        await api(`/goals/${goal.id}/`, { method: "PATCH", body: JSON.stringify(payload) });
      } else {
        await api("/goals/", { method: "POST", body: JSON.stringify(payload) });
      }
      onSaved();
      onClose();
    } catch (err) {
      if (err instanceof ApiError) {
        setErrors(err.fields);
        setMessage(Object.keys(err.fields).length ? t("errors.generic") : err.message);
      } else {
        setMessage(t("errors.generic"));
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={goal ? t("goals.edit") : t("goals.add")}
      description={t("goals.examples")}
      footer={
        <>
          <button className="btn btn-outline" onClick={onClose} type="button">{t("common.cancel")}</button>
          <button className="btn btn-primary" form="goal-form" disabled={busy}>
            {busy ? <Loader2 size={15} className="spin" /> : null} {t("common.save")}
          </button>
        </>
      }
    >
      <form id="goal-form" onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label={t("common.title")} error={errors.title?.[0]} className="sm:col-span-2" htmlFor="goal-title">
          <input id="goal-title" className="input" value={form.title} onChange={(event) => update("title", event.target.value)} required maxLength={180} />
        </Field>
        <Field label={t("common.description")} className="sm:col-span-2" htmlFor="goal-description">
          <textarea id="goal-description" className="textarea" value={form.description} onChange={(event) => update("description", event.target.value)} />
        </Field>
        <Field label={t("common.category")} htmlFor="goal-category">
          <select id="goal-category" className="select" value={form.category} onChange={(event) => update("category", event.target.value)}>
            {CATEGORIES.map((category) => <option key={category} value={category}>{t(`goals.category.${category}`)}</option>)}
          </select>
        </Field>
        {form.category === "topic" && (
          <Field label={t("goals.topic")} error={errors.topic?.[0]} className="sm:col-span-2" htmlFor="goal-topic">
            <input
              id="goal-topic"
              className="input"
              value={form.topic}
              onChange={(event) => update("topic", event.target.value)}
              placeholder={t("goals.topicPlaceholder")}
              maxLength={80}
            />
          </Field>
        )}
        <Field label={t("common.deadline")} htmlFor="goal-deadline">
          <input id="goal-deadline" className="input" type="date" value={form.deadline} onChange={(event) => update("deadline", event.target.value)} />
        </Field>
        <Field label={t("common.target")} error={errors.target_value?.[0]} htmlFor="goal-target">
          <input id="goal-target" className="input" type="number" min={1} value={form.target_value} onChange={(event) => update("target_value", event.target.value)} required />
        </Field>
        {form.track_solved_total ? (
          <Field label={t("goals.current")} htmlFor="goal-current-auto" hint={t("goals.autoHint")}>
            <input id="goal-current-auto" className="input opacity-70" value={t("goals.autoBadge")} readOnly />
          </Field>
        ) : (
          <Field label={t("goals.current")} error={errors.current_value?.[0]} htmlFor="goal-current">
            <input id="goal-current" className="input" type="number" min={0} value={form.current_value} onChange={(event) => update("current_value", event.target.value)} />
          </Field>
        )}
        <label className="flex items-center gap-2 text-xs sm:col-span-2">
          <input type="checkbox" checked={form.track_solved_total} onChange={(event) => update("track_solved_total", event.target.checked)} className="accent-[var(--green)]" />
          {t("goals.autoProgress")}
        </label>
        <label className="flex items-center gap-2 text-xs sm:col-span-2">
          <input type="checkbox" checked={form.reminder} onChange={(event) => update("reminder", event.target.checked)} className="accent-[var(--green)]" />
          {t("contests.reminder")}
        </label>
        {message && <p role="alert" className="text-xs sm:col-span-2" style={{ color: "var(--error)" }}>{message}</p>}
      </form>
    </Modal>
  );
}
