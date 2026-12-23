"use client";

import { DownloadSection } from "@/components/DownloadSection";
import { useI18n } from "@/lib/i18n";

export default function DownloadPage() {
  const { t } = useI18n();

  return (
    <div className="page-container">
      <div>
        <p className="eyebrow">{t("download.eyebrow")}</p>
        <h1 className="page-title mt-2">{t("download.title")}</h1>
        <p className="text2 mt-1.5 max-w-2xl text-sm">{t("download.subtitle")}</p>
      </div>
      <DownloadSection compact showHeader={false} />
    </div>
  );
}
