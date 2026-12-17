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

## Host on a local Windows server (LAN)
1. **Install Python 3.12** from python.org. In the installer, choose *Customize* and tick
   **"Install for all users"** and **"Add Python to environment variables"**.
2. **Copy the code** to `C:\PlantationDashboard\` so that `server.py` is in
   `C:\PlantationDashboard\weighbridge-dashboard\`.
3. **Test with demo data.** In Command Prompt:
   `cd C:\PlantationDashboard\weighbridge-dashboard`, then `python seed_demo_data.py`, then `python server.py`.
   Open http://localhost:8050 and press Ctrl+C to stop.
4. **Settings:** copy `.env.example` to `.env` and fill in the source, the API token or database connection, and the port.
5. **Open the firewall** for staff PCs. In PowerShell (run as Administrator):
   `New-NetFirewallRule -DisplayName "Plantation Dashboard" -Direction Inbound -Protocol TCP -LocalPort 8050 -Action Allow -Profile Domain,Private`
6. **Start automatically with Windows.** In Command Prompt (run as Administrator):
   `schtasks /Create /TN "Plantation Dashboard" /TR "C:\PlantationDashboard\weighbridge-dashboard\start-dashboard.bat" /SC ONSTART /RU SYSTEM /F`
   then `schtasks /Run /TN "Plantation Dashboard"`. Logs are written to `logs\server.log`.
7. **Share the link.** Run `ipconfig` to find the server's IPv4 address; staff open `http://<that-ip>:8050`.
   Ask IT for a **fixed IP**, and ideally a DNS name such as `plantation.company.local`.

To **update**, copy the new files over the old ones (keep `.env`), then run
`schtasks /End /TN "Plantation Dashboard"` and `schtasks /Run /TN "Plantation Dashboard"`.

## Host on a local Linux server
Either use Docker:
```bash
cp .env.example .env
```
Edit `.env` (source, token, and `DASHBOARD_HOST=plantation.yourcompany.lk`), then:
```bash
docker compose up -d --build
```
Caddy then serves the dashboard over HTTPS on ports 80/443. Or run `python3 server.py` as a systemd service.

## Security notes
- The dashboard has no login of its own. Keep it on the company LAN or VPN; to reach it from outside, use a
  zero-trust tunnel with company sign-in, such as Cloudflare Tunnel or Entra Application Proxy.
  Do not port-forward it to the internet.
- Use a read-only API token or database user. `.env` holds secrets, so do not share it or commit it.
- **Health check:** `GET /api/health` returns 200 when the data source can be reached.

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
| `.env.example` | Settings template: copy to `.env` |
| `start-dashboard.bat` | Windows start script (used by Task Scheduler) |
| `Dockerfile`, `docker-compose.yml` | Linux / Docker deployment |
