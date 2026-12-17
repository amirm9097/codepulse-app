"use client";

import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { useI18n } from "@/lib/i18n";
import { useTheme } from "@/lib/theme";
import { formatDate, formatNumber } from "@/lib/format";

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

type ChartColors = ReturnType<typeof useChartColors>;

function useWidth<T extends HTMLElement>(height: number) {
  const ref = useRef<T | null>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const update = () => setWidth(Math.floor(node.getBoundingClientRect().width));
    update();
    const observer = new ResizeObserver(update);
    observer.observe(node);
    return () => observer.disconnect();
  }, [height]);
  return { ref, width };
}

function niceScale(values: number[], ticks = 4) {
  const rawMax = Math.max(...values, 1);
  const step = Math.max(1, Math.ceil(rawMax / ticks));
  return { min: 0, max: step * ticks, step };
}

function Tooltip({
  x,
  y,
  width,
  label,
  value,
  colors,
  dir,
}: {
  x: number;
  y: number;
  width: number;
  label: string;
  value: string;
  colors: ChartColors;
  dir: "rtl" | "ltr";
}) {
  const left = Math.min(Math.max(x, 70), Math.max(width - 70, 70));
  return (
    <div
      className="pointer-events-none absolute z-10 whitespace-nowrap rounded-[10px] px-2.5 py-2 text-xs shadow-[0_10px_30px_rgba(0,0,0,.2)]"
      style={{
        left,
        top: Math.max(y - 54, 0),
        transform: "translateX(-50%)",
        background: colors.tooltipBg,
        border: `1px solid ${colors.tooltipBorder}`,
        color: colors.text,
      }}
      dir={dir}
    >
      <div className="mb-1 font-semibold">{label}</div>
      <div>{value}</div>
    </div>
  );
}

function AxisLabel({ x, y, children, colors, anchor = "middle" }: { x: number; y: number; children: ReactNode; colors: ChartColors; anchor?: "start" | "middle" | "end" }) {
  return (
    <text x={x} y={y} fill={colors.axis} fontSize={10} textAnchor={anchor}>
      {children}
    </text>
  );
}

function VerticalBars({
  data,
  height,
  fill,
  gradient,
  tipLabel,
  tipValue,
  colors,
  dateFor,
  dateOptions,
}: {
  data: { key: string; count: number }[];
  height: number;
  fill: string;
  gradient?: { id: string; top: string; bottom: string };
  tipLabel: (key: string) => string;
  tipValue: (count: number) => string;
  colors: ChartColors;
  dateFor: (key: string) => string;
  dateOptions: Intl.DateTimeFormatOptions;
}) {
  const { language } = useI18n();
  const { ref, width } = useWidth<HTMLDivElement>(height);
  const [hover, setHover] = useState<number | null>(null);
  const margin = { top: 10, right: 10, bottom: 24, left: 42 };
  const plotW = Math.max(width - margin.left - margin.right, 1);
  const plotH = Math.max(height - margin.top - margin.bottom, 1);
  const scale = niceScale(data.map((row) => row.count));
  const slot = plotW / Math.max(data.length, 1);
  const barW = Math.min(34, Math.max(4, slot * 0.58));
  const maxLabels = Math.max(2, Math.floor(plotW / 46));
  const labelStep = Math.max(1, Math.ceil(data.length / maxLabels));
  const yFor = (value: number) => margin.top + plotH - (value / scale.max) * plotH;
  const active = hover !== null ? data[hover] : null;
  return (
    <div ref={ref} className="relative w-full" style={{ height }}>
      {width > 0 && (
        <svg width={width} height={height} role="img" aria-label={active ? tipLabel(active.key) : ""}>
          {gradient && (
            <defs>
              <linearGradient id={gradient.id} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={gradient.top} stopOpacity={0.95} />
                <stop offset="100%" stopColor={gradient.bottom} stopOpacity={0.7} />
              </linearGradient>
            </defs>
          )}
          {[0, 1, 2, 3, 4].map((index) => {
            const value = scale.step * index;
            const y = yFor(value);
            return (
              <g key={index}>
                {index > 0 && <line x1={margin.left} x2={width - margin.right} y1={y} y2={y} stroke={colors.grid} />}
                <AxisLabel x={margin.left - 8} y={y + 3} colors={colors} anchor="end">
                  {formatNumber(value, language)}
                </AxisLabel>
              </g>
            );
          })}
          {data.map((row, index) => {
            const x = margin.left + index * slot + (slot - barW) / 2;
            const y = yFor(row.count);
            const h = Math.max(margin.top + plotH - y, row.count > 0 ? 2 : 0);
            const isHover = hover === index;
            return (
              <g
                key={row.key}
                onMouseEnter={() => setHover(index)}
                onMouseLeave={() => setHover(null)}
                onFocus={() => setHover(index)}
                onBlur={() => setHover(null)}
                tabIndex={0}
              >
                <title>{`${tipLabel(row.key)} — ${tipValue(row.count)}`}</title>
                <rect x={margin.left + index * slot} y={margin.top} width={slot} height={plotH} fill={isHover ? "rgba(22,167,101,0.08)" : "transparent"} />
                <rect x={x} y={y} width={barW} height={h} rx={5} fill={gradient ? `url(#${gradient.id})` : fill} />
                {index % labelStep === 0 && (
                  <AxisLabel x={margin.left + index * slot + slot / 2} y={height - 6} colors={colors}>
                    {formatDate(dateFor(row.key), language, dateOptions)}
                  </AxisLabel>
                )}
              </g>
            );
          })}
        </svg>
      )}
      {active && hover !== null && (
        <Tooltip
          x={margin.left + hover * slot + slot / 2}
          y={yFor(active.count)}
          width={width}
          label={tipLabel(active.key)}
          value={tipValue(active.count)}
          colors={colors}
          dir={language === "fa" ? "rtl" : "ltr"}
        />
      )}
    </div>
  );
}

export function ActivityChart({ data, height = 220 }: { data: { date: string; count: number }[]; height?: number }) {
  const { language, t } = useI18n();
  const colors = useChartColors();
  const gradientId = `activity-${useId().replace(/:/g, "")}`;
  const rows = useMemo(() => data.map((row) => ({ key: row.date, count: row.count })), [data]);
  if (rows.length === 0) return null;
  return (
    <VerticalBars
      data={rows}
      height={height}
      fill={colors.green}
      gradient={{ id: gradientId, top: colors.cyan, bottom: colors.green }}
      dateFor={(key) => key}
      dateOptions={{ weekday: "short" }}
      tipLabel={(key) => formatDate(key, language, { weekday: "long", month: "short", day: "numeric" })}
      tipValue={(count) => `${formatNumber(count, language)} ${t("overview.solved")}`}
      colors={colors}
    />
  );
}

export function MonthlyChart({ data, height = 220 }: { data: { month: string; count: number }[]; height?: number }) {
  const { language, t } = useI18n();
  const colors = useChartColors();
  const rows = useMemo(() => data.map((row) => ({ key: row.month, count: row.count })), [data]);
  if (rows.length === 0) return null;
  return (
    <VerticalBars
      data={rows}
      height={height}
      fill={colors.green}
      dateFor={(key) => `${key}-01`}
      dateOptions={{ month: "short" }}
      tipLabel={(key) => formatDate(`${key}-01`, language, { month: "long", year: "numeric" })}
      tipValue={(count) => `${formatNumber(count, language)} ${t("overview.solved")}`}
      colors={colors}
    />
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
  const gradientId = `rating-${useId().replace(/:/g, "")}`;
  const { ref, width } = useWidth<HTMLDivElement>(height);
  const [hover, setHover] = useState<number | null>(null);
  const margin = { top: 10, right: 10, bottom: 24, left: 52 };
  const plotW = Math.max(width - margin.left - margin.right, 1);
  const plotH = Math.max(height - margin.top - margin.bottom, 1);

  if (data.length === 0) return null;
  const ratings = data.map((row) => row.rating);
  const domainMin = Math.min(...ratings) - 50;
  const domainMax = Math.max(...ratings) + 50;
  const range = Math.max(domainMax - domainMin, 1);
  const xFor = (index: number) => margin.left + (data.length === 1 ? plotW / 2 : (index / (data.length - 1)) * plotW);
  const yFor = (value: number) => margin.top + plotH - ((value - domainMin) / range) * plotH;
  const points = data.map((row, index) => [xFor(index), yFor(row.rating)] as const);
  let line = "";
  if (points.length === 1) {
    line = `M ${points[0][0]} ${points[0][1]}`;
  } else {
    line = `M ${points[0][0]} ${points[0][1]}`;
    for (let index = 0; index < points.length - 1; index += 1) {
      const p0 = points[Math.max(index - 1, 0)];
      const p1 = points[index];
      const p2 = points[index + 1];
      const p3 = points[Math.min(index + 2, points.length - 1)];
      const c1x = p1[0] + (p2[0] - p0[0]) / 6;
      const c1y = p1[1] + (p2[1] - p0[1]) / 6;
      const c2x = p2[0] - (p3[0] - p1[0]) / 6;
      const c2y = p2[1] - (p3[1] - p1[1]) / 6;
      line += ` C ${c1x} ${c1y}, ${c2x} ${c2y}, ${p2[0]} ${p2[1]}`;
    }
  }
  const baseY = margin.top + plotH;
  const area = `${line} L ${points[points.length - 1][0]} ${baseY} L ${points[0][0]} ${baseY} Z`;
  const maxLabels = Math.max(2, Math.floor(plotW / 62));
  const labelStep = Math.max(1, Math.ceil(data.length / maxLabels));
  const active = hover !== null ? data[hover] : null;

  const handleMove = (event: React.MouseEvent<SVGRectElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const ratio = Math.min(Math.max((event.clientX - box.left) / Math.max(box.width, 1), 0), 1);
    setHover(Math.round(ratio * (data.length - 1)));
  };

  return (
    <div ref={ref} className="relative w-full" style={{ height }}>
      {width > 0 && (
        <svg width={width} height={height} role="img" aria-label={t("overview.rating")}>
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={colors.violet} stopOpacity={0.32} />
              <stop offset="100%" stopColor={colors.violet} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          {[0, 1, 2, 3, 4].map((index) => {
            const value = Math.round(domainMin + (range * index) / 4);
            const y = yFor(value);
            return (
              <g key={index}>
                {index > 0 && <line x1={margin.left} x2={width - margin.right} y1={y} y2={y} stroke={colors.grid} />}
                <AxisLabel x={margin.left - 8} y={y + 3} colors={colors} anchor="end">
                  {formatNumber(value, language)}
                </AxisLabel>
              </g>
            );
          })}
          <path d={area} fill={`url(#${gradientId})`} />
          <path d={line} fill="none" stroke={colors.violet} strokeWidth={2.4} strokeLinejoin="round" strokeLinecap="round" />
          {hover !== null && (
            <g>
              <line x1={points[hover][0]} x2={points[hover][0]} y1={margin.top} y2={baseY} stroke={colors.grid} />
              <circle cx={points[hover][0]} cy={points[hover][1]} r={4} fill={colors.violet} stroke={colors.tooltipBg} strokeWidth={2} />
            </g>
          )}
          {data.map((row, index) =>
            index % labelStep === 0 ? (
              <AxisLabel key={`${row.date}-${index}`} x={xFor(index)} y={height - 6} colors={colors}>
                {formatDate(row.date, language, { month: "short", day: "numeric" })}
              </AxisLabel>
            ) : null,
          )}
          <rect
            x={margin.left}
            y={margin.top}
            width={plotW}
            height={plotH}
            fill="transparent"
            onMouseMove={handleMove}
            onMouseLeave={() => setHover(null)}
          />
        </svg>
      )}
      {active && hover !== null && (
        <Tooltip
          x={points[hover][0]}
          y={points[hover][1]}
          width={width}
          label={formatDate(active.date, language, { year: "numeric", month: "short", day: "numeric" })}
          value={`${t("overview.rating")}: ${formatNumber(active.rating, language)}`}
          colors={colors}
          dir={language === "fa" ? "rtl" : "ltr"}
        />
      )}
    </div>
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
  const { ref, width } = useWidth<HTMLDivElement>(height);
  const [hover, setHover] = useState<number | null>(null);
  const top = useMemo(() => data.slice(0, 7), [data]);
  if (top.length === 0) return null;
  const left = width > 0 && width < 380 ? 88 : 110;
  const margin = { top: 4, right: 16, bottom: 22, left };
  const plotW = Math.max(width - margin.left - margin.right, 1);
  const plotH = Math.max(height - margin.top - margin.bottom, 1);
  const rowH = plotH / top.length;
  const barH = 14;
  const active = hover !== null ? top[hover] : null;

  return (
    <div ref={ref} className="relative w-full" style={{ height }}>
      {width > 0 && (
        <svg width={width} height={height} role="img" aria-label={t("analytics.solveRate")}>
          {[0, 25, 50, 75, 100].map((tick) => {
            const x = margin.left + (tick / 100) * plotW;
            return (
              <g key={tick}>
                {tick > 0 && tick < 100 && <line x1={x} x2={x} y1={margin.top} y2={margin.top + plotH} stroke={colors.grid} />}
                <AxisLabel x={x} y={height - 6} colors={colors}>
                  {`${formatNumber(tick, language)}%`}
                </AxisLabel>
              </g>
            );
          })}
          {top.map((row, index) => {
            const y = margin.top + index * rowH + (rowH - barH) / 2;
            const rate = Math.min(Math.max(row.rate, 0), 100);
            const topicLabel = row.topic.length > 16 ? `${row.topic.slice(0, 15)}…` : row.topic;
            return (
              <g
                key={row.topic}
                onMouseEnter={() => setHover(index)}
                onMouseLeave={() => setHover(null)}
                onFocus={() => setHover(index)}
                onBlur={() => setHover(null)}
                tabIndex={0}
              >
                <title>{`${row.topic} — ${formatNumber(rate, language)}% (${formatNumber(row.solved, language)}/${formatNumber(row.total, language)})`}</title>
                <rect x={margin.left} y={y} width={plotW} height={barH} rx={5} fill={colors.grid} />
                <rect
                  x={margin.left}
                  y={y}
                  width={Math.max((rate / 100) * plotW, rate > 0 ? 4 : 0)}
                  height={barH}
                  rx={5}
                  fill={colors.green}
                  opacity={hover === null || hover === index ? 1 : 0.82}
                />
                <text x={margin.left - 8} y={y + barH - 3} fill={colors.axis} fontSize={11} textAnchor="end">
                  {topicLabel}
                </text>
              </g>
            );
          })}
        </svg>
      )}
      {active && hover !== null && (
        <Tooltip
          x={margin.left + (Math.min(Math.max(active.rate, 0), 100) / 100) * plotW}
          y={margin.top + hover * rowH + rowH / 2}
          width={width}
          label={active.topic}
          value={`${t("analytics.solveRate")}: ${formatNumber(active.rate, language)}% (${formatNumber(active.solved, language)}/${formatNumber(active.total, language)})`}
          colors={colors}
          dir={language === "fa" ? "rtl" : "ltr"}
        />
      )}
    </div>
  );
}

function arcPath(cx: number, cy: number, outer: number, inner: number, start: number, end: number) {
  const large = end - start > Math.PI ? 1 : 0;
  const x1 = cx + outer * Math.cos(start);
  const y1 = cy + outer * Math.sin(start);
  const x2 = cx + outer * Math.cos(end);
  const y2 = cy + outer * Math.sin(end);
  const x3 = cx + inner * Math.cos(end);
  const y3 = cy + inner * Math.sin(end);
  const x4 = cx + inner * Math.cos(start);
  const y4 = cy + inner * Math.sin(start);
  return `M ${x1} ${y1} A ${outer} ${outer} 0 ${large} 1 ${x2} ${y2} L ${x3} ${y3} A ${inner} ${inner} 0 ${large} 0 ${x4} ${y4} Z`;
}

export function DifficultyPie({ data, height = 220 }: { data: { difficulty: string; total: number; solved: number }[]; height?: number }) {
  const { t, language } = useI18n();
  const colors = useChartColors();
  const { ref, width } = useWidth<HTMLDivElement>(190);
  const [hover, setHover] = useState<number | null>(null);
  const rows = data.filter((row) => row.total > 0);
  if (rows.length === 0) return null;
  const total = rows.reduce((sum, row) => sum + row.total, 0);
  const outer = Math.min(Math.max(width, 120), 220) / 2 - 4;
  const inner = outer * 0.58;
  const cx = Math.max(width, 120) / 2;
  const cy = 95;
  const gap = rows.length > 1 ? 0.05 : 0;
  const slices = rows.map((row, index) => {
    const before = rows.slice(0, index).reduce((sum, item) => sum + item.total, 0);
    const startAngle = -Math.PI / 2 + (before / total) * Math.PI * 2;
    const sweep = (row.total / total) * Math.PI * 2;
    const start = startAngle + gap / 2;
    const end = startAngle + sweep - gap / 2;
    return { row, start, end: Math.max(end, start + 0.001) };
  });
  const active = hover !== null ? rows[hover] : null;

  return (
    <div className="flex flex-col items-center gap-4 sm:flex-row" style={{ minHeight: height }}>
      <div ref={ref} className="relative h-[190px] w-full max-w-[220px]">
        {width > 0 && (
          <svg width={width} height={190} role="img" aria-label={t("common.total")}>
            {slices.map(({ row, start, end }, index) => (
              <path
                key={row.difficulty}
                d={arcPath(cx, cy, outer, inner, start, end)}
                fill={colors.series[index % colors.series.length]}
                opacity={hover === null || hover === index ? 1 : 0.75}
                onMouseEnter={() => setHover(index)}
                onMouseLeave={() => setHover(null)}
              >
                <title>{`${t(`difficulty.${row.difficulty}`)} — ${formatNumber(row.total, language)} ${t("common.total")}`}</title>
              </path>
            ))}
          </svg>
        )}
        {active && hover !== null && (
          <div
            className="pointer-events-none absolute left-1/2 top-1/2 z-10 -translate-x-1/2 -translate-y-1/2 whitespace-nowrap rounded-[10px] px-2.5 py-2 text-xs shadow-[0_10px_30px_rgba(0,0,0,.2)]"
            style={{ background: colors.tooltipBg, border: `1px solid ${colors.tooltipBorder}`, color: colors.text }}
            dir={language === "fa" ? "rtl" : "ltr"}
          >
            <div className="mb-1 font-semibold">{t(`difficulty.${active.difficulty}`)}</div>
            <div>{`${formatNumber(active.total, language)} ${t("common.total")}`}</div>
          </div>
        )}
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
