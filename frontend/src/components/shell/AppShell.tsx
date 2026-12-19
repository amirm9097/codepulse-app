"use client";

import dynamic from "next/dynamic";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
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

const COLLAPSE_KEY = "codepulse_sidebar_collapsed";

export function AppShell({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const { user } = useAuth();
  const { isEnabled } = useModules();
  const { setLanguage } = useI18n();
  const { setTheme } = useTheme();
  const synced = useRef(false);

  useEffect(() => {
    setCollapsed(localStorage.getItem(COLLAPSE_KEY) === "1");
  }, []);

  useEffect(() => {
    if (!user || synced.current) return;
    synced.current = true;
    setLanguage(user.profile.preferred_language);
    // A theme chosen on this device wins over the account default.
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

  function toggleCollapse() {
    setCollapsed((value) => {
      localStorage.setItem(COLLAPSE_KEY, value ? "0" : "1");
      return !value;
    });
  }

  return (
    <div className="app-bg">
      <DesktopSidebar collapsed={collapsed} onToggle={toggleCollapse} />
      <MobileSidebar open={mobileOpen} onClose={() => setMobileOpen(false)} />
      <div className="shell-content min-h-screen" data-collapsed={collapsed ? "true" : "false"}>
        <Topbar onOpenMenu={() => setMobileOpen(true)} onOpenPalette={() => setPaletteOpen(true)} />
        <main>{children}</main>
      </div>
      {paletteOpen && <CommandPalette open onClose={() => setPaletteOpen(false)} />}
    </div>
  );
}
