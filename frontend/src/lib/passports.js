// Passports the user has opened on this device. Server-side codes are the source
// of truth; this is only so they can find their quests again (no accounts yet).
import axios from "axios";

const KEY = "ff_passports";
// Secret owner keys (one per passport this device dealt or claimed). The code is
// shareable; only the key lets you stamp, edit, post or see private selfies.
const KEYS = "ff_passport_keys";
const MAX = 12;

export function readPassports() {
  try {
    const list = JSON.parse(localStorage.getItem(KEY) || "[]");
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

export function rememberPassport(p) {
  if (!p?.code) return;
  try {
    const list = readPassports().filter((x) => x.code !== p.code);
    list.unshift({ ...p, opened_at: Date.now() });
    localStorage.setItem(KEY, JSON.stringify(list.slice(0, MAX)));
  } catch { /* storage unavailable */ }
}

export function forgetPassport(code) {
  try {
    localStorage.setItem(KEY, JSON.stringify(readPassports().filter((x) => x.code !== code)));
  } catch { /* storage unavailable */ }
}

const readKeys = () => { try { return JSON.parse(localStorage.getItem(KEYS) || "{}"); } catch { return {}; } };
export const passportKey = (code) => readKeys()[(code || "").toUpperCase()] || "";
function savePassportKey(code, key) {
  if (!code || !key) return;
  try { localStorage.setItem(KEYS, JSON.stringify({ ...readKeys(), [code.toUpperCase()]: key })); } catch { /* storage unavailable */ }
}
/** Read-only photo key for <img> URLs (can't send headers); never the owner key. */
export const keyParam = (viewKey) => (viewKey ? `&k=${encodeURIComponent(viewKey)}` : "");

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const codeOf = (url = "") => (url.match(/\/api\/passports\/([A-Za-z0-9]{4,8})(?=[/?]|$)/) || [])[1];

const claiming = {};

// Attach the owner key to every passport request, and keep keys handed out on create/claim.
axios.interceptors.request.use((config) => {
  const code = codeOf(config.url);
  const k = code && passportKey(code);
  if (k) config.headers = { ...(config.headers || {}), "X-Passport-Key": k };
  return config;
});
axios.interceptors.response.use(async (res) => {
  const d = res.data;
  if (d?.owner_key && d?.code) savePassportKey(d.code, d.owner_key);
  // Passports dealt on this device before owner keys existed: claim once, then refetch.
  const code = codeOf(res.config?.url);
  if (code && res.config.method === "get" && d?.claimable && !passportKey(code) && readPassports().some((p) => p.code === d.code)) {
    // One claim per code even if several loads race (StrictMode double effects).
    if (!claiming[d.code]) claiming[d.code] = axios.post(`${API}/passports/${d.code}/claim`).then((r) => r.data).catch(() => null);
    const c = await claiming[d.code];
    if (c?.owner_key || passportKey(code)) return axios.get(res.config.url);
  }
  return res;
});
