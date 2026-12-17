"""Run with:  python -m pytest tests"""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
import metrics  # noqa: E402
import source  # noqa: E402


def P(ticket, t, kg, wood="Gliricidia", supply="Long Distance", amount=None, paid=0, moist=20.0, status="COMPLETED",
      pay_date=None, vehicle="CP KA 2241", supplier="S1"):
    return source.normalise_purchase(dict(ticket_no=ticket, weigh_time=t, vehicle_no=vehicle, supplier=supplier,
                                          wood_type=wood, supply_type=supply, net_kg=kg, moisture_pct=moist,
                                          amount=kg * 15 if amount is None else amount, paid_amount=paid,
                                          payment_date=pay_date, status=status))


PURCHASES = [
    P("1", "2026-03-02 08:00:00", 2000, paid=30000, pay_date="2026-03-20"),
    P("2", "2026-03-03 09:00:00", 1000, wood="Mango", supply="Short Distance", moist=30),
    P("3", "2026-03-03 10:00:00", 3000, wood="Own", supply="Own", moist=10, paid=20000),
    P("4", "2026-03-03 11:00:00", 9999, status="CANCELLED"),
    P("5", "2025-12-31 11:00:00", 5000),  # other year: ignored
]
CONSUMPTION = [{"date": "2026-03-02", "consumption_kg": 1500}, {"date": "2026-03-03", "consumption_kg": 2500}]


def setup_module():
    config.OPENING_STOCK_KG = {2026: 1000}


def test_overview_last_date_kpis():
    o = metrics.overview(PURCHASES, CONSUMPTION, 2026)
    assert o["last_update"] == "2026-03-03"
    assert {t["name"]: t["kg"] for t in o["purchasing_by_type"]} == {"Gliricidia": 0, "Mango": 1000, "Own": 3000}
    sup = {s["name"]: s["pct"] for s in o["supply_by_distance"]}
    assert sup == {"Long Distance": 0, "Own": 75.0, "Short Distance": 25.0}
    assert o["moisture"]["last_pct"] == 15.0          # weighted by kg: (1000*30 + 3000*10) / 4000
    assert o["stock"] == {"last_consumption": 2500, "balance": 1000 + 6000 - 4000}


def test_payments_and_cancelled_excluded():
    o = metrics.overview(PURCHASES, CONSUMPTION, 2026)
    assert o["payment"] == {"made": 50000, "outstanding": 0 + 15000 + 25000}
    assert [p["status"] for p in o["pending"]] == ["Pending", "Partial"]
    assert o["annual"] == {"consumption": 4000, "stock_in": 6000, "outstanding": 40000}
    assert o["monthly"][0]["payment_made"] == 50000


def test_other_pages():
    s = metrics.suppliers(PURCHASES, CONSUMPTION, 2026)
    assert s["suppliers"][0]["kg"] == 6000 and s["suppliers"][0]["trips"] == 3
    p = metrics.payments(PURCHASES, CONSUMPTION, 2026)
    assert p["counts"] == {"Paid": 1, "Pending": 1, "Partial": 1}
    st = metrics.stock(PURCHASES, CONSUMPTION, 2026)
    assert st["monthly"] == [{"month": "2026-03", "stock_in": 6000, "consumption": 4000,
                              "closing_balance": 3000, "moisture_pct": 16.67}]


def test_empty_year():
    o = metrics.overview([], [], 2030)
    assert o["last_update"] is None and o["monthly"] == [] and o["pending"] == []


def test_rest_api_source_with_pagination_and_field_map(monkeypatch):
    seen = []

    class Fake(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append((self.path, self.headers.get("Authorization")))
            port = self.server.server_address[1]
            if self.path.startswith("/tickets") and "page=2" not in self.path:
                body = {"data": [{"SlipNo": "A1", "Time": "2026-05-01T10:00:00", "Kg": "2500", "Status": "Completed"}],
                        "next": f"http://127.0.0.1:{port}/tickets?page=2"}
            elif self.path.startswith("/tickets"):
                body = {"data": [{"SlipNo": "A2", "Time": "2026-05-02T10:00:00", "Kg": 100, "Status": "VOID"}]}
            else:
                body = [{"date": "2026-05-01", "consumption_kg": 700}]
            data = json.dumps(body).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(config, "SOURCE_TYPE", "api")
    monkeypatch.setattr(config, "API_BASE_URL", f"http://127.0.0.1:{srv.server_address[1]}")
    monkeypatch.setattr(config, "API_TOKEN", "secret")
    monkeypatch.setattr(config, "API_FIELD_MAP", {**config.API_FIELD_MAP, "ticket_no": "SlipNo",
                                                  "weigh_time": "Time", "net_kg": "Kg", "status": "Status"})
    source._cache.clear()
    purchases, consumption = source.fetch("2026-01-01", "2027-01-01")
    srv.shutdown()
    assert [(p["ticket_no"], p["weigh_time"], p["net_kg"], p["status"]) for p in purchases] == [
        ("A1", "2026-05-01 10:00:00", 2500.0, "COMPLETED"), ("A2", "2026-05-02 10:00:00", 100.0, "CANCELLED")]
    assert consumption == [{"date": "2026-05-01", "consumption_kg": 700.0}]
    assert seen[0] == ("/tickets?from=2026-01-01&to=2027-01-01", "Bearer secret")
