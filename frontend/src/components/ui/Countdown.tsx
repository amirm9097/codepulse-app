"use client";

import { useEffect, useState } from "react";
import { formatClock } from "@/lib/format";
import { useI18n } from "@/lib/i18n";

type CountdownProps = {
  target: string | null | undefined;
  label?: string;
  expiredLabel?: string;
  className?: string;
};

export function Countdown({ target, label, expiredLabel, className = "" }: CountdownProps) {
  const { t, language } = useI18n();
  const [now, setNow] = useState<number | null>(null);

  useEffect(() => {
    if (!target) return;
    setNow(Date.now());
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [target]);

  if (!target) return null;
  const end = new Date(target).getTime();
  if (Number.isNaN(end)) return null;

  const remaining = Math.max(0, end - (now ?? end));
  const expired = now !== null && remaining <= 0;
  const urgent = !expired && remaining > 0 && remaining <= 5 * 60_000;
  const text = now === null
    ? "--:--"
    : expired
      ? (expiredLabel ?? t("common.timeUp"))
      : formatClock(remaining, language);

  return (
    <span className={`inline-flex items-center gap-1.5 text-[10px] ${className}`} role="timer">
      {label && <span className="muted">{label}</span>}
      <span
        className="font-mono font-semibold tabular-nums"
        style={{ color: expired || urgent ? "var(--error)" : "var(--accent)" }}
      >
        {text}
      </span>
    </span>
  );
}
