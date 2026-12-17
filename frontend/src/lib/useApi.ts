"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "./api";
import { runAutoSync } from "./autoSync";

export function useApiResource<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(Boolean(path));
  const requestId = useRef(0);
  const controllerRef = useRef<AbortController | null>(null);

  const reload = useCallback(async (silent = false) => {
    if (!path) {
      setLoading(false);
      return;
    }
    // Cancel an older request for this resource before starting a new one.
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    const current = ++requestId.current;
    if (!silent) setLoading(true);
    setError("");
    // Start the background sync, but never make the page wait for it.
    // The sync sends one request per page load and failures are ignored.
    void runAutoSync();
    try {
      const result = await api<T>(path, { signal: controller.signal });
      if (current === requestId.current) setData(result);
    } catch (err) {
      if (controller.signal.aborted || current !== requestId.current) return;
      setError(err instanceof ApiError ? err.message : err instanceof Error ? err.message : "Request failed.");
    } finally {
      if (current === requestId.current && !controller.signal.aborted) setLoading(false);
    }
  }, [path]);

  useEffect(() => {
    void reload();
    return () => {
      requestId.current += 1;
      controllerRef.current?.abort();
    };
  }, [reload]);

  return { data, error, loading, reload, setData };
}
