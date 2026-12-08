import pytest
from app import create_app


@pytest.fixture()
def c(tmp_path):
    return create_app(str(tmp_path / "t.db")).test_client()


def o(day, cust, prod, qty, price):
    return {"day": day, "customer": cust, "product": prod, "qty": qty, "price": price}


DATA = [o("2026-01-05", "a", "pen", 10, 2), o("2026-01-20", "b", "book", 2, 15),
        o("2026-02-03", "a", "book", 1, 15), o("2026-02-10", "c", "pen", 5, 2),
        o("2026-02-11", "d", "pen", 4, 2), o("2026-02-12", "e", "lamp", 40, 25)]


def test_health(c):
    assert c.get("/api/health").get_json()["status"] == "ok"


def test_insert_and_summary(c):
    assert c.post("/api/orders", json=DATA).status_code == 201
    s = c.get("/api/summary").get_json()
    assert s["orders"] == 6 and s["customers"] == 5
    assert s["revenue"] == 20 + 30 + 15 + 10 + 8 + 1000


def test_validation(c):
    assert c.post("/api/orders", json=[]).status_code == 400
    assert c.post("/api/orders", json=[o("bad", "a", "p", 1, 1)]).status_code == 400
    assert c.post("/api/orders", json=[o("2026-01-01", "a", "p", 0, 1)]).status_code == 400
    assert c.post("/api/orders", json=[{"day": "2026-01-01"}]).status_code == 400


def test_top_products(c):
    c.post("/api/orders", json=DATA)
    top = c.get("/api/top-products?limit=2").get_json()
    assert [t["product"] for t in top] == ["lamp", "book"]
    assert c.get("/api/top-products?limit=x").status_code == 400


def test_monthly_growth(c):
    c.post("/api/orders", json=DATA)
    m = c.get("/api/monthly").get_json()
    assert m[0]["growth_pct"] is None
    assert m[1]["revenue"] == 1033 and m[1]["growth_pct"] == round((1033 - 50) / 50 * 100, 1)


def test_repeat_rate(c):
    assert c.get("/api/repeat-rate").get_json()["repeat_rate_pct"] == 0
    c.post("/api/orders", json=DATA)
    assert c.get("/api/repeat-rate").get_json()["repeat_rate_pct"] == 20.0


def test_outliers(c):
    c.post("/api/orders", json=DATA)
    out = c.get("/api/outliers").get_json()
    assert len(out) == 1 and out[0]["customer"] == "e"


def test_empty_summary(c):
    assert c.get("/api/summary").get_json()["avg_order_value"] == 0
