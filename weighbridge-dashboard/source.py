"""Read-only data source adapters: SQL databases or the weighbridge REST API.

Both return plain dicts with the field names documented in config.py, so the
rest of the dashboard does not care where the data came from.
"""
import json
import sqlite3
import time
import urllib.parse
import urllib.request
from threading import Lock

import config

PURCHASE_FIELDS = ("ticket_no", "weigh_time", "vehicle_no", "supplier", "wood_type", "supply_type", "net_kg",
                   "moisture_pct", "amount", "paid_amount", "payment_date", "status")
CONSUMPTION_FIELDS = ("date", "consumption_kg")


# ------------------------------------------------------------------ SQL
def _connect():
    t = config.SOURCE_TYPE
    if t == "sqlite":
        # mode=ro: the dashboard can never write to the database
        return sqlite3.connect(f"file:{config.SQLITE_PATH}?mode=ro", uri=True), "?"
    if t == "mssql":
        import pyodbc  # pip install pyodbc
        return pyodbc.connect(config.MSSQL_CONN_STR, readonly=True), "?"
    if t == "mysql":
        import pymysql  # pip install pymysql
        return pymysql.connect(**config.MYSQL), "%s"
    if t == "postgres":
        import psycopg2  # pip install psycopg2-binary
        conn = psycopg2.connect(config.POSTGRES_DSN)
        conn.set_session(readonly=True)
        return conn, "%s"
    raise ValueError(f"Unknown SOURCE_TYPE {t!r}")


def _sql(query: str, start: str, end: str) -> list[dict]:
    conn, placeholder = _connect()
    try:
        cur = conn.cursor()
        cur.execute(query.replace("?", placeholder), (start, end))
        cols = [c[0].lower() for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        conn.close()


# ------------------------------------------------------------------ API
def _api(path: str, start: str, end: str) -> list[dict]:
    """GET {base}{path}?from=..&to=.. ; follows `next` links for pagination.

    Accepts a JSON list, or an object with the rows in `data`/`items`/`results`
    and an optional `next` URL.
    """
    url = config.API_BASE_URL.rstrip("/") + path + "?" + urllib.parse.urlencode(
        {config.API_FROM_PARAM: start, config.API_TO_PARAM: end})
    rows, pages = [], 0
    while url and pages < 1000:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        if config.API_TOKEN:
            req.add_header(config.API_AUTH_HEADER, config.API_AUTH_PREFIX + config.API_TOKEN)
        with urllib.request.urlopen(req, timeout=config.API_TIMEOUT_S) as res:
            body = json.load(res)
        if isinstance(body, list):
            rows += body
            break
        rows += body.get("data") or body.get("items") or body.get("results") or []
        url, pages = body.get("next"), pages + 1
    fmap = config.API_FIELD_MAP
    return [{k: r.get(fmap.get(k, k)) for k in PURCHASE_FIELDS + CONSUMPTION_FIELDS} for r in rows]


# ------------------------------------------------------------ normalise
def _num(v, default=0.0):
    try:
        return float(v) if v is not None and v != "" else default
    except (TypeError, ValueError):
        return default


def normalise_purchase(r: dict) -> dict:
    status = str(r.get("status") or "COMPLETED").upper()
    return {
        "ticket_no": str(r.get("ticket_no") or ""),
        "weigh_time": str(r.get("weigh_time") or "").replace("T", " ")[:19],
        "vehicle_no": str(r.get("vehicle_no") or "").strip(),
        "supplier": str(r.get("supplier") or "Unknown").strip(),
        "wood_type": str(r.get("wood_type") or "Other").strip(),
        "supply_type": str(r.get("supply_type") or "Other").strip(),
        "net_kg": _num(r.get("net_kg")),
        "moisture_pct": _num(r.get("moisture_pct"), None),
        "amount": _num(r.get("amount")),
        "paid_amount": _num(r.get("paid_amount")),
        "payment_date": str(r["payment_date"])[:10] if r.get("payment_date") else None,
        "status": "CANCELLED" if status.startswith(("CANCEL", "VOID")) else "COMPLETED",
    }


def normalise_consumption(r: dict) -> dict:
    return {"date": str(r.get("date") or "")[:10], "consumption_kg": _num(r.get("consumption_kg"))}


# ------------------------------------------------------------ public API
_cache: dict = {}
_lock = Lock()


def fetch(start: str, end: str) -> tuple[list[dict], list[dict]]:
    """(purchases, consumption) for dates in [start, end), cached CACHE_SECONDS."""
    key = (config.SOURCE_TYPE, start, end)
    with _lock:
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < config.CACHE_SECONDS:
            return hit[1]
        if config.SOURCE_TYPE == "api":
            purchases = _api(config.API_PURCHASES_PATH, start, end)
            consumption = _api(config.API_CONSUMPTION_PATH, start, end) if config.API_CONSUMPTION_PATH else []
        else:
            purchases = _sql(config.PURCHASES_QUERY, start + " 00:00:00", end + " 00:00:00")
            consumption = _sql(config.CONSUMPTION_QUERY, start, end)
        data = ([normalise_purchase(r) for r in purchases],
                [normalise_consumption(r) for r in consumption])
        if len(_cache) > 8:
            _cache.clear()
        _cache[key] = (time.time(), data)
        return data
