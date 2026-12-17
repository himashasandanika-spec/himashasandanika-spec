"""
==========================  PLUG-IN POINT  ==========================
This is the ONLY file you normally change to connect the dashboard
to your real weighbridge system. Every setting can also be given as
an environment variable (see .env.example), so the same code runs on
a test PC and on the production server.

1. Pick SOURCE_TYPE:
     "sqlite"   - built-in demo database (python seed_demo_data.py)
     "api"      - the weighbridge system's read-only REST API
     "mssql" / "mysql" / "postgres" - read-only DB user on the
                  weighbridge (or reporting replica) database
2. For a database: edit PURCHASES_QUERY and CONSUMPTION_QUERY so they
   SELECT from YOUR tables and rename your columns (AS ...) to the
   names the dashboard expects. Keep the two `?` placeholders.
3. For the API: set API_BASE_URL / API_TOKEN and map the JSON field
   names in API_FIELD_MAP.
=====================================================================
"""
import os


def _load_dotenv(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")):
    """Read KEY=VALUE lines from .env next to this file (real environment variables win)."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()

SOURCE_TYPE = os.getenv("WB_SOURCE", "sqlite")

# ----------------------------------------------------------------- database
SQLITE_PATH = os.getenv("WB_SQLITE_PATH", os.path.join(os.path.dirname(__file__), "demo_weighbridge.db"))
MSSQL_CONN_STR = os.getenv(
    "WB_MSSQL_CONN",
    "DRIVER={ODBC Driver 18 for SQL Server};SERVER=192.168.1.10;DATABASE=Weighbridge;"
    "UID=dashboard_ro;PWD=change_me;TrustServerCertificate=yes",
)
MYSQL = dict(host=os.getenv("WB_MYSQL_HOST", "localhost"), user=os.getenv("WB_MYSQL_USER", "dashboard_ro"),
             password=os.getenv("WB_MYSQL_PWD", ""), database=os.getenv("WB_MYSQL_DB", "weighbridge"))
POSTGRES_DSN = os.getenv("WB_PG_DSN", "dbname=weighbridge user=dashboard_ro host=localhost")

# One row per firewood purchase (weighbridge ticket). Required columns:
#   ticket_no      slip / ticket number (unique)
#   weigh_time     'YYYY-MM-DD HH:MM:SS' of the weighing
#   vehicle_no     e.g. 'CP KA 2241'
#   supplier       supplier name
#   wood_type      Gliricidia / Mango / Own / ... (see WOOD_TYPES)
#   supply_type    Long Distance / Short Distance / Own (see SUPPLY_TYPES)
#   net_kg         net firewood weight after deductions
#   moisture_pct   moisture % measured at intake (NULL if not measured)
#   amount         value of the load in LKR
#   paid_amount    LKR paid so far (0 if unpaid)
#   payment_date   'YYYY-MM-DD' of payment (NULL if unpaid)
#   status         COMPLETED / CANCELLED
PURCHASES_QUERY = """
SELECT ticket_no, weigh_time, vehicle_no, supplier, wood_type, supply_type,
       net_kg, moisture_pct, amount, paid_amount, payment_date, status
FROM   firewood_purchases
WHERE  weigh_time >= ? AND weigh_time < ?
"""

# One row per day of boiler / plant firewood consumption: date, consumption_kg
CONSUMPTION_QUERY = """
SELECT cons_date AS date, consumption_kg
FROM   firewood_consumption
WHERE  cons_date >= ? AND cons_date < ?
"""

# --- Example for a typical SQL Server weighbridge database (adjust names) ---
# PURCHASES_QUERY = '''
# SELECT  t.SlipNo                                   AS ticket_no,
#         CONVERT(varchar(19), t.SecondDateTime, 120) AS weigh_time,
#         t.VehicleNo                                AS vehicle_no,
#         s.SupplierName                             AS supplier,
#         i.ItemName                                 AS wood_type,
#         CASE WHEN s.IsOwnPlantation = 1 THEN 'Own'
#              WHEN s.DistanceKm > 50 THEN 'Long Distance'
#              ELSE 'Short Distance' END             AS supply_type,
#         ABS(t.FirstWeight - t.SecondWeight) - ISNULL(t.Deduction, 0) AS net_kg,
#         t.MoisturePct                              AS moisture_pct,
#         t.Amount                                   AS amount,
#         ISNULL(p.PaidAmount, 0)                    AS paid_amount,
#         CONVERT(varchar(10), p.PaidDate, 120)      AS payment_date,
#         CASE WHEN t.IsCancelled = 1 THEN 'CANCELLED' ELSE 'COMPLETED' END AS status
# FROM    WeighTransactions t
# JOIN    Suppliers s ON s.SupplierID = t.SupplierID
# JOIN    Items     i ON i.ItemID     = t.ItemID
# LEFT JOIN Payments p ON p.SlipNo    = t.SlipNo
# WHERE   t.SecondDateTime >= ? AND t.SecondDateTime < ? AND t.SecondWeight IS NOT NULL
# '''

# --------------------------------------------------------------------- API
API_BASE_URL = os.getenv("WB_API_URL", "https://weighbridge.example.local/api/v1")
API_TOKEN = os.getenv("WB_API_TOKEN", "")              # read-only token; never commit it
API_AUTH_HEADER = os.getenv("WB_API_AUTH_HEADER", "Authorization")
API_AUTH_PREFIX = os.getenv("WB_API_AUTH_PREFIX", "Bearer ")
API_PURCHASES_PATH = os.getenv("WB_API_PURCHASES_PATH", "/tickets")
API_CONSUMPTION_PATH = os.getenv("WB_API_CONSUMPTION_PATH", "/consumption")   # "" if not available
API_FROM_PARAM, API_TO_PARAM = "from", "to"            # query-string names of the date range
API_TIMEOUT_S = 20
# dashboard field -> field name in the API's JSON (edit the right-hand side)
API_FIELD_MAP = {
    "ticket_no": "ticket_no", "weigh_time": "weigh_time", "vehicle_no": "vehicle_no",
    "supplier": "supplier", "wood_type": "wood_type", "supply_type": "supply_type",
    "net_kg": "net_kg", "moisture_pct": "moisture_pct", "amount": "amount",
    "paid_amount": "paid_amount", "payment_date": "payment_date", "status": "status",
    "date": "date", "consumption_kg": "consumption_kg",
}

# ------------------------------------------------------------ business rules
WOOD_TYPES = ["Gliricidia", "Mango", "Own"]                      # display order; others shown after
SUPPLY_TYPES = ["Long Distance", "Own", "Short Distance"]
# Firewood stock at the start of each year (kg), from the yearly stock count.
OPENING_STOCK_KG = {2026: 45000}

# ------------------------------------------------------------------- server
HOST = os.getenv("WB_HOST", "0.0.0.0")
PORT = int(os.getenv("WB_PORT", "8050"))
CACHE_SECONDS = int(os.getenv("WB_CACHE_SECONDS", "30"))   # protects the weighbridge from repeated reads
REFRESH_SECONDS = int(os.getenv("WB_REFRESH_SECONDS", "60"))  # browser auto-refresh
COMPANY_NAME = os.getenv("WB_COMPANY", "VIDULLANKA PLC")
COMPANY_TAGLINE = os.getenv("WB_TAGLINE", "Building on Renewable Energy Sources")
