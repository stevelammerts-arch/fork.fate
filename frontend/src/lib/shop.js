// Fork·Fate gear lives on Shopify. Designs with a live listing link straight to it.
import { useEffect, useState } from "react";
import axios from "axios";

export const SHOPIFY_URL = "https://fork-fate.myshopify.com";

const PRODUCT_HANDLES = {
  "reaper-crypt": "fork-fate-grim-reaper-theme",
  "reaper-classic": "fork-fate-grim-reaper",
  "spring-petals": "cherry-blossoms",
  "spring-scene": "unisex-staple-eco-t-shirt",
  "fall-scene": "fork-fate-fall-theme",
};

export const productUrl = (designKey) =>
  PRODUCT_HANDLES[designKey] ? `${SHOPIFY_URL}/products/${PRODUCT_HANDLES[designKey]}` : SHOPIFY_URL;
export const hasProduct = (designKey) => Boolean(PRODUCT_HANDLES[designKey]);

// Live catalog (photos, prices, sizes) via the backend proxy; fetched once per visit.
let catalogPromise = null;
const loadCatalog = () => {
  if (!catalogPromise) {
    catalogPromise = axios.get(`${process.env.REACT_APP_BACKEND_URL}/api/shop/products`)
      .then(({ data }) => data.items || [])
      .catch(() => { catalogPromise = null; return []; });
  }
  return catalogPromise;
};

/** null while loading, then the live product list ([] if the store is unreachable).
 *  Duplicate listings are kept (a design may link to one) — grids filter them. */
export function useShopCatalog() {
  const [items, setItems] = useState(null);
  useEffect(() => { let on = true; loadCatalog().then((x) => on && setItems(x)); return () => { on = false; }; }, []);
  return items;
}

export const productForDesign = (items, designKey) =>
  (items || []).find((p) => p.handle === PRODUCT_HANDLES[designKey]) || null;
export const money = (n) => `$${Number(n).toFixed(2)}`;
export const uniqueProducts = (items) => (items ? items.filter((p) => !p.duplicate) : items);
