// Fork·Fate gear lives on Shopify. Designs with a live listing link straight to it.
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
