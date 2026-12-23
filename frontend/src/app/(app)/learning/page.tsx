"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight, BookOpen, Clock, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { api } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatNumber } from "@/lib/format";
import type { LearningPathSummary } from "@/lib/types";

type Response = { paths: LearningPathSummary[]; active_path: string | null };

export default function LearningPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const { data, error, loading, reload } = useApiResource<Response>("/learning/paths/");
  const [busy, setBusy] = useState<string | null>(null);

  async function enroll(path: LearningPathSummary, status: "active" | "saved") {
    setBusy(path.slug);
    try {
      await api(`/learning/paths/${path.slug}/enroll/`, {
        method: "POST",
        body: JSON.stringify({ status }),
      });
      toast(status === "active" ? t("learning.started") : t("learning.savedForLater"));
      void reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(null);
    }
  }

  if (loading) return <div className="page-container"><PageSkeleton /></div>;
  if (error) {
    return (
      <div className="page-container">
        <div className="card mx-auto max-w-xl p-8 text-center">
          <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
          <p className="muted mt-2 text-xs">{error}</p>
          <button className="btn btn-primary mt-4" onClick={() => void reload()}>{t("common.retry")}</button>
        </div>
      </div>
    );
  }
  if (!data) return null;

  return (
    <div className="page-container">
      <div>
        <p className="eyebrow">{t("nav.insights")}</p>
        <h1 className="page-title mt-2">{t("learning.title")}</h1>
        <p className="text2 mt-1.5 max-w-2xl text-sm">{t("learning.subtitle")}</p>
      </div>

      {data.active_path && (
        <div className="card mt-5 flex flex-wrap items-center gap-2 p-4" style={{ borderColor: "var(--green-border)", background: "var(--green-soft)" }}>
          <Sparkles size={15} style={{ color: "var(--accent)" }} />
          <span className="text-xs font-semibold">{t("learning.active")}</span>
          <Link href={`/learning/${data.active_path}`} className="link-green text-xs">{data.active_path}</Link>
        </div>
      )}

      {data.paths.length === 0 ? (
        <div className="card mt-6"><EmptyState title={t("learning.title")} body={t("analytics.empty")} icon={<BookOpen size={18} />} /></div>
      ) : (
        <div className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {data.paths.map((path) => (
            <article key={path.slug} className="card card-hover flex flex-col p-5">
              <div className="flex items-start justify-between gap-2">
                <Badge tone={path.level === "advanced" ? "purple" : path.level === "intermediate" ? "amber" : "green"}>
                  {t(`learning.level.${path.level}`)}
                </Badge>
                {path.enrollment_status && <Badge tone="gray">{t(`learning.enrollment.${path.enrollment_status}`)}</Badge>}
              </div>
              <h2 className="mt-3 text-sm font-semibold">{path.title}</h2>
              <p className="text2 mt-1.5 line-clamp-3 text-[11px] leading-5">{path.description}</p>
              <p className="muted mt-2 flex items-center gap-3 text-[10px]">
                <span className="flex items-center gap-1"><BookOpen size={10} /> {formatNumber(path.topic_count, language)} {t("learning.topics")}</span>
                <span className="flex items-center gap-1"><Clock size={10} /> {t("learning.hours", { hours: formatNumber(path.estimated_hours, language) })}</span>
              </p>
              {path.recommended_reason && (
                <p className="mt-2 text-[10px]" style={{ color: "var(--accent)" }}>
                  {t("learning.recommended", { reason: path.recommended_reason })}
                </p>
              )}
              <div className="mt-3">
                <div className="flex items-center justify-between text-[10px]">
                  <span className="muted">{t("learning.progress", { done: formatNumber(path.completed, language), total: formatNumber(path.topic_count, language) })}</span>
                  <span>{formatNumber(path.percent, language)}%</span>
                </div>
                <div className="progress mt-1.5"><span style={{ width: `${path.percent}%` }} /></div>
              </div>
              <div className="mt-auto flex flex-wrap gap-1.5 pt-4">
                <Link href={`/learning/${path.slug}`} className="btn btn-primary btn-sm">{t("common.detail")} <ArrowRight size={11} className="rtl-flip" /></Link>
                {path.enrollment_status !== "active" && (
                  <button className="btn btn-outline btn-sm" disabled={busy === path.slug} onClick={() => void enroll(path, "active")}>
                    {t("learning.enroll")}
                  </button>
                )}
                {!path.enrollment_status && (
                  <button className="btn btn-ghost btn-sm" disabled={busy === path.slug} onClick={() => void enroll(path, "saved")}>
                    {t("learning.save")}
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
