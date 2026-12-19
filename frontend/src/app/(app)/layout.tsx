"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Activity } from "lucide-react";
import { AppShell } from "@/components/shell/AppShell";
import { ModuleDisabled } from "@/components/shell/ModuleDisabled";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { moduleForPath, useModules } from "@/lib/modules";

export default function ProtectedLayout({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const { t } = useI18n();
  const { loading: modulesLoading, isEnabled, defaultRoute } = useModules();
  const moduleKey = moduleForPath(pathname ?? "");
  const blocked = Boolean(moduleKey && !isEnabled(moduleKey));

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  useEffect(() => {
    if (!loading && !modulesLoading && user && blocked && pathname === "/dashboard" && defaultRoute !== "/dashboard") {
      router.replace(defaultRoute);
    }
  }, [loading, modulesLoading, user, blocked, pathname, defaultRoute, router]);

  if (loading || modulesLoading) {
    return (
      <div className="app-bg grid min-h-screen place-items-center">
        <div className="flex flex-col items-center gap-3">
          <span className="grid h-11 w-11 place-items-center rounded-2xl text-white" style={{ background: "linear-gradient(140deg, var(--accent), var(--green))" }}>
            <Activity size={21} />
          </span>
          <p className="muted text-xs">{t("common.loading")}</p>
        </div>
      </div>
    );
  }

  if (!user) return <div className="app-bg min-h-screen" />;

  return (
    <AppShell>
      {blocked && moduleKey ? <ModuleDisabled moduleKey={moduleKey} /> : children}
    </AppShell>
  );
}
