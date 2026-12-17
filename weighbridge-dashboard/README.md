# Weighbridge Dashboard (plantation) – example

A lightweight web dashboard that plugs into an existing weighbridge system's
database. No Power BI, no licences, no external JS libraries: a small Python
server + a single HTML page. Runs on any PC on the estate/factory LAN.

![screenshot](docs/screenshot.png)

## What it shows
- **KPIs**: today's net weight, total net weight, completed trips, avg net per day,
  avg turnaround (1st → 2nd weighing), deduction %, vehicles on site now
- **Daily net weight** (IN receipts vs OUT dispatches)
- **Net weight by product** (Green Leaf, Rubber Latex, Coconut, Made Tea, Fertilizer …)
- **Vehicle arrivals by hour** (find peak queue times)
- **Top suppliers / estates** with deduction %
- **Vehicles on site now** – waiting > 45 min highlighted red
- **Recent tickets** table
- Filters: date range, direction, product, supplier/estate · auto-refresh every 30 s

## Try the demo (2 commands)
```bash
python seed_demo_data.py
```
```bash
python server.py
```
Open http://localhost:8050 (or `http://<pc-ip>:8050` from another PC/phone on the LAN).

## Plug it into your real weighbridge system
Everything is in **`config.py`**:

1. **Choose the database** – `DB_TYPE = "mssql"` (SQL Server), `"mysql"`, `"postgres"`
   or `"sqlite"`, and set the connection string. Install the driver:
   `pip install pyodbc` (SQL Server) / `pymysql` / `psycopg2-binary`.
   Use a **read-only** DB user – the dashboard never writes.
2. **Map your columns** – edit `TICKETS_QUERY` so it selects from your weighbridge
   tables and renames your columns to the names the dashboard expects
   (`ticket_no, vehicle_no, driver, supplier, division, product, direction,
   first_weight, second_weight, deduction_kg, time_in, time_out, operator, status`).
   A commented SQL Server example is included. Keep the two `?` parameters
   (start / end datetime).
3. Run `python server.py`.

Net weight is calculated as `|first_weight − second_weight| − deduction_kg`, so it
works for both receipts (gross → tare) and dispatches (tare → gross).

If your weighbridge software uses **MS Access (.mdb/.accdb)**, use `DB_TYPE="mssql"`
with an Access ODBC connection string, e.g.
`DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=C:\WB\weigh.mdb;`
and Access date syntax in the query.

## Files
| File | Purpose |
|---|---|
| `config.py` | **Plug-in point** – DB connection + column-mapping query |
| `db.py` | Database adapter (SQLite / SQL Server / MySQL / PostgreSQL) |
| `server.py` | Web server + KPI calculations (`/api/dashboard`) |
| `static/` | Dashboard page (HTML/CSS/JS, SVG charts) |
| `schema.sql`, `seed_demo_data.py` | Demo database with 60 days of sample tickets |

## Run it permanently (Windows)
Create a Task Scheduler task "At startup" running `python C:\weighbridge-dashboard\server.py`,
or use NSSM to install it as a Windows service.
