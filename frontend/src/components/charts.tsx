"use client";

import { useMemo } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useI18n } from "@/lib/i18n";
import { useTheme } from "@/lib/theme";
import { formatDate, formatNumber } from "@/lib/format";
import { ratingColor } from "@/lib/utils";

function useChartColors() {
  const { resolved } = useTheme();
  return resolved === "dark"
    ? {
        green: "#19c37d",
        greenDim: "#129a62",
        cyan: "#38bdf8",
        violet: "#a78bfa",
        grid: "rgba(255,255,255,0.06)",
        axis: "#748078",
        tooltipBg: "#111513",
        tooltipBorder: "rgba(255,255,255,0.13)",
        text: "#eef4ef",
        series: ["#38bdf8", "#19c37d", "#a78bfa", "#f0b45a", "#5b8cff", "#f47c8c"],
      }
    : {
        green: "#147a50",
        greenDim: "#3aa678",
        cyan: "#0e8fbf",
        violet: "#7c5bd3",
        grid: "#e5eae6",
        axis: "#85928a",
        tooltipBg: "#ffffff",
        tooltipBorder: "#d6ded8",
        text: "#151b17",
        series: ["#0e8fbf", "#147a50", "#7c5bd3", "#b77914", "#3d68d8", "#cc5265"],
      };
}

const tooltipStyle = (colors: ReturnType<typeof useChartColors>) => ({
  contentStyle: {
    background: colors.tooltipBg,
    border: `1px solid ${colors.tooltipBorder}`,
    borderRadius: 10,
    fontSize: 12,
    color: colors.text,
    boxShadow: "0 10px 30px rgba(0,0,0,.2)",
  },
  labelStyle: { color: colors.text, fontWeight: 600, marginBottom: 4 },
  itemStyle: { color: colors.text },
});

export function ActivityChart({ data, height = 220 }: { data: { date: string; count: number }[]; height?: number }) {
  const { language, t } = useI18n();
  const colors = useChartColors();
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id="activityGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={colors.cyan} stopOpacity={0.95} />
            <stop offset="100%" stopColor={colors.green} stopOpacity={0.7} />
          </linearGradient>
        </defs>
        <CartesianGrid vertical={false} stroke={colors.grid} />
        <XAxis
          dataKey="date"
          tickLine={false}
          axisLine={false}
          tick={{ fill: colors.axis, fontSize: 10 }}
          tickFormatter={(value: string) => formatDate(value, language, { weekday: "short" })}
        />
        <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: colors.axis, fontSize: 10 }} width={38} tickFormatter={(value) => formatNumber(Number(value), language)} />
        <Tooltip
          {...tooltipStyle(colors)}
          cursor={{ fill: "rgba(22,167,101,0.08)" }}
          labelFormatter={(value) => formatDate(String(value), language, { weekday: "long", month: "short", day: "numeric" })}
          formatter={(value) => [String(value), t("overview.solved")]}
        />
        <Bar dataKey="count" fill="url(#activityGrad)" radius={[5, 5, 0, 0]} maxBarSize={34} isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function MonthlyChart({ data, height = 220 }: { data: { month: string; count: number }[]; height?: number }) {
  const { language, t } = useI18n();
  const colors = useChartColors();
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke={colors.grid} />
        <XAxis
          dataKey="month"
          tickLine={false}
          axisLine={false}
          tick={{ fill: colors.axis, fontSize: 10 }}
          tickFormatter={(value: string) => formatDate(`${value}-01`, language, { month: "short" })}
        />
        <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: colors.axis, fontSize: 10 }} width={38} tickFormatter={(value) => formatNumber(Number(value), language)} />
        <Tooltip
          {...tooltipStyle(colors)}
          cursor={{ fill: "rgba(22,167,101,0.08)" }}
          labelFormatter={(value) => formatDate(`${String(value)}-01`, language, { month: "long", year: "numeric" })}
          formatter={(value) => [String(value), t("overview.solved")]}
        />
        <Bar dataKey="count" fill={colors.green} radius={[5, 5, 0, 0]} maxBarSize={42} isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function RatingChart({
  data,
  height = 260,
}: {
  data: { date: string; rating: number; platform?: string }[];
  height?: number;
}) {
  const { language, t } = useI18n();
  const colors = useChartColors();
  if (data.length === 0) return null;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id="ratingGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={colors.violet} stopOpacity={0.32} />
            <stop offset="100%" stopColor={colors.violet} stopOpacity={0.02} />
          </linearGradient>
        </defs>
        <CartesianGrid vertical={false} stroke={colors.grid} />
        <XAxis
          dataKey="date"
          tickLine={false}
          axisLine={false}
          tick={{ fill: colors.axis, fontSize: 10 }}
          tickFormatter={(value: string) => formatDate(value, language, { month: "short", day: "numeric" })}
          minTickGap={28}
        />
        <YAxis
          domain={["dataMin - 50", "dataMax + 50"]}
          tickLine={false}
          axisLine={false}
          tick={{ fill: colors.axis, fontSize: 10 }}
          width={52}
          tickFormatter={(value) => formatNumber(Number(value), language)}
        />
        <Tooltip
          {...tooltipStyle(colors)}
          labelFormatter={(value) => formatDate(String(value), language, { year: "numeric", month: "short", day: "numeric" })}
          formatter={(value) => [formatNumber(Number(value), language), t("overview.rating")]}
        />
        <Area
          type="monotone"
          dataKey="rating"
          stroke={colors.violet}
          strokeWidth={2.4}
          fill="url(#ratingGrad)"
          isAnimationActive={false}
          dot={false}
          activeDot={{ r: 4, strokeWidth: 2, stroke: colors.tooltipBg }}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function TopicBars({
  data,
  height = 260,
}: {
  data: { topic: string; total: number; solved: number; rate: number }[];
  height?: number;
}) {
  const { t, language } = useI18n();
  const colors = useChartColors();
  const top = useMemo(() => data.slice(0, 7), [data]);
  if (top.length === 0) return null;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={top} layout="vertical" margin={{ top: 4, right: 16, left: 4, bottom: 0 }}>
        <CartesianGrid horizontal={false} stroke={colors.grid} />
        <XAxis type="number" domain={[0, 100]} tickLine={false} axisLine={false} tick={{ fill: colors.axis, fontSize: 10 }} tickFormatter={(value) => `${formatNumber(Number(value), language)}%`} />
        <YAxis
          type="category"
          dataKey="topic"
          width={110}
          tickLine={false}
          axisLine={false}
          tick={{ fill: colors.axis, fontSize: 11 }}
        />
        <Tooltip
          {...tooltipStyle(colors)}
          cursor={{ fill: "rgba(22,167,101,0.08)" }}
          formatter={(value, _name, item) => {
            const row = item?.payload as { solved: number; total: number } | undefined;
            return [
              `${formatNumber(Number(value), language)}% (${formatNumber(row?.solved ?? 0, language)}/${formatNumber(row?.total ?? 0, language)})`,
              t("analytics.solveRate"),
            ];
          }}
        />
        <Bar dataKey="rate" fill={colors.green} radius={[0, 5, 5, 0]} maxBarSize={16} background={{ fill: colors.grid, radius: 5 } as never} isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function DifficultyPie({ data, height = 220 }: { data: { difficulty: string; total: number; solved: number }[]; height?: number }) {
  const { t, language } = useI18n();
  const colors = useChartColors();
  const rows = data.filter((row) => row.total > 0);
  if (rows.length === 0) return null;
  return (
    <div className="flex flex-col items-center gap-4 sm:flex-row" style={{ minHeight: height }}>
      <div className="h-[190px] w-full max-w-[220px]">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={rows} dataKey="total" nameKey="difficulty" innerRadius="58%" outerRadius="86%" paddingAngle={3} stroke="none" isAnimationActive={false}>
              {rows.map((row, index) => (
                <Cell key={row.difficulty} fill={colors.series[index % colors.series.length]} />
              ))}
            </Pie>
            <Tooltip
              {...tooltipStyle(colors)}
              formatter={(value, name) => [`${value} ${t("common.total")}`, t(`difficulty.${String(name)}`)]}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <ul className="w-full space-y-2">
        {rows.map((row, index) => (
          <li key={row.difficulty} className="flex items-center justify-between gap-3 text-xs">
            <span className="flex items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-sm" style={{ background: colors.series[index % colors.series.length] }} />
              {t(`difficulty.${row.difficulty}`)}
            </span>
            <span className="muted">{formatNumber(row.solved, language)}/{formatNumber(row.total, language)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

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
  const colors = useChartColors();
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
            <span key={level} className="heat-cell" data-level={level} style={{ background: level === 0 ? colors.grid : undefined }} />
          ))}
          <span>{language === "fa" ? "بیشتر" : "More"}</span>
        </div>
      </div>
    </div>
  );
}
