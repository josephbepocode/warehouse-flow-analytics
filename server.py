"""Zero-dependency HTTP server for Warehouse Flow Analytics Dashboard."""
from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from analytics_engine import compute_analytics, executive_kpi_csv, load_csv_file, parse_csv_text

ROOT_DIR = Path(__file__).resolve().parent
STATIC_DIR = ROOT_DIR / "static"
SAMPLE_CSV = ROOT_DIR / "data" / "sample_warehouse_logs.csv"


def create_handler(initial_records: list[dict]):
    state = {"records": list(initial_records)}

    class AnalyticsHandler(BaseHTTPRequestHandler):
        def _send_bytes(self, raw: bytes, content_type: str, status: int = HTTPStatus.OK, filename: str | None = None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, format: str, *args) -> None:
            return

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            if parsed.path == "/api/analytics":
                report = compute_analytics(state["records"])
                self._send_bytes(json.dumps(report, indent=2).encode("utf-8"), "application/json; charset=utf-8")
                return
            if parsed.path == "/api/export":
                fmt = qs.get("format", ["json"])[0].lower()
                report = compute_analytics(state["records"])
                if fmt == "csv":
                    csv_data = executive_kpi_csv(report).encode("utf-8")
                    self._send_bytes(csv_data, "text/csv; charset=utf-8", filename="warehouse_kpi_report.csv")
                    return
                self._send_bytes(
                    json.dumps(report, indent=2).encode("utf-8"),
                    "application/json; charset=utf-8",
                    filename="warehouse_kpi_report.json",
                )
                return

            rel = "index.html" if parsed.path in ("/", "") else parsed.path.lstrip("/")
            file_path = (STATIC_DIR / rel).resolve()
            if not str(file_path).startswith(str(STATIC_DIR.resolve())) or not file_path.is_file():
                self._send_bytes(b'{"error":"Not found"}', "application/json", HTTPStatus.NOT_FOUND)
                return
            mime, _ = mimetypes.guess_type(str(file_path))
            self._send_bytes(file_path.read_bytes(), mime or "application/octet-stream")

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/upload":
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8")
                try:
                    recs = parse_csv_text(raw)
                    if not recs:
                        raise ValueError("No valid warehouse movement rows found in CSV.")
                    state["records"] = recs
                    report = compute_analytics(recs)
                    self._send_bytes(json.dumps(report, indent=2).encode("utf-8"), "application/json; charset=utf-8")
                except Exception as exc:
                    self._send_bytes(json.dumps({"error": str(exc)}).encode("utf-8"), "application/json", HTTPStatus.BAD_REQUEST)
                return
            self._send_bytes(b'{"error":"Not found"}', "application/json", HTTPStatus.NOT_FOUND)

    return AnalyticsHandler


def run_server(host: str = "127.0.0.1", port: int = 8082) -> None:
    records = load_csv_file(SAMPLE_CSV)
    server = ThreadingHTTPServer((host, port), create_handler(records))
    print(f"Warehouse Flow Analytics running at http://{host}:{port} (Sample Data)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
