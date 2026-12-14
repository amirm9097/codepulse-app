"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import { Field } from "@/components/ui/Field";
import { ApiError, api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { platformLabel } from "@/lib/utils";
import type { Contest, ExternalContest } from "@/lib/types";

const PLATFORMS = ["codeforces", "codechef", "atcoder", "leetcode", "quera"];

function toLocalInput(iso: string | null | undefined): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function initial(contest?: Contest | null, external?: ExternalContest | null) {
  const start = contest?.start_at ?? external?.start_at ?? "";
  const end = contest?.end_at ?? (external ? new Date(new Date(external.start_at).getTime() + external.duration_minutes * 60_000).toISOString() : null);
  return {
    name: contest?.name ?? external?.name ?? "",
    platform: contest?.platform ?? external?.platform ?? "codeforces",
    external_id: contest?.external_id ?? external?.external_id ?? "",
    url: contest?.url ?? external?.url ?? "",
    start_at: toLocalInput(start),
    end_at: toLocalInput(end),
    status: contest?.status ?? (external ? "upcoming" : "completed"),
    rank: contest?.rank ? String(contest.rank) : "",
    rating_before: contest?.rating_before !== null && contest?.rating_before !== undefined ? String(contest.rating_before) : "",
    rating_after: contest?.rating_after !== null && contest?.rating_after !== undefined ? String(contest.rating_after) : "",
    solved_count: contest ? String(contest.solved_count) : "0",
    total_problems: contest ? String(contest.total_problems) : "0",
    notes: contest?.notes ?? "",
    reminder: contest?.reminder ?? Boolean(external),
  };
}

export function ContestForm({
  open,
  contest,
  external,
  onClose,
  onSaved,
}: {
  open: boolean;
  contest?: Contest | null;
  external?: ExternalContest | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useI18n();
  const [form, setForm] = useState(() => initial(contest, external));
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open) return;
    setForm(initial(contest, external));
    setErrors({});
    setMessage("");
  }, [open, contest, external]);

  function update(field: string, value: string | boolean) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!form.name.trim() || !form.start_at) {
      setErrors({ name: [t("errors.required")], start_at: [t("errors.required")] });
      return;
    }
    setBusy(true);
    setErrors({});
    setMessage("");
    const payload = {
      name: form.name.trim(),
      platform: form.platform,
      external_id: form.external_id.trim(),
      url: form.url.trim(),
      start_at: new Date(form.start_at).toISOString(),
      end_at: form.end_at ? new Date(form.end_at).toISOString() : null,
      status: form.status,
      rank: form.rank ? Number(form.rank) : null,
      rating_before: form.rating_before ? Number(form.rating_before) : null,
      rating_after: form.rating_after ? Number(form.rating_after) : null,
      solved_count: Number(form.solved_count || 0),
      total_problems: Number(form.total_problems || 0),
      notes: form.notes,
      reminder: form.reminder,
    };
    try {
      if (contest) {
        await api(`/contests/${contest.id}/`, { method: "PATCH", body: JSON.stringify(payload) });
      } else {
        await api("/contests/", { method: "POST", body: JSON.stringify(payload) });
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
      title={contest ? t("contests.edit") : t("contests.add")}
      size="lg"
      footer={
        <>
          <button className="btn btn-outline" onClick={onClose} type="button">{t("common.cancel")}</button>
          <button className="btn btn-primary" form="contest-form" disabled={busy}>
            {busy ? <Loader2 size={15} className="spin" /> : null} {t("common.save")}
          </button>
        </>
      }
    >
      <form id="contest-form" onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label={t("contests.name")} error={errors.name?.[0]} className="sm:col-span-2" htmlFor="contest-name">
          <input id="contest-name" className="input" value={form.name} onChange={(event) => update("name", event.target.value)} required />
        </Field>
        <Field label={t("common.platform")} htmlFor="contest-platform">
          <select id="contest-platform" className="select" value={form.platform} onChange={(event) => update("platform", event.target.value)}>
            {PLATFORMS.map((platform) => <option key={platform} value={platform}>{platformLabel(platform)}</option>)}
          </select>
        </Field>
        <Field label={t("common.status")} htmlFor="contest-status">
          <select id="contest-status" className="select" value={form.status} onChange={(event) => update("status", event.target.value)}>
            <option value="upcoming">{t("status.upcoming")}</option>
            <option value="completed">{t("status.completed")}</option>
            <option value="missed">{t("status.missed")}</option>
          </select>
        </Field>
        <Field label={t("contests.start")} error={errors.start_at?.[0]} htmlFor="contest-start">
          <input id="contest-start" className="input" type="datetime-local" value={form.start_at} onChange={(event) => update("start_at", event.target.value)} required />
        </Field>
        <Field label={t("contests.end")} error={errors.end_at?.[0]} htmlFor="contest-end">
          <input id="contest-end" className="input" type="datetime-local" value={form.end_at} onChange={(event) => update("end_at", event.target.value)} />
        </Field>
        <Field label={t("contests.rank")} error={errors.rank?.[0]} htmlFor="contest-rank">
          <input id="contest-rank" className="input" type="number" min={1} value={form.rank} onChange={(event) => update("rank", event.target.value)} />
        </Field>
        <Field label={t("problems.url")} error={errors.url?.[0]} htmlFor="contest-url">
          <input id="contest-url" className="input" type="url" value={form.url} onChange={(event) => update("url", event.target.value)} placeholder="https://" />
        </Field>
        <Field label={t("contests.ratingBefore")} error={errors.rating_before?.[0]} htmlFor="contest-rating-before">
          <input id="contest-rating-before" className="input" type="number" value={form.rating_before} onChange={(event) => update("rating_before", event.target.value)} />
        </Field>
        <Field label={t("contests.ratingAfter")} error={errors.rating_after?.[0]} htmlFor="contest-rating-after">
          <input id="contest-rating-after" className="input" type="number" value={form.rating_after} onChange={(event) => update("rating_after", event.target.value)} />
        </Field>
        <Field label={t("contests.solved")} htmlFor="contest-solved">
          <input id="contest-solved" className="input" type="number" min={0} value={form.solved_count} onChange={(event) => update("solved_count", event.target.value)} />
        </Field>
        <Field label={t("contests.totalProblems")} htmlFor="contest-total">
          <input id="contest-total" className="input" type="number" min={0} value={form.total_problems} onChange={(event) => update("total_problems", event.target.value)} />
        </Field>
        <Field label={t("common.notes")} className="sm:col-span-2" htmlFor="contest-notes">
          <textarea id="contest-notes" className="textarea" value={form.notes} onChange={(event) => update("notes", event.target.value)} placeholder={t("contests.notesPlaceholder")} />
        </Field>
        <label className="flex items-center gap-2 text-xs sm:col-span-2">
          <input type="checkbox" checked={form.reminder} onChange={(event) => update("reminder", event.target.checked)} className="accent-[var(--green)]" />
          {t("contests.reminder")}
        </label>
        {message && <p role="alert" className="text-xs sm:col-span-2" style={{ color: "var(--error)" }}>{message}</p>}
      </form>
    </Modal>
  );
}
