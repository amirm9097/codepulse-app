"use client";

import { useI18n } from "@/lib/i18n";

export function Badge({ tone = "gray", children }: { tone?: "green" | "blue" | "amber" | "red" | "gray" | "purple"; children: React.ReactNode }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function StatusBadge({ status }: { status: string }) {
  const { t } = useI18n();
  const tones: Record<string, "green" | "blue" | "amber" | "red" | "gray" | "purple"> = {
    solved: "green",
    attempted: "amber",
    unsolved: "gray",
    needs_review: "purple",
    active: "green",
    completed: "green",
    archived: "gray",
    upcoming: "blue",
    missed: "red",
  };
  return <Badge tone={tones[status] ?? "gray"}>{t(`status.${status}`)}</Badge>;
}

export function DifficultyBadge({ difficulty }: { difficulty: string }) {
  const { t } = useI18n();
  const tones: Record<string, "green" | "amber" | "red" | "gray"> = {
    easy: "green",
    medium: "amber",
    hard: "red",
    unknown: "gray",
  };
  return <Badge tone={tones[difficulty] ?? "gray"}>{t(`difficulty.${difficulty}`)}</Badge>;
}

export function PriorityBadge({ priority }: { priority: string }) {
  const { t } = useI18n();
  const tones: Record<string, "red" | "amber" | "gray"> = { high: "red", medium: "amber", low: "gray" };
  return <Badge tone={tones[priority] ?? "gray"}>{t(`priority.${priority}`)}</Badge>;
}
