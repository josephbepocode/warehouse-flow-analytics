"""Automated unit and HTTP API tests for Warehouse Flow Analytics."""
import json
import threading
import unittest
from datetime import date
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analytics_engine import compute_analytics, executive_kpi_csv, load_csv_file
from server import SAMPLE_CSV, create_handler


class TestWarehouseAnalytics(unittest.TestCase):
    def setUp(self):
        self.records = load_csv_file(SAMPLE_CSV)
        self.report = compute_analytics(self.records, as_of_date=date(2026, 12, 24))

    def test_kpi_totals(self):
        k = self.report["kpis"]
        self.assertEqual(k["total_movements"], 14)
        self.assertEqual(k["inbound_pallets"] + k["outbound_pallets"], k["total_pallets"])
        self.assertGreater(k["overall_units_per_hour"], 0)
        self.assertGreater(k["inventory_accuracy_pct"], 99.0)

    def test_cold_chain_and_expiry_alerts(self):
        alerts = self.report["risk_alerts"]
        self.assertTrue(len(alerts) >= 3)
        severities = [a["severity"] for a in alerts]
        self.assertIn("Critical", severities)
        self.assertTrue(any("Temp excursion" in a["reasons"] for a in alerts))
        self.assertTrue(any("Expiring in" in a["reasons"] for a in alerts))

    def test_csv_export(self):
        csv_text = executive_kpi_csv(self.report)
        self.assertIn("Section,Metric_or_ID,Value_or_Detail,Notes", csv_text)
        self.assertIn("Dock Utilization", csv_text)
        self.assertIn("Risk Alert", csv_text)


class TestWarehouseHttpApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        records = load_csv_file(SAMPLE_CSV)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(records))
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_analytics_and_export_endpoints(self):
        base = f"http://127.0.0.1:{self.port}"
        with urlopen(f"{base}/api/analytics") as resp:
            data = json.loads(resp.read().decode())
            self.assertTrue(data["is_sample_data"])
            self.assertGreaterEqual(len(data["dock_utilization"]), 5)

        with urlopen(f"{base}/api/export?format=csv") as resp:
            csv_body = resp.read().decode()
            self.assertIn("total_pallets", csv_body)


if __name__ == "__main__":
    unittest.main()
