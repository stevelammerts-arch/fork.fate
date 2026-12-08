import { Link } from "react-router-dom";
import { ExternalLink, ShoppingBag } from "lucide-react";
import { useShopCatalog, productForDesign, money } from "../../lib/shop";
import { trackEvent } from "../../lib/analytics";
import { useLang } from "../../i18n/i18n";

// Realms whose shirt is live on Shopify: show the real tee (back print) + price.
const REALM_GEAR = {
  dark: { key: "reaper-crypt", accent: "#E01E26" },
  spring: { key: "spring-scene", accent: "#C24D78" },
  fall: { key: "fall-scene", accent: "#C56A1F" },
};

export default function RevealGear({ theme, fallback }) {
  const { t } = useLang();
  const catalog = useShopCatalog();
  const g = REALM_GEAR[theme];
  const p = g && productForDesign(catalog, g.key);
  if (!p) return fallback;
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-[#E2E4E7] bg-white/80 p-3 shadow-sm" data-testid="reveal-gear">
      <img src={p.images[1] || p.images[0]} alt={p.title} loading="lazy" className="h-16 w-16 shrink-0 rounded-xl bg-white object-cover" />
      <div className="min-w-[140px] flex-1">
        <p className="font-sans text-[11px] font-bold uppercase tracking-wider" style={{ color: g.accent }}>{t("Wear this realm")}</p>
        <p className="font-serif text-base font-bold leading-tight text-[#0E0E0E]" data-testid="reveal-gear-title">{p.title}</p>
        <p className="font-sans text-sm font-bold text-[#0E0E0E]" data-testid="reveal-gear-price">
          {money(p.price)} <Link to="/shop" className="ml-1 text-xs font-semibold text-[#6B7075] underline-offset-2 hover:underline" data-testid="reveal-gear-all">{t("All gear")}</Link>
        </p>
      </div>
      <a
        href={p.url}
        target="_blank"
        rel="noopener noreferrer"
        onClick={() => trackEvent("merch_cta_click", { from: "reveal_gear", theme, product: p.handle })}
        data-testid="reveal-gear-buy"
        className="inline-flex w-full items-center justify-center gap-1.5 rounded-full px-4 py-2.5 text-sm font-bold text-white transition-transform hover:-translate-y-0.5 sm:w-auto"
        style={{ backgroundColor: g.accent }}
      >
        <ShoppingBag className="h-4 w-4" /> {t("Buy the tee")} <ExternalLink className="h-3.5 w-3.5" />
      </a>
    </div>
  );
}
