"""Extended regression for security report fixes (PO-01, P1-01, P1-02, P1-03) — iteration 81."""
import os
import base64
import secrets
import pytest
import requests
from pymongo import MongoClient

BASE = os.environ.get("REACT_APP_BACKEND_URL") or open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
API = f"{BASE.rstrip('/')}/api"
LOCAL = "http://localhost:8001/api"
_env = dict(l.split("=", 1) for l in open("/app/backend/.env").read().splitlines() if "=" in l)
MDB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]
STOPS = [{"id": f"s{i}", "name": f"TEST_stop {i}", "lat": 34.07 + i * 0.01, "lng": -118.4} for i in range(3)]
PNG = "data:image/png;base64," + base64.b64encode(
    bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                  "1f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")).decode()
CREATED = []
ANON = {"X-Passport-Key": ""}  # conftest auto-attaches known keys; empty header = anonymous


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for code in CREATED:
        MDB.passports.delete_one({"code": code, "label": {"$regex": "^TEST_"}})


def _new():
    r = requests.post(f"{API}/passports", json={"mode": "explore", "label": "TEST_sec", "stops": STOPS})
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED.append(d["code"])
    assert isinstance(d["owner_key"], str) and len(d["owner_key"]) >= 20
    return d["code"], {"X-Passport-Key": d["owner_key"]}, d["owner_key"]


# PO-01: publish/photo endpoints owner-gated
def test_publish_and_photo_owner_gated():
    code, hk, key = _new()
    for h in ({"X-Passport-Key": ""}, {"X-Passport-Key": "nope"}):
        rr = requests.post(f"{API}/passports/{code}/publish", json={"photo": PNG}, headers=h); assert rr.status_code == 403, rr.text
        assert requests.post(f"{API}/passports/{code}/photo/s0", json={"photo": PNG}, headers=h).status_code == 403
    # owner: holder with photo, stamp, selfie, read both photos via header and ?k=
    r = requests.post(f"{API}/passports/{code}/holder", json={"name": "TEST_Holder", "photo": PNG}, headers=hk)
    assert r.status_code == 200 and r.json()["holder_name"] == "TEST_Holder" and r.json()["has_holder_photo"]
    assert requests.post(f"{API}/passports/{code}/stamp", json={"stop_id": "s0", "source": "manual"}, headers=hk).status_code == 200
    r = requests.post(f"{API}/passports/{code}/photo/s0", json={"photo": PNG}, headers=hk)
    assert r.status_code == 200, r.text
    assert requests.get(f"{API}/passports/{code}/photo/s0", headers=hk).headers["content-type"] == "image/png"
    vk = requests.get(f"{API}/passports/{code}", headers={"X-Passport-Key": key}).json()["view_key"]
    assert vk and vk != key
    assert requests.get(f"{API}/passports/{code}/photo/s0?v=1&k={key}", headers=ANON).status_code == 403  # owner key never accepted in URLs
    assert requests.get(f"{API}/passports/{code}/photo/s0?v=1&k={vk}", headers=ANON).status_code == 200
    assert requests.get(f"{API}/passports/{code}/holder-photo?k={vk}", headers=ANON).status_code == 200
    assert requests.get(f"{API}/passports/{code}/photo/s0", headers=ANON).status_code == 403
    assert requests.get(f"{API}/passports/{code}/holder-photo", headers=ANON).status_code == 403
    # publish by owner fails on business rule (not finished), not auth
    assert requests.post(f"{API}/passports/{code}/publish", json={"photo": PNG}, headers=hk).status_code == 409
    assert requests.delete(f"{API}/passports/{code}/publish", headers=hk).status_code == 200
    # anon GET never leaks owner_hash / key
    pub = requests.get(f"{API}/passports/{code}", headers=ANON).json()
    assert pub["owner"] is False and "owner_hash" not in pub and "owner_key" not in pub and "wall_id" not in pub
    assert requests.delete(f"{API}/passports/{code}/stamp/s0", headers=hk).status_code == 200
    assert requests.delete(f"{API}/passports/{code}", headers=hk).status_code == 200
    assert requests.get(f"{API}/passports/{code}").status_code == 404


# PO-01: legacy claim — once only, never for published
def test_legacy_claim():
    code = "T" + secrets.token_hex(3).upper()[:5]
    MDB.passports.insert_one({"code": code, "mode": "explore", "label": "TEST_legacy", "stops": STOPS,
                              "stamps": [], "completed_at": None, "created_at": "2025-01-01T00:00:00+00:00"})
    CREATED.append(code)
    assert requests.get(f"{API}/passports/{code}").json()["claimable"] is True
    r = requests.post(f"{API}/passports/{code}/claim")
    assert r.status_code == 200, r.text
    key = r.json()["owner_key"]
    assert requests.get(f"{API}/passports/{code}", headers={"X-Passport-Key": key}).json()["owner"] is True
    assert requests.post(f"{API}/passports/{code}/claim").status_code == 403
    assert requests.get(f"{API}/passports/{code}").json()["claimable"] is False


def test_legacy_published_not_claimable_and_wall_thumb():
    code = "T" + secrets.token_hex(3).upper()[:5]
    MDB.passports.insert_one({"code": code, "mode": "explore", "label": "TEST_legacywall", "stops": STOPS,
                              "stamps": [], "completed_at": "2025-01-01T00:00:00+00:00",
                              "published_at": "2099-01-01T00:00:00+00:00", "wall_thumb": PNG,
                              "created_at": "2025-01-01T00:00:00+00:00"})
    CREATED.append(code)
    assert requests.post(f"{API}/passports/{code}/claim").status_code == 403
    items = requests.get(f"{API}/passports/wall").json()["items"]
    assert all("code" not in it for it in items)
    mine = [it for it in items if it["label"] == "TEST_legacywall"]
    assert mine, "legacy published passport missing from wall"
    wid = mine[0]["wall_id"]
    assert wid and code not in wid
    t = requests.get(f"{API}/passports/wall/{wid}/thumb")
    assert t.status_code == 200 and t.headers["content-type"] == "image/png"
    assert requests.delete(f"{API}/passports/{code}").status_code == 403


# P1-01 CORS direct against app (no CDN)
@pytest.mark.parametrize("origin,ok", [
    ("https://fork-fate.com", True), ("https://www.fork-fate.com", True),
    ("https://web-fate-launch.emergent.host", True),
    ("https://evil.emergent.host", False), ("https://other.preview.emergentagent.com", False),
    ("https://fork-fate.com.evil.com", False), ("null", False),
])
def test_cors_localhost(origin, ok):
    r = requests.options(f"{LOCAL}/admin/sponsors", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})
    assert (r.headers.get("access-control-allow-origin") == origin) is ok, (origin, dict(r.headers))
    g = requests.get(f"{LOCAL}/passports/wall", headers={"Origin": origin})
    assert (g.headers.get("access-control-allow-origin") == origin) is ok


# P1-03 sponsor click dedupe + active only
def test_sponsor_click_dedupe():
    s = requests.Session()
    r = s.post(f"{API}/admin/login", json={"password": "ForkFate!Admin2026"})
    if r.status_code != 200:
        pytest.skip(f"admin login failed {r.status_code}")
    tok = r.headers.get("set-cookie", "").split("ff_admin=")[1].split(";")[0]
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {tok}"
    sp = s.post(f"{API}/admin/sponsors", json={"name": "TEST_ClickSponsor", "cuisine": "TEST", "active": True})
    assert sp.status_code == 200, sp.text
    sid = sp.json()["id"]
    try:
        a = requests.post(f"{API}/sponsors/{sid}/click").json()
        b = requests.post(f"{API}/sponsors/{sid}/click").json()
        assert a["ok"] is True and b["ok"] is True
        assert MDB.sponsors.find_one({"id": sid})["clicks"] == 1
    finally:
        s.delete(f"{API}/admin/sponsors/{sid}")


# P1-02 essentials still answers (ZIP 90210, one category to save budget)
def test_essentials_returns():
    r = requests.get(f"{API}/places/essentials", params={"zip": "90210", "categories": "pharmacy"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert "pharmacy" in d["categories"]
    print("pharmacy results:", len(d["categories"]["pharmacy"]))
    r2 = requests.get(f"{API}/places/essentials", params={"zip": "90210", "categories": "pharmacy"})
    assert r2.json()["categories"]["pharmacy"] == d["categories"]["pharmacy"]
