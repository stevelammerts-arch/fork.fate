// Event inbox: in-app news (heists, trophies, rewards, install tips) lands here
// instead of popping over the screen. The flashing "!" bell opens it.
// Actions are plain data so messages survive reloads (offline-first).
import { replayHeist } from "../components/scenes/heistLib";
import { HEISTS, RITUALS } from "./rituals";
import { setTheme } from "../hooks/useTheme";

// A heist only plays in its home realm: switch there first if needed.
const realmTheme = (key) => {
  const realm = HEISTS.find((h) => h.key === key)?.realm;
  return RITUALS.find((r) => r.realm === realm && r.theme)?.theme;
};

const KEY = "ff_inbox";
const MAX = 40;

export const INBOX_TABS = ["all", "heist", "reward", "news"];

export function readInbox() {
  try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch { return []; }
}

function save(list) {
  try { localStorage.setItem(KEY, JSON.stringify(list.slice(0, MAX))); } catch { /* storage unavailable */ }
  window.dispatchEvent(new Event("ff:inbox"));
}

// Soft realm-themed chime so a new "!" gets noticed mid-read.
const CHIME = { light: ["/barista-bell.mp3", 0.3], fantasy: ["/coin-clink.mp3", 0.35], steam: ["/coin-clink.mp3", 0.35], tiki: ["/coin-clink.mp3", 0.35], summer: ["/coin-clink.mp3", 0.35] };
let lastChime = 0;
function chime() {
  try {
    if (localStorage.getItem("ff_muted") === "1" || Date.now() - lastChime < 1500) return;
    lastChime = Date.now();
    const [src, vol] = CHIME[localStorage.getItem("ff_theme")] || ["/pixie-chime.mp3", 0.3];
    const a = new Audio(src);
    a.volume = vol;
    a.play().catch(() => {});
  } catch { /* audio unavailable */ }
}

/** category: "heist" | "reward" | "news"; actions: [{ label, kind: "nav"|"replay"|"event"|"scroll", value }] */
export function notify(title, { description = "", accent = "", actions = [], category = "news" } = {}) {
  const item = { id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`, title, description, accent, actions, category, at: Date.now(), read: false };
  save([item, ...readInbox()]);
  chime();
  return item.id;
}

export const markAllRead = () => save(readInbox().map((m) => ({ ...m, read: true })));
export const clearInbox = () => save([]);
export const removeMessage = (id) => save(readInbox().filter((m) => m.id !== id));

/** Runs an inbox/collection action; scene actions hop home first when needed. */
export function runInboxAction(a, navigate, onHome, onFail) {
  const theme = a.kind === "replay" ? realmTheme(a.value) : null;
  const switching = theme && theme !== (localStorage.getItem("ff_theme") || "dark");
  if (switching) setTheme(theme);
  const later = (fn) => {
    if (onHome) { setTimeout(fn, switching ? 1600 : 250); return; }
    window.__ffSkipGuidedOnce = true;
    window.__ffRealmChosenThisLoad = true; // straight to the scenery, no realm picker
    navigate("/");
    setTimeout(() => { fn(); window.__ffSkipGuidedOnce = false; }, switching ? 2200 : 1400);
  };
  if (a.kind === "nav") navigate(a.value);
  else if (a.kind === "replay") later(() => { if (!replayHeist(a.value) && onFail) onFail(); });
  else if (a.kind === "event") later(() => window.dispatchEvent(new Event(a.value)));
  else if (a.kind === "scroll") later(() => {
    const el = document.querySelector(a.value);
    if (!el) return;
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    el.classList.add("ff-nudge-glow");
    setTimeout(() => el.classList.remove("ff-nudge-glow"), 3400);
  });
}
