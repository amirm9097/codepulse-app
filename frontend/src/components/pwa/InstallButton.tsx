"use client";

import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { hasNativeBridge } from "@/lib/native";

type InstallPromptEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: string }>;
};

type InstallPromptWindow = Window & { __codepulseInstallPrompt?: InstallPromptEvent | null };

export function InstallButton() {
  const { t } = useI18n();
  const [deferred, setDeferred] = useState<InstallPromptEvent | null>(null);
  const [installed, setInstalled] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const host = window as InstallPromptWindow;
    if (window.matchMedia("(display-mode: standalone)").matches) setInstalled(true);
    // The inline script in layout.tsx can catch the event before this component mounts.
    const takeStoredPrompt = () => {
      const stored = host.__codepulseInstallPrompt;
      if (stored) {
        host.__codepulseInstallPrompt = null;
        setDeferred(stored);
      }
    };
    const onPrompt = (event: Event) => {
      event.preventDefault();
      host.__codepulseInstallPrompt = null;
      setDeferred(event as InstallPromptEvent);
    };
    const onReady = () => takeStoredPrompt();
    const onInstalled = () => {
      host.__codepulseInstallPrompt = null;
      setInstalled(true);
      setDeferred(null);
    };
    takeStoredPrompt();
    window.addEventListener("beforeinstallprompt", onPrompt);
    window.addEventListener("codepulse:install-ready", onReady);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", onPrompt);
      window.removeEventListener("codepulse:install-ready", onReady);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, []);

  // Installed Windows, Linux, and Android apps already are the app; no install prompt is needed there.
  if (!deferred || installed || hasNativeBridge()) return null;

  async function install() {
    if (!deferred) return;
    const event = deferred;
    setDeferred(null);
    await event.prompt();
    await event.userChoice.catch(() => undefined);
  }

  return (
    <button
      type="button"
      className="icon-btn h-10 w-10"
      onClick={() => void install()}
      aria-label={t("pwa.install")}
      title={t("pwa.install")}
    >
      <Download size={17} />
    </button>
  );
}
