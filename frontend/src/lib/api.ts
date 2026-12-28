const configuredApiBase = process.env.NEXT_PUBLIC_API_URL?.trim();
if (!configuredApiBase && process.env.NODE_ENV === "production") {
  throw new Error(
    "NEXT_PUBLIC_API_URL is required for a production build. Set it to the full REST API base URL, including /api.",
  );
}
export const API_BASE = (configuredApiBase || "http://127.0.0.1:8000/api").replace(/\/$/, "");

export const TOKEN_KEY = "codepulse_tokens";
export const UNAUTHORIZED_EVENT = "codepulse:unauthorized";
export const OFFLINE_EVENT = "codepulse:offline-change";
const API_CACHE_KEY = "codepulse_api_cache_v1";
const MAX_CACHE_ENTRIES = 80;

type CachedResponse = { data: unknown; savedAt: string };
type NativeCacheBridge = { getOfflineCache?: () => string };

type Tokens = { access: string; refresh: string };
type TokenPayload = { access?: unknown; refresh?: unknown; user?: unknown };

let refreshInFlight: Promise<string | null> | null = null;

export class ApiError extends Error {
  status: number;
  fields: Record<string, string[]>;

  constructor(message: string, status = 0, fields: Record<string, string[]> = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fields = fields;
  }
}

export function readTokens(): Tokens | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(TOKEN_KEY);
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as Partial<Tokens>;
    if (typeof parsed.access !== "string" || typeof parsed.refresh !== "string") return null;
    return { access: parsed.access, refresh: parsed.refresh };
  } catch {
    return null;
  }
}

export function saveTokens(tokens: Tokens): void {
  if (typeof window !== "undefined") localStorage.setItem(TOKEN_KEY, JSON.stringify(tokens));
}

export function clearTokens(): void {
  if (typeof window !== "undefined") localStorage.removeItem(TOKEN_KEY);
}

function parseCacheMap(raw: string | null): Record<string, CachedResponse> {
  if (!raw) return {};
  try {
    const parsed = JSON.parse(raw) as unknown;
    return parsed && typeof parsed === "object" ? (parsed as Record<string, CachedResponse>) : {};
  } catch {
    return {};
  }
}

function readNativeApiCache(): Record<string, CachedResponse> {
  if (typeof window === "undefined") return {};
  try {
    const host = (window as unknown as { CodePulseHost?: NativeCacheBridge; CodePulseNative?: NativeCacheBridge });
    const getter = host.CodePulseHost?.getOfflineCache || host.CodePulseNative?.getOfflineCache;
    if (!getter) return {};
    return parseCacheMap(getter.call(host.CodePulseHost || host.CodePulseNative));
  } catch {
    return {};
  }
}

function readApiCache(): Record<string, CachedResponse> {
  if (typeof window === "undefined") return {};
  let stored: Record<string, CachedResponse> = {};
  try {
    stored = parseCacheMap(localStorage.getItem(API_CACHE_KEY));
  } catch {
    stored = {};
  }
  const native = readNativeApiCache();
  for (const [key, entry] of Object.entries(native)) {
    if (!entry || typeof entry !== "object") continue;
    const existing = stored[key];
    if (!existing || String(entry.savedAt || "") > String(existing.savedAt || "")) stored[key] = entry;
  }
  return stored;
}

function clearApiCache(): void {
  if (typeof window === "undefined") return;
  try {
    localStorage.removeItem(API_CACHE_KEY);
  } catch {
    // Ignore storage errors.
  }
}

export function getLastSyncAt(): string | null {
  const cache = readApiCache();
  let latest = "";
  for (const entry of Object.values(cache)) {
    if (entry && typeof entry.savedAt === "string" && entry.savedAt > latest) latest = entry.savedAt;
  }
  return latest || null;
}

function notifyOffline(offline: boolean, savedAt?: string): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(
    new CustomEvent(OFFLINE_EVENT, { detail: { offline, lastSyncAt: savedAt ?? getLastSyncAt() } }),
  );
}

function cacheApiResponse(path: string, data: unknown): void {
  if (typeof window === "undefined") return;
  const savedAt = new Date().toISOString();
  try {
    const cache = readApiCache();
    cache[path] = { data, savedAt };
    const entries = Object.entries(cache);
    if (entries.length > MAX_CACHE_ENTRIES) {
      entries.sort((a, b) => (a[1].savedAt || "").localeCompare(b[1].savedAt || ""));
      for (const [key] of entries.slice(0, entries.length - MAX_CACHE_ENTRIES)) delete cache[key];
    }
    localStorage.setItem(API_CACHE_KEY, JSON.stringify(cache));
  } catch {
    // Ignore storage quota errors.
  }
  notifyOffline(false, savedAt);
}

function readCachedApiResponse(path: string): unknown | null {
  const cache = readApiCache();
  if (cache[path]) return cache[path].data;
  const base = path.split("?")[0];
  let best: CachedResponse | null = null;
  for (const [key, entry] of Object.entries(cache)) {
    if (!entry || key.split("?")[0] !== base) continue;
    if (!best || String(entry.savedAt || "") > String(best.savedAt || "")) best = entry;
  }
  return best ? best.data : null;
}

export function getAccessToken(): string | null {
  return readTokens()?.access ?? null;
}

export function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "" || value === false) continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

async function refreshAccessToken(): Promise<string | null> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    const tokens = readTokens();
    if (!tokens?.refresh) return null;
    try {
      const response = await fetch(`${API_BASE}/token/refresh/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh: tokens.refresh }),
        cache: "no-store",
      });
      if (!response.ok) {
        clearTokens();
        return null;
      }
      const payload = (await response.json()) as TokenPayload;
      if (typeof payload.access !== "string") {
        clearTokens();
        return null;
      }
      saveTokens({
        access: payload.access,
        refresh: typeof payload.refresh === "string" ? payload.refresh : tokens.refresh,
      });
      return payload.access;
    } catch {
      // Keep the refresh token when the network is temporarily unavailable.
      throw new ApiError("Cannot reach the CODEPULSE server. Make sure the backend is running and try again.", 0);
    }
  })();
  try {
    return await refreshInFlight;
  } finally {
    refreshInFlight = null;
  }
}

function extractError(payload: unknown, status: number): ApiError {
  if (payload && typeof payload === "object") {
    const body = payload as { detail?: unknown; errors?: unknown };
    const fields: Record<string, string[]> = {};
    if (body.errors && typeof body.errors === "object") {
      for (const [key, value] of Object.entries(body.errors as Record<string, unknown>)) {
        fields[key] = Array.isArray(value) ? value.map(String) : [String(value)];
      }
    }
    if (typeof body.detail === "string") return new ApiError(body.detail, status, fields);
    const first = Object.values(fields)[0]?.[0];
    return new ApiError(first ?? `Request failed with status ${status}.`, status, fields);
  }
  return new ApiError(
    status === 0
      ? "Cannot reach the CODEPULSE server. Make sure the backend is running and try again."
      : `Request failed with status ${status}.`,
    status,
  );
}

async function parseError(response: Response): Promise<ApiError> {
  const payload: unknown = await response.json().catch(() => null);
  return extractError(payload, response.status);
}

async function authorizedFetch(url: string, init: RequestInit = {}, allowRefresh = true): Promise<Response> {
  const makeRequest = (token: string | null) => {
    const headers = new Headers(init.headers);
    const isFormData = typeof FormData !== "undefined" && init.body instanceof FormData;
    if (init.body && !isFormData && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    if (token) headers.set("Authorization", `Bearer ${token}`);
    return fetch(url, { ...init, headers, cache: "no-store" });
  };

  let response: Response;
  try {
    response = await makeRequest(getAccessToken());
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("Cannot reach the CODEPULSE server. Make sure the backend is running and try again.", 0);
  }
  if (response.status === 401 && allowRefresh) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      try {
        response = await makeRequest(refreshed);
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") throw error;
        throw new ApiError("Cannot reach the CODEPULSE server. Make sure the backend is running and try again.", 0);
      }
    } else {
      clearTokens();
      if (typeof window !== "undefined") window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    }
  }
  return response;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const url = `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;
  const method = (init.method || "GET").toUpperCase();
  const canUseCache = method === "GET" && !path.startsWith("/token/");
  let response: Response;
  try {
    response = await authorizedFetch(url, init, !path.startsWith("/token/"));
  } catch (error) {
    if (canUseCache && error instanceof ApiError && error.status === 0) {
      const cached = readCachedApiResponse(path);
      if (cached !== null) {
        notifyOffline(true);
        return cached as T;
      }
    }
    throw error;
  }
  if (!response.ok) throw await parseError(response);
  if (response.status === 204 || response.status === 205) return undefined as T;
  const data = (await response.json()) as T;
  if (canUseCache) cacheApiResponse(path, data);
  else if (method === "GET") notifyOffline(false);
  return data;
}

export async function login(email: string, password: string): Promise<{ access: string; refresh: string; user: unknown }> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/token/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
      cache: "no-store",
    });
  } catch {
    throw new ApiError("Cannot reach the CODEPULSE server. Make sure the backend is running and try again.", 0);
  }
  const data: unknown = await response.json().catch(() => ({}));
  if (!response.ok) throw extractError(data, response.status);
  const payload = data as TokenPayload;
  if (typeof payload.access !== "string" || typeof payload.refresh !== "string") {
    throw new ApiError("The authentication server returned an invalid token response.", 500);
  }
  clearApiCache();
  saveTokens({ access: payload.access, refresh: payload.refresh });
  return { access: payload.access, refresh: payload.refresh, user: payload.user };
}

export async function register(username: string, email: string, password: string): Promise<unknown> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/auth/register/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, email, password }),
      cache: "no-store",
    });
  } catch {
    throw new ApiError("Cannot reach the CODEPULSE server. Make sure the backend is running and try again.", 0);
  }
  if (!response.ok) throw await parseError(response);
  return response.json();
}

export async function logout(): Promise<void> {
  const tokens = readTokens();
  try {
    if (tokens?.refresh) {
      let response = await fetch(`${API_BASE}/auth/logout/`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${tokens.access}` },
        body: JSON.stringify({ refresh: tokens.refresh }),
        cache: "no-store",
      });
      if (response.status === 401) {
        const access = await refreshAccessToken();
        const latest = readTokens();
        if (access && latest?.refresh) {
          response = await fetch(`${API_BASE}/auth/logout/`, {
            method: "POST",
            headers: { "Content-Type": "application/json", Authorization: `Bearer ${access}` },
            body: JSON.stringify({ refresh: latest.refresh }),
            cache: "no-store",
          });
        }
      }
      void response;
    }
  } catch {
    // Local sign-out must work even without the server.
  } finally {
    clearTokens();
    clearApiCache();
  }
}

export async function downloadCalendar(): Promise<Blob> {
  const response = await authorizedFetch(`${API_BASE}/contests/calendar/`);
  if (!response.ok) throw await parseError(response);
  return response.blob();
}

export async function downloadExport(): Promise<Blob> {
  const response = await authorizedFetch(`${API_BASE}/auth/export/`);
  if (!response.ok) throw await parseError(response);
  return response.blob();
}
