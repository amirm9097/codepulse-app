"use client";

import Link from "next/link";
import { ArrowRight, ExternalLink, Target } from "lucide-react";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { formatNumber } from "@/lib/format";
import type { WeakTopicsReport } from "@/lib/types";

export default function WeakTopicsPage() {
  const { t, language } = useI18n();
  const { data, error, loading, reload } = useApiResource<WeakTopicsReport>("/analytics/weak-topics/");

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
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">{t("nav.insights")}</p>
          <h1 className="page-title mt-2">{t("weak.title")}</h1>
          <p className="text2 mt-1.5 max-w-2xl text-sm">{t("weak.subtitle")}</p>
        </div>
        <Link href="/analytics" className="link-green flex items-center gap-1 text-[11px]">
          {t("weak.backAnalytics")} <ArrowRight size={11} className="rtl-flip" />
        </Link>
      </div>

      {data.weak_topics.length === 0 ? (
        <div className="card mt-6">
          <EmptyState
            title={t("weak.empty")}
            body={t("weak.emptyBody")}
            icon={<Target size={22} />}
            action={<Link href="/problems?new=1" className="btn btn-primary">{t("problems.add")}</Link>}
          />
        </div>
      ) : (
        <div className="mt-6 grid gap-4 lg:grid-cols-2">
          {data.weak_topics.map((row) => (
            <article key={row.topic} className="card p-5">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <h2 className="truncate text-sm font-semibold">{row.topic}</h2>
                  <p className="muted mt-1 text-[11px]">
                    {t("weak.solvedOf", { solved: formatNumber(row.solved, language), total: formatNumber(row.total, language) })}
                    {" · "}
                    {t("weak.open", { count: formatNumber(row.open, language) })}
                  </p>
                </div>
                <span className="badge badge-amber">{formatNumber(row.rate, language)}%</span>
              </div>
              <div className="progress mt-3"><span style={{ width: `${row.rate}%` }} /></div>
              <div className="mt-4 flex flex-wrap items-center gap-2">
                <a href={row.practice_url} target="_blank" rel="noreferrer noopener" className="btn btn-secondary btn-sm">
                  <ExternalLink size={12} /> {t("weak.practice")}
                </a>
              </div>
              <div className="mt-4 border-t pt-3" style={{ borderColor: "var(--line)" }}>
                <p className="mini-label">{t("weak.suggested")}</p>
                {row.problems.length === 0 ? (
                  <p className="muted mt-2 text-[11px]">{t("weak.noSuggested")}</p>
                ) : (
                  <ul className="mt-2 space-y-1.5">
                    {row.problems.map((problem) => {
                      const href = problem.url || `/problems?open=${problem.id}`;
                      const external = Boolean(problem.url);
                      return (
                        <li key={problem.id}>
                          <a
                            href={href}
                            {...(external ? { target: "_blank", rel: "noreferrer noopener" } : {})}
                            className="surface-inset flex items-center gap-2 p-2 text-[11.5px] transition-colors hover:border-[var(--line-strong)]"
                          >
                            <span className="badge badge-gray">{t(`difficulty.${problem.difficulty}`)}</span>
                            <span className="min-w-0 flex-1 truncate font-medium">{problem.title}</span>
                            {problem.rating ? <span className="muted shrink-0 text-[10px]">{formatNumber(problem.rating, language)}</span> : null}
                          </a>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      <p className="muted mt-4 text-[10px]">{t("weak.footnote", { count: formatNumber(data.total_topics, language) })}</p>
    </div>
  );
}
