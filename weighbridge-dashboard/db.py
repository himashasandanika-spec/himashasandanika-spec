"""Database adapter: runs config.TICKETS_QUERY on the configured database."""
import sqlite3
import config


def _connect():
    t = config.DB_TYPE
    if t == "sqlite":
        return sqlite3.connect(config.SQLITE_PATH), "?"
    if t == "mssql":
        import pyodbc  # pip install pyodbc
        return pyodbc.connect(config.MSSQL_CONN_STR), "?"
    if t == "mysql":
        import pymysql  # pip install pymysql
        return pymysql.connect(**config.MYSQL), "%s"
    if t == "postgres":
        import psycopg2  # pip install psycopg2-binary
        return psycopg2.connect(config.POSTGRES_DSN), "%s"
    raise ValueError(f"Unknown DB_TYPE {t!r}")


def fetch_tickets(start: str, end: str) -> list[dict]:
    """Return tickets with time_in in [start, end) as a list of dicts."""
    conn, placeholder = _connect()
    try:
        sql = config.TICKETS_QUERY.replace("?", placeholder)
        cur = conn.cursor()
        cur.execute(sql, (start, end))
        cols = [c[0].lower() for c in cur.description]
        rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        conn.close()
    for r in rows:  # normalise types coming from different drivers
        for k in ("time_in", "time_out"):
            if r.get(k) is not None:
                r[k] = str(r[k])[:19]
        for k in ("first_weight", "second_weight", "deduction_kg"):
            r[k] = float(r[k]) if r.get(k) is not None else None
    return rows
