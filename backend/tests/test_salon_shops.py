# Salon / barber / spa chips under Shops category + walk-in query (iteration 83)
import os
import sys
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
if not BASE_URL:
    with open("/app/frontend/.env") as f:
        for line in f:
            if line.startswith("REACT_APP_BACKEND_URL="):
                BASE_URL = line.split("=", 1)[1].strip().rstrip("/")

sys.path.insert(0, "/app/backend")

HINTS = {
    "Barber Shop": ("barber",),
    "Hair Salon": ("hair", "salon", "beauty", "barber"),
    "Nail Salon": ("nail",),
    "Day Spa": ("spa",),
    "Massage": ("massage", "spa"),
}
BAD = ("restaurant", "bar_and_grill", "pub", "night_club", "cafe", "coffee")


# Unit: walk-in query steering
def test_build_text_query_walkins():
    from routes.places import _build_text_query
    assert _build_text_query("shops", ["Barber Shop"], True).endswith("walk-ins welcome")
    assert _build_text_query("shops", ["Nail Salon", "Massage"], True).endswith("walk-ins welcome")
    assert "walk-ins" not in _build_text_query("shops", ["Barber Shop"], False)
    assert "walk-ins" not in _build_text_query("shops", ["Barber Shop", "Antiques"], True)
    assert "walk-ins" not in _build_text_query("food", ["Italian"], True)


# Unit: barber_shop primaryType not dropped by _NON_SHOP_TYPES ("bar" substring)
def test_barber_not_filtered():
    from routes.places import _place_to_result, PlacesSearchRequest
    req = PlacesSearchRequest(zip_code="90210", category="shops", cuisines=["Barber Shop"])
    p = {"displayName": {"text": "Joe's Barber"}, "primaryType": "barber_shop",
         "location": {"latitude": 34.09, "longitude": -118.40}}
    assert _place_to_result(p, req, 34.09, -118.40, "Barber Shop") is not None
    p2 = dict(p, primaryType="bar", displayName={"text": "Some Bar"})
    assert _place_to_result(p2, req, 34.09, -118.40, "Barber Shop") is None


@pytest.mark.parametrize("cuisine", list(HINTS.keys()))
def test_salon_search_live(cuisine):
    r = requests.post(f"{BASE_URL}/api/places/search", json={
        "zip_code": "90210", "category": "shops", "cuisines": [cuisine], "radius_miles": 10}, timeout=60)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d.get("source") == "google", d.get("source")
    rs = d.get("restaurants") or []
    assert len(rs) > 0
    names = [(x.get("name"), x.get("cuisine"), x.get("primary_type") or x.get("type")) for x in rs]
    print(cuisine, names[:8])
    for x in rs:
        assert x.get("category") == "shops"
