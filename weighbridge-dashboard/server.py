"""
Weighbridge dashboard server - Python standard library only (no pip needed
for the SQLite demo).

    python seed_demo_data.py   # once, creates demo_weighbridge.db
    python server.py           # open http://localhost:8050
"""
import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import config
import db

STATIC = Path(__file__).parent / "static"
FMT = "%Y-%m-%d %H:%M:%S"


def net_kg(t):
    """Net weight = |first - second| - deductions (0 while ticket is open)."""
    if t["first_weight"] is None or t["second_weight"] is None:
        return 0.0
    return max(abs(t["first_weight"] - t["second_weight"]) - (t["deduction_kg"] or 0), 0.0)


def build_dashboard(params):
    today = date.today()
    d_from = params.get("from") or (today - timedelta(days=29)).isoformat()
    d_to = params.get("to") or today.isoformat()
    product = params.get("product") or ""
    supplier = params.get("supplier") or ""
    direction = params.get("direction") or ""
    end_excl = (date.fromisoformat(d_to) + timedelta(days=1)).isoformat()

    all_rows = db.fetch_tickets(d_from + " 00:00:00", end_excl + " 00:00:00")
    filter_opts = {
        "products": sorted({r["product"] for r in all_rows}),
        "suppliers": sorted({r["supplier"] for r in all_rows}),
    }
    rows = [r for r in all_rows
            if (not product or r["product"] == product)
            and (not supplier or r["supplier"] == supplier)
            and (not direction or r["direction"] == direction)]
    valid = [r for r in rows if r["status"] != "CANCELLED"]
    done = [r for r in valid if r["status"] == "COMPLETED"]
    for r in rows:
        r["net_kg"] = round(net_kg(r), 1)

    # KPIs
    total_net = sum(r["net_kg"] for r in done)
    total_ded = sum(r["deduction_kg"] or 0 for r in done)
    turn = [(datetime.strptime(r["time_out"], FMT) - datetime.strptime(r["time_in"], FMT)).total_seconds() / 60
            for r in done if r["time_out"]]
    days = (date.fromisoformat(d_to) - date.fromisoformat(d_from)).days + 1
    today_s = today.isoformat()
    today_done = [r for r in done if r["time_in"].startswith(today_s)]

    # Daily trend (every day in range, zero-filled), split IN/OUT
    trend = {(date.fromisoformat(d_from) + timedelta(days=i)).isoformat(): {"in": 0.0, "out": 0.0, "trips": 0}
             for i in range(days)}
    for r in done:
        d = trend.get(r["time_in"][:10])
        if d is not None:
            d["in" if r["direction"] == "IN" else "out"] += r["net_kg"]
            d["trips"] += 1

    by_product, by_supplier = defaultdict(float), defaultdict(lambda: {"net": 0.0, "trips": 0, "ded": 0.0})
    hourly = [0] * 24
    for r in done:
        by_product[r["product"]] += r["net_kg"]
        s = by_supplier[r["supplier"]]
        s["net"] += r["net_kg"]; s["trips"] += 1; s["ded"] += r["deduction_kg"] or 0
    for r in valid:
        hourly[int(r["time_in"][11:13])] += 1

    on_site = sorted([r for r in rows if r["status"] == "OPEN"], key=lambda r: r["time_in"])
    recent = sorted(rows, key=lambda r: r["time_in"], reverse=True)[:25]

    return {
        "generated_at": datetime.now().strftime(FMT),
        "range": {"from": d_from, "to": d_to},
        "filters": filter_opts,
        "kpi": {
            "total_net_kg": round(total_net),
            "trips": len(done),
            "avg_net_per_day_kg": round(total_net / days) if days else 0,
            "avg_turnaround_min": round(sum(turn) / len(turn), 1) if turn else None,
            "deduction_pct": round(100 * total_ded / (total_net + total_ded), 2) if total_net else 0,
            "today_net_kg": round(sum(r["net_kg"] for r in today_done)),
            "today_trips": len(today_done),
            "on_site": len(on_site),
            "cancelled": sum(1 for r in rows if r["status"] == "CANCELLED"),
        },
        "trend": [{"date": k, **{kk: round(vv) for kk, vv in v.items()}} for k, v in trend.items()],
        "by_product": sorted(({"name": k, "net": round(v)} for k, v in by_product.items()), key=lambda x: -x["net"]),
        "by_supplier": sorted(({"name": k, "net": round(v["net"]), "trips": v["trips"],
                                "ded_pct": round(100 * v["ded"] / (v["net"] + v["ded"]), 2) if v["net"] else 0}
                               for k, v in by_supplier.items()), key=lambda x: -x["net"])[:10],
        "hourly": hourly,
        "on_site": on_site,
        "recent": recent,
    }


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(STATIC), **kw)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/dashboard":
            params = {k: v[0] for k, v in parse_qs(url.query).items()}
            try:
                body, code = json.dumps(build_dashboard(params)).encode(), 200
            except Exception as e:  # show DB / query errors in the UI
                body, code = json.dumps({"error": f"{type(e).__name__}: {e}"}).encode(), 500
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    print(f"Weighbridge dashboard on http://localhost:{config.PORT}  (DB_TYPE={config.DB_TYPE})")
    ThreadingHTTPServer((config.HOST, config.PORT), Handler).serve_forever()
