"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BarChart3,
  BookOpen,
  CalendarClock,
  ChevronLeft,
  ChevronRight,
  Goal,
  Layers,
  ListChecks,
  Plug,
  Settings,
  Swords,
  Target,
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
import { cn, initials } from "@/lib/utils";

export const NAV_ITEMS = [
  { href: "/dashboard", key: "nav.overview", icon: Activity, group: "workspace" },
  { href: "/daily", key: "nav.daily", icon: Target, group: "workspace" },
  { href: "/problems", key: "nav.problems", icon: Layers, group: "workspace" },
  { href: "/contests", key: "nav.contests", icon: CalendarClock, group: "workspace" },
  { href: "/battles", key: "nav.battles", icon: Zap, group: "compete" },
  { href: "/tournaments", key: "nav.tournaments", icon: Swords, group: "compete" },
  { href: "/leaderboard", key: "nav.leaderboard", icon: Trophy, group: "compete" },
  { href: "/teams", key: "nav.teams", icon: UsersRound, group: "compete" },
  { href: "/friends", key: "nav.friends", icon: UserCheck, group: "insights" },
  { href: "/analytics", key: "nav.analytics", icon: BarChart3, group: "insights" },
  { href: "/learning", key: "nav.learning", icon: BookOpen, group: "insights" },
  { href: "/recaps", key: "nav.recaps", icon: CalendarClock, group: "insights" },
  { href: "/goals", key: "nav.goals", icon: Goal, group: "insights" },
  { href: "/reviews", key: "nav.reviews", icon: ListChecks, group: "insights" },
  { href: "/groups", key: "nav.groups", icon: Users, group: "insights" },
  { href: "/integrations", key: "nav.integrations", icon: Plug, group: "account" },
  { href: "/settings", key: "nav.settings", icon: Settings, group: "account" },
];

function NavContent({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  const pathname = usePathname();
  const { t, language } = useI18n();
  const { user } = useAuth();

  const groups: { id: string; label: string }[] = [
    { id: "workspace", label: "nav.workspace" },
    { id: "compete", label: "nav.compete" },
    { id: "insights", label: "nav.insights" },
    { id: "account", label: "nav.account" },
  ];

  return (
    <div className="flex h-full flex-col">
      <div className={cn("flex h-16 items-center border-b px-4", collapsed && "justify-center px-2")} style={{ borderColor: "var(--line)" }}>
        <Link href="/dashboard" className="flex items-center gap-2.5" onClick={onNavigate}>
          <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg text-white" style={{ background: "var(--green)" }}>
            <Activity size={17} strokeWidth={2.2} />
          </span>
          {!collapsed && (
            <span className="text-[14px] font-semibold tracking-[-0.01em]">{t("app.name")}</span>
          )}
        </Link>
      </div>

      <nav className="scroll-thin flex-1 overflow-y-auto px-2.5 py-5">
        {groups.map((group) => (
          <div key={group.id} className="mb-5">
            {!collapsed && <p className="mb-1.5 px-2 text-[10px] font-medium uppercase tracking-[0.06em] text-[var(--muted)]">{t(group.label)}</p>}
            <div className="space-y-0.5">
              {NAV_ITEMS.filter((item) => item.group === group.id).map((item) => {
                const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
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
        ))}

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

export function DesktopSidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  const { t, dir } = useI18n();
  const Chevron = dir === "rtl" ? ChevronRight : ChevronLeft;
  return (
    <aside
      className="sidebar-bg fixed inset-y-0 start-0 z-30 hidden border-e transition-[width] duration-200 lg:block"
      style={{ width: collapsed ? 68 : 236 }}
    >
      <NavContent collapsed={collapsed} />
      <button
        onClick={onToggle}
        className="icon-btn absolute top-[68px] -end-3 z-10 h-6 w-6 rounded-full border"
        style={{ background: "var(--card)", borderColor: "var(--line-strong)" }}
        aria-label={t(collapsed ? "nav.expand" : "nav.collapse")}
      >
        <Chevron size={13} className={collapsed ? "rtl-flip" : ""} />
      </button>
    </aside>
  );
}

export function MobileSidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useI18n();
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[60] lg:hidden">
      <div className="overlay" onClick={onClose} />
      <aside className="mobile-nav absolute inset-y-0 start-0 w-[270px] shadow-2xl">
        <button className="icon-btn absolute end-3 top-4 z-10" onClick={onClose} aria-label={t("nav.closeMenu")}>
          <X size={16} />
        </button>
        <NavContent collapsed={false} onNavigate={onClose} />
      </aside>
    </div>
  );
}
