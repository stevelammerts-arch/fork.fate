import axios from "axios";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

/** Multi-leg crawl (e.g. Glow Up): one search per leg, one random stop from each,
 *  kept in leg order. Legs with no results are skipped. */
export async function searchCrawlLegs(legs, where) {
  const lists = await Promise.all(legs.map((leg) =>
    axios.post(`${API}/places/search`, { ...where, category: leg.category, cuisines: leg.cuisines })
      .then(({ data }) => (data.restaurants || []).map((r) => ({ ...r, category: r.category || leg.category })))
      .catch(() => []),
  ));
  return { all: lists.flat(), ordered: pickPerLeg(lists) };
}

/** One random stop per leg list, in order, never repeating a place. */
function pickPerLeg(lists) {
  const used = new Set();
  const ordered = [];
  for (const list of lists) {
    const pool = list.filter((r) => !used.has(r.place_id || r.name));
    if (!pool.length) continue;
    const pick = pool[Math.floor(Math.random() * pool.length)];
    used.add(pick.place_id || pick.name);
    ordered.push(pick);
  }
  return ordered;
}

/** "New crawl" re-deal for a multi-leg crawl from the results already fetched. */
export const reshuffleLegs = (legs, results) => pickPerLeg(legs.map((leg) => results.filter((r) => r.category === leg.category)));
