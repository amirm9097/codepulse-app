"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { LogOut, Menu, Moon, Search, Settings, Sun, UserRound } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { useModules } from "@/lib/modules";
import { useTheme } from "@/lib/theme";
import { initials } from "@/lib/utils";
import { NAV_ITEMS } from "./Sidebar";
import { NotificationCenter } from "./NotificationCenter";
import { LanguageSwitcher } from "./LanguageSwitcher";
import { InstallButton } from "@/components/pwa/InstallButton";

export function Topbar({ onOpenMenu, onOpenPalette }: { onOpenMenu: () => void; onOpenPalette: () => void }) {
  const pathname = usePathname();
  const router = useRouter();
  const { t } = useI18n();
  const { resolved, toggle } = useTheme();
  const { user, logout } = useAuth();
  const { isEnabled, defaultRoute } = useModules();
  const [profileOpen, setProfileOpen] = useState(false);
  const profileRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handler = (event: MouseEvent) => {
      if (profileRef.current && !profileRef.current.contains(event.target as Node)) setProfileOpen(false);
    };
    const keyHandler = (event: KeyboardEvent) => {
      if (event.key === "Escape") setProfileOpen(false);
    };
    document.addEventListener("mousedown", handler);
    document.addEventListener("keydown", keyHandler);
    return () => {
      document.removeEventListener("mousedown", handler);
      document.removeEventListener("keydown", keyHandler);
    };
  }, []);

  const current = NAV_ITEMS.find((item) => pathname === item.href || pathname.startsWith(`${item.href}/`));
  const currentLabel = pathname.startsWith("/profile/trophies") ? t("trophies.title") : current ? t(current.key) : t("app.name");

  async function signOut() {
    setProfileOpen(false);
    await logout();
    router.replace("/login");
  }

  const searchBar = (
    <button
      onClick={onOpenPalette}
      className="flex h-11 w-full items-center justify-between gap-3 rounded-xl border px-4 text-sm text-[var(--muted)] transition-all hover:border-[var(--line-strong)] hover:text-[var(--text)]"
      style={{ borderColor: "var(--line)", background: "var(--card)" }}
      aria-label={t("common.search")}
    >
      <span className="flex items-center gap-2.5">
        <Search size={18} />
        <span>{t("nav.searchHint")}</span>
      </span>
      <kbd className="hidden rounded border px-1.5 py-0.5 text-[10px] text-[var(--muted)] sm:block" style={{ borderColor: "var(--line)" }}>⌘K</kbd>
    </button>
  );

  return (
    <header className="sticky top-0 z-20 border-b backdrop-blur-xl" style={{ borderColor: "var(--line)", background: "color-mix(in srgb, var(--bg) 84%, transparent)" }}>
      <div className="flex items-center gap-3 px-4 py-3 md:px-6">
        <div className="flex flex-1 min-w-0 items-center gap-2.5">
          <button className="icon-btn shrink-0" onClick={onOpenMenu} aria-label={t("nav.openMenu")}>
            <Menu size={17} />
          </button>
          <nav className="hidden min-w-0 items-center gap-2 text-[12.5px] lg:flex" aria-label="Breadcrumb">
            <Link href={defaultRoute} className="hidden text-[var(--muted)] transition-colors hover:text-[var(--text)] xl:block">{t("app.name")}</Link>
            <span className="hidden text-[var(--line-strong)] xl:block">/</span>
            <span className="truncate font-medium">{currentLabel}</span>
          </nav>
        </div>

        <div className="hidden max-w-2xl flex-1 justify-center lg:flex lg:flex-[1.6]">{searchBar}</div>

        <div className="flex flex-1 items-center justify-end gap-1.5 sm:gap-2">
          <InstallButton />
          <LanguageSwitcher compact />
          <button className="icon-btn h-10 w-10" onClick={toggle} aria-label={t("theme.toggle")}>
            {resolved === "dark" ? <Sun size={18} /> : <Moon size={18} />}
          </button>
          {isEnabled("notifications") && <NotificationCenter />}
          {user && (
            <div className="relative" ref={profileRef}>
              <button
                className="flex h-11 items-center gap-2 rounded-xl border ps-1.5 pe-2.5"
                style={{ borderColor: "var(--line)", background: "var(--card)" }}
                onClick={() => setProfileOpen((value) => !value)}
                aria-expanded={profileOpen}
                aria-label={t("nav.profile")}
              >
                {user.profile.avatar_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={user.profile.avatar_url} alt="" className="h-9 w-9 rounded-full object-cover" />
                ) : (
                  <span className="grid h-9 w-9 place-items-center rounded-full text-xs font-semibold" style={{ background: "var(--elev)", color: "var(--text2)" }}>
                    {initials(user.profile.display_name || user.username)}
                  </span>
                )}
              </button>
              {profileOpen && (
                <div className="menu absolute end-0 top-[3rem] w-56">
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
      <div className="px-4 pb-3 md:px-6 lg:hidden">{searchBar}</div>
    </header>
  );
}
