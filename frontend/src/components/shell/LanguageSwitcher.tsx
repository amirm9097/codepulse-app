"use client";

import { useEffect, useRef, useState } from "react";
import { Languages } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { useAuth } from "@/lib/auth";

export function LanguageSwitcher({ compact = false }: { compact?: boolean }) {
  const { language, setLanguage, t } = useI18n();
  const { user, saveProfile } = useAuth();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handler = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  const choose = (next: "en" | "fa") => {
    setLanguage(next);
    setOpen(false);
    if (user) void saveProfile({ preferred_language: next }).catch(() => undefined);
  };

  return (
    <div className="relative" ref={ref}>
      <button
        className={compact ? "lang-btn" : "lang-btn icon-only"}
        onClick={() => setOpen((value) => !value)}
        aria-label={t("common.language")}
        aria-expanded={open}
      >
        <Languages size={compact ? 18 : 19} />
        {compact && <span className="text-xs font-semibold">{language === "fa" ? "فا" : "EN"}</span>}
      </button>
      {open && (
        <div className="menu absolute end-0 top-11 w-36">
          <button className="menu-item w-full" onClick={() => choose("en")} data-active={language === "en"}>
            <span className="text-[11px] font-bold">EN</span> {t("settings.english")}
          </button>
          <button className="menu-item w-full" onClick={() => choose("fa")} data-active={language === "fa"}>
            <span className="text-[11px] font-bold">فا</span> {t("settings.persian")}
          </button>
        </div>
      )}
    </div>
  );
}
