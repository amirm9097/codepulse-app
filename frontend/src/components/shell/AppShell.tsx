"use client";

import dynamic from "next/dynamic";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useAuth } from "@/lib/auth";
import { LANGUAGE_STORAGE_KEY, useI18n } from "@/lib/i18n";
import { useModules } from "@/lib/modules";
import { THEME_STORAGE_KEY, useTheme } from "@/lib/theme";
import { runAutoSync } from "@/lib/autoSync";
import { DesktopSidebar, MobileSidebar } from "./Sidebar";
import { Topbar } from "./Topbar";
// The command palette is only needed when the user opens it with Ctrl/Cmd+K.
const CommandPalette = dynamic(
  () => import("./CommandPalette").then((module) => module.CommandPalette),
  { ssr: false },
);

export function AppShell({ children }: { children: ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const { user } = useAuth();
  const { isEnabled } = useModules();
  const { setLanguage } = useI18n();
  const { setTheme } = useTheme();
  const synced = useRef(false);

  useEffect(() => {
    if (!user || synced.current) return;
    synced.current = true;
    // A language or theme chosen on this device wins over the account default.
    if (!localStorage.getItem(LANGUAGE_STORAGE_KEY)) setLanguage(user.profile.preferred_language);
    if (!localStorage.getItem(THEME_STORAGE_KEY)) setTheme(user.profile.theme);
    if (isEnabled("integrations")) void runAutoSync();
  }, [user, isEnabled, setLanguage, setTheme]);

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((value) => !value);
      }
    };
    document.addEventListener("keydown", handler);
    return () => document.removeEventListener("keydown", handler);
  }, []);

  return (
    <div className="app-bg">
      <DesktopSidebar />
      <MobileSidebar open={mobileOpen} onClose={() => setMobileOpen(false)} />
      <div className="shell-content min-h-screen" data-collapsed="false">
        <Topbar onOpenMenu={() => setMobileOpen(true)} onOpenPalette={() => setPaletteOpen(true)} />
        <main>{children}</main>
      </div>
      {paletteOpen && <CommandPalette open onClose={() => setPaletteOpen(false)} />}
    </div>
  );
}
