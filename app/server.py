"""Local IntelliOps HTTP application. Binds to loopback through the CLI."""
import argparse
import hashlib
import json
import math
import re
import secrets
import sqlite3
from collections import Counter
from contextlib import closing, contextmanager
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from app.engine import analytics, csv_bytes, forecast, grouped, inventory, parse_csv, seed

ROOT = Path(__file__).resolve().parents[1]
MAX_BODY = 2_000_000
SEEDED_ROWS = seed()
POLICIES = [
    ("Supplier operations handbook", "When a lead time increases, recalculate the reorder threshold and stockout risk. Confirm any expedited purchase with the supplier."),
    ("Inventory replenishment policy", "Critical shortage risk means stock does not cover projected demand through supplier lead time. Raise a proposed reorder for manager approval. Maintain a safety buffer for demand variation."),
    ("Promotions policy", "Demand simulations are directional. Historical promotional correlations do not establish causal effects. Review the result with store operations before committing inventory."),
]
ASSETS = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}


DB_PATH = ROOT / "intelliops.db"


@contextmanager
def connect():
    with closing(sqlite3.connect(DB_PATH, timeout=10)) as db, db:
        yield db


def initialize():
    with connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS datasets (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, data TEXT NOT NULL,
                fingerprint TEXT NOT NULL UNIQUE, created TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL,
                UNIQUE(title, body)
            );
            CREATE TABLE IF NOT EXISTS proposals (
                id INTEGER PRIMARY KEY, dataset INTEGER NOT NULL,
                evidence TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
                created TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)
        db.executemany("INSERT OR IGNORE INTO documents(title, body) VALUES (?, ?)", POLICIES)


def rows_for(dataset):
    if dataset == 0:
        return SEEDED_ROWS
    with connect() as db:
        result = db.execute("SELECT data FROM datasets WHERE id = ?", (dataset,)).fetchone()
    if result is None:
        raise LookupError("Dataset was not found")
    return json.loads(result[0])


def terms(value):
    return Counter(re.findall(r"[a-z0-9]{3,}", value.lower()))


def retrieve(question):
    query = terms(question)
    with connect() as db:
        documents = db.execute("SELECT id,title,body FROM documents").fetchall()
    matches = []
    for key, title, body in documents:
        for offset in range(0, len(body), 650):
            snippet = body[max(0, offset - 100):offset + 650]
            candidate = terms(title + " " + snippet)
            dot = sum(count * candidate[term] for term, count in query.items())
            if dot:
                norm = math.sqrt(sum(n*n for n in query.values()) * sum(n*n for n in candidate.values()))
                matches.append(dict(id=key, title=title, excerpt=snippet, score=round(dot/norm, 4)))
    return sorted(matches, key=lambda row: row["score"], reverse=True)[:3]


class Handler(BaseHTTPRequestHandler):
    def respond(self, payload, status=200, kind="application/json", filename=None):
        data = json.dumps(payload, allow_nan=False).encode() if kind == "application/json" else payload
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; frame-ancestors 'none'")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        if self.headers.get("Origin") != f"http://{self.headers.get('Host')}":
            raise PermissionError("Requests must come from the local application")
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Expected an application/json request")
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= MAX_BODY:
            raise ValueError("Request must be between 1 byte and 2 MB")
        data = json.loads(self.rfile.read(size))
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object")
        return data

    def do_GET(self):
        self.dispatch(False)

    def do_POST(self):
        self.dispatch(True)

    def dispatch(self, write):
        if self.headers.get("Host") not in self.server.allowed_hosts:
            self.respond({"error": "Invalid host"}, 403)
            return
        location = urlsplit(self.path)
        query = {key: values[-1] for key, values in parse_qs(location.query).items()}
        try:
            path = location.path
            if path in ASSETS and not write:
                filename, kind = ASSETS[path]
                self.respond((ROOT / "web" / filename).read_bytes(), kind=kind)
                return
            data = self.body() if write else query
            result = self.route(path, data, write)
            if isinstance(result, bytes):
                self.respond(result, kind="text/csv", filename="intelliops-export.csv")
            else:
                self.respond(result)
        except PermissionError as error:
            self.respond({"error": str(error)}, HTTPStatus.FORBIDDEN)
        except LookupError as error:
            self.respond({"error": str(error)}, HTTPStatus.NOT_FOUND)
        except (ValueError, TypeError, OverflowError, sqlite3.IntegrityError) as error:
            message = "A matching record already exists" if isinstance(error, sqlite3.IntegrityError) else str(error)
            self.respond({"error": message}, HTTPStatus.BAD_REQUEST)

    def route(self, path, data, write):
        if path == "/api/health" and not write:
            with connect() as db:
                db.execute("SELECT 1").fetchone()
            return {"status": "healthy", "mode": "local"}
        if path == "/api/datasets":
            with connect() as db:
                if write:
                    title, raw = str(data.get("title", "")).strip(), data.get("csv")
                    if not title or len(title) > 100 or not isinstance(raw, str):
                        raise ValueError("Enter a title and choose a CSV file")
                    rows = parse_csv(raw)
                    encoded = json.dumps(rows, sort_keys=True)
                    digest = hashlib.sha256(encoded.encode()).hexdigest()
                    cursor = db.execute("INSERT INTO datasets(title,data,fingerprint) VALUES (?,?,?)",
                                        (title, encoded, digest))
                    return {"id": cursor.lastrowid, "observations": len(rows)}
                result = db.execute("SELECT id,title,created FROM datasets ORDER BY id DESC")
                return [{"id": 0, "title": "Synthetic retail demo"}] + [
                    dict(id=key, title=title, created=created) for key, title, created in result]
        if path == "/api/documents":
            with connect() as db:
                if write:
                    title, body = str(data.get("title", "")).strip(), str(data.get("body", "")).strip()
                    if not 0 < len(title) <= 100 or not 0 < len(body) <= 100_000:
                        raise ValueError("Provide a title and document text")
                    cursor = db.execute("INSERT INTO documents(title,body) VALUES (?,?)", (title, body))
                    return {"id": cursor.lastrowid}
                return [dict(id=key, title=title) for key, title in db.execute("SELECT id,title FROM documents")]
        if path == "/api/retrieve" and not write:
            return retrieve(data.get("q", ""))
        if path == "/api/approvals":
            with connect() as db:
                if write:
                    status = data.get("status")
                    if status not in ("approved", "rejected"):
                        raise ValueError("Choose approved or rejected")
                    result = db.execute("UPDATE proposals SET status=? WHERE id=? AND status='pending'",
                                        (status, int(data.get("id", 0))))
                    if result.rowcount != 1:
                        raise LookupError("Pending proposal was not found")
                    return {"status": status}
                return [dict(id=key, evidence=json.loads(evidence), status=status, created=created)
                        for key, evidence, status, created in db.execute(
                            "SELECT id,evidence,status,created FROM proposals ORDER BY id DESC")]
        dataset = int(data.get("dataset", 0))
        rows = rows_for(dataset)
        if path == "/api/analytics" and not write:
            return analytics(rows)
        if path == "/api/preview" and not write:
            return rows[-20:]
        if path == "/api/export" and not write:
            return csv_bytes(rows)
        series = grouped(rows)
        if path == "/api/series" and not write:
            return [dict(product=product, store=store) for product, store in series]
        if path == "/api/inventory" and not write:
            output = []
            for value in series.values():
                try:
                    output.append(inventory(value))
                except ValueError:
                    last = value[-1]
                    output.append(dict(product=last["product"], store=last["store"], stock=last["stock"],
                                       risk="Insufficient history"))
            return output
        key = (data.get("product"), data.get("store"))
        if path in ("/api/forecast", "/api/scenario", "/api/copilot") and key not in series:
            raise LookupError("Select an available product and store")
        if path == "/api/forecast" and not write:
            result = forecast(series[key], int(data.get("horizon", 7)))
            if data.get("export") == "1":
                return csv_bytes(result["points"], ("date", "demand", "low", "high"))
            return result
        if path == "/api/scenario" and not write:
            change = float(data.get("change", 0))
            delay, stock = int(data.get("delay", 0)), int(data.get("stock", 0))
            if not -100 <= change <= 300 or not 0 <= delay <= 90 or abs(stock) > 100000:
                raise ValueError("Scenario inputs are outside supported limits")
            return {"baseline": inventory(series[key]), "scenario": inventory(series[key], change, delay, stock)}
        if path == "/api/copilot" and write:
            question = str(data.get("question", "")).strip()
            if not 0 < len(question) <= 2000:
                raise ValueError("Enter a question of up to 2,000 characters")
            evidence = inventory(series[key])
            result = forecast(series[key], 7)
            citations = retrieve(question)
            response = dict(inventory=evidence, forecast=result["points"], model=result["model"],
                            citations=citations, tools=["inventory", "forecast", "policy retrieval"])
            if evidence["reorder_qty"] > 0 and data.get("propose") is True:
                with connect() as db:
                    cursor = db.execute("INSERT INTO proposals(dataset,evidence) VALUES (?,?)",
                                        (dataset, json.dumps(evidence)))
                    response["proposal"] = cursor.lastrowid
            return response
        raise LookupError("Endpoint was not found")

    def log_message(self, format, *args):
        # Request targets can contain business questions, so log no URL or body.
        pass


def create_server(port):
    initialize()
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    bound = server.server_port
    server.allowed_hosts = {f"127.0.0.1:{bound}", f"localhost:{bound}"}
    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    with create_server(parser.parse_args().port) as server:
        print(f"IntelliOps AI running at http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

