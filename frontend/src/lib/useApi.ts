"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "./api";
import { runAutoSync } from "./autoSync";

export function useApiResource<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(Boolean(path));
  const requestId = useRef(0);

  const reload = useCallback(async (silent = false) => {
    if (!path) {
      setLoading(false);
      return;
    }
    const current = ++requestId.current;
    if (!silent) setLoading(true);
    setError("");
    try {
      // Wait for the automatic platform sync so pages show freshly synced data.
      await runAutoSync();
      const result = await api<T>(path);
      if (current === requestId.current) setData(result);
    } catch (err) {
      if (current !== requestId.current) return;
      setError(err instanceof ApiError ? err.message : err instanceof Error ? err.message : "Request failed.");
    } finally {
      if (current === requestId.current) setLoading(false);
    }
  }, [path]);

  useEffect(() => {
    void reload();
    return () => { requestId.current += 1; };
  }, [reload]);

  return { data, error, loading, reload, setData };
}
