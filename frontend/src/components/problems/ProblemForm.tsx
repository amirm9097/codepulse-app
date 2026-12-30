"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import { Field } from "@/components/ui/Field";
import { ApiError, api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Problem } from "@/lib/types";
import { platformLabel } from "@/lib/utils";

const PLATFORMS = ["custom", "codeforces", "codechef", "atcoder", "leetcode", "quera"];
const DIFFICULTIES = ["unknown", "easy", "medium", "hard"];
const STATUSES = ["unsolved", "attempted", "solved", "needs_review"];

type FormState = {
  title: string;
  platform: string;
  difficulty: string;
  rating: string;
  status: string;
  external_id: string;
  url: string;
  topics: string;
  solving_time_minutes: string;
  personal_notes: string;
};

function initial(problem?: Problem | null): FormState {
  return {
    title: problem?.title ?? "",
    platform: problem?.platform ?? "custom",
    difficulty: problem?.difficulty ?? "unknown",
    rating: problem?.rating ? String(problem.rating) : "",
    status: problem?.status ?? "unsolved",
    external_id: problem?.external_id ?? "",
    url: problem?.url ?? "",
    topics: problem?.topics.join(", ") ?? "",
    solving_time_minutes: problem?.solving_time_minutes ? String(problem.solving_time_minutes) : "",
    personal_notes: problem?.personal_notes ?? "",
  };
}

export type ProblemPrefill = {
  title?: string;
  platform?: string;
  external_id?: string;
  url?: string;
};

export function ProblemForm({
  open,
  problem,
  prefill,
  onClose,
  onSaved,
}: {
  open: boolean;
  problem?: Problem | null;
  prefill?: ProblemPrefill | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useI18n();
  const [form, setForm] = useState<FormState>(() => initial(problem));
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  // Reset the form whenever a different problem is opened.
  useEffect(() => {
    if (!open) return;
    const base = initial(problem);
    if (!problem && prefill) {
      setForm({
        ...base,
        title: prefill.title ?? base.title,
        platform: prefill.platform ?? base.platform,
        external_id: prefill.external_id ?? base.external_id,
        url: prefill.url ?? base.url,
      });
    } else {
      setForm(base);
    }
    setErrors({});
    setMessage("");
  }, [open, problem, prefill]);

  function update<K extends keyof FormState>(field: K, value: FormState[K]) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!form.title.trim()) {
      setErrors({ title: [t("errors.required")] });
      return;
    }
    setBusy(true);
    setErrors({});
    setMessage("");
    const payload = {
      title: form.title.trim(),
      platform: form.platform,
      difficulty: form.difficulty,
      rating: form.rating ? Number(form.rating) : null,
      status: form.status,
      external_id: form.external_id.trim(),
      url: form.url.trim(),
      topics: form.topics.split(",").map((topic) => topic.trim()).filter(Boolean),
      solving_time_minutes: form.solving_time_minutes ? Number(form.solving_time_minutes) : null,
      personal_notes: form.personal_notes,
    };
    try {
      if (problem) {
        await api(`/problems/${problem.id}/`, { method: "PATCH", body: JSON.stringify(payload) });
      } else {
        await api("/problems/", { method: "POST", body: JSON.stringify(payload) });
      }
      onSaved();
      onClose();
    } catch (err) {
      if (err instanceof ApiError) {
        setErrors(err.fields);
        setMessage(Object.keys(err.fields).length ? t("problems.saveFailed") : err.message);
      } else {
        setMessage(t("problems.saveFailed"));
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={problem ? t("problems.edit") : t("problems.add")}
      size="lg"
      footer={
        <>
          <button className="btn btn-outline" onClick={onClose} type="button">{t("common.cancel")}</button>
          <button className="btn btn-primary" form="problem-form" disabled={busy}>
            {busy ? <Loader2 size={15} className="spin" /> : null} {t("common.save")}
          </button>
        </>
      }
    >
      <form id="problem-form" onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label={t("common.title")} error={errors.title?.[0]} className="sm:col-span-2" htmlFor="problem-title">
          <input id="problem-title" className="input" value={form.title} onChange={(event) => update("title", event.target.value)} required maxLength={200} />
        </Field>
        <Field label={t("common.platform")} htmlFor="problem-platform">
          <select id="problem-platform" className="select" value={form.platform} onChange={(event) => update("platform", event.target.value)}>
            {PLATFORMS.map((platform) => <option key={platform} value={platform}>{platformLabel(platform)}</option>)}
          </select>
        </Field>
        <Field label={t("common.difficulty")} htmlFor="problem-difficulty">
          <select id="problem-difficulty" className="select" value={form.difficulty} onChange={(event) => update("difficulty", event.target.value)}>
            {DIFFICULTIES.map((difficulty) => <option key={difficulty} value={difficulty}>{t(`difficulty.${difficulty}`)}</option>)}
          </select>
        </Field>
        <Field label={t("common.status")} htmlFor="problem-status">
          <select id="problem-status" className="select" value={form.status} onChange={(event) => update("status", event.target.value)}>
            {STATUSES.map((status) => <option key={status} value={status}>{t(`status.${status}`)}</option>)}
          </select>
        </Field>
        <Field label={t("common.rating")} hint={t("problems.ratingHint")} error={errors.rating?.[0]} htmlFor="problem-rating">
          <input
            id="problem-rating"
            className="input font-mono"
            type="number"
            min={1}
            max={4000}
            placeholder="1200"
            value={form.rating}
            onChange={(event) => update("rating", event.target.value)}
          />
        </Field>
        <Field label={t("problems.externalId")} error={errors.external_id?.[0]} htmlFor="problem-external">
          <input id="problem-external" className="input" value={form.external_id} onChange={(event) => update("external_id", event.target.value)} maxLength={120} />
        </Field>
        <Field label={t("problems.url")} error={errors.url?.[0]} className="sm:col-span-2" htmlFor="problem-url">
          <input id="problem-url" className="input" type="url" value={form.url} onChange={(event) => update("url", event.target.value)} placeholder="https://" />
        </Field>
        <Field label={t("common.topics")} hint={t("problems.topicsHint")} error={errors.topics?.[0]} className="sm:col-span-2" htmlFor="problem-topics">
          <input id="problem-topics" className="input" value={form.topics} onChange={(event) => update("topics", event.target.value)} placeholder={t("problems.topicsPlaceholder")} />
        </Field>
        <Field label={t("problems.solvingTime")} error={errors.solving_time_minutes?.[0]} htmlFor="problem-time">
          <input id="problem-time" className="input" type="number" min={1} value={form.solving_time_minutes} onChange={(event) => update("solving_time_minutes", event.target.value)} />
        </Field>
        <Field label={t("problems.personalNotes")} error={errors.personal_notes?.[0]} className="sm:col-span-2" htmlFor="problem-notes">
          <textarea id="problem-notes" className="textarea" value={form.personal_notes} onChange={(event) => update("personal_notes", event.target.value)} placeholder={t("problems.notesPlaceholder")} />
        </Field>
        {message && <p role="alert" className="text-xs sm:col-span-2" style={{ color: "var(--error)" }}>{message}</p>}
      </form>
    </Modal>
  );
}
