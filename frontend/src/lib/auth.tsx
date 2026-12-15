"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { ApiError, UNAUTHORIZED_EVENT, api, clearTokens, getAccessToken, login as apiLogin, logout as apiLogout } from "./api";
import type { Profile, User } from "./types";

type AuthContextValue = {
  user: User | null;
  loading: boolean;
  error: string;
  login: (email: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  saveProfile: (profile: Partial<Profile>) => Promise<User>;
  uploadAvatar: (file: File) => Promise<User>;
  deleteAvatar: () => Promise<User>;
  setUser: (user: User | null) => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refreshUser = useCallback(async () => {
    if (!getAccessToken()) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await api<User>("/auth/profile/");
      setUser(me);
      setError("");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearTokens();
        setUser(null);
      } else {
        setError(err instanceof Error ? err.message : "Could not load your profile.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshUser();
    const onUnauthorized = () => setUser(null);
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, [refreshUser]);

  const login = useCallback(async (email: string, password: string) => {
    await apiLogin(email, password);
    const me = await api<User>("/auth/profile/");
    setUser(me);
    setError("");
    return me;
  }, []);

  const logout = useCallback(async () => {
    await apiLogout();
    setUser(null);
  }, []);

  const saveProfile = useCallback(async (profile: Partial<Profile>) => {
    const me = await api<User>("/auth/profile/", {
      method: "PATCH",
      body: JSON.stringify({ profile }),
    });
    setUser(me);
    return me;
  }, []);

  const uploadAvatar = useCallback(async (file: File) => {
    const form = new FormData();
    form.append("avatar", file);
    const me = await api<User>("/auth/profile/", { method: "PATCH", body: form });
    setUser(me);
    return me;
  }, []);

  const deleteAvatar = useCallback(async () => {
    const me = await api<User>("/auth/avatar/", { method: "DELETE" });
    setUser(me);
    return me;
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, loading, error, login, logout, refreshUser, saveProfile, uploadAvatar, deleteAvatar, setUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
