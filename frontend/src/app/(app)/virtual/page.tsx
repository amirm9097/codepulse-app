"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Pause, Play, RotateCcw, Timer } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { formatClock, formatDuration } from "@/lib/format";

const STORAGE_KEY = "codepulse_virtual_contest_v1";
const PRESETS = [60, 120, 150, 180];

type TimerStatus = "idle" | "running" | "paused" | "finished";

type TimerState = {
  name: string;
  minutes: number;
  status: TimerStatus;
  endsAt: number | null;
  remainingMs: number;
};

const DEFAULT_STATE: TimerState = {
  name: "",
  minutes: 120,
  status: "idle",
  endsAt: null,
  remainingMs: 120 * 60_000,
};

export default function VirtualContestPage() {
  const { t, language } = useI18n();
  const [timer, setTimer] = useState<TimerState>(DEFAULT_STATE);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as Partial<TimerState>;
        const minutes = [60, 120, 150, 180].includes(Number(parsed.minutes)) || (Number(parsed.minutes) >= 5 && Number(parsed.minutes) <= 600)
          ? Number(parsed.minutes)
          : 120;
        const status: TimerStatus = parsed.status === "running" || parsed.status === "paused" || parsed.status === "finished" ? parsed.status : "idle";
        const endsAt = typeof parsed.endsAt === "number" ? parsed.endsAt : null;
        let remainingMs = typeof parsed.remainingMs === "number" && parsed.remainingMs >= 0 ? parsed.remainingMs : minutes * 60_000;
        let resolvedStatus = status;
        if (status === "running" && endsAt !== null) {
          remainingMs = Math.max(0, endsAt - Date.now());
          if (remainingMs <= 0) resolvedStatus = "finished";
        }
        setTimer({
          name: typeof parsed.name === "string" ? parsed.name : "",
          minutes,
          status: resolvedStatus,
          endsAt: resolvedStatus === "running" ? endsAt : null,
          remainingMs,
        });
      }
    } catch {
      // Ignore broken stored data and keep the default timer.
    }
    setReady(true);
  }, []);

  useEffect(() => {
    if (!ready) return;
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(timer));
    } catch {
      // Ignore storage errors.
    }
  }, [ready, timer]);

  useEffect(() => {
    if (timer.status !== "running" || timer.endsAt === null) return;
    const tick = () => {
      const remaining = Math.max(0, (timer.endsAt as number) - Date.now());
      if (remaining <= 0) {
        setTimer((prev) => ({ ...prev, status: "finished", endsAt: null, remainingMs: 0 }));
      } else {
        setTimer((prev) => (prev.status === "running" ? { ...prev, remainingMs: remaining } : prev));
      }
    };
    tick();
    const interval = window.setInterval(tick, 250);
    return () => window.clearInterval(interval);
  }, [timer.status, timer.endsAt]);

  useEffect(() => {
    if (timer.status !== "running") return;
    const previousTitle = document.title;
    document.title = `${formatClock(timer.remainingMs, language)} · CODEPULSE`;
    return () => {
      document.title = previousTitle;
    };
  }, [timer.status, timer.remainingMs, language]);

  const totalMs = timer.minutes * 60_000;
  const remainingMs = timer.status === "idle" ? totalMs : timer.remainingMs;
  const elapsedPercent = Math.min(100, Math.max(0, 100 - (remainingMs / totalMs) * 100));
  const editable = timer.status === "idle" || timer.status === "finished";

  function start() {
    setTimer((prev) => {
      if (prev.status === "paused" && prev.remainingMs > 0) {
        return { ...prev, status: "running", endsAt: Date.now() + prev.remainingMs };
      }
      const total = prev.minutes * 60_000;
      return { ...prev, status: "running", endsAt: Date.now() + total, remainingMs: total };
    });
  }

  function pause() {
    setTimer((prev) => {
      if (prev.status !== "running") return prev;
      const remaining = prev.endsAt ? Math.max(0, prev.endsAt - Date.now()) : prev.remainingMs;
      if (remaining <= 0) return { ...prev, status: "finished", endsAt: null, remainingMs: 0 };
      return { ...prev, status: "paused", endsAt: null, remainingMs: remaining };
    });
  }

  function reset() {
    setTimer((prev) => ({ ...prev, status: "idle", endsAt: null, remainingMs: prev.minutes * 60_000 }));
  }

  function setMinutes(minutes: number) {
    const clean = Math.min(600, Math.max(5, Math.round(minutes)));
    setTimer((prev) =>
      prev.status === "finished"
        ? { ...prev, status: "idle", endsAt: null, minutes: clean, remainingMs: clean * 60_000 }
        : { ...prev, minutes: clean, remainingMs: clean * 60_000 },
    );
  }

  const statusLabel = timer.status === "running"
    ? t("virtual.running")
    : timer.status === "paused"
      ? t("virtual.paused")
      : timer.status === "finished"
        ? t("virtual.finished")
        : t("virtual.ready");

  return (
    <div className="page-container">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">{t("nav.compete")}</p>
          <h1 className="page-title mt-2">{t("virtual.title")}</h1>
          <p className="text2 mt-1.5 max-w-2xl text-sm">{t("virtual.subtitle")}</p>
        </div>
        <Link href="/contests" className="link-green flex items-center gap-1 text-[11px]">
          {t("virtual.openContests")} <ArrowRight size={11} className="rtl-flip" />
        </Link>
      </div>

      <section className="card mt-6 p-6">
        <div className="flex flex-col items-center gap-3 text-center">
          <span className="grid h-12 w-12 place-items-center rounded-2xl" style={{ background: "var(--green-soft)", color: "var(--accent)" }}>
            <Timer size={22} />
          </span>
          <p className="max-w-full truncate text-sm font-medium text-[var(--text2)]">
            {timer.name.trim() || t("virtual.untitled")}
          </p>
          <p className="font-mono text-5xl font-semibold tabular-nums tracking-tight sm:text-6xl" aria-live="off">
            {formatClock(remainingMs, language)}
          </p>
          <span className="badge badge-gray">{statusLabel}</span>
          <div className="progress w-full max-w-xl">
            <span style={{ width: `${elapsedPercent}%` }} />
          </div>
        </div>

        {timer.status === "finished" && (
          <div className="mt-5 rounded-xl border p-4 text-center" style={{ borderColor: "var(--green-border)", background: "var(--green-soft)" }}>
            <p className="text-sm font-semibold">{t("virtual.timeUp")}</p>
            <p className="text2 mt-1 text-xs">{t("virtual.timeUpBody")}</p>
          </div>
        )}

        <div className="mt-6 flex flex-wrap justify-center gap-2">
          {timer.status !== "running" && (
            <button className="btn btn-primary" onClick={start}>
              <Play size={14} /> {timer.status === "paused" ? t("virtual.resume") : timer.status === "finished" ? t("virtual.restart") : t("virtual.start")}
            </button>
          )}
          {timer.status === "running" && (
            <button className="btn btn-secondary" onClick={pause}>
              <Pause size={14} /> {t("virtual.pause")}
            </button>
          )}
          {timer.status !== "idle" && (
            <button className="btn btn-outline" onClick={reset}>
              <RotateCcw size={14} /> {t("virtual.reset")}
            </button>
          )}
        </div>
      </section>

      <section className="card mt-5 p-5">
        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label htmlFor="virtual-name" className="mini-label">{t("virtual.name")}</label>
            <input
              id="virtual-name"
              className="input mt-2"
              value={timer.name}
              onChange={(event) => setTimer((prev) => ({ ...prev, name: event.target.value }))}
              placeholder={t("virtual.namePlaceholder")}
              maxLength={120}
              disabled={!editable}
            />
          </div>
          <div>
            <label htmlFor="virtual-minutes" className="mini-label">{t("virtual.duration")}</label>
            <div className="mt-2 flex flex-wrap items-center gap-1.5">
              {PRESETS.map((preset) => (
                <button
                  key={preset}
                  type="button"
                  className={`btn btn-sm ${timer.minutes === preset ? "btn-primary" : "btn-outline"}`}
                  onClick={() => setMinutes(preset)}
                  disabled={!editable}
                >
                  {formatDuration(preset, language)}
                </button>
              ))}
            </div>
            <div className="mt-2.5 flex items-center gap-2">
              <input
                id="virtual-minutes"
                type="number"
                min={5}
                max={600}
                className="input w-28"
                value={timer.minutes}
                onChange={(event) => setMinutes(Number(event.target.value) || 5)}
                disabled={!editable}
              />
              <span className="muted text-xs">{t("virtual.minutes")}</span>
            </div>
          </div>
        </div>
        <p className="muted mt-4 text-[10px]">{t("virtual.saved")}</p>
      </section>
    </div>
  );
}
