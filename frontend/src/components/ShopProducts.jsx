import React, { useEffect, useRef, useState } from "react";
import axios from "axios";
import { ExternalLink, RefreshCw } from "lucide-react";
import { trackEvent } from "../lib/analytics";
import { useLang } from "../i18n/i18n";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const money = (n) => `$${Number(n).toFixed(2)}`;

function ProductCard({ p, i }) {
  const { t } = useLang();
  const [back, setBack] = useState(false);
  const mouse = useRef(false); // mouse flips on hover; taps toggle
  const hasBack = p.images.length > 1;
  return (
    <article
      className="ff-product-card group overflow-hidden rounded-2xl border border-white/10 bg-white/[0.03] transition-[transform,border-color] duration-300 hover:-translate-y-1 hover:border-white/25"
      style={{ animationDelay: `${i * 70}ms` }}
      data-testid={`shop-product-${p.handle}`}
    >
      <button
        type="button"
        onPointerDown={(e) => { mouse.current = e.pointerType === "mouse"; }}
        onClick={() => hasBack && !mouse.current && setBack((b) => !b)}
        onPointerEnter={(e) => e.pointerType === "mouse" && hasBack && setBack(true)}
        onPointerLeave={(e) => e.pointerType === "mouse" && setBack(false)}
        aria-label={hasBack ? t("Flip to see the other side") : p.title}
        data-testid={`shop-product-flip-${p.handle}`}
        className="relative block aspect-square w-full bg-white"
      >
        {p.images.map((src, k) => (
          <img
            key={src}
            src={src}
            alt={`${p.title} ${k === 0 ? "front" : "back"}`}
            loading="lazy"
            className={`absolute inset-0 h-full w-full object-cover transition-opacity duration-500 ${(back ? k === 1 : k === 0) ? "opacity-100" : "opacity-0"}`}
          />
        ))}
        {hasBack && (
          <span className="absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-full bg-black/70 px-2.5 py-1 text-[11px] font-bold text-white">
            <RefreshCw className="h-3 w-3" /> {back ? t("Back") : t("Front")}
          </span>
        )}
        {!p.available && <span className="absolute left-2 top-2 rounded-full bg-black/80 px-2.5 py-1 text-[11px] font-bold text-white">{t("Sold out")}</span>}
      </button>
      <div className="p-4">
        <h3 className="font-serif text-lg font-bold leading-tight text-white" data-testid={`shop-product-title-${p.handle}`}>{p.title}</h3>
        <p className="mt-1 font-sans text-base font-bold text-[#E6B23A]" data-testid={`shop-product-price-${p.handle}`}>
          {p.price_varies && <span className="mr-1 text-xs font-semibold text-white/50">{t("from")}</span>}{money(p.price)}
        </p>
        <a
          href={p.url}
          target="_blank"
          rel="noopener noreferrer"
          onClick={() => trackEvent("shop_shopify_click", { placement: "product_card", product: p.handle })}
          data-testid={`shop-product-buy-${p.handle}`}
          className="mt-3 inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#E01E26] px-4 py-2.5 font-sans text-sm font-bold text-white transition-colors hover:bg-[#FF2E38]"
        >
          {p.available ? t("Buy now") : t("View in store")} <ExternalLink className="h-4 w-4" />
        </a>
      </div>
    </article>
  );
}

/** Live gear from the Shopify store (photos + prices), above the design gallery. */
export default function ShopProducts() {
  const { t } = useLang();
  const [items, setItems] = useState(null);
  useEffect(() => {
    axios.get(`${API}/shop/products`).then(({ data }) => setItems(data.items || [])).catch(() => setItems([]));
  }, []);
  if (items && items.length === 0) return null;
  return (
    <section className="mx-auto max-w-6xl px-5 pt-12" data-testid="shop-products">
      <p className="font-sans text-xs font-bold uppercase tracking-[0.25em] text-[#E01E26]">{t("In the store now")}</p>
      <h2 className="mt-1 font-serif text-3xl font-bold text-white sm:text-4xl">{t("Real gear, ready to ship")}</h2>
      <p className="mt-2 max-w-xl font-sans text-sm text-white/60">{t("Tap a shirt to see the back. Checkout happens securely on Shopify.")}</p>
      <div className="mt-6 grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-3">
        {items === null
          ? [0, 1, 2].map((k) => <div key={k} className="aspect-[3/4] animate-pulse rounded-2xl bg-white/5" data-testid="shop-product-skeleton" />)
          : items.map((p, i) => <ProductCard key={p.handle} p={p} i={i} />)}
      </div>
    </section>
  );
}
