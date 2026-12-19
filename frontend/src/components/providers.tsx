"use client";

import type { ReactNode } from "react";
import { AuthProvider } from "@/lib/auth";
import { I18nProvider } from "@/lib/i18n";
import { ModulesProvider } from "@/lib/modules";
import { ThemeProvider } from "@/lib/theme";
import { ToastProvider } from "@/lib/toast";

export function Providers({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider>
      <I18nProvider>
        <ToastProvider>
          <ModulesProvider>
            <AuthProvider>{children}</AuthProvider>
          </ModulesProvider>
        </ToastProvider>
      </I18nProvider>
    </ThemeProvider>
  );
}
