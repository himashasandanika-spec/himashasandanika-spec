"""
==========================  PLUG-IN POINT  ==========================
This is the ONLY file you normally change to connect the dashboard
to your real weighbridge database.

1. Pick DB_TYPE and fill in the connection settings.
2. Edit TICKETS_QUERY so it SELECTs from YOUR tables and renames your
   columns (AS ...) to the column names the dashboard expects.
   Keep the two `?` placeholders: start datetime, end datetime.
=====================================================================
"""
import os

# "sqlite" (demo), "mssql" (SQL Server via pyodbc), "mysql" (via pymysql),
# "postgres" (via psycopg2)
DB_TYPE = os.getenv("WB_DB_TYPE", "sqlite")

SQLITE_PATH = os.getenv("WB_SQLITE_PATH", os.path.join(os.path.dirname(__file__), "demo_weighbridge.db"))

# SQL Server example - most Sri Lankan weighbridge software uses MS SQL / Access
MSSQL_CONN_STR = os.getenv(
    "WB_MSSQL_CONN",
    "DRIVER={ODBC Driver 18 for SQL Server};SERVER=192.168.1.10;DATABASE=Weighbridge;"
    "UID=dashboard_ro;PWD=change_me;TrustServerCertificate=yes",
)

MYSQL = dict(host=os.getenv("WB_MYSQL_HOST", "localhost"), user="dashboard_ro",
             password=os.getenv("WB_MYSQL_PWD", ""), database="weighbridge")

POSTGRES_DSN = os.getenv("WB_PG_DSN", "dbname=weighbridge user=dashboard_ro host=localhost")

# Required output columns (names must match exactly):
#   ticket_no, vehicle_no, driver, supplier, division, product, direction,
#   first_weight, second_weight, deduction_kg, time_in, time_out, operator, status
TICKETS_QUERY = """
SELECT ticket_no, vehicle_no, driver, supplier, division, product, direction,
       first_weight, second_weight, deduction_kg, time_in, time_out, operator, status
FROM   weigh_tickets
WHERE  time_in >= ? AND time_in < ?
"""

# --- Example for a typical SQL Server weighbridge table (adjust names) ---
# TICKETS_QUERY = '''
# SELECT  t.SlipNo        AS ticket_no,
#         t.VehicleNo     AS vehicle_no,
#         t.DriverName    AS driver,
#         s.SupplierName  AS supplier,
#         t.Division      AS division,
#         p.ItemName      AS product,
#         CASE WHEN t.TransType = 'R' THEN 'IN' ELSE 'OUT' END AS direction,
#         t.FirstWeight   AS first_weight,
#         t.SecondWeight  AS second_weight,
#         ISNULL(t.Deduction, 0) AS deduction_kg,
#         CONVERT(varchar(19), t.FirstDateTime, 120)  AS time_in,
#         CONVERT(varchar(19), t.SecondDateTime, 120) AS time_out,
#         t.UserName      AS operator,
#         CASE WHEN t.IsCancelled = 1 THEN 'CANCELLED'
#              WHEN t.SecondWeight IS NULL THEN 'OPEN' ELSE 'COMPLETED' END AS status
# FROM    WeighTransactions t
# JOIN    Suppliers s ON s.SupplierID = t.SupplierID
# JOIN    Items     p ON p.ItemID     = t.ItemID
# WHERE   t.FirstDateTime >= ? AND t.FirstDateTime < ?
# '''

HOST = os.getenv("WB_HOST", "0.0.0.0")
PORT = int(os.getenv("WB_PORT", "8050"))
