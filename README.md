# SalesPulse API

Small sales-analytics backend: Flask + SQLite. Load orders, then query revenue summary, top products, monthly trend with growth %, repeat-customer rate and unusual orders (z-score).

Built as a practice project for a data analytics internship application. AI-assisted, synthetic data only, not a production system.

Endpoints: `GET /api/health`, `POST /api/orders` (JSON list of day, customer, product, qty, price), `GET /api/summary`, `/api/top-products?limit=`, `/api/monthly`, `/api/repeat-rate`, `/api/outliers?z=`.

Run: `pip install flask pytest && python -m pytest -q && python app.py`

On the free Vercel deploy the SQLite file is in `/tmp`, so data resets when the instance recycles.
