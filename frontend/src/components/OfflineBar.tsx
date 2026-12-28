"use client";

import { useEffect, useState } from "react";
import { WifiOff } from "lucide-react";
import { OFFLINE_EVENT, getLastSyncAt } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

function formatSync(stamp: string | null, language: string): string {
  if (!stamp) return "";
  const date = new Date(stamp);
  if (Number.isNaN(date.getTime())) return "";
  try {
    return date.toLocaleString(language === "fa" ? "fa-IR" : "en-US");
  } catch {
    return date.toLocaleString();
  }
}

export function OfflineBar() {
  const { t, language } = useI18n();
  const [offline, setOffline] = useState(false);
  const [lastSync, setLastSync] = useState<string | null>(null);

  useEffect(() => {
    const updateFromNetwork = () => {
      setOffline(typeof navigator !== "undefined" && !navigator.onLine);
      setLastSync(getLastSyncAt());
    };
    const onStatus = (event: Event) => {
      const detail = (event as CustomEvent<{ offline?: boolean; lastSyncAt?: string | null }>).detail;
      if (!detail) return;
      if (typeof detail.offline === "boolean") {
        setOffline(detail.offline || (typeof navigator !== "undefined" && !navigator.onLine));
      }
      if (detail.lastSyncAt !== undefined) setLastSync(detail.lastSyncAt ?? getLastSyncAt());
    };
    updateFromNetwork();
    window.addEventListener("online", updateFromNetwork);
    window.addEventListener("offline", updateFromNetwork);
    window.addEventListener(OFFLINE_EVENT, onStatus);
    return () => {
      window.removeEventListener("online", updateFromNetwork);
      window.removeEventListener("offline", updateFromNetwork);
      window.removeEventListener(OFFLINE_EVENT, onStatus);
    };
  }, []);

  useEffect(() => {
    document.body.classList.toggle("offline-mode", offline);
    return () => document.body.classList.remove("offline-mode");
  }, [offline]);

  if (!offline) return null;
  const syncText = formatSync(lastSync, language);

  return (
    <div
      className="offline-top-bar fixed inset-x-0 top-0 z-[100] flex h-8 items-center justify-center gap-2 border-b px-3 text-[11px] font-semibold"
      role="status"
      aria-live="polite"
      style={{
        background: "color-mix(in srgb, var(--warning) 14%, var(--bg))",
        borderColor: "var(--line)",
        color: "var(--warning)",
      }}
    >
      <WifiOff size={13} />
      <span>{t("offline.bar")}</span>
      {syncText && <span className="truncate opacity-80">· {t("offline.lastSync", { time: syncText })}</span>}
    </div>
  );
}
