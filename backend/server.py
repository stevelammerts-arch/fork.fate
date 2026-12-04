"""Fork·Fate API entrypoint: wires routers, CORS, startup/shutdown."""
import os
import asyncio
from datetime import datetime, timezone
from fastapi import FastAPI, APIRouter
from starlette.middleware.cors import CORSMiddleware

from core import client, logger, ALLOWED_ORIGIN_REGEX, REQUEST_IP, client_ip
from seed_data import seed_db
from routes import restaurants, stats, crawls, places, sponsors, admin, passkey, merch, passports, weather, share, duels
from routes.sponsors import reconcile_sponsors

app = FastAPI()
api_router = APIRouter(prefix="/api")

api_router.include_router(restaurants.router)
api_router.include_router(stats.router)
api_router.include_router(crawls.router)
api_router.include_router(passports.router)
api_router.include_router(weather.router)
api_router.include_router(places.router)
api_router.include_router(sponsors.router)
api_router.include_router(admin.router)
api_router.include_router(passkey.router)
api_router.include_router(merch.router)
api_router.include_router(share.router)
api_router.include_router(duels.router)

app.include_router(api_router)


@app.middleware("http")
async def security_headers(request, call_next):
    REQUEST_IP.set(client_ip(request))  # per-visitor Google budget (core._google_reserve)
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    # API responses never embed active content; lock them down completely.
    resp.headers.setdefault("Content-Security-Policy", "default-src 'none'; img-src 'self'; frame-ancestors 'none'")
    return resp

# Restrict CORS to the app's own domains (prod fork-fate.com + Emergent preview subdomains).
# Extra explicit origins can be added via the CORS_ORIGINS env (comma-separated).
_extra_origins = [o.strip() for o in os.environ.get('CORS_ORIGINS', '').split(',') if o.strip() and o.strip() != '*']
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=_extra_origins,
    allow_origin_regex=ALLOWED_ORIGIN_REGEX,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def _reconcile_loop():
    """Daily background job: auto-pause lapsed/cancelled sponsors (webhook alternative)."""
    while True:
        try:
            res = await reconcile_sponsors()
            if res.get("checked"):
                logger.info(f"Daily sponsor reconcile: {res}")
        except Exception as e:
            logger.warning(f"Reconcile loop error: {e}")
        await asyncio.sleep(24 * 60 * 60)


async def _monthly_summary_loop():
    """Auto-send the sponsor summary email on the 1st of each month (idempotent)."""
    from core import send_email, db
    from routes.admin import build_sponsor_summary
    while True:
        try:
            now = datetime.now(timezone.utc)
            if now.day == 1:
                tag = now.strftime("%Y-%m")
                already = await db.config.find_one({"key": "summary_sent", "month": tag})
                if not already:
                    subject, html = await build_sponsor_summary()
                    if await send_email(subject, html):
                        await db.config.update_one(
                            {"key": "summary_sent", "month": tag},
                            {"$set": {"sent_at": now.isoformat()}}, upsert=True)
                        logger.info(f"Sent monthly sponsor summary for {tag}")
        except Exception as e:
            logger.warning(f"Monthly summary loop error: {e}")
        await asyncio.sleep(6 * 60 * 60)


async def _coupon_recap_loop():
    """Auto-send per-sponsor coupon analytics recaps on the 1st of each month (idempotent)."""
    from core import db
    from routes.sponsors import send_coupon_recaps
    while True:
        try:
            now = datetime.now(timezone.utc)
            if now.day == 1:
                tag = now.strftime("%Y-%m")
                already = await db.config.find_one({"key": "coupon_recaps_sent", "month": tag})
                if not already:
                    res = await send_coupon_recaps()
                    await db.config.update_one(
                        {"key": "coupon_recaps_sent", "month": tag},
                        {"$set": {"sent_at": now.isoformat(), **res}}, upsert=True)
                    logger.info(f"Sent sponsor coupon recaps for {tag}: {res}")
        except Exception as e:
            logger.warning(f"Coupon recap loop error: {e}")
        await asyncio.sleep(6 * 60 * 60)


@app.on_event("startup")
async def startup_event():
    await seed_db()
    try:
        from core import init_storage
        await init_storage()
        logger.info("Object storage initialized")
    except Exception as e:
        logger.error(f"Object storage init failed: {e}")
    asyncio.create_task(_reconcile_loop())
    asyncio.create_task(_monthly_summary_loop())
    asyncio.create_task(_coupon_recap_loop())
    asyncio.create_task(_scrub_raw_ips())


async def _scrub_raw_ips():
    """One-time privacy scrub (SEC-004): replace any raw IPs persisted by older
    builds with salted hashes. Idempotent; new writes are hash-only."""
    from core import db, hash_ip
    try:
        for col in (db.feedback, db.merch_interest):
            async for doc in col.find({"ip": {"$exists": True}}, {"_id": 1, "ip": 1}):
                await col.update_one(
                    {"_id": doc["_id"]},
                    {"$set": {"ip_hash": hash_ip(doc.get("ip") or "")}, "$unset": {"ip": ""}},
                )
        # Sponsors wrote raw created_ip before this fix; hashes have no dots/colons
        # so the regex filter makes this pass idempotent.
        async for doc in db.sponsors.find({"created_ip": {"$regex": "[.:]"}}, {"_id": 1, "created_ip": 1}):
            await db.sponsors.update_one(
                {"_id": doc["_id"]},
                {"$set": {"created_ip": hash_ip(doc["created_ip"])}},
            )
        res = await db.geo_diag.delete_many({"chosen": {"$exists": True}})
        logger.info(f"Raw IP scrub done (old geo_diag rows removed: {res.deleted_count})")
    except Exception as e:
        logger.warning(f"Raw IP scrub error: {e}")


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
