// "What's new" release notes, delivered to the inbox News tab once per device.
// Add new entries at the TOP; ids must never change.
import { notify } from "./inbox";

const SEEN = "ff_whatsnew_seen";

export const UPDATES = [
  { id: "2026-12-holiday", date: "2026-12-08", title: "New: holiday markets & cocoa", description: "Holiday Market crawls, a twinkling market stall in Winter, a cocoa companion to tap, crawl postcards and closing-time alerts for markets." },
  { id: "2026-12-popups", date: "2026-12-08", title: "New: pop-up & themed spots", description: "Christmas markets, farmers markets, pop-up bars, themed restaurants and a Themed Night crawl." },
  { id: "2026-12-salons", date: "2026-12-08", title: "New: salons, barbers & spas", description: "Let fate pick your next cut, nails, spa or massage — plus the Glow Up crawl and walk-in mode.", action: { label: "Try it", kind: "nav", value: "/" } },
  { id: "2026-12-gear", date: "2026-12-08", title: "Real gear in the Shop", description: "Live shirts, photos and prices from the Fork·Fate store — and your realm's tee after each reveal.", action: { label: "See the gear", kind: "nav", value: "/shop" } },
  { id: "2026-12-replays", date: "2026-11-28", title: "Replay witnessed heists", description: "Every heist you've seen now has a Replay button in your Collection.", action: { label: "Collection", kind: "nav", value: "/rituals" } },
  { id: "2026-12-mobile", date: "2026-12-08", archived: true, title: "Faster on phones", description: "Lighter images (about 90% smaller), bigger tap targets and notch-safe layouts for quicker loading on mobile data." },
  { id: "2026-12-security", date: "2026-12-04", archived: true, title: "Stronger privacy & security", description: "Tighter protection for admin tools, private IP handling and cleaner public files." },
  { id: "2026-11-watchhow", date: "2026-11-29", archived: true, title: "Watch how it works", description: "A \"Watch how\" button on the Where to first? screen plays a short explainer of solo, group, crawls and passports." },
  { id: "2026-11-inbox", date: "2026-11-28", archived: true, title: "A calmer inbox", description: "Pop-ups are gone — a flashing ! in the top corner holds your Heists, Rewards and News, with a soft realm chime." },
];

/** Queue unseen notes into the inbox. First-ever visit: only the newest one. */
export function announceUpdates() {
  let seen;
  try { seen = JSON.parse(localStorage.getItem(SEEN) || "null"); } catch { seen = null; }
  const fresh = UPDATES.filter((u) => !u.archived && !(seen || []).includes(u.id));
  const toSend = (seen ? fresh.slice(0, 3) : fresh.slice(0, 1)).reverse(); // oldest first → newest on top
  toSend.forEach((u) => notify(u.title, { description: u.description, category: "news", accent: "#E6B23A", actions: u.action ? [u.action] : [] }));
  try { localStorage.setItem(SEEN, JSON.stringify(UPDATES.map((u) => u.id))); } catch { /* storage unavailable */ }
}
