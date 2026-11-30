#!/usr/bin/env python3
"""OpsBeacon: dependency-free incident dashboard for cloud operations practice."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
DB_PATH = Path(os.getenv("OPSBEACON_DB", ROOT / "data" / "opsbeacon.db"))
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8080"))
STATUSES = {"open", "investigating", "mitigated", "resolved"}
SEVERITIES = {"critical", "high", "medium", "low"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def initialize() -> None:
    with connect() as db:
        db.executescript("""
          CREATE TABLE IF NOT EXISTS incidents (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, service TEXT NOT NULL,
            severity TEXT NOT NULL, status TEXT NOT NULL, owner TEXT NOT NULL,
            summary TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
          );
          CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, incident_id TEXT NOT NULL,
            action TEXT NOT NULL, detail TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY(incident_id) REFERENCES incidents(id) ON DELETE CASCADE
          );
        """)
        if db.execute("SELECT COUNT(*) FROM incidents").fetchone()[0] == 0:
            samples = [
                ("API latency above SLO", "Checkout API", "high", "investigating", "Platform", "p95 latency reached 1.8s after the 14:20 UTC release."),
                ("Elevated 5xx from search", "Search", "medium", "mitigated", "Web team", "Rollback reduced error rate; monitoring cache warm-up."),
                ("Queue depth rising", "Order worker", "low", "open", "SRE", "Background queue is above its usual weekday range."),
            ]
            for title, service, severity, status, owner, summary in samples:
                incident_id, timestamp = str(uuid.uuid4())[:8], now()
                db.execute("INSERT INTO incidents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           (incident_id, title, service, severity, status, owner, summary, timestamp, timestamp))
                db.execute("INSERT INTO events (incident_id, action, detail, created_at) VALUES (?, 'created', ?, ?)",
                           (incident_id, f"Incident opened by {owner}", timestamp))


def incident_dict(row: sqlite3.Row) -> dict:
    return dict(row)


class Handler(BaseHTTPRequestHandler):
    server_version = "OpsBeacon/1.0"

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"{self.log_date_time_string()} {self.address_string()} {fmt % args}", flush=True)

    def _send(self, status: int, body: object, content_type: str = "application/json; charset=utf-8") -> None:
        payload = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(payload)

    def _json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 16_384:
            raise ValueError("Request body is too large")
        data = json.loads(self.rfile.read(length) or b"{}")
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        return data

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/health":
            try:
                with connect() as db:
                    db.execute("SELECT 1")
                self._send(200, {"status": "ok", "service": "opsbeacon"})
            except sqlite3.Error:
                self._send(503, {"status": "unavailable"})
            return
        if path == "/api/incidents":
            with connect() as db:
                rows = db.execute("SELECT * FROM incidents ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, updated_at DESC").fetchall()
            self._send(200, [incident_dict(r) for r in rows])
            return
        if path.startswith("/api/incidents/"):
            parts = path.strip("/").split("/")
            incident_id = parts[2]
            with connect() as db:
                row = db.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
                if not row:
                    self._send(404, {"error": "Incident not found"})
                    return
                if len(parts) == 4 and parts[3] == "events":
                    events = db.execute("SELECT action, detail, created_at FROM events WHERE incident_id=? ORDER BY id DESC", (incident_id,)).fetchall()
                    self._send(200, [dict(e) for e in events])
                    return
                self._send(200, incident_dict(row))
            return
        if path in ("/", "/index.html"):
            self._send(200, (ROOT / "static" / "index.html").read_bytes(), "text/html; charset=utf-8")
            return
        if path == "/app.css":
            self._send(200, (ROOT / "static" / "app.css").read_bytes(), "text/css; charset=utf-8")
            return
        if path == "/app.js":
            self._send(200, (ROOT / "static" / "app.js").read_bytes(), "text/javascript; charset=utf-8")
            return
        self._send(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/incidents":
            self._send(404, {"error": "Not found"})
            return
        try:
            data = self._json()
            title, service = str(data.get("title", "")).strip(), str(data.get("service", "")).strip()
            severity = str(data.get("severity", "medium"))
            owner, summary = str(data.get("owner", "Unassigned")).strip(), str(data.get("summary", "")).strip()
            if not title or not service:
                raise ValueError("Title and service are required")
            if len(title) > 120 or len(service) > 80 or len(owner) > 80 or len(summary) > 1000:
                raise ValueError("A field exceeds its maximum length")
            if severity not in SEVERITIES:
                raise ValueError("Severity must be critical, high, medium, or low")
        except (ValueError, json.JSONDecodeError) as e:
            self._send(400, {"error": str(e)})
            return
        incident_id, timestamp = str(uuid.uuid4())[:8], now()
        with connect() as db:
            db.execute("INSERT INTO incidents VALUES (?, ?, ?, ?, 'open', ?, ?, ?, ?)",
                       (incident_id, title, service, severity, owner or "Unassigned", summary, timestamp, timestamp))
            db.execute("INSERT INTO events (incident_id, action, detail, created_at) VALUES (?, 'created', ?, ?)",
                       (incident_id, f"Incident opened by {owner or 'Unassigned'}", timestamp))
        self._send(201, {"id": incident_id, "status": "open"})

    def do_PATCH(self) -> None:
        parts = urlparse(self.path).path.strip("/").split("/")
        if len(parts) != 3 or parts[:2] != ["api", "incidents"]:
            self._send(404, {"error": "Not found"})
            return
        try:
            data = self._json()
            status = str(data.get("status", ""))
            if status not in STATUSES:
                raise ValueError("Status must be open, investigating, mitigated, or resolved")
        except (ValueError, json.JSONDecodeError) as e:
            self._send(400, {"error": str(e)})
            return
        timestamp = now()
        with connect() as db:
            row = db.execute("SELECT id, status FROM incidents WHERE id=?", (parts[2],)).fetchone()
            if not row:
                self._send(404, {"error": "Incident not found"})
                return
            old = row["status"]
            db.execute("UPDATE incidents SET status=?, updated_at=? WHERE id=?", (status, timestamp, parts[2]))
            db.execute("INSERT INTO events (incident_id, action, detail, created_at) VALUES (?, 'status_changed', ?, ?)",
                       (parts[2], f"Status changed from {old} to {status}", timestamp))
        self._send(200, {"id": parts[2], "status": status})

    def do_DELETE(self) -> None:
        parts = urlparse(self.path).path.strip("/").split("/")
        if len(parts) != 3 or parts[:2] != ["api", "incidents"]:
            self._send(404, {"error": "Not found"})
            return
        with connect() as db:
            result = db.execute("DELETE FROM incidents WHERE id=?", (parts[2],))
            if result.rowcount == 0:
                self._send(404, {"error": "Incident not found"})
                return
        self._send(200, {"deleted": parts[2]})

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Allow", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Content-Length", "0")
        self.end_headers()


if __name__ == "__main__":
    initialize()
    print(f"OpsBeacon listening on http://{HOST}:{PORT}", flush=True)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
