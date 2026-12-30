"""api/send_workout.py con `modality`, en modo vista previa (no toca Garmin)."""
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
BASE = {"session_type": "z2", "date": "2026-12-30", "ftp_watts": 215, "duration_minutes": 75, "preview": True}


class ModalityEndpointTest(unittest.TestCase):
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

    def test_missing_or_invalid_modality_is_400(self):
        self.assertEqual(self.post(BASE)[0], 400)
        self.assertEqual(self.post({**BASE, "modality": "cinta"})[0], 400)

    def test_rodillo_preview_trims_with_warning(self):
        status, body = self.post({**BASE, "modality": "rodillo"})
        self.assertEqual(status, 200)
        p = body["preview"]
        self.assertEqual(p["estimated_duration_minutes"], 60)
        self.assertEqual(len(p["warnings"]), 1)
        self.assertEqual(len(p["chips"]), 3)

    def test_rodillo_cap_from_body(self):
        status, body = self.post({**BASE, "modality": "rodillo", "max_minutes": 90})
        self.assertEqual(body["preview"]["estimated_duration_minutes"], 75)
        self.assertEqual(body["preview"]["warnings"], [])

    def test_gimnasio_preview_without_ftp(self):
        body = {**BASE, "modality": "gimnasio"}
        del body["ftp_watts"]
        status, res = self.post(body)
        self.assertEqual(status, 200)
        self.assertTrue(all("target_hr_zone" in s for s in res["preview"]["steps"]))

    def test_calle_preview_has_lap_rows(self):
        status, body = self.post({**BASE, "modality": "calle", "session_type": "quality", "planned_tss": 60})
        self.assertEqual(status, 200)
        self.assertIn("lap", [s["end"] for s in body["preview"]["steps"]])

    def test_ramp_outside_rodillo_is_clear_error(self):
        status, body = self.post({**BASE, "modality": "calle", "session_type": "quality", "ramp_test": True})
        self.assertEqual(status, 400)
        self.assertIn("rodillo", body["error"])

    def test_extra_hr_needs_no_modality(self):
        status, body = self.post({"session_type": "extra_hr", "variant": "hr_z2", "date": "2026-12-30", "preview": True})
        self.assertEqual(status, 200)
        self.assertIn("steps", body["preview"])


if __name__ == "__main__":
    unittest.main()
