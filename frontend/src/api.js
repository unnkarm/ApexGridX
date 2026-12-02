const DEFAULT_DEV_API =
  typeof window !== "undefined" &&
  (window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1")
    ? "http://localhost:8000"
    : "";

export const API_BASE = (
  process.env.REACT_APP_API_BASE !== undefined ? process.env.REACT_APP_API_BASE : DEFAULT_DEV_API
).replace(/\/+$/, "");

export function getWsBase() {
  if (process.env.REACT_APP_WS_BASE) {
    return process.env.REACT_APP_WS_BASE.replace(/\/+$/, "");
  }
  const base = API_BASE || (typeof window !== "undefined" ? window.location.origin : "");
  if (base.startsWith("https://")) return "wss://" + base.slice("https://".length);
  if (base.startsWith("http://")) return "ws://" + base.slice("http://".length);
  return base;
}

const TOKEN_KEY = "apexgrid_token";

export function getToken() {
  try {
    return window.localStorage.getItem(TOKEN_KEY) || "";
  } catch {
    return "";
  }
}

export function setToken(token) {
  try {
    if (token) window.localStorage.setItem(TOKEN_KEY, token);
    else window.localStorage.removeItem(TOKEN_KEY);
  } catch {
    // ignore storage failures
  }
}

export async function apiFetch(path, options = {}) {
  const token = getToken();
  const headers = {
    ...(options.body ? { "Content-Type": "application/json" } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  const resp = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  let data = null;
  try {
    data = await resp.json();
  } catch {
    data = null;
  }

  if (!resp.ok) {
    const err = new Error(data?.detail || `Request failed (${resp.status})`);
    err.status = resp.status;
    err.detail = data?.detail || err.message;
    throw err;
  }
  return data;
}
