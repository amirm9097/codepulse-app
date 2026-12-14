"use client";

import { api } from "./api";

let inFlight: Promise<void> | null = null;

// A page must never wait on the network for a sync. The sync can take many
// seconds when Codeforces is slow, so cap the wait and let it finish unseen.
const MAX_WAIT_MS = 2500;

/**
 * Ask the server to sync connected platform accounts.
 * The server skips accounts that were synced recently, so this is cheap.
 * It runs at most once per page load and never blocks the page on failure.
 */
export function runAutoSync(): Promise<void> {
  if (!inFlight) {
    const request = api<{ synced: number }>("/integrations/auto-sync/", { method: "POST" })
      .then(() => undefined)
      .catch(() => undefined);
    const wait = new Promise<void>((resolve) => setTimeout(resolve, MAX_WAIT_MS));
    inFlight = Promise.race([request, wait]);
  }
  return inFlight;
}
