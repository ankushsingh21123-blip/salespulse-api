"""SalesPulse API: small sales-analytics backend (Flask + SQLite).

Load order rows, then query revenue summaries, top products, monthly trend,
repeat-customer rate and unusual orders (z-score). Synthetic data only.
AI-assisted practice project.
"""
import os
import re
import sqlite3
import statistics
from flask import Flask, g, jsonify, request

SCHEMA = """CREATE TABLE IF NOT EXISTS orders(
  id INTEGER PRIMARY KEY, day TEXT NOT NULL, customer TEXT NOT NULL,
  product TEXT NOT NULL, qty INTEGER NOT NULL, price REAL NOT NULL)"""


def create_app(db_path=None):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path or os.environ.get("SALESPULSE_DB", "/tmp/salespulse.db")

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DB_PATH"])
            g.db.row_factory = sqlite3.Row
            g.db.execute(SCHEMA)
        return g.db

    @app.teardown_appcontext
    def close(_e):
        c = g.pop("db", None)
        if c is not None:
            c.close()

    def err(m, code=400):
        return jsonify({"error": m}), code

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "salespulse-api"})

    @app.post("/api/orders")
    def add_orders():
        rows = request.get_json(silent=True)
        if not isinstance(rows, list) or not rows or len(rows) > 1000:
            return err("send a JSON list of 1-1000 orders")
        clean = []
        for i, r in enumerate(rows):
            try:
                day, cust, prod = str(r["day"]), str(r["customer"]).strip(), str(r["product"]).strip()
                qty, price = int(r["qty"]), float(r["price"])
            except (KeyError, TypeError, ValueError):
                return err(f"row {i}: needs day, customer, product, qty, price")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) or not cust or not prod or qty <= 0 or price <= 0:
                return err(f"row {i}: invalid values")
            clean.append((day, cust, prod, qty, price))
        db().executemany("INSERT INTO orders(day,customer,product,qty,price) VALUES (?,?,?,?,?)", clean)
        db().commit()
        return jsonify({"inserted": len(clean)}), 201

    @app.get("/api/summary")
    def summary():
        r = db().execute(
            "SELECT COUNT(*) n, COALESCE(SUM(qty*price),0) rev, COUNT(DISTINCT customer) cust FROM orders").fetchone()
        n = r["n"]
        return jsonify({"orders": n, "revenue": round(r["rev"], 2), "customers": r["cust"],
                        "avg_order_value": round(r["rev"] / n, 2) if n else 0})

    @app.get("/api/top-products")
    def top_products():
        try:
            limit = max(1, min(int(request.args.get("limit", 5)), 50))
        except ValueError:
            return err("limit must be an integer")
        rows = db().execute(
            "SELECT product, SUM(qty) units, SUM(qty*price) revenue FROM orders GROUP BY product "
            "ORDER BY revenue DESC, product LIMIT ?", (limit,)).fetchall()
        return jsonify([{"product": x["product"], "units": x["units"], "revenue": round(x["revenue"], 2)} for x in rows])

    @app.get("/api/monthly")
    def monthly():
        rows = db().execute(
            "SELECT substr(day,1,7) m, SUM(qty*price) rev FROM orders GROUP BY m ORDER BY m").fetchall()
        out, prev = [], None
        for x in rows:
            rev = round(x["rev"], 2)
            growth = None if not prev else round((rev - prev) / prev * 100, 1)
            out.append({"month": x["m"], "revenue": rev, "growth_pct": growth})
            prev = rev
        return jsonify(out)

    @app.get("/api/repeat-rate")
    def repeat_rate():
        rows = db().execute("SELECT customer, COUNT(*) c FROM orders GROUP BY customer").fetchall()
        if not rows:
            return jsonify({"customers": 0, "repeat_customers": 0, "repeat_rate_pct": 0})
        rep = sum(1 for x in rows if x["c"] > 1)
        return jsonify({"customers": len(rows), "repeat_customers": rep,
                        "repeat_rate_pct": round(rep / len(rows) * 100, 1)})

    @app.get("/api/outliers")
    def outliers():
        rows = db().execute("SELECT id, customer, product, qty*price AS total FROM orders").fetchall()
        if len(rows) < 5:
            return jsonify([])
        vals = [x["total"] for x in rows]
        mu, sd = statistics.mean(vals), statistics.pstdev(vals)
        if sd == 0:
            return jsonify([])
        z = float(request.args.get("z", 2.0))
        return jsonify([{"id": x["id"], "customer": x["customer"], "product": x["product"],
                         "total": round(x["total"], 2), "z": round((x["total"] - mu) / sd, 2)}
                        for x in rows if abs((x["total"] - mu) / sd) >= z])

    return app


app = create_app()

if __name__ == "__main__":
    app.run()
