import axios from "axios";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const dist2 = (a, b) => (a.lat - b.lat) ** 2 + ((a.lng - b.lng) * Math.cos((a.lat * Math.PI) / 180)) ** 2;

/** Multi-leg crawl (e.g. Glow Up): one search per leg, one random stop from each,
 *  kept in leg order. Legs with no results are skipped. */
export async function searchCrawlLegs(legs, where) {
  const seen = {}; // legs repeating a search (two market stops) share one request
  const lists = await Promise.all(legs.map((leg) => {
    const k = `${leg.category}|${leg.cuisines.join(",")}`;
    seen[k] = seen[k] || axios.post(`${API}/places/search`, { ...where, category: leg.category, cuisines: leg.cuisines })
      .then(({ data }) => (data.restaurants || []).map((r) => ({ ...r, category: r.category || leg.category })))
      .catch(() => []);
    return seen[k];
  }));
  return { all: [...new Map(lists.flat().map((r) => [r.place_id || r.name, r])).values()], ordered: pickPerLeg(lists) };
}

/** One random stop per leg list, in order, never repeating a place. */
function pickPerLeg(lists) {
  const used = new Set();
  const ordered = [];
  for (const list of lists) {
    let pool = list.filter((r) => !used.has(r.place_id || r.name));
    if (!pool.length) continue;
    // After the first stop, stay close: pick among the 3 nearest to the previous stop.
    const prev = ordered[ordered.length - 1];
    if (prev?.lat != null) {
      pool = pool.filter((r) => r.lat != null).sort((a, b) => dist2(prev, a) - dist2(prev, b)).slice(0, 3);
      if (!pool.length) continue;
    }
    const pick = pool[Math.floor(Math.random() * pool.length)];
    used.add(pick.place_id || pick.name);
    ordered.push(pick);
  }
  return ordered;
}

/** "New crawl" re-deal for a multi-leg crawl from the results already fetched. */
export const reshuffleLegs = (legs, results) => pickPerLeg(legs.map((leg) => {
  const inCat = results.filter((r) => r.category === leg.category);
  const exact = inCat.filter((r) => leg.cuisines.includes(r.cuisine));
  return exact.length ? exact : inCat;
}));
