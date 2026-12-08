# closes_at field on /api/places/search (crawl "closing soon" alerts) - iteration 85
import os
from datetime import datetime
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
if not BASE_URL:
    for line in open("/app/frontend/.env"):
        if line.startswith("REACT_APP_BACKEND_URL="):
            BASE_URL = line.split("=", 1)[1].strip().rstrip("/")
API = f"{BASE_URL}/api"


def _check_closes_at(rows):
    for r in rows:
        assert "closes_at" in r, r.get("name")
        v = r["closes_at"]
        if v is not None:
            assert isinstance(v, str)
            datetime.fromisoformat(v.replace("Z", "+00:00"))


def test_curated_has_closes_at_field():
    r = requests.post(f"{API}/places/search", json={"cuisines": [], "price_levels": []}, timeout=30)
    assert r.status_code == 200
    d = r.json()
    assert len(d["restaurants"]) > 0
    _check_closes_at(d["restaurants"])


@pytest.mark.parametrize("cat,cuisine", [("desserts", "Chocolate"), ("shops", "Christmas Market")])
def test_google_has_closes_at(cat, cuisine):
    r = requests.post(f"{API}/places/search", json={"zip_code": "10001", "category": cat, "cuisines": [cuisine], "price_levels": []}, timeout=40)
    assert r.status_code == 200, r.text
    d = r.json()
    print(cat, cuisine, d.get("source"), len(d["restaurants"]), [x.get("closes_at") for x in d["restaurants"][:5]])
    _check_closes_at(d["restaurants"])
