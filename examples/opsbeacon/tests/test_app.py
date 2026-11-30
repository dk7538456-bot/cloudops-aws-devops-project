import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

import app


class OpsBeaconApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.db_patch = patch.object(app, "DB_PATH", Path(cls.temp_dir.name) / "test.db")
        cls.db_patch.start()
        app.initialize()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls.db_patch.stop()
        cls.temp_dir.cleanup()

    def setUp(self):
        with app.connect() as db:
            db.execute("DELETE FROM events")
            db.execute("DELETE FROM incidents")
        app.initialize()

    def call(self, path, method="GET", body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = Request(self.base + path, data=data, method=method,
                          headers={"Content-Type": "application/json"})
        try:
            response = urlopen(request, timeout=3)
        except HTTPError as error:
            response = error
        return response.code, json.loads(response.read())

    def test_health_and_seed_data(self):
        self.assertEqual(self.call("/health")[0], 200)
        status, incidents = self.call("/api/incidents")
        self.assertEqual(status, 200)
        self.assertEqual(len(incidents), 3)

    def test_create_update_and_audit_history(self):
        status, created = self.call("/api/incidents", "POST", {
            "title": "Test outage", "service": "API", "severity": "critical",
            "owner": "SRE", "summary": "Test only"})
        self.assertEqual(status, 201)
        incident_id = created["id"]
        self.assertEqual(self.call(f"/api/incidents/{incident_id}", "PATCH", {"status": "investigating"})[0], 200)
        status, events = self.call(f"/api/incidents/{incident_id}/events")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(events), 2)
        self.assertIn("investigating", events[0]["detail"])

    def test_invalid_incident_is_rejected(self):
        status, body = self.call("/api/incidents", "POST", {"title": "Missing service"})
        self.assertEqual(status, 400)
        self.assertIn("required", body["error"])

    def test_unknown_incident_returns_404(self):
        self.assertEqual(self.call("/api/incidents/no-such-id")[0], 404)


if __name__ == "__main__":
    unittest.main()
