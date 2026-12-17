"use client";

import { useMemo } from "react";
import { useI18n } from "@/lib/i18n";
import { useTheme } from "@/lib/theme";
import { formatDate, formatNumber } from "@/lib/format";
import { ratingColor } from "@/lib/utils";

export function RatingDistribution({
  data,
  unrated = 0,
}: {
  data: { rating: number; count: number }[];
  unrated?: number;
}) {
  const { language, t } = useI18n();
  const rows: { rating: number | null; count: number }[] = [
    ...data,
    ...(unrated > 0 ? [{ rating: null, count: unrated }] : []),
  ];
  if (rows.length === 0) return null;
  const max = Math.max(...rows.map((row) => row.count), 1);
  return (
    <div className="space-y-2.5" dir={language === "fa" ? "rtl" : "ltr"}>
      {rows.map((row) => {
        const color = ratingColor(row.rating);
        return (
          <div key={row.rating ?? "unrated"} className="grid grid-cols-[62px_1fr_38px] items-center gap-3">
            <span className="font-mono text-[11px] font-medium" style={{ color }}>
              {row.rating ? formatNumber(row.rating, language) : t("overview.unrated")}
            </span>
            <div className="h-1.5 overflow-hidden rounded-full" style={{ background: "var(--heat-empty)" }}>
              <span
                className="block h-full rounded-full"
                style={{ width: `${Math.max(4, (row.count / max) * 100)}%`, background: color }}
              />
            </div>
            <span className="text-end font-mono text-[11px] text-[var(--text2)]">
              {formatNumber(row.count, language)}
            </span>
          </div>
        );
      })}
    </div>
  );
}

export function Heatmap({ data }: { data: { date: string; count: number }[] }) {
  const { language } = useI18n();
  const { resolved } = useTheme();
  const grid = resolved === "dark" ? "rgba(255,255,255,0.06)" : "#e5eae6";
  const columns = useMemo(() => {
    const weeks: { date: string; count: number }[][] = [];
    for (let index = 0; index < data.length; index += 7) weeks.push(data.slice(index, index + 7));
    return weeks;
  }, [data]);

  const monthLabels = useMemo(() => {
    const labels: { index: number; label: string }[] = [];
    let lastMonth = "";
    columns.forEach((week, index) => {
      const first = week[0];
      if (!first) return;
      const month = first.date.slice(0, 7);
      if (month !== lastMonth) {
        labels.push({ index, label: formatDate(first.date, language, { month: "short" }) });
        lastMonth = month;
      }
    });
    return labels;
  }, [columns, language]);

  return (
    <div className="w-full overflow-x-auto pb-1">
      <div dir="ltr" className="inline-block min-w-full">
        <div className="mb-2 flex gap-[3px] ps-[2px] text-[10px] text-[var(--muted)]">
          {columns.map((_, index) => {
            const label = monthLabels.find((item) => item.index === index);
            return <span key={index} className="w-[10px] shrink-0">{label ? label.label : ""}</span>;
          })}
        </div>
        <div className="flex gap-[3px]">
          {columns.map((week, weekIndex) => (
            <div key={weekIndex} className="flex flex-col gap-[3px]">
              {week.map((day) => {
                const level = day.count === 0 ? 0 : day.count < 2 ? 1 : day.count < 4 ? 2 : day.count < 7 ? 3 : 4;
                return (
                  <div
                    key={day.date}
                    className="heat-cell"
                    data-level={level}
                    title={`${formatDate(day.date, language, { month: "short", day: "numeric", year: "numeric" })} — ${formatNumber(day.count, language)}`}
                  />
                );
              })}
            </div>
          ))}
        </div>
        <div className="mt-2 flex items-center gap-1.5 text-[9px] text-[var(--muted)]" dir={language === "fa" ? "rtl" : "ltr"}>
          <span>{language === "fa" ? "کمتر" : "Less"}</span>
          {[0, 1, 2, 3, 4].map((level) => (
            <span key={level} className="heat-cell" data-level={level} style={{ background: level === 0 ? grid : undefined }} />
          ))}
          <span>{language === "fa" ? "بیشتر" : "More"}</span>
        </div>
      </div>
    </div>
  );
}
