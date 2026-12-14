"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ChevronDown, LogOut, Menu, Moon, Search, Settings, Sun, UserRound } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { useTheme } from "@/lib/theme";
import { initials } from "@/lib/utils";
import { NAV_ITEMS } from "./Sidebar";
import { NotificationCenter } from "./NotificationCenter";
import { LanguageSwitcher } from "./LanguageSwitcher";

export function Topbar({ onOpenMenu, onOpenPalette }: { onOpenMenu: () => void; onOpenPalette: () => void }) {
  const pathname = usePathname();
  const router = useRouter();
  const { t } = useI18n();
  const { resolved, toggle } = useTheme();
  const { user, logout } = useAuth();
  const [profileOpen, setProfileOpen] = useState(false);
  const profileRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handler = (event: MouseEvent) => {
      if (profileRef.current && !profileRef.current.contains(event.target as Node)) setProfileOpen(false);
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  const current = NAV_ITEMS.find((item) => pathname === item.href || pathname.startsWith(`${item.href}/`));

  async function signOut() {
    setProfileOpen(false);
    await logout();
    router.replace("/login");
  }

  return (
    <header className="sticky top-0 z-20 border-b backdrop-blur-xl" style={{ borderColor: "var(--line)", background: "color-mix(in srgb, var(--bg) 84%, transparent)" }}>
      <div className="flex h-16 items-center justify-between gap-3 px-4 md:px-6">
        <div className="flex min-w-0 items-center gap-2.5">
          <button className="icon-btn lg:hidden" onClick={onOpenMenu} aria-label={t("nav.openMenu")}>
            <Menu size={17} />
          </button>
          <nav className="flex min-w-0 items-center gap-2 text-[12.5px]" aria-label="Breadcrumb">
            <Link href="/dashboard" className="hidden text-[var(--muted)] transition-colors hover:text-[var(--text)] sm:block">{t("app.name")}</Link>
            <span className="hidden text-[var(--line-strong)] sm:block">/</span>
            <span className="truncate font-medium">{current ? t(current.key) : t("app.name")}</span>
          </nav>
        </div>

        <div className="flex items-center gap-1.5 sm:gap-2">
          <button
            onClick={onOpenPalette}
            className="hidden h-8.5 items-center gap-2 rounded-lg border px-2.5 text-[11.5px] text-[var(--muted)] transition-colors hover:border-[var(--line-strong)] hover:text-[var(--text)] md:flex"
            style={{ borderColor: "var(--line)", background: "var(--card)" }}
          >
            <Search size={14} />
            <span>{t("nav.searchHint")}</span>
            <kbd className="ms-5 rounded border px-1.5 py-0.5 text-[9px] text-[var(--muted)]" style={{ borderColor: "var(--line)" }}>⌘K</kbd>
          </button>
          <button className="icon-btn md:hidden" onClick={onOpenPalette} aria-label={t("common.search")}>
            <Search size={16} />
          </button>
          <LanguageSwitcher compact />
          <button className="icon-btn" onClick={toggle} aria-label={t("theme.toggle")}>
            {resolved === "dark" ? <Sun size={16} /> : <Moon size={16} />}
          </button>
          <NotificationCenter />
          {user && (
            <div className="relative" ref={profileRef}>
              <button
                className="flex h-9 items-center gap-2 rounded-lg border ps-1 pe-2"
                style={{ borderColor: "var(--line)", background: "var(--card)" }}
                onClick={() => setProfileOpen((value) => !value)}
                aria-expanded={profileOpen}
                aria-label={t("nav.profile")}
              >
                {user.profile.avatar_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={user.profile.avatar_url} alt="" className="h-7 w-7 rounded-full object-cover" />
                ) : (
                  <span className="grid h-7 w-7 place-items-center rounded-full text-[10px] font-semibold" style={{ background: "var(--elev)", color: "var(--text2)" }}>
                    {initials(user.profile.display_name || user.username)}
                  </span>
                )}
                <ChevronDown size={13} className="text-[var(--muted)] hidden sm:block" />
              </button>
              {profileOpen && (
                <div className="menu absolute end-0 top-11 w-56">
                  <div className="border-b px-3 py-2.5" style={{ borderColor: "var(--line)" }}>
                    <p className="truncate text-[12.5px] font-medium">{user.profile.display_name || user.username}</p>
                    <p className="truncate text-[10.5px] text-[var(--muted)]">{user.email}</p>
                  </div>
                  <div className="mt-1">
                    <Link href="/settings" className="menu-item" onClick={() => setProfileOpen(false)}>
                      <UserRound size={14} /> {t("nav.profile")}
                    </Link>
                    <Link href="/settings" className="menu-item" onClick={() => setProfileOpen(false)}>
                      <Settings size={14} /> {t("nav.settings")}
                    </Link>
                    <button className="menu-item w-full" onClick={signOut}>
                      <LogOut size={14} /> {t("nav.signOut")}
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
