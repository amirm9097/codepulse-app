"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, CheckCircle2, ExternalLink, Lock, Target } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { api } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatNumber } from "@/lib/format";
import type { LearningPathDetail, LearningTopic } from "@/lib/types";

const STATE_TONE = {
  not_started: "gray",
  learning: "amber",
  practicing: "green",
  proficient: "green",
  mastered: "purple",
} as const;

export default function LearningPathPage() {
  const params = useParams<{ slug: string }>();
  const { t, language } = useI18n();
  const { toast } = useToast();
  const { data, error, loading, reload } = useApiResource<LearningPathDetail>(
    params?.slug ? `/learning/paths/${params.slug}/` : null,
  );
  const [busy, setBusy] = useState<string | null>(null);

  async function act(topic: LearningTopic, action: "open" | "checkpoint") {
    setBusy(topic.slug);
    try {
      await api(`/learning/topics/${topic.slug}/${action}/`, { method: "POST" });
      if (action === "checkpoint") toast(t("learning.checkpointDone"));
      void reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(null);
    }
  }

  if (loading) return <div className="page-container"><PageSkeleton /></div>;
  if (error || !data) {
    return (
      <div className="page-container">
        <div className="card mx-auto max-w-xl p-8 text-center">
          <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
          <p className="muted mt-2 text-xs">{error}</p>
          <Link href="/learning" className="btn btn-primary mt-4">{t("common.back")}</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="page-container">
      <Link href="/learning" className="link-green inline-flex items-center gap-1 text-[11px]">
        <ArrowLeft size={12} className="rtl-flip" /> {t("learning.title")}
      </Link>
      <div className="mt-3 flex flex-wrap items-end justify-between gap-3">
        <div>
          <Badge tone={data.level === "advanced" ? "purple" : data.level === "intermediate" ? "amber" : "green"}>
            {t(`learning.level.${data.level}`)}
          </Badge>
          <h1 className="page-title mt-2">{data.title}</h1>
          <p className="text2 mt-1.5 max-w-3xl text-sm">{data.description}</p>
        </div>
        <div className="min-w-[180px]">
          <p className="muted text-[10px]">{t("learning.progress", { done: formatNumber(data.completed, language), total: formatNumber(data.total, language) })}</p>
          <div className="progress mt-2"><span style={{ width: `${data.percent}%` }} /></div>
          <p className="mt-1 text-end text-xs font-semibold">{formatNumber(data.percent, language)}%</p>
        </div>
      </div>

      <div className="mt-6 space-y-3">
        {data.topics.map((topic, index) => (
          <details
            key={topic.slug}
            className="card p-4"
            onToggle={(event) => {
              if ((event.currentTarget as HTMLDetailsElement).open && !topic.opened) {
                void act(topic, "open");
              }
            }}
          >
            <summary className="flex cursor-pointer list-none flex-wrap items-center gap-2">
              <span className="grid h-7 w-7 shrink-0 place-items-center rounded-lg text-[10px] font-bold" style={{ background: "var(--elev)", color: "var(--text2)" }}>
                {index + 1}
              </span>
              <span className="min-w-0 flex-1 truncate text-[13px] font-semibold">{topic.title}</span>
              <span className="muted hidden text-[10px] sm:block">{topic.practice_solved > 0 ? t("learning.solved", { count: formatNumber(topic.practice_solved, language) }) : ""}</span>
              <Badge tone={STATE_TONE[topic.state]}>{t(`learning.state.${topic.state}`)}</Badge>
              {!topic.ready && <Lock size={12} className="muted" />}
            </summary>

            <div className="mt-4 space-y-4 border-t pt-4" style={{ borderColor: "var(--line)" }}>
              <p className="text2 text-xs leading-6">{topic.content}</p>

              {topic.objectives.length > 0 && (
                <div>
                  <p className="mini-label">{t("learning.objectives")}</p>
                  <ul className="mt-1.5 space-y-1">
                    {topic.objectives.map((item) => (
                      <li key={item} className="flex items-start gap-1.5 text-[11px]">
                        <CheckCircle2 size={11} className="mt-0.5 shrink-0" style={{ color: "var(--accent)" }} /> {item}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {topic.complexity && (
                <p className="text-[11px]"><span className="mini-label">{t("learning.complexity")}: </span>{topic.complexity}</p>
              )}

              {topic.code_example && (
                <div>
                  <p className="mini-label">{t("learning.code")}</p>
                  <pre className="surface-inset mt-1.5 overflow-x-auto p-3 text-[10.5px] leading-5" dir="ltr">{topic.code_example}</pre>
                </div>
              )}

              {topic.prerequisites.length > 0 && (
                <div>
                  <p className="mini-label">{t("learning.prerequisites")}</p>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {topic.prerequisites.map((item) => (
                      <Link key={item.slug} href={`/learning/${item.path_slug}`} className="badge badge-gray">
                        {item.completed ? "✓ " : ""}{item.title}
                      </Link>
                    ))}
                  </div>
                </div>
              )}

              {topic.practice_links.length > 0 && (
                <div>
                  <p className="mini-label">{t("learning.practice")} · {topic.practice_tag}</p>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {topic.practice_links.map((link, index) => (
                      <a key={link} href={link} target="_blank" rel="noreferrer noopener" className="btn btn-outline btn-sm">
                        <ExternalLink size={11} /> {t(index === 0 ? "learning.practiceLevel" : "learning.practiceAll")}
                      </a>
                    ))}
                  </div>
                </div>
              )}

              <div className="flex flex-wrap items-center gap-2">
                <button
                  className="btn btn-primary btn-sm"
                  disabled={busy === topic.slug}
                  onClick={() => void act(topic, "checkpoint")}
                >
                  <Target size={12} /> {topic.checkpoint_passed ? t("learning.checkpointDone") : t("learning.checkpoint")}
                </button>
                <span className="muted text-[10px]">
                  {topic.ready ? t("learning.ready") : t("learning.locked")} · {t("learning.checkpointNeeds")}
                </span>
              </div>
            </div>
          </details>
        ))}
      </div>

    </div>
  );
}
