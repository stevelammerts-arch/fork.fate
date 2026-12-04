"""Security report fixes: PO-01 passport ownership, P1-01 CORS, P1-02 Google budget, P1-03 clicks/check-ins."""
import os
import requests

BASE = os.environ.get("REACT_APP_BACKEND_URL") or open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
API = f"{BASE}/api"
STOPS = [{"id": f"s{i}", "name": f"TEST stop {i}", "lat": 34.07 + i * 0.01, "lng": -118.4} for i in range(3)]


def _new_passport():
    r = requests.post(f"{API}/passports", json={"mode": "explore", "label": "", "stops": STOPS})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["code"] and d["owner_key"]
    return d["code"], d["owner_key"]


def test_passport_writes_need_owner_key():
    code, key = _new_passport()
    hk = {"X-Passport-Key": key}
    bad = {"X-Passport-Key": "wrong"}
    anon = {"X-Passport-Key": ""}
    assert requests.get(f"{API}/passports/{code}", headers=anon).json()["owner"] is False
    assert requests.get(f"{API}/passports/{code}", headers=hk).json()["owner"] is True
    for h in (anon, bad):
        assert requests.post(f"{API}/passports/{code}/stamp", json={"stop_id": "s0", "source": "manual"}, headers=h).status_code == 403
        assert requests.post(f"{API}/passports/{code}/holder", json={"name": "x"}, headers=h).status_code == 403
        assert requests.delete(f"{API}/passports/{code}/publish", headers=h).status_code == 403
        assert requests.delete(f"{API}/passports/{code}/stamp/s0", headers=h).status_code == 403
        assert requests.get(f"{API}/passports/{code}/photo/s0", headers=h).status_code == 403
        assert requests.get(f"{API}/passports/{code}/holder-photo", headers=h).status_code == 403
        assert requests.delete(f"{API}/passports/{code}", headers=h).status_code == 403
    # new passports already have an owner -> cannot be claimed
    assert requests.post(f"{API}/passports/{code}/claim", headers=anon).status_code == 403
    r = requests.post(f"{API}/passports/{code}/stamp", json={"stop_id": "s0", "source": "manual"}, headers=hk)
    assert r.status_code == 200 and r.json()["owner"] is True
    vk = requests.get(f"{API}/passports/{code}", headers=hk).json()["view_key"]
    assert requests.get(f"{API}/passports/{code}/photo/s0?k={vk}", headers=anon).status_code == 404  # authorised, just no photo
    assert requests.delete(f"{API}/passports/{code}", headers=hk).status_code == 200


def test_wall_never_exposes_code():
    items = requests.get(f"{API}/passports/wall").json()["items"]
    for it in items:
        assert "code" not in it and it["wall_id"]
    assert requests.get(f"{API}/passports/wall/doesnotexist/thumb").status_code == 404


def test_cors_rejects_sibling_apps():
    for origin, ok in [("https://fork-fate.com", True), ("https://evil.emergent.host", False),
                       ("https://other.preview.emergentagent.com", False), ("https://evil.fork-fate.com", False)]:
        r = requests.options(f"{API}/admin/sponsors", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})
        assert (r.headers.get("access-control-allow-origin") == origin) is ok, origin


def test_legacy_click_route_removed_and_click_dedupes():
    assert requests.post(f"{API}/track/sponsor-click", json={"sponsor_id": "x"}).status_code in (404, 405)
    r1 = requests.post(f"{API}/sponsors/not-a-sponsor/click").json()
    assert r1["ok"] is False


def test_checkins_bound_to_real_crawl_stops():
    assert requests.post(f"{API}/crawls/NOPE0000/checkin", json={"stop_id": "s0", "source": "gps", "lat": 34.07, "lng": -118.4}).status_code == 404
    code = requests.post(f"{API}/crawls", json={"mode": "bars", "label": "", "stops": STOPS}).json()["code"]
    url = f"{API}/crawls/{code}/checkin"
    assert requests.post(url, json={"stop_id": "zzz", "source": "gps", "lat": 34.07, "lng": -118.4}).status_code == 400
    assert requests.post(url, json={"stop_id": "s0", "source": "gps", "lat": 40.0, "lng": -100.0}).status_code == 409
    assert requests.post(url, json={"stop_id": "s0", "source": "gps"}).status_code == 400
    assert requests.post(url, json={"stop_id": "s0", "source": "gps", "lat": 34.0705, "lng": -118.4}).status_code == 200
    assert requests.post(url, json={"stop_id": "s1", "source": "manual"}).status_code == 200
    # a scripted run "arriving" at the next stop seconds later is rejected
    assert requests.post(url, json={"stop_id": "s1", "source": "gps", "lat": 34.08, "lng": -118.4}).status_code == 429
