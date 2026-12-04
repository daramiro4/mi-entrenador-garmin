"""api/send_workout.py con session_type "spinning_hr", en modo vista previa (no toca Garmin)."""
import json
import os
import sys
import threading
import types
import unittest
import urllib.error
import urllib.request
from http.server import HTTPServer
from unittest import mock

fake_gc = types.ModuleType("garminconnect")
fake_gc.Garmin = object
sys.modules.setdefault("garminconnect", fake_gc)

from api import send_workout  # noqa: E402

SECRET = "secreto-de-prueba"


class SpinningEndpointTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), send_workout.handler)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"GARMIN_SEND_SECRET": SECRET})
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def post(self, body):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {SECRET}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_z2_preview_with_spice_by_default(self):
        status, body = self.post({"session_type": "spinning_hr", "kind": "z2", "duration_minutes": 60, "date": "2026-12-05", "preview": True})
        self.assertEqual(status, 200)
        self.assertEqual(body["preview"]["workout_name"], "Spinning Z2 + picante 2026-12-05")
        self.assertEqual(body["preview"]["estimated_duration_minutes"], 60)

    def test_z2_preview_without_spice(self):
        status, body = self.post({"session_type": "spinning_hr", "kind": "z2", "duration_minutes": 60, "date": "2026-12-05", "preview": True, "spice": False})
        self.assertEqual(status, 200)
        self.assertEqual(body["preview"]["workout_name"], "Spinning Z2 2026-12-05")

    def test_quality_preview(self):
        status, body = self.post({"session_type": "spinning_hr", "kind": "quality", "date": "2026-12-05", "preview": True})
        self.assertEqual(status, 200)
        self.assertEqual(body["preview"]["estimated_duration_minutes"], 43)

    def test_invalid(self):
        self.assertEqual(self.post({"session_type": "spinning_hr", "kind": "rest", "date": "2026-12-05", "preview": True})[0], 400)
        self.assertEqual(self.post({"session_type": "spinning_hr", "kind": "z2", "date": "2026-12-05", "preview": True})[0], 400)


if __name__ == "__main__":
    unittest.main()
