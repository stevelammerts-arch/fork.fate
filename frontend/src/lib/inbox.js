// Event inbox: in-app news (heists, trophies, rewards, install tips) lands here
// instead of popping over the screen. The flashing "!" bell opens it.
// Actions are plain data so messages survive reloads (offline-first).
const KEY = "ff_inbox";
const MAX = 40;

export function readInbox() {
  try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch { return []; }
}

function save(list) {
  try { localStorage.setItem(KEY, JSON.stringify(list.slice(0, MAX))); } catch { /* storage unavailable */ }
  window.dispatchEvent(new Event("ff:inbox"));
}

/** actions: [{ label, kind: "nav"|"replay"|"event"|"scroll", value }] */
export function notify(title, { description = "", accent = "", actions = [] } = {}) {
  const item = { id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`, title, description, accent, actions, at: Date.now(), read: false };
  save([item, ...readInbox()]);
  return item.id;
}

export const markAllRead = () => save(readInbox().map((m) => ({ ...m, read: true })));
export const clearInbox = () => save([]);
export const removeMessage = (id) => save(readInbox().filter((m) => m.id !== id));
