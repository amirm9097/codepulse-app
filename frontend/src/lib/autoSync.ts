"use client";

import { api } from "./api";

let inFlight: Promise<void> | null = null;

/**
 * Ask the server to sync connected platform accounts.
 * The server skips accounts that were synced recently, so this is cheap.
 * It runs at most once per page load and never blocks the page on failure.
 */
export function runAutoSync(): Promise<void> {
  if (!inFlight) {
    inFlight = api<{ synced: number }>("/integrations/auto-sync/", { method: "POST" })
      .then(() => undefined)
      .catch(() => undefined);
  }
  return inFlight;
}
