"""Merch store: live Shopify catalog + pre-launch 'notify me when it drops' interest."""
import time
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, Request

from core import db, rate_limit, require_admin, client_ip, hash_ip
from models import MerchNotify

router = APIRouter()

SHOPIFY_STORE = "https://fork-fate.myshopify.com"
_CATALOG_TTL = 30 * 60
_catalog: dict = {"at": 0.0, "items": []}


def _img(src: str) -> str:
    return f"{src.split('?')[0]}?width=700"


def _trim(products: list) -> list:
    seen, items = set(), []
    for p in products:
        variants = p.get("variants") or []
        prices = [float(v["price"]) for v in variants if v.get("price")]
        images = [_img(i["src"]) for i in (p.get("images") or [])[:2]]
        # skip $0 placeholders; flag duplicate listings (same photos) so grids show one
        if not prices or max(prices) <= 0 or not images:
            continue
        duplicate = images[0] in seen
        seen.add(images[0])
        items.append({
            "handle": p["handle"],
            "title": p.get("title") or "",
            "price": min(prices),
            "price_varies": len(set(prices)) > 1,
            "available": any(v.get("available") for v in variants),
            "images": images,
            "sizes": next((o.get("values") or [] for o in p.get("options") or [] if (o.get("name") or "").lower() == "size"), []),
            "url": f"{SHOPIFY_STORE}/products/{p['handle']}",
            "duplicate": duplicate,
        })
    return items


@router.get("/shop/products", dependencies=[Depends(rate_limit(60))])
async def shop_products():
    """Public: the live Shopify catalog (cached 30 min; served stale if Shopify is down)."""
    if time.time() - _catalog["at"] > _CATALOG_TTL:
        try:
            async with httpx.AsyncClient(timeout=10) as http:
                r = await http.get(f"{SHOPIFY_STORE}/products.json", params={"limit": 250})
                r.raise_for_status()
            _catalog.update(at=time.time(), items=_trim(r.json().get("products") or []))
        except (httpx.HTTPError, ValueError):
            _catalog["at"] = time.time() - _CATALOG_TTL + 120  # retry in 2 min
    return {"items": _catalog["items"], "store": SHOPIFY_STORE}


@router.post("/merch/notify", dependencies=[Depends(rate_limit(20))])
async def merch_notify(payload: MerchNotify, request: Request):
    """Public: capture an email interested in a merch design before launch."""
    email = payload.email.strip().lower()
    await db.merch_interest.update_one(
        {"email": email, "design": payload.design},
        {"$setOnInsert": {
            "email": email,
            "design": payload.design,
            "product_key": payload.product_key,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "ip_hash": hash_ip(client_ip(request)),
        }},
        upsert=True,
    )
    return {"ok": True, "count": await db.merch_interest.count_documents({})}


@router.get("/admin/merch-interest", dependencies=[Depends(require_admin)])
async def list_merch_interest():
    """Admin: list all merch interest signups + per-design tally."""
    docs = await db.merch_interest.find({}, {"_id": 0}).sort("created_at", -1).to_list(5000)
    by_design = {}
    for d in docs:
        key = d.get("design") or "—"
        by_design[key] = by_design.get(key, 0) + 1
    return {"signups": docs, "count": len(docs), "by_design": by_design}
