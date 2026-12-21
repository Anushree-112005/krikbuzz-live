const rawApiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim();
const rawWsBase = (import.meta.env.VITE_WS_BASE_URL as string | undefined)?.trim();
const rawDefaultMatch = (import.meta.env.VITE_DEFAULT_MATCH_ID as string | undefined)?.trim();

function deriveWsBase(apiBase: string): string {
  if (apiBase.startsWith("https://")) {
    return apiBase.replace(/^https:\/\//, "wss://");
  }
  if (apiBase.startsWith("http://")) {
    return apiBase.replace(/^http:\/\//, "ws://");
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}`;
}

export const API_BASE_URL = (rawApiBase || "http://127.0.0.1:8000").replace(/\/+$/, "");
export const WS_BASE_URL = (rawWsBase || deriveWsBase(API_BASE_URL)).replace(/\/+$/, "");
export const DEFAULT_MATCH_ID = rawDefaultMatch || "demo";
export const AUTH_TOKEN_STORAGE_KEY = "krikbuzz_auth_token";
