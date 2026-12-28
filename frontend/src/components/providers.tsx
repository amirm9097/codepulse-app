"use client";

import { useEffect, type ReactNode } from "react";
import { AuthProvider } from "@/lib/auth";
import { I18nProvider } from "@/lib/i18n";
import { ModulesProvider } from "@/lib/modules";
import { ThemeProvider } from "@/lib/theme";
import { ToastProvider } from "@/lib/toast";
import { OfflineBar } from "@/components/OfflineBar";

export function Providers({ children }: { children: ReactNode }) {
  useEffect(() => {
    if (process.env.NODE_ENV !== "production") return;
    if (typeof navigator === "undefined" || !("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/sw.js").catch(() => undefined);
  }, []);

  return (
    <ThemeProvider>
      <I18nProvider>
        <OfflineBar />
        <ToastProvider>
          <ModulesProvider>
            <AuthProvider>{children}</AuthProvider>
          </ModulesProvider>
        </ToastProvider>
      </I18nProvider>
    </ThemeProvider>
  );
}
