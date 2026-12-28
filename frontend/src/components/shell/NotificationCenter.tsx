"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Bell, CheckCheck } from "lucide-react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { formatRelative } from "@/lib/format";
import type { Notification } from "@/lib/types";
import { cn } from "@/lib/utils";

export function NotificationCenter() {
  const { t, language } = useI18n();
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<Notification[]>([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      // Load the list and the unread counter together, not one after the other.
      const [data, counter] = await Promise.all([
        api<{ count: number; results: Notification[] }>("/notifications/?page_size=12"),
        api<{ count: number }>("/notifications/unread_count/"),
      ]);
      setItems(data.results);
      setUnread(counter.count);
    } catch {
      // Keep the bell usable even when notifications fail to load.
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    const refreshIfVisible = () => {
      if (document.visibilityState === "visible") void load();
    };
    const timer = window.setInterval(refreshIfVisible, 15_000);
    document.addEventListener("visibilitychange", refreshIfVisible);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", refreshIfVisible);
    };
  }, [load]);

  useEffect(() => {
    const handler = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    };
    const keyHandler = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", handler);
    document.addEventListener("keydown", keyHandler);
    return () => {
      document.removeEventListener("mousedown", handler);
      document.removeEventListener("keydown", keyHandler);
    };
  }, []);

  async function markAll() {
    await api("/notifications/read_all/", { method: "POST" });
    setItems((current) => current.map((item) => ({ ...item, is_read: true })));
    setUnread(0);
  }

  async function openItem(item: Notification) {
    if (!item.is_read) {
      await api(`/notifications/${item.id}/read/`, { method: "POST" }).catch(() => undefined);
      setItems((current) => current.map((entry) => (entry.id === item.id ? { ...entry, is_read: true } : entry)));
      setUnread((value) => Math.max(0, value - 1));
    }
    setOpen(false);
    if (item.url) window.location.assign(item.url);
  }

  return (
    <div className="relative" ref={ref}>
      <button
        className="icon-btn relative"
        onClick={() => { setOpen((value) => !value); if (!open) void load(); }}
        aria-label={t("notifications.title")}
        aria-expanded={open}
        aria-haspopup="menu"
      >
        <Bell size={16} />
        {unread > 0 && (
          <span className="absolute -end-1 -top-1 grid h-4 min-w-4 place-items-center rounded-full px-1 text-[9px] font-bold text-white" style={{ background: "var(--error)" }}>
            {unread > 9 ? "9+" : unread}
          </span>
        )}
      </button>
      {open && (
        <div className="menu fixed end-3 top-16 w-[min(320px,calc(100vw-24px))] p-0 sm:absolute sm:end-0 sm:top-11 sm:w-[360px]">
          <div className="flex items-center justify-between border-b px-3.5 py-2.5" style={{ borderColor: "var(--line)" }}>
            <p className="text-xs font-semibold">{t("notifications.title")}</p>
            {unread > 0 && (
              <button className="link-green flex items-center gap-1 text-[10px]" onClick={markAll}>
                <CheckCheck size={12} /> {t("notifications.markAll")}
              </button>
            )}
          </div>
          <div className="scroll-thin max-h-[320px] overflow-y-auto p-1">
            {loading && items.length === 0 && <p className="muted p-5 text-center text-xs">{t("common.loading")}</p>}
            {!loading && items.length === 0 && <p className="muted p-6 text-center text-xs">{t("notifications.empty")}</p>}
            {items.map((item) => (
              <button
                key={item.id}
                onClick={() => void openItem(item)}
                className={cn("menu-item flex-col items-start gap-0.5", !item.is_read && "bg-[var(--green-soft)]")}
              >
                <span className="flex w-full items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold" style={{ color: item.is_read ? "var(--text2)" : "var(--text)" }}>{item.title}</span>
                  {!item.is_read && <span className="h-1.5 w-1.5 rounded-full" style={{ background: "var(--accent)" }} />}
                </span>
                {item.message && <span className="muted text-[10px] leading-4">{item.message}</span>}
                <span className="muted text-[9px]">{formatRelative(item.created_at, language)}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
