"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Activity } from "lucide-react";
import { AppShell } from "@/components/shell/AppShell";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

export default function ProtectedLayout({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const { t } = useI18n();

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  if (loading) {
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

  return <AppShell>{children}</AppShell>;
}
