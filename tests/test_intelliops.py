import json
import tempfile
import io
from types import SimpleNamespace
import unittest
from pathlib import Path
from unittest.mock import patch


from app import server
from app.engine import backtest, csv_bytes, forecast, grouped, metrics, parse_csv, seed


class EngineTests(unittest.TestCase):
    def test_round_trip_and_all_horizons(self):
        rows = parse_csv(csv_bytes(seed()).decode())
        selected = next(iter(grouped(rows).values()))
        self.assertEqual(len(rows), 2352)
        for horizon in (7, 14, 30):
            result = forecast(selected, horizon)
            self.assertEqual(len(result["points"]), horizon)
            self.assertEqual(len(result["comparisons"]), 4)
            self.assertTrue(all(p["low"] <= p["demand"] <= p["high"] for p in result["points"]))

    def test_held_out_values_do_not_change_selection_or_band(self):
        values = [10 + index % 7 for index in range(140)]
        before = backtest(values, 14)
        after = backtest(values[:-14] + [999] * 14, 14)
        self.assertEqual((before[0], before[2]), (after[0], after[2]))
        self.assertNotEqual(before[1][0]["test"], after[1][0]["test"])

    def test_invalid_and_zero_values(self):
        self.assertIsNone(metrics([0], [1])["wape"])
        with self.assertRaises(ValueError):
            parse_csv("date,sales\n2025-01-01,10")


class ResponseError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class ApiTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        patcher = patch.object(server, "DB_PATH", Path(directory.name) / "test.db")
        patcher.start()
        self.addCleanup(patcher.stop)
        server.initialize()
        self.host = "127.0.0.1:8000"
        self.base = "http://" + self.host

    def call(self, uri, body=None, origin=True):
        method = "GET" if body is None else "POST"
        encoded = b"" if body is None else json.dumps(body).encode()
        headers = [f"{method} {uri} HTTP/1.1", f"Host: {self.host}", "Connection: close"]
        if body is not None:
            headers.extend(["Content-Type: application/json", f"Content-Length: {len(encoded)}"])
            if origin:
                headers.append(f"Origin: {self.base}")
        request = io.BytesIO(("\r\n".join(headers) + "\r\n\r\n").encode() + encoded)
        response = bytearray()
        socket = SimpleNamespace(makefile=lambda *args: request, sendall=response.extend)
        server.Handler(socket, ("127.0.0.1", 1), SimpleNamespace(allowed_hosts={self.host}))
        head, data = bytes(response).split(b"\r\n\r\n", 1)
        code = int(head.split()[1])
        if code >= 400:
            raise ResponseError(code, data.decode())
        return json.loads(data) if b"Content-Type: application/json" in head else data

    def test_import_forecast_and_analytics(self):
        self.assertIn(b"IntelliOps AI", self.call("/"))
        self.assertEqual(self.call("/api/health")["status"], "healthy")
        exported = self.call("/api/export").decode()
        imported = self.call("/api/datasets", {"title": "Round trip", "csv": exported})
        suffix = f"?dataset={imported['id']}"
        self.assertEqual(self.call("/api/analytics" + suffix)["observations"], 2352)
        result = self.call("/api/forecast" + suffix + "&product=Trail+Bottle&store=Central&horizon=14")
        self.assertEqual(len(result["points"]), 14)
        with self.assertRaises(ResponseError) as error:
            self.call("/api/datasets", {"title": "Duplicate", "csv": exported})
        self.assertEqual(error.exception.code, 400)

    def test_retrieval_scenario_and_approval(self):
        self.call("/api/documents", {"title":"Escalation", "body":"A mercury shortage requires expedited escalation."})
        hits = self.call("/api/retrieve?q=mercury")
        self.assertEqual(hits[0]["title"], "Escalation")
        risky = next(row for row in self.call("/api/inventory") if row["reorder_qty"] > 0)
        from urllib.parse import urlencode
        keys = {key:risky[key] for key in ("product","store")}
        scenario = self.call("/api/scenario?" + urlencode({**keys,"delay":4}))
        self.assertEqual(scenario["scenario"]["lead_days"], scenario["baseline"]["lead_days"] + 4)
        result = self.call("/api/copilot", {**keys,"question":"mercury shortage","propose":True})
        proposal = result["proposal"]
        self.call("/api/approvals", {"id":proposal,"status":"approved"})
        self.assertEqual(self.call("/api/approvals")[0]["status"], "approved")
        with self.assertRaises(ResponseError) as error:
            self.call("/api/approvals", {"id":proposal,"status":"rejected"})
        self.assertEqual(error.exception.code, 404)

    def test_same_origin_guard(self):
        with self.assertRaises(ResponseError) as error:
            self.call("/api/documents", {"title":"Example","body":"Example"}, origin=False)
        self.assertEqual(error.exception.code, 403)

