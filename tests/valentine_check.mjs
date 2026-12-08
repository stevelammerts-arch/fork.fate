// Unit-check seasonal ordering of homeConstants under faked dates.
import { copyFileSync } from "fs";
const RealDate = Date;
async function load(iso, tag) {
  globalThis.Date = class extends RealDate { constructor(...a) { super(...(a.length ? a : [iso])); } static now() { return new RealDate(iso).getTime(); } };
  const p = `/tmp/hc_${tag}.mjs`;
  copyFileSync("/app/frontend/src/pages/homeConstants.js", p);
  const m = await import(p);
  globalThis.Date = RealDate;
  return m;
}
for (const [iso, tag] of [["2027-02-05T12:00:00", "feb5"], ["2027-02-15T12:00:00", "feb15"], ["2026-12-10T12:00:00", "dec"], ["2027-07-01T12:00:00", "jul"]]) {
  const m = await load(iso, tag);
  console.log(tag, "valentine:", m.isValentineSeason(), "holiday:", m.isHolidaySeason(),
    "crawls:", m.CRAWL_TYPES_SEASONAL.map((c) => c.key).join(","),
    "| food first:", m.FOOD_GROUPS_SEASONAL[0].label);
}
