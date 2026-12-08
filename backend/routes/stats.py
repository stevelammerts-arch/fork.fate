import ipaddress
"""Community stat counters: fates dealt, crawls completed, reveal reactions,
plus the anonymous visitor-geography pageview beacon."""
import logging
from datetime import datetime, timezone, timedelta

import httpx
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, field_validator
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from core import db, rate_limit, client_ip, is_infra_ip, hash_ip

router = APIRouter()


@router.get("/stats/fates")
async def get_fates_dealt():
    doc = await db.stats.find_one({"key": "fates_dealt"})
    return {"count": doc["count"] if doc else 1042}


@router.post("/stats/fate-dealt", dependencies=[Depends(rate_limit(120))])
async def increment_fates_dealt():
    doc = await db.stats.find_one_and_update(
        {"key": "fates_dealt"},
        {"$inc": {"count": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return {"count": doc.get("count", 1)}


@router.get("/stats/crawls")
async def get_crawls_completed():
    doc = await db.stats.find_one({"key": "crawls_completed"})
    return {"count": doc["count"] if doc else 0}


@router.post("/stats/crawl-completed", dependencies=[Depends(rate_limit(60))])
async def increment_crawls_completed():
    doc = await db.stats.find_one_and_update(
        {"key": "crawls_completed"},
        {"$inc": {"count": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return {"count": doc.get("count", 1)}


# ── Reveal reactions ("Fate chose well" / "Fate failed me") ──────────────────
# One vote per (place, IP) per 30 days, enforced with the same stat_dedupe TTL
# collection the sponsor endpoints use (its `exp` index already auto-expires).
_REACTION_TTL = 30 * 86400
_reaction_dedupe_ready = False


class ReactionVote(BaseModel):
    place_id: str = Field(min_length=1, max_length=200)
    vote: str = Field(max_length=8)

    @field_validator("vote")
    @classmethod
    def _valid_vote(cls, v):
        if v not in ("up", "down"):
            raise ValueError("vote must be up|down")
        return v


async def _reaction_first_vote(key: str) -> bool:
    global _reaction_dedupe_ready
    if not _reaction_dedupe_ready:
        try:
            await db.stat_dedupe.create_index("exp", expireAfterSeconds=0)
        except Exception:
            pass
        _reaction_dedupe_ready = True
    now = datetime.now(timezone.utc)
    try:
        await db.stat_dedupe.update_one(
            {"_id": key, "exp": {"$lte": now}},
            {"$set": {"exp": now + timedelta(seconds=_REACTION_TTL)}},
            upsert=True,
        )
        return True
    except DuplicateKeyError:
        return False


def _reaction_payload(doc: dict | None) -> dict:
    up = int(doc.get("up", 0)) if doc else 0
    down = int(doc.get("down", 0)) if doc else 0
    total = up + down
    return {"up": up, "down": down, "total": total,
            "pct": round(up / total * 100) if total else None}


@router.get("/reactions/{place_id}", dependencies=[Depends(rate_limit(120))])
async def get_reactions(place_id: str):
    doc = await db.reactions.find_one({"place_id": place_id})
    return _reaction_payload(doc)


@router.post("/reactions", dependencies=[Depends(rate_limit(30))])
async def post_reaction(payload: ReactionVote, request: Request):
    if not await _reaction_first_vote(f"rxn:{payload.place_id}:{client_ip(request)}"):
        doc = await db.reactions.find_one({"place_id": payload.place_id})
        return {"counted": False, **_reaction_payload(doc)}
    doc = await db.reactions.find_one_and_update(
        {"place_id": payload.place_id},
        {"$inc": {payload.vote: 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return {"counted": True, **_reaction_payload(doc)}


# ── Visitor geography (pageview beacon) ──────────────────────────────────────
# One counted view per visitor (hashed IP) per 6h window. Geo comes from a
# free server-side IP lookup (ip-api.com), cached per IP for 30 days, with the
# Cloudflare CF-IPCountry header as a country-only fallback. Raw IPs are never
# stored — only a truncated SHA-256. Views expire after 180 days (TTL).
_PAGEVIEW_TTL_DAYS = 180
_GEO_CACHE_TTL_DAYS = 30
_PAGEVIEW_DEDUPE_HOURS = 6
_pageview_indexes_ready = False


async def _ensure_pageview_indexes():
    global _pageview_indexes_ready
    if _pageview_indexes_ready:
        return
    await db.pageviews.create_index("expire_at", expireAfterSeconds=0)
    await db.pageviews.create_index([("ip_hash", 1), ("ts", -1)])
    await db.pageviews.create_index("ts")
    await db.geo_cache.create_index("expire_at", expireAfterSeconds=0)
    await db.geo_cache.create_index("ip_hash", unique=True)
    await db.geo_diag.create_index("expire_at", expireAfterSeconds=0)
    _pageview_indexes_ready = True


def _hash_ip(ip: str) -> str:
    return hash_ip(ip)


_geo_reset_done = False


async def _reset_bogus_geo_once():
    """One-time wipe of the 'everyone is in Kansas City' data: prod diagnosis showed
    100% of pageviews (149 rows, 8 distinct ip_hashes) were infra IPs geolocated to
    the LB's region — the entire panel history is garbage. Wipe it once (Mongo marker
    doc makes this idempotent across restarts/workers) and let the fixed client_ip()
    rebuild it from real visitors."""
    global _geo_reset_done
    if _geo_reset_done:
        return
    _geo_reset_done = True
    marker = await db.stats.find_one({"key": "geo_reset_v2"}, {"_id": 1})
    if marker:
        return
    await db.pageviews.delete_many({})
    await db.geo_cache.delete_many({})
    await db.stats.update_one(
        {"key": "geo_reset_v2"},
        {"$set": {"done_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )


async def _geo_for_ip(ip: str, request: Request) -> dict:
    cf_country = request.headers.get("cf-ipcountry", "").strip().upper()
    fallback = {
        "country": cf_country if cf_country and cf_country not in ("XX", "T1") else "Unknown",
        "region": "",
        "city": "",
    }
    # Never geolocate our own infrastructure (private ranges OR Cloudflare/Google
    # hops): those resolve to a data-center city — the 'Kansas City' bug.
    if is_infra_ip(ip):
        return fallback
    ip_hash = _hash_ip(ip)
    cached = await db.geo_cache.find_one({"ip_hash": ip_hash}, {"_id": 0})
    if cached:
        return {"country": cached.get("country", "Unknown"), "region": cached.get("region", ""), "city": cached.get("city", "")}
    geo = fallback
    try:
        async with httpx.AsyncClient(timeout=4) as http:
            r = await http.get(f"https://ipwho.is/{ipaddress.ip_address(ip)}", params={"fields": "success,country,region,city"})
            data = r.json()
        if data.get("success") is True:
            geo = {
                "country": str(data.get("country") or fallback["country"])[:64],
                "region": str(data.get("region") or "")[:64],
                "city": str(data.get("city") or "")[:64],
            }
    except Exception:
        pass  # lookup is best-effort; the fallback still counts the view
    await db.geo_cache.update_one(
        {"ip_hash": ip_hash},
        {"$set": {**geo, "expire_at": datetime.now(timezone.utc) + timedelta(days=_GEO_CACHE_TTL_DAYS)}},
        upsert=True,
    )
    return geo


@router.post("/stats/pageview", dependencies=[Depends(rate_limit(60))])
async def record_pageview(request: Request):
    await _ensure_pageview_indexes()
    await _reset_bogus_geo_once()
    ip = client_ip(request)
    # TEMP DIAGNOSTIC (safe to keep): prod's proxy-header shape was unverified —
    # log + persist the raw chain so a production log/DB read can calibrate the
    # hop-stripping if visitors ever collapse onto one location again.
    xff = request.headers.get("x-forwarded-for", "")
    logging.info(f"pageview geo: xff_hash=[{_hash_ip(xff) if xff else '-'}] "
                 f"cf_hash={_hash_ip(request.headers.get('cf-connecting-ip')) if request.headers.get('cf-connecting-ip') else '-'} "
                 f"peer_hash={_hash_ip(request.client.host) if request.client else '-'} chosen_hash={_hash_ip(ip)}")
    ip_hash = _hash_ip(ip)
    now = datetime.now(timezone.utc)
    recent = await db.pageviews.find_one(
        {"ip_hash": ip_hash, "ts": {"$gt": now - timedelta(hours=_PAGEVIEW_DEDUPE_HOURS)}},
        {"_id": 1},
    )
    if recent:
        return {"counted": False}
    geo = await _geo_for_ip(ip, request)
    await db.geo_diag.insert_one({
        "xff_hash": _hash_ip(xff) if xff else "",
        "cf_hash": _hash_ip(request.headers.get("cf-connecting-ip", "")) if request.headers.get("cf-connecting-ip") else "",
        "peer_hash": _hash_ip(request.client.host) if request.client else "",
        "chosen_hash": ip_hash,
        "geo": geo,
        "ts": now,
        "expire_at": now + timedelta(days=3),
    })
    await db.pageviews.insert_one({
        "ip_hash": ip_hash,
        "country": geo["country"],
        "region": geo["region"],
        "city": geo["city"],
        "ts": now,
        "expire_at": now + timedelta(days=_PAGEVIEW_TTL_DAYS),
    })
    return {"counted": True}
