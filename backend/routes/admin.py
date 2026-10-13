"""Admin portal: auth, sponsor CRUD/stats, submissions moderation, reconcile."""
import uuid
import hmac
import re
from typing import List
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, HTTPException, Depends, Request, Response
from pydantic import BaseModel

from core import (db, rate_limit, require_admin, create_admin_token, client_ip, hash_ip,
                  check_login_lockout, record_login_failure, clear_login_failures,
                  set_admin_cookie, clear_admin_cookie,
                  ADMIN_PASSWORD, SPONSOR_PRICE, SPONSOR_PRICE_ANNUAL, FALLBACK_IMG,
                  GOOGLE_SEARCH_DAILY_CAP, GOOGLE_SEARCH_ALERT_PCT, send_email)
from models import AdminLogin, SponsorCreate, SponsorUpdate, SponsorClick, Restaurant, FeedbackCreate
from routes.sponsors import reconcile_sponsors, send_coupon_recaps

router = APIRouter()


def _monthly_value(sponsor) -> float:
    """Normalized monthly revenue for a paying sponsor (annual plans divided by 12)."""
    if sponsor.get("billing_period") == "yearly":
        return float(SPONSOR_PRICE_ANNUAL) / 12
    return float(SPONSOR_PRICE)


@router.post("/admin/login", dependencies=[Depends(rate_limit(10))])
async def admin_login(payload: AdminLogin, request: Request, response: Response):
    ip = client_ip(request)
    await check_login_lockout(ip)  # per-IP failed-attempt lockout + generous global backstop
    if not ADMIN_PASSWORD or not hmac.compare_digest(payload.password, ADMIN_PASSWORD):
        await record_login_failure(ip)
        raise HTTPException(status_code=401, detail="Incorrect password")
    await clear_login_failures(ip)
    set_admin_cookie(response, create_admin_token())
    return {"ok": True}


@router.post("/admin/logout")
async def admin_logout(response: Response):
    clear_admin_cookie(response)
    return {"ok": True}


@router.get("/admin/verify", dependencies=[Depends(require_admin)])
async def admin_verify():
    return {"ok": True}


@router.post("/feedback", dependencies=[Depends(rate_limit(10))])
async def submit_feedback(payload: FeedbackCreate, request: Request):
    """Public: in-app feedback (closed-test testers + anyone). Stored in Mongo;
    a heads-up email is fired best-effort and never blocks the response."""
    import asyncio
    import html as html_mod
    doc = {
        "id": str(uuid.uuid4()),
        "message": payload.message.strip(),
        "email": (payload.email or "").strip(),
        "page": (payload.page or "").strip(),
        "ua": request.headers.get("user-agent", "")[:300],
        "ip_hash": hash_ip(client_ip(request)),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.feedback.insert_one(dict(doc))
    esc = html_mod.escape
    asyncio.get_event_loop().create_task(send_email(
        "Fork·Fate: new in-app feedback",
        "<div style='font-family:Arial,sans-serif;color:#1a1a1a'>"
        "<h2 style='color:#E01E26;margin:0 0 8px'>New in-app feedback</h2>"
        f"<p style='white-space:pre-wrap'>{esc(doc['message'])}</p>"
        f"<p style='color:#666'><b>From:</b> {esc(doc['email'] or 'anonymous')}"
        f" · <b>Page:</b> {esc(doc['page'] or '-')}</p></div>",
    ))
    return {"ok": True}


@router.get("/admin/feedback", dependencies=[Depends(require_admin)])
async def list_feedback():
    docs = await db.feedback.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)
    return {"feedback": docs, "count": len(docs)}


@router.get("/admin/geo-stats", dependencies=[Depends(require_admin)])
async def geo_stats(days: int = 30):
    """Visitor geography from the anonymous pageview beacon: unique-ish views
    (one per visitor per 6h) grouped by country and by city."""
    days = max(0, min(days, 3650))
    match = {}
    if days:
        match = {"ts": {"$gte": datetime.now(timezone.utc) - timedelta(days=days)}}
    total = await db.pageviews.count_documents(match)
    countries = await db.pageviews.aggregate([
        {"$match": match},
        {"$group": {"_id": "$country", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 30},
    ]).to_list(30)
    cities = await db.pageviews.aggregate([
        {"$match": {**match, "city": {"$ne": ""}}},
        {"$group": {"_id": {"city": "$city", "region": "$region", "country": "$country"}, "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 20},
    ]).to_list(20)
    # Daily trend line: unique-ish views per UTC day over the selected window
    # (capped at 90 points so the chart stays readable), zero-filled so quiet
    # days render as dips instead of gaps.
    trend_days = min(days or 90, 90)
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    trend_start = today - timedelta(days=trend_days - 1)
    daily = await db.pageviews.aggregate([
        {"$match": {"ts": {"$gte": trend_start}}},
        {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$ts"}}, "views": {"$sum": 1}}},
    ]).to_list(trend_days + 1)
    by_day = {d["_id"]: d["views"] for d in daily}
    trend = []
    for i in range(trend_days):
        day = trend_start + timedelta(days=i)
        key = day.strftime("%Y-%m-%d")
        trend.append({"date": key, "label": day.strftime("%b %d"), "views": by_day.get(key, 0)})
    markers = await db.trend_markers.find({}, {"_id": 0}).sort("date", 1).to_list(200)
    return {
        "days": days,
        "total": total,
        "trend": trend,
        "markers": markers,
        "countries": [{"name": c["_id"] or "Unknown", "count": c["count"]} for c in countries],
        "cities": [
            {"name": c["_id"]["city"], "region": c["_id"].get("region", ""), "country": c["_id"]["country"], "count": c["count"]}
            for c in cities
        ],
    }


class TrendMarkerIn(BaseModel):
    date: str
    label: str


@router.post("/admin/trend-markers", dependencies=[Depends(require_admin)])
async def add_trend_marker(body: TrendMarkerIn):
    """Pin a dated event (Play launch, promo post, ad run) onto the visitor
    trend chart so traffic spikes can be tied back to what caused them."""
    date = body.date.strip()
    label = body.label.strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise HTTPException(status_code=422, detail="date must be YYYY-MM-DD")
    if not 1 <= len(label) <= 40:
        raise HTTPException(status_code=422, detail="label must be 1-40 characters")
    doc = {
        "id": str(uuid.uuid4()),
        "date": date,
        "label": label,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.trend_markers.insert_one({**doc})
    return doc


@router.delete("/admin/trend-markers/{mid}", dependencies=[Depends(require_admin)])
async def delete_trend_marker(mid: str):
    res = await db.trend_markers.delete_one({"id": mid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="marker not found")
    return {"ok": True}


@router.get("/admin/geo-diag", dependencies=[Depends(require_admin)])
async def geo_diag(limit: int = 25):
    """Diagnostic view of the last N pageview beacons: raw proxy-header chain,
    the IP the parser chose, and the geo it resolved to. Used to calibrate the
    X-Forwarded-For hop-stripping against production's real proxy chain."""
    limit = max(1, min(limit, 100))
    rows = await db.geo_diag.find({}, {"_id": 0, "expire_at": 0}).sort("ts", -1).to_list(limit)
    for r in rows:
        if isinstance(r.get("ts"), datetime):
            r["ts"] = r["ts"].isoformat()
    return {"samples": rows}


@router.delete("/admin/feedback/{fid}", dependencies=[Depends(require_admin)])
async def delete_feedback(fid: str):
    r = await db.feedback.delete_one({"id": fid})
    return {"ok": r.deleted_count > 0}


@router.get("/admin/sponsors", dependencies=[Depends(require_admin)])
async def list_sponsors():
    return await db.sponsors.find({}, {"_id": 0}).sort("created_at", -1).to_list(200)


@router.post("/admin/sponsors/coupon-recaps", dependencies=[Depends(require_admin)])
async def trigger_coupon_recaps():
    """Manually fire the monthly per-sponsor analytics recap emails."""
    return await send_coupon_recaps()


@router.get("/admin/sponsors/stats", dependencies=[Depends(require_admin)])
async def sponsor_stats():
    """Aggregate MRR + subscriber counts for the admin dashboard."""
    sponsors = await db.sponsors.find({}, {"_id": 0}).to_list(500)
    price = float(SPONSOR_PRICE)
    active = [s for s in sponsors if s.get("active")]
    paying = [s for s in sponsors if s.get("sub_status") == "active"]
    total_impressions = sum(int(s.get("impressions", 0) or 0) for s in sponsors)
    total_clicks = sum(int(s.get("clicks", 0) or 0) for s in sponsors)
    mrr = round(sum(_monthly_value(s) for s in paying), 2)
    yearly_subs = len([s for s in paying if s.get("billing_period") == "yearly"])
    return {
        "total_sponsors": len(sponsors),
        "active_sponsors": len(active),
        "paying_subscribers": len(paying),
        "yearly_subscribers": yearly_subs,
        "mrr": mrr,
        "arr": round(mrr * 12, 2),
        "price": price,
        "total_impressions": total_impressions,
        "total_clicks": total_clicks,
    }


@router.get("/admin/sponsors/impressions-week", dependencies=[Depends(require_admin)])
async def sponsor_impressions_week():
    """Sponsor impressions over the trailing 7 days.

    Aggregates the `sponsor_impression_events` collection (TTL 35 days). Returns
    a total count, an anchor "since" timestamp, and the top 5 sponsors by
    weekly impressions with their display name so the admin can show real ROI
    numbers to prospective sponsors.
    """
    since = datetime.now(timezone.utc) - timedelta(days=7)
    pipeline = [
        {"$match": {"ts": {"$gte": since}}},
        {"$group": {"_id": "$sponsor_id", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    rows = await db.sponsor_impression_events.aggregate(pipeline).to_list(500)
    total = sum(int(r.get("count", 0)) for r in rows)

    top_ids = [r["_id"] for r in rows[:5] if r.get("_id")]
    name_by_id: dict[str, str] = {}
    if top_ids:
        docs = await db.sponsors.find(
            {"id": {"$in": top_ids}}, {"_id": 0, "id": 1, "name": 1}
        ).to_list(len(top_ids))
        name_by_id = {d["id"]: d.get("name", "—") for d in docs}
    top = [
        {"sponsor_id": r["_id"], "name": name_by_id.get(r["_id"], "(deleted)"),
         "count": int(r["count"])}
        for r in rows[:5] if r.get("_id")
    ]
    return {
        "since": since.isoformat(),
        "total_impressions_7d": total,
        "unique_sponsors_7d": len(rows),
        "top": top,
    }


@router.post("/admin/sponsors", dependencies=[Depends(require_admin)])
async def create_sponsor(payload: SponsorCreate):
    doc = payload.model_dump()
    doc['id'] = str(uuid.uuid4())
    doc['image'] = doc['image'] or FALLBACK_IMG
    doc['open_now'] = True
    doc['impressions'] = 0
    doc['clicks'] = 0
    doc['coupon_copies'] = 0
    doc['created_at'] = datetime.now(timezone.utc).isoformat()
    await db.sponsors.insert_one(doc)
    doc.pop('_id', None)
    return doc


@router.patch("/admin/sponsors/{sponsor_id}", dependencies=[Depends(require_admin)])
async def update_sponsor(sponsor_id: str, payload: SponsorUpdate):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    res = await db.sponsors.update_one({"id": sponsor_id}, {"$set": updates})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Sponsor not found")
    return await db.sponsors.find_one({"id": sponsor_id}, {"_id": 0})


@router.delete("/admin/sponsors/{sponsor_id}", dependencies=[Depends(require_admin)])
async def delete_sponsor(sponsor_id: str):
    res = await db.sponsors.delete_one({"id": sponsor_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Sponsor not found")
    return {"ok": True}


@router.post("/track/sponsor-click", dependencies=[Depends(rate_limit(120))])
async def track_sponsor_click(payload: SponsorClick):
    """Public: record a click on a sponsored spot's outbound link."""
    await db.sponsors.update_one({"id": payload.sponsor_id}, {"$inc": {"clicks": 1}})
    return {"ok": True}


@router.get("/admin/submissions", response_model=List[Restaurant], dependencies=[Depends(require_admin)])
async def list_submissions():
    """Community-submitted spots awaiting review."""
    return await db.restaurants.find({"status": "pending"}, {"_id": 0}).sort("created_at", -1).to_list(500)


@router.post("/admin/submissions/{restaurant_id}/approve", dependencies=[Depends(require_admin)])
async def approve_submission(restaurant_id: str):
    res = await db.restaurants.update_one({"id": restaurant_id}, {"$set": {"status": "approved"}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Submission not found")
    return {"ok": True}


@router.delete("/admin/submissions/{restaurant_id}", dependencies=[Depends(require_admin)])
async def reject_submission(restaurant_id: str):
    res = await db.restaurants.delete_one({"id": restaurant_id, "status": "pending"})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Submission not found")
    return {"ok": True}


@router.post("/admin/sponsors/reconcile", dependencies=[Depends(require_admin)])
async def admin_reconcile_sponsors():
    return await reconcile_sponsors()


@router.get("/admin/cost-status", dependencies=[Depends(require_admin)])
async def cost_status():
    """Today's billed Google search/geocode usage vs the daily cost cap, plus recent history."""
    today = datetime.now(timezone.utc).date().isoformat()
    doc = await db.config.find_one({"key": "google_budget", "date": today}, {"_id": 0})
    used = int(doc.get("searches", 0)) if doc else 0
    recent = await db.config.find({"key": "google_budget"}, {"_id": 0}).sort("date", -1).to_list(7)
    history = [{"date": d.get("date"), "searches": int(d.get("searches", 0) or 0)} for d in recent]
    cap = GOOGLE_SEARCH_DAILY_CAP
    return {
        "date": today,
        "used": used,
        "cap": cap,
        "remaining": max(0, cap - used),
        "pct": round((used / cap) * 100, 1) if cap else 0,
        "alert_pct": GOOGLE_SEARCH_ALERT_PCT,
        "alerted": bool(doc.get("alerted")) if doc else False,
        "history": history,
    }



async def build_sponsor_summary():
    """Build the (subject, html) for the sponsor performance summary email."""
    sponsors = await db.sponsors.find({}, {"_id": 0}).to_list(500)
    paying = [s for s in sponsors if s.get("sub_status") == "active"]
    active = [s for s in sponsors if s.get("active")]
    total_impressions = sum(int(s.get("impressions", 0) or 0) for s in sponsors)
    total_clicks = sum(int(s.get("clicks", 0) or 0) for s in sponsors)
    mrr = round(sum(_monthly_value(s) for s in paying), 2)
    yearly_subs = len([s for s in paying if s.get("billing_period") == "yearly"])
    arr = round(mrr * 12, 2)
    ctr = round(total_clicks / total_impressions * 100, 1) if total_impressions else 0
    month = datetime.now(timezone.utc).strftime("%B %Y")
    top = sorted(sponsors, key=lambda s: int(s.get("clicks", 0) or 0), reverse=True)[:5]
    if top and total_clicks:
        rows = "".join(
            f"<tr><td style='padding:7px 12px;border-bottom:1px solid #eee'>{i+1}. {(s.get('name') or 'Sponsor')}</td>"
            f"<td style='padding:7px 12px;border-bottom:1px solid #eee;text-align:right'>{int(s.get('clicks',0) or 0)}</td>"
            f"<td style='padding:7px 12px;border-bottom:1px solid #eee;text-align:right'>{int(s.get('impressions',0) or 0)}</td></tr>"
            for i, s in enumerate(top))
    else:
        rows = "<tr><td style='padding:7px 12px' colspan='3'>No sponsor clicks yet.</td></tr>"
    subject = f"Fork·Fate sponsor summary — {month}"
    html = (
        "<div style='font-family:Arial,sans-serif;color:#1a1a1a;max-width:560px'>"
        f"<h2 style='color:#E01E26;margin:0 0 4px'>Fork·Fate sponsor summary</h2>"
        f"<p style='margin:0 0 16px;color:#666'>{month}</p>"
        "<table style='border-collapse:collapse;width:100%;margin-bottom:18px'>"
        f"<tr><td style='padding:6px 0'>Paying subscribers</td><td style='text-align:right;font-weight:bold'>{len(paying)}</td></tr>"
        f"<tr><td style='padding:6px 0'>Annual subscribers</td><td style='text-align:right;font-weight:bold'>{yearly_subs}</td></tr>"
        f"<tr><td style='padding:6px 0'>MRR</td><td style='text-align:right;font-weight:bold'>${mrr:,.2f}</td></tr>"
        f"<tr><td style='padding:6px 0'>ARR (projected)</td><td style='text-align:right;font-weight:bold'>${arr:,.2f}</td></tr>"
        f"<tr><td style='padding:6px 0'>Active sponsors shown</td><td style='text-align:right;font-weight:bold'>{len(active)}</td></tr>"
        f"<tr><td style='padding:6px 0'>Total clicks (all-time)</td><td style='text-align:right;font-weight:bold'>{total_clicks:,}</td></tr>"
        f"<tr><td style='padding:6px 0'>Total impressions (all-time)</td><td style='text-align:right;font-weight:bold'>{total_impressions:,}</td></tr>"
        f"<tr><td style='padding:6px 0'>Click-through rate</td><td style='text-align:right;font-weight:bold'>{ctr}%</td></tr>"
        "</table>"
        "<h3 style='margin:0 0 8px'>Top sponsors by clicks</h3>"
        "<table style='border-collapse:collapse;width:100%'>"
        "<tr style='text-align:left;color:#666;font-size:13px'><th style='padding:7px 12px'>Sponsor</th>"
        "<th style='padding:7px 12px;text-align:right'>Clicks</th><th style='padding:7px 12px;text-align:right'>Impressions</th></tr>"
        f"{rows}</table>"
        "<p style='margin:18px 0 0;color:#999;font-size:12px'>Clicks &amp; impressions are all-time cumulative totals.</p>"
        "</div>"
    )
    return subject, html


@router.post("/admin/email-summary", dependencies=[Depends(require_admin)])
async def email_summary():
    """Send the sponsor performance summary email on demand."""
    subject, html = await build_sponsor_summary()
    ok = await send_email(subject, html)
    if not ok:
        raise HTTPException(status_code=503, detail="email-not-configured-or-failed")
    return {"sent": True}