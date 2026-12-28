"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { CornerDownLeft, Goal, Layers, Search, Swords } from "lucide-react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useModules } from "@/lib/modules";
import { NAV_ITEMS } from "./Sidebar";
import type { SearchResults } from "@/lib/types";

export function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useI18n();
  const { isEnabled } = useModules();
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResults | null>(null);
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setQuery("");
      setResults(null);
      setActiveIndex(0);
      window.setTimeout(() => inputRef.current?.focus(), 30);
    }
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const handler = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", handler);
    return () => document.removeEventListener("keydown", handler);
  }, [open, onClose]);

  useEffect(() => {
    if (!open) return;
    const trimmed = query.trim();
    if (trimmed.length < 2) { setResults(null); return; }
    let active = true;
    const timer = window.setTimeout(async () => {
      try {
        const data = await api<SearchResults>(`/search/?q=${encodeURIComponent(trimmed)}`);
        if (active) setResults(data);
      } catch {
        if (active) setResults(null);
      }
    }, 260);
    return () => { active = false; window.clearTimeout(timer); };
  }, [query, open]);

  const flatItems = useMemo(() => {
    const pages = NAV_ITEMS
      .filter((item) => isEnabled(item.module) && t(item.key).toLowerCase().includes(query.toLowerCase()))
      .map((item) => ({ type: "page" as const, label: t(item.key), href: item.href }));
    const problems = (results?.problems ?? []).map((item) => ({ type: "problem" as const, label: item.title, href: `/problems?open=${item.id}` }));
    const goals = (results?.goals ?? []).map((item) => ({ type: "goal" as const, label: item.title, href: "/goals" }));
    const contests = (results?.contests ?? []).map((item) => ({ type: "contest" as const, label: item.title, href: "/contests" }));
    return [...pages, ...problems, ...goals, ...contests];
  }, [query, results, t, isEnabled]);

  useEffect(() => {
    setActiveIndex((index) => Math.min(index, Math.max(0, flatItems.length - 1)));
  }, [flatItems.length]);

  const go = useCallback((href: string) => {
    onClose();
    router.push(href);
  }, [onClose, router]);

  function onKeyDown(event: React.KeyboardEvent) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActiveIndex((index) => Math.min(flatItems.length - 1, index + 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex((index) => Math.max(0, index - 1));
    } else if (event.key === "Enter" && flatItems[activeIndex]) {
      event.preventDefault();
      go(flatItems[activeIndex].href);
    }
  }

  if (!open) return null;

  const iconFor = (type: string) => type === "goal" ? Goal : type === "problem" ? Layers : type === "contest" ? Swords : Search;

  return (
    <div className="fixed inset-0 z-[75] flex items-start justify-center p-4 pt-[12vh]" role="dialog" aria-modal="true" aria-label={t("common.search")}>
      <div className="overlay" onClick={onClose} />
      <div className="modal relative w-full max-w-xl overflow-hidden p-0">
        <div className="flex items-center gap-2.5 border-b px-4" style={{ borderColor: "var(--line)" }}>
          <Search size={16} className="muted" />
          <input
            ref={inputRef}
            value={query}
            onChange={(event) => { setQuery(event.target.value); setActiveIndex(0); }}
            onKeyDown={onKeyDown}
            placeholder={t("palette.placeholder")}
            className="h-12 flex-1 bg-transparent text-sm outline-none"
          />
          <kbd className="chip px-1.5 py-0.5 text-[9px]">ESC</kbd>
        </div>
        <div className="scroll-thin max-h-[50vh] overflow-y-auto p-2">
          {query.trim().length < 2 && (
            <p className="muted px-3 py-6 text-center text-xs">{t("palette.hint")}</p>
          )}
          {query.trim().length >= 2 && flatItems.length === 0 && (
            <p className="muted px-3 py-6 text-center text-xs">{t("palette.noResults")}</p>
          )}
          {flatItems.map((item, index) => {
            const Icon = iconFor(item.type);
            return (
              <button
                key={`${item.type}-${item.href}-${index}`}
                className={`menu-item w-full ${index === activeIndex ? "bg-[var(--green-soft)] text-[var(--text)]" : ""}`}
                onMouseEnter={() => setActiveIndex(index)}
                onClick={() => go(item.href)}
              >
                <Icon size={14} className="muted" />
                <span className="flex-1 truncate">{item.label}</span>
                <span className="muted text-[9px] uppercase">{item.type}</span>
                {index === activeIndex && <CornerDownLeft size={11} className="muted" />}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
