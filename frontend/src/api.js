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

function formatErrorDetail(detail, fallbackStatus) {
  if (!detail) return `Request failed (${fallbackStatus})`;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === "string") return item;
        const field = Array.isArray(item?.loc) ? item.loc[item.loc.length - 1] : "";
        return field ? `${field}: ${item?.msg || "invalid"}` : (item?.msg || "Validation error");
      })
      .join(" · ");
  }
  return String(detail);
}

export async function apiFetch(path, options = {}) {
  const token = getToken();
  const headers = {
    ...(options.body ? { "Content-Type": "application/json" } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  let resp;
  try {
    resp = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
    });
  } catch (networkErr) {
    const target = API_BASE || window.location.origin;
    const err = new Error(`Cannot reach API server at ${target}. Make sure the backend is running.`);
    err.status = 0;
    err.detail = err.message;
    throw err;
  }

  let data = null;
  try {
    data = await resp.json();
  } catch {
    data = null;
  }

  if (!resp.ok) {
    const msg = formatErrorDetail(data?.detail, resp.status);
    const err = new Error(msg);
    err.status = resp.status;
    err.detail = msg;
    throw err;
  }
  return data;
}
