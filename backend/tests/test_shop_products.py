import requests

API = "http://localhost:8001/api"


def test_shop_products_live_catalog():
    r = requests.get(f"{API}/shop/products", timeout=20)
    assert r.status_code == 200
    d = r.json()
    assert d["store"].startswith("https://fork-fate.myshopify.com")
    for p in d["items"]:
        assert p["price"] > 0 and p["images"] and p["url"].endswith(p["handle"])
    uniq = [p for p in d["items"] if not p["duplicate"]]
    assert len({p["images"][0] for p in uniq}) == len(uniq)  # one card per design
