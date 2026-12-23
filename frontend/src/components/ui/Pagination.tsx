"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { formatNumber } from "@/lib/format";

export function Pagination({
  page,
  pageSize,
  count,
  onChange,
}: {
  page: number;
  pageSize: number;
  count: number;
  onChange: (page: number) => void;
}) {
  const { t, language } = useI18n();
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (count === 0) return null;
  const isRtl = language === "fa";
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 px-1 py-3 text-xs">
      <p className="muted">
        {t("common.page")} {formatNumber(page, language)} {t("common.of")} {formatNumber(pages, language)} · {formatNumber(count, language)} {t("common.results")}
      </p>
      <div className="flex items-center gap-1.5">
        <button
          className="btn btn-outline btn-sm"
          onClick={() => onChange(page - 1)}
          disabled={page <= 1}
          aria-label={t("common.previous")}
        >
          {isRtl ? <ChevronRight size={14} /> : <ChevronLeft size={14} />}
          {t("common.previous")}
        </button>
        <button
          className="btn btn-outline btn-sm"
          onClick={() => onChange(page + 1)}
          disabled={page >= pages}
          aria-label={t("common.next")}
        >
          {t("common.next")}
          {isRtl ? <ChevronLeft size={14} /> : <ChevronRight size={14} />}
        </button>
      </div>
    </div>
  );
}
