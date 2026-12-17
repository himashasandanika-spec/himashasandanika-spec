# Plantation Dashboard – firewood purchasing, stock & payments

A browser dashboard for the plantation weighbridge system, built to the approved
design. It is **read-only**: it only reads from the weighbridge API or database
and never writes back.

![screenshot](docs/screenshot.png)

**No installs, no licences, no external JavaScript libraries.** The server uses
only the Python standard library, and charts are drawn as SVG in the browser.

## Pages
| Page | What it shows |
|---|---|
| **Overview** | Last-date purchasing by wood type (Gliricidia / Mango / Own) · last-date supply by distance (kg, %) · payment made vs outstanding · last-date consumption & stock balance · last-date moisture % and monthly moisture trend · monthly stock in vs consumption · monthly payments · payment summary of unpaid loads (with total) · annual consumption / stock in / outstanding |
| **Suppliers** | Intake by wood type, top-10 suppliers, a supplier performance table (loads, kg, moisture, amount, paid, outstanding) |
| **Payments** | Paid vs outstanding, monthly payments, every ticket with status filter & search |
| **Stocks & Consumption** | Opening, in, consumed, balance (and days of cover), daily in vs consumption, balance trend, monthly stock report |

Common to all pages: a year selector, auto-refresh every 60 s, a "last synced" note in the sidebar,
sortable tables, CSV export (opens in Excel), and a layout that works on phones and tablets.

## Try the demo
```bash
python seed_demo_data.py
```
```bash
python server.py
```
Open http://localhost:8050, or `http://<server-ip>:8050` from any PC or phone on the LAN.

## Connect it to the real weighbridge system
Everything is in **`config.py`**. Each setting can also be set as an environment variable (see `.env.example`).

### Option A – weighbridge REST API (`WB_SOURCE=api`)
1. Set `WB_API_URL` and `WB_API_TOKEN` (a read-only token).
2. The dashboard calls `GET {WB_API_URL}/tickets?from=YYYY-MM-DD&to=YYYY-MM-DD`
   (and `/consumption` with the same parameters). The response may be a JSON list, or
   `{"data": [...], "next": "<url of next page>"}`.
3. Edit `API_FIELD_MAP` in `config.py` so it maps each dashboard field to the API's own JSON field
   names. For example, `"ticket_no": "SlipNo"`.

### Option B – read-only database user (`WB_SOURCE=mssql|mysql|postgres`)
1. Set the connection string and install the driver (`pip install pyodbc`, `pymysql` or `psycopg2-binary`).
2. Edit `PURCHASES_QUERY` and `CONSUMPTION_QUERY` so they select from your tables and rename your columns
   to the expected names. A commented SQL Server example is included. Keep the two `?` placeholders.

### Fields the dashboard needs
**Purchases** (one row per weighbridge ticket): `ticket_no, weigh_time, vehicle_no, supplier, wood_type,
supply_type, net_kg, moisture_pct, amount, paid_amount, payment_date, status`

**Consumption** (one row per day): `date, consumption_kg`

If payments or consumption live in a different system (for example the finance ERP), expose them through
the same API, or a database view that joins them, so the dashboard still makes a single read.

### Business settings
- `WOOD_TYPES` and `SUPPLY_TYPES`: the order of the tiles and rows.
- `OPENING_STOCK_KG`: the stock count at 1 January of each year. The stock balance is
  opening stock + purchases − consumption.

## Calculations
| KPI | Formula |
|---|---|
| Last date | Latest date with a completed purchase in the selected year |
| Supply % | That day's kg for the supply type ÷ that day's total kg |
| Moisture % | Average weighted by net kg |
| Payment made / outstanding | Σ paid_amount / Σ (amount − paid_amount) for the year's tickets |
| Status | Paid (nothing outstanding) · Partial (some paid) · Pending (nothing paid) |
| Stock balance | Opening stock + Σ net_kg − Σ consumption_kg up to the last date |

Cancelled or void tickets are excluded everywhere.

## Deploy for employees
**On a Windows PC or server on the LAN:** install Python 3.10+, copy this folder, set the variables,
and run `python server.py` as a service, either with NSSM or as a Task Scheduler task set to "At startup".

**On a Linux server with Docker (recommended):**
```bash
cp .env.example .env
```
Edit `.env` (source, token, and `DASHBOARD_HOST=plantation.yourcompany.lk`), then:
```bash
docker compose up -d --build
```
Caddy serves the dashboard over HTTPS with an automatic certificate. To give staff outside the office
access, use the company VPN or a zero-trust tunnel such as Cloudflare Tunnel or Entra Application Proxy,
which also adds company sign-in. Do not open the port directly to the internet: the dashboard has no
login of its own.

**Health check:** `GET /api/health` returns 200 when the data source can be reached, so it can be
plugged into uptime monitoring.

## Files
| File | Purpose |
|---|---|
| `config.py` | **Plug-in point**: data source, field mapping, business settings |
| `source.py` | Read-only adapters (REST API with pagination, SQL Server, MySQL, PostgreSQL, SQLite) and a 30 s cache |
| `metrics.py` | All KPI calculations (pure functions) |
| `server.py` | Web server and JSON API: `/api/overview`, `/api/suppliers`, `/api/payments`, `/api/stock` |
| `static/` | Dashboard page (HTML, CSS, JS, SVG charts). Replace `static/img/logo.svg` with the official logo |
| `schema.sql`, `seed_demo_data.py` | Demo database |
| `tests/` | `python -m pytest tests` |
| `Dockerfile`, `docker-compose.yml`, `.env.example` | Deployment |
