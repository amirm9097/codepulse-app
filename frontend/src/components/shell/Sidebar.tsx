"use client";

import { useEffect } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BarChart3,
  BookOpen,
  CalendarClock,
  Download,
  Flame,
  Goal,
  Layers,
  ListChecks,
  Plug,
  Settings,
  Swords,
  Target,
  Timer,
  Trophy,
  UserCheck,
  Users,
  UsersRound,
  X,
  Zap,
} from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { formatNumber } from "@/lib/format";
import { useAuth } from "@/lib/auth";
import { useModules } from "@/lib/modules";
import { cn, initials } from "@/lib/utils";

export const NAV_ITEMS: { href: string; key: string; icon: typeof Activity; group: string; module?: string }[] = [
  { href: "/dashboard", key: "nav.overview", icon: Activity, group: "workspace", module: "dashboard" },
  { href: "/daily", key: "nav.daily", icon: Target, group: "workspace", module: "daily" },
  { href: "/problems", key: "nav.problems", icon: Layers, group: "workspace", module: "problems" },
  { href: "/contests", key: "nav.contests", icon: CalendarClock, group: "workspace", module: "contests" },
  { href: "/virtual", key: "nav.virtual", icon: Timer, group: "compete", module: "contests" },
  { href: "/battles", key: "nav.battles", icon: Zap, group: "compete", module: "battles" },
  { href: "/tournaments", key: "nav.tournaments", icon: Swords, group: "compete", module: "tournaments" },
  { href: "/leaderboard", key: "nav.leaderboard", icon: Trophy, group: "compete", module: "leaderboard" },
  { href: "/teams", key: "nav.teams", icon: UsersRound, group: "compete", module: "teams" },
  { href: "/friends", key: "nav.friends", icon: UserCheck, group: "insights", module: "friends" },
  { href: "/analytics", key: "nav.analytics", icon: BarChart3, group: "insights", module: "analytics" },
  { href: "/weak-topics", key: "nav.weakTopics", icon: Target, group: "insights", module: "analytics" },
  { href: "/streak", key: "nav.streak", icon: Flame, group: "insights", module: "analytics" },
  { href: "/learning", key: "nav.learning", icon: BookOpen, group: "insights", module: "learning" },
  { href: "/recaps", key: "nav.recaps", icon: CalendarClock, group: "insights", module: "recaps" },
  { href: "/goals", key: "nav.goals", icon: Goal, group: "insights", module: "goals" },
  { href: "/reviews", key: "nav.reviews", icon: ListChecks, group: "insights", module: "reviews" },
  { href: "/groups", key: "nav.groups", icon: Users, group: "insights", module: "groups" },
  { href: "/integrations", key: "nav.integrations", icon: Plug, group: "account", module: "integrations" },
  { href: "/downloads", key: "nav.downloads", icon: Download, group: "account" },
  { href: "/settings", key: "nav.settings", icon: Settings, group: "account" },
];

function NavContent({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  const pathname = usePathname();
  const { t, language } = useI18n();
  const { user } = useAuth();
  const { isEnabled, defaultRoute } = useModules();

  const groups: { id: string; label: string }[] = [
    { id: "workspace", label: "nav.workspace" },
    { id: "compete", label: "nav.compete" },
    { id: "insights", label: "nav.insights" },
    { id: "account", label: "nav.account" },
  ];

  return (
    <div className="flex h-full flex-col">
      <div className={cn("flex h-16 items-center border-b px-4", collapsed && "justify-center px-2")} style={{ borderColor: "var(--line)" }}>
        <Link href={defaultRoute} className="flex items-center gap-2.5" onClick={onNavigate}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/logo.svg" alt="" className="h-9 w-9 shrink-0 rounded-xl" width={36} height={36} />
          {!collapsed && (
            <span className="text-[14px] font-semibold tracking-[-0.01em]">{t("app.name")}</span>
          )}
        </Link>
      </div>

      <nav className="scroll-thin flex-1 overflow-y-auto px-2.5 py-5">
        {groups.map((group) => {
          const items = NAV_ITEMS.filter((item) => item.group === group.id);
          if (items.length === 0) return null;
          return (
            <div key={group.id} className="mb-5">
              {!collapsed && <p className="mb-1.5 px-2 text-[10px] font-medium uppercase tracking-[0.06em] text-[var(--muted)]">{t(group.label)}</p>}
              <div className="space-y-0.5">
                {items.map((item) => {
                  const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
                  const enabled = isEnabled(item.module);
                  if (!enabled) {
                    return (
                      <span
                        key={item.href}
                        className={cn("nav-link is-disabled", collapsed && "justify-center px-0")}
                        aria-disabled="true"
                        data-disabled-module={item.module}
                        title={`${t(item.key)} — ${t("modules.disabledTitle")}`}
                      >
                        <item.icon size={16} strokeWidth={1.8} className="shrink-0" aria-hidden="true" />
                        {!collapsed && <span className="truncate">{t(item.key)}</span>}
                      </span>
                    );
                  }
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={onNavigate}
                      title={collapsed ? t(item.key) : undefined}
                      className={cn("nav-link", active && "active", collapsed && "justify-center px-0")}
                    >
                      <item.icon size={16} strokeWidth={1.8} className="shrink-0" />
                      {!collapsed && <span className="truncate">{t(item.key)}</span>}
                    </Link>
                  );
                })}
              </div>
            </div>
          );
        })}

      </nav>

      {user && (
        <div className="border-t p-2.5" style={{ borderColor: "var(--line)" }}>
          <Link
            href="/settings"
            onClick={onNavigate}
            className={cn("flex items-center gap-2.5 rounded-md p-1.5 transition-colors hover:bg-[var(--green-soft)]", collapsed && "justify-center")}
            title={collapsed ? user.profile.display_name || user.username : undefined}
          >
            {user.profile.avatar_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={user.profile.avatar_url} alt="" className="h-7 w-7 shrink-0 rounded-full object-cover" />
            ) : (
              <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full text-[10px] font-semibold" style={{ background: "var(--elev)", color: "var(--text2)" }}>
                {initials(user.profile.display_name || user.username)}
              </span>
            )}
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <p className="truncate text-[11.5px] font-medium">{user.profile.display_name || user.username}</p>
                <p className="truncate text-[10px] text-[var(--muted)]">{formatNumber(user.stats.profile_solved ?? user.stats.solved, language)} {t("overview.solved").toLowerCase()}</p>
              </div>
            )}
          </Link>
        </div>
      )}
    </div>
  );
}

export function DesktopSidebar() {
  return (
    <aside
      className="sidebar-bg fixed inset-y-0 start-0 z-30 hidden border-e transition-[width] duration-200 lg:block"
      style={{ width: 236 }}
    >
      <NavContent collapsed={false} />
    </aside>
  );
}

export function MobileSidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useI18n();
  useEffect(() => {
    if (!open) return;
    const handler = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", handler);
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", handler);
      document.body.style.overflow = previous;
    };
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[60]" role="dialog" aria-modal="true" aria-label={t("app.name")}>
      <div className="overlay" onClick={onClose} />
      <aside className="mobile-nav absolute inset-y-0 start-0 z-50 w-[270px] shadow-2xl">
        <button className="icon-btn absolute end-3 top-4 z-10" onClick={onClose} aria-label={t("nav.closeMenu")}>
          <X size={16} />
        </button>
        <NavContent collapsed={false} onNavigate={onClose} />
      </aside>
    </div>
  );
}
