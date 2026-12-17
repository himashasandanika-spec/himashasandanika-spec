"""
Plantation dashboard server - Python standard library only (no pip needed
for the SQLite demo or the REST API source).

    python seed_demo_data.py   # once, creates demo_weighbridge.db
    python server.py           # open http://localhost:8050
"""
import json
import traceback
from datetime import date, datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import config
import metrics
import source

STATIC = Path(__file__).parent / "static"
PAGES = {"overview": metrics.overview, "suppliers": metrics.suppliers,
         "payments": metrics.payments, "stock": metrics.stock}


def api(page: str, params: dict) -> dict:
    year = int(params.get("year") or date.today().year)
    purchases, consumption = source.fetch(f"{year}-01-01", f"{year + 1}-01-01")
    data = PAGES[page](purchases, consumption, year)
    data["generated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data["source"] = config.SOURCE_TYPE
    return data


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(STATIC), **kw)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        super().end_headers()

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/config":
            return self._json(200, {"company": config.COMPANY_NAME, "tagline": config.COMPANY_TAGLINE,
                                    "refresh_seconds": config.REFRESH_SECONDS, "year": date.today().year})
        if url.path == "/api/health":
            try:
                source.fetch(date.today().isoformat(), date.today().isoformat())
                return self._json(200, {"status": "ok", "source": config.SOURCE_TYPE})
            except Exception as e:
                return self._json(503, {"status": "error", "error": f"{type(e).__name__}: {e}"})
        if url.path.startswith("/api/"):
            page = url.path[5:]
            if page not in PAGES:
                return self._json(404, {"error": "unknown endpoint"})
            params = {k: v[0] for k, v in parse_qs(url.query).items()}
            try:
                return self._json(200, api(page, params))
            except Exception as e:  # show source / query errors in the UI
                traceback.print_exc()
                return self._json(500, {"error": f"{type(e).__name__}: {e}"})
        super().do_GET()

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    print(f"Plantation dashboard on http://localhost:{config.PORT}  (source={config.SOURCE_TYPE})")
    ThreadingHTTPServer((config.HOST, config.PORT), Handler).serve_forever()
