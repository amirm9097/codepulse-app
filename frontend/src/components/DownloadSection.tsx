"use client";

import { Download, Monitor, Smartphone, Terminal } from "lucide-react";
import { useI18n } from "@/lib/i18n";

const WINDOWS_INSTALLER = "/downloads/CODEPULSE-Setup-1.1.0.exe";
const ANDROID_APK = "/downloads/CODEPULSE-android.apk";
const LINUX_DEB = "/downloads/CODEPULSE-linux-x64.deb";

export function DownloadSection({ compact = false, showHeader = true }: { compact?: boolean; showHeader?: boolean }) {
  const { t } = useI18n();

  const header = compact ? (
    <div>
      <p className="eyebrow">{t("download.eyebrow")}</p>
      <h2 className="mt-2 text-xl font-bold tracking-tight">{t("download.title")}</h2>
      <p className="text2 mt-1.5 text-xs leading-6">{t("download.subtitle")}</p>
    </div>
  ) : (
    <div className="max-w-2xl">
      <p className="eyebrow">{t("download.eyebrow")}</p>
      <h2 id="download-title" className="mt-3 text-3xl font-bold tracking-tight md:text-4xl">
        {t("download.title")}
      </h2>
      <p className="text2 mt-3 text-sm leading-6">{t("download.subtitle")}</p>
    </div>
  );

  const content = (
    <>
      {showHeader && header}

      <div className="mt-6 grid gap-4 md:grid-cols-3">
        <article className="card flex h-full flex-col p-5">
          <span className="grid h-10 w-10 place-items-center rounded-xl" style={{ background: "var(--green-soft)", color: "var(--accent)" }}>
            <Monitor size={19} />
          </span>
          <h3 className="mt-4 text-sm font-semibold">{t("download.windows")}</h3>
          <p className="muted mt-1 text-[11px]">{t("download.windowsMeta")}</p>
          <p className="text2 mt-2 flex-1 text-[11px] leading-5">{t("download.windowsNote")}</p>
          <a href={WINDOWS_INSTALLER} download className="btn btn-primary mt-4 w-full">
            <Download size={14} /> {t("download.exe")} <span className="ms-auto text-[10px] font-normal opacity-80">{t("download.windowsSize")}</span>
          </a>
        </article>

        <article className="card flex h-full flex-col p-5">
          <span className="grid h-10 w-10 place-items-center rounded-xl" style={{ background: "var(--green-soft)", color: "var(--accent)" }}>
            <Smartphone size={19} />
          </span>
          <h3 className="mt-4 text-sm font-semibold">{t("download.android")}</h3>
          <p className="muted mt-1 text-[11px]">{t("download.androidMeta")}</p>
          <p className="text2 mt-2 flex-1 text-[11px] leading-5">{t("download.androidNote")}</p>
          <a href={ANDROID_APK} download className="btn btn-primary mt-4 w-full">
            <Download size={14} /> {t("download.apk")} <span className="ms-auto text-[10px] font-normal opacity-80">{t("download.androidSize")}</span>
          </a>
        </article>

        <article className="card flex h-full flex-col p-5">
          <span className="grid h-10 w-10 place-items-center rounded-xl" style={{ background: "var(--green-soft)", color: "var(--accent)" }}>
            <Terminal size={19} />
          </span>
          <h3 className="mt-4 text-sm font-semibold">{t("download.linux")}</h3>
          <p className="muted mt-1 text-[11px]">{t("download.linuxMeta")}</p>
          <p className="text2 mt-2 flex-1 text-[11px] leading-5">{t("download.linuxNote")}</p>
          <a href={LINUX_DEB} download className="btn btn-primary mt-4 w-full">
            <Download size={14} /> {t("download.deb")} <span className="ms-auto text-[10px] font-normal opacity-80">{t("download.linuxSize")}</span>
          </a>
        </article>
      </div>

      <p className="muted mt-4 text-[11px] leading-5">{t("download.hint")}</p>
    </>
  );

  if (compact) {
    return (
      <section className="mt-8" aria-label={t("download.title")} id="download">
        {content}
      </section>
    );
  }

  return (
    <section id="download" className="mx-auto max-w-7xl px-5 pb-16 md:px-8" aria-labelledby="download-title">
      {content}
    </section>
  );
}
