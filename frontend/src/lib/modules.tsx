"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api } from "./api";

export type SiteModule = {
  key: string;
  name: string;
  description: string;
  enabled: boolean;
  disabled_message: string;
};

type ModulesContextValue = {
  modules: SiteModule[];
  loading: boolean;
  isEnabled: (key?: string | null) => boolean;
  getModule: (key?: string | null) => SiteModule | undefined;
  defaultRoute: string;
  refresh: () => Promise<void>;
};

const MODULE_ROUTES: { prefix: string; key: string }[] = [
  { prefix: "/profile/trophies", key: "tournaments" },
  { prefix: "/dashboard", key: "dashboard" },
  { prefix: "/daily", key: "daily" },
  { prefix: "/problems", key: "problems" },
  { prefix: "/contests", key: "contests" },
  { prefix: "/virtual", key: "contests" },
  { prefix: "/battles", key: "battles" },
  { prefix: "/tournaments", key: "tournaments" },
  { prefix: "/leaderboard", key: "leaderboard" },
  { prefix: "/teams", key: "teams" },
  { prefix: "/friends", key: "friends" },
  { prefix: "/analytics", key: "analytics" },
  { prefix: "/weak-topics", key: "analytics" },
  { prefix: "/streak", key: "analytics" },
  { prefix: "/learning", key: "learning" },
  { prefix: "/recaps", key: "recaps" },
  { prefix: "/goals", key: "goals" },
  { prefix: "/reviews", key: "reviews" },
  { prefix: "/groups", key: "groups" },
  { prefix: "/integrations", key: "integrations" },
];

const DEFAULT_ROUTES = [
  "/dashboard",
  "/daily",
  "/problems",
  "/contests",
  "/virtual",
  "/battles",
  "/tournaments",
  "/leaderboard",
  "/teams",
  "/friends",
  "/analytics",
  "/weak-topics",
  "/streak",
  "/learning",
  "/recaps",
  "/goals",
  "/reviews",
  "/groups",
  "/integrations",
  "/downloads",
  "/settings",
];

const SORTED_ROUTE_MODULES = [...MODULE_ROUTES].sort((a, b) => b.prefix.length - a.prefix.length);

export function moduleForPath(pathname: string): string | null {
  for (const entry of SORTED_ROUTE_MODULES) {
    if (pathname === entry.prefix || pathname.startsWith(`${entry.prefix}/`)) return entry.key;
  }
  return null;
}

const FALLBACK: ModulesContextValue = {
  modules: [],
  loading: false,
  isEnabled: () => true,
  getModule: () => undefined,
  defaultRoute: "/dashboard",
  refresh: async () => undefined,
};

const ModulesContext = createContext<ModulesContextValue | null>(null);

export function ModulesProvider({ children }: { children: ReactNode }) {
  const [modules, setModules] = useState<SiteModule[]>([]);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const data = await api<{ modules: SiteModule[] }>("/modules/");
      setModules(Array.isArray(data.modules) ? data.modules : []);
    } catch {
      // If the status endpoint is unavailable, keep every section available.
      setModules([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const isEnabled = useCallback(
    (key?: string | null) => {
      if (!key) return true;
      const found = modules.find((item) => item.key === key);
      return found ? found.enabled : true;
    },
    [modules],
  );

  const getModule = useCallback(
    (key?: string | null) => (key ? modules.find((item) => item.key === key) : undefined),
    [modules],
  );

  const defaultRoute = useMemo(() => {
    if (loading) return "/dashboard";
    return DEFAULT_ROUTES.find((route) => isEnabled(moduleForPath(route))) ?? "/settings";
  }, [loading, isEnabled]);

  const value = useMemo(
    () => ({ modules, loading, isEnabled, getModule, defaultRoute, refresh }),
    [modules, loading, isEnabled, getModule, defaultRoute, refresh],
  );

  return <ModulesContext.Provider value={value}>{children}</ModulesContext.Provider>;
}

export function useModules(): ModulesContextValue {
  return useContext(ModulesContext) ?? FALLBACK;
}
