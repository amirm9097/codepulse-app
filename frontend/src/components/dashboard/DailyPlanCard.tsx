"use client";

import { useState } from "react";
import Link from "next/link";
import { CheckCircle2, ExternalLink, ListChecks, Target } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { api } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatNumber } from "@/lib/format";
import { platformLabel } from "@/lib/utils";
import type { DailyPlan, PlanItem } from "@/lib/types";

const REASON_TONE = {
  review_due: "amber",
  weak_topic: "red",
  target_rating: "green",
} as const;

export function DailyPlanCard() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const plan = useApiResource<DailyPlan>("/plan/");
  const [busy, setBusy] = useState<number | null>(null);

  async function markSolved(item: PlanItem) {
    setBusy(item.problem_id);
    try {
      await api(`/problems/${item.problem_id}/`, {
        method: "PATCH",
        body: JSON.stringify({ status: "solved" }),
      });
      toast(t("plan.solved"));
      void plan.reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(null);
    }
  }

  const items = plan.data?.items ?? [];

  return (
    <section className="card mt-5 p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="section-title">{t("plan.title")}</h2>
          <p className="mt-0.5 text-[11.5px] text-[var(--muted)]">{t("plan.subtitle")}</p>
        </div>
        {plan.data && (
          <span className="badge badge-green flex items-center gap-1.5">
            <Target size={11} />
            {t("plan.target", { rating: formatNumber(plan.data.target_rating, language) })}
          </span>
        )}
      </div>

      {plan.loading && !plan.data ? (
        <div className="mt-4 space-y-3" aria-busy="true">
          {[0, 1, 2].map((row) => <Skeleton key={row} className="h-12 w-full" />)}
        </div>
      ) : plan.error && !plan.data ? (
        <div className="mt-4 rounded-lg border p-4 text-center" style={{ borderColor: "var(--line)" }}>
          <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
          <p className="muted mt-1.5 text-xs">{plan.error}</p>
          <button className="btn btn-outline btn-sm mt-3" onClick={() => void plan.reload()}>{t("common.retry")}</button>
        </div>
      ) : items.length === 0 ? (
        <div className="mt-4">
          <EmptyState
            title={t("plan.emptyTitle")}
            body={t("plan.emptyBody")}
            icon={<ListChecks size={18} />}
          />
        </div>
      ) : (
        <ul className="mt-3">
          {items.map((item) => (
            <li
              key={`${item.kind}-${item.problem_id}`}
              className="flex flex-col gap-2 border-b py-3 first:pt-0 last:border-0 last:pb-0 sm:flex-row sm:items-center sm:gap-3"
              style={{ borderColor: "var(--line)" }}
            >
              <div className="flex min-w-0 flex-1 items-start gap-2">
                <span className="shrink-0">
                  <Badge tone={REASON_TONE[item.reason]}>{t(`plan.reason.${item.reason}`)}</Badge>
                </span>
                <div className="min-w-0">
                  <p className="truncate text-xs font-semibold">{item.title}</p>
                  <p className="muted mt-0.5 text-[10.5px]">
                    {platformLabel(item.platform)}
                    {item.rating ? ` · ${formatNumber(item.rating, language)}` : ""}
                    {item.topics.length ? ` · ${item.topics.join(", ")}` : ""}
                  </p>
                </div>
              </div>
              <div className="flex shrink-0 gap-1.5 sm:ms-auto">
                {item.url && (
                  <a
                    href={item.url}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="btn btn-outline btn-sm"
                  >
                    <ExternalLink size={12} /> {t("plan.open")}
                  </a>
                )}
                {item.kind === "review" ? (
                  <Link href="/reviews" className="btn btn-secondary btn-sm">
                    <ListChecks size={12} /> {t("nav.reviews")}
                  </Link>
                ) : (
                  <button
                    className="btn btn-secondary btn-sm"
                    onClick={() => void markSolved(item)}
                    disabled={busy === item.problem_id}
                  >
                    <CheckCircle2 size={12} /> {t("plan.markSolved")}
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
