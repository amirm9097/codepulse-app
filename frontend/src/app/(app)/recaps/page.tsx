"use client";

import { useEffect, useState } from "react";
import { Download, Share2, TrendingDown, TrendingUp } from "lucide-react";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { API_BASE, getAccessToken } from "@/lib/api";
import { hasNativeBridge, shareText } from "@/lib/native";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { formatDate, formatNumber } from "@/lib/format";
import type { Recap } from "@/lib/types";

export default function RecapsPage() {
  const { t, language } = useI18n();
  const [kind, setKind] = useState<"weekly" | "monthly">("weekly");
  const [period, setPeriod] = useState("");
  const [hideName, setHideName] = useState(false);
  const [preview, setPreview] = useState<string | null>(null);
  const [cardError, setCardError] = useState("");
  const [nativeApp, setNativeApp] = useState(false);

  useEffect(() => {
    setNativeApp(hasNativeBridge());
  }, []);

  const query = `kind=${kind}${period ? `&period=${encodeURIComponent(period)}` : ""}`;
  const { data, error, loading, reload } = useApiResource<Recap>(`/recaps/?${query}`);

  useEffect(() => {
    setPreview((current) => {
      if (current) URL.revokeObjectURL(current);
      return null;
    });
    setCardError("");
  }, [kind, period, hideName]);

  async function loadCard() {
    setCardError("");
    try {
      const params = new URLSearchParams({
        kind,
        fields: "solved,attempted,acceptance,rating,workout,challenger,bonus,battles,trophies",
        name: hideName ? "0" : "1",
      });
      if (period) params.set("period", period);
      const response = await fetch(`${API_BASE}/recaps/card.png?${params.toString()}`, {
        headers: { Authorization: `Bearer ${getAccessToken() ?? ""}` },
        cache: "no-store",
      });
      if (!response.ok) throw new Error(t("errors.generic"));
      const blob = await response.blob();
      setPreview(URL.createObjectURL(blob));
    } catch (err) {
      setCardError(err instanceof Error ? err.message : t("errors.generic"));
    }
  }

  async function shareSummary() {
    if (!data) return;
    const lines = [
      `${t("recaps.title")} · CODEPULSE`,
      `${t("recaps.solved")}: ${formatNumber(data.solved, language)} · ${t("recaps.ratingChange")}: ${data.rating.change === null ? "—" : `${data.rating.change >= 0 ? "+" : ""}${formatNumber(data.rating.change, language)}`}`,
      `${t("recaps.contests")}: ${formatNumber(data.contests.count, language)} · ${t("recaps.totalSolved")}: ${formatNumber(data.personal_records.total_solved ?? 0, language)}`,
      typeof window !== "undefined" ? `${window.location.origin}/recaps` : "",
    ].filter(Boolean);
    const text = lines.join("\n");
    if (!hasNativeBridge()) return;
    if (await shareText(text)) return;
    await loadCard();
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

  const metrics = [
    { label: t("recaps.solved"), value: formatNumber(data.solved, language), delta: data.change.solved },
    { label: t("recaps.attempted"), value: formatNumber(data.attempted, language), delta: data.change.attempted },
    { label: t("recaps.acceptance"), value: data.acceptance === null ? "—" : `${formatNumber(data.acceptance, language)}%`, delta: data.change.acceptance },
    { label: t("recaps.ratingChange"), value: data.rating.change === null ? "—" : `${data.rating.change >= 0 ? "+" : ""}${formatNumber(data.rating.change, language)}`, delta: data.rating.change ?? 0 },
    { label: t("recaps.contests"), value: formatNumber(data.contests.count, language) },
    { label: t("recaps.stages"), value: `${data.stages.workout + data.stages.challenger}/2`, hint: `+${data.stages.bonus}` },
    { label: t("recaps.learning"), value: formatNumber(data.learning.topics_completed, language) },
    { label: t("recaps.battles"), value: `${data.competition.battles_won}/${data.competition.battles_played}` },
  ];

  return (
    <div className="page-container">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">{t("nav.insights")}</p>
          <h1 className="page-title mt-2">{t("recaps.title")}</h1>
          <p className="text2 mt-1.5 max-w-2xl text-sm">{t("recaps.subtitle")}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-lg border p-0.5" style={{ borderColor: "var(--line)", background: "var(--card)" }}>
            {(["weekly", "monthly"] as const).map((value) => (
              <button
                key={value}
                className={`btn btn-sm ${kind === value ? "btn-primary" : "btn-ghost"}`}
                onClick={() => { setKind(value); setPeriod(""); }}
              >
                {t(`recaps.${value}`)}
              </button>
            ))}
          </div>
          <input
            className="input w-auto"
            type={kind === "weekly" ? "date" : "month"}
            value={period || (data ? (kind === "weekly" ? data.start : data.start.slice(0, 7)) : "")}
            onChange={(event) => setPeriod(event.target.value)}
            aria-label={t("recaps.period")}
          />
        </div>
      </div>

      <p className="muted mt-4 text-[11px]">
        {kind === "weekly"
          ? t("recaps.weekOf", { date: formatDate(data.start, language) })
          : formatDate(data.start, language, { month: "long", year: "numeric" })}
        {" · "}{data.timezone}
      </p>

      <section className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
        {metrics.map((metric) => (
          <article key={metric.label} className="card p-4">
            <p className="mini-label truncate">{metric.label}</p>
            <p className="mt-2 text-xl font-bold">{metric.value}</p>
            {typeof metric.delta === "number" && metric.delta !== 0 && (
              <p className="mt-1 flex items-center gap-1 text-[10px]" style={{ color: metric.delta > 0 ? "var(--accent)" : "var(--error)" }}>
                {metric.delta > 0 ? <TrendingUp size={11} /> : <TrendingDown size={11} />}
                {metric.delta > 0 ? "+" : ""}{formatNumber(metric.delta, language)} {t("recaps.comparison")}
              </p>
            )}
            {metric.hint && <p className="muted mt-1 text-[10px]">{t("daily.bonus")} {metric.hint}</p>}
          </article>
        ))}
      </section>

      {!data.has_data && (
                  <div className="card mt-5"><EmptyState title={t("recaps.noData")} body={t("recaps.noDataBody")} icon={<Share2 size={18} />} /></div>
      )}

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <section className="card p-5">
          <h2 className="section-title">{t("recaps.strongest")}</h2>
          <ul className="mt-3 space-y-2">
            {data.strongest_topics.length === 0 && <li className="muted text-xs">{t("recaps.noData")}</li>}
            {data.strongest_topics.map((row) => (
              <li key={row.topic} className="flex items-center justify-between gap-2 text-xs">
                <span className="truncate">{row.topic}</span>
                <span className="muted shrink-0">{formatNumber(row.count, language)}</span>
              </li>
            ))}
          </ul>
        </section>
        <section className="card p-5">
          <h2 className="section-title">{t("recaps.improved")}</h2>
          <ul className="mt-3 space-y-2">
            {data.improved_topics.length === 0 && <li className="muted text-xs">{t("recaps.noData")}</li>}
            {data.improved_topics.map((row) => (
              <li key={row.topic} className="flex items-center justify-between gap-2 text-xs">
                <span className="truncate">{row.topic}</span>
                <span className="shrink-0" style={{ color: "var(--accent)" }}>+{formatNumber(row.count - row.previous, language)}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="card mt-5 p-5">
        <h2 className="section-title">{t("recaps.records")}</h2>
        <div className="mt-3 grid grid-cols-2 gap-3 md:grid-cols-4">
          {[
            { label: t("recaps.bestRating"), value: data.personal_records.best_rating },
            { label: t("recaps.bestRank"), value: data.personal_records.best_contests_rank },
            { label: t("recaps.streak"), value: data.personal_records.longest_streak_days },
            { label: t("recaps.totalSolved"), value: data.personal_records.total_solved },
          ].map((row) => (
            <div key={row.label} className="surface-inset p-3">
              <p className="mini-label">{row.label}</p>
              <p className="mt-1 text-lg font-bold">{row.value === null ? "—" : formatNumber(row.value, language)}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="card mt-5 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="section-title">{t("recaps.share")}</h2>
          <label className="flex items-center gap-1.5 text-[11px]">
            <input type="checkbox" checked={hideName} onChange={(event) => setHideName(event.target.checked)} />
            {t("recaps.hideName")}
          </label>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          <button className="btn btn-primary btn-sm" onClick={() => void loadCard()}><Share2 size={12} /> {t("recaps.share")}</button>
          {nativeApp && (
            <button className="btn btn-outline btn-sm" onClick={() => void shareSummary()}><Share2 size={12} /> {t("recaps.shareText")}</button>
          )}
          {preview && (
            <a className="btn btn-outline btn-sm" href={preview} download={`codepulse-${kind}-recap.png`}>
              <Download size={12} /> {t("recaps.download")}
            </a>
          )}
        </div>
        {cardError && <p className="field-error mt-2">{cardError}</p>}
        {preview && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={preview} alt={t("recaps.share")} className="mt-4 w-full max-w-md rounded-xl border" style={{ borderColor: "var(--line)" }} />
        )}
      </section>
    </div>
  );
}
