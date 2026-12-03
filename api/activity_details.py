"""Vercel Python Function: descarga y guarda la serie de vatios/pulso de UNA actividad bajo demanda.

La invoca mi-entrenador-web al abrir el detalle de un entreno antiguo que aún no tiene serie (las nuevas la guarda
la sincronización). Mismo secreto y mismo patrón que send_workout.py / sync_now.py. La web lee después la serie de
Supabase (RLS), así que aquí solo se confirma si quedó guardada.
Cuerpo: {"activity_id": <id de activities>}.
"""

import hmac
import json
import os
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(__file__))

from garminconnect import Garmin
from garmin_sync import USER_ID, get_supabase, store_activity_series


class handler(BaseHTTPRequestHandler):
    def _send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        send_secret = os.environ.get("GARMIN_SEND_SECRET")
        auth_header = self.headers.get("Authorization", "")
        if not send_secret or not hmac.compare_digest(auth_header, f"Bearer {send_secret}"):
            self._send_json(401, {"ok": False, "error": "unauthorized"})
            return

        try:
            content_length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(content_length)) if content_length else {}
        except (ValueError, json.JSONDecodeError):
            self._send_json(400, {"ok": False, "error": "invalid JSON body"})
            return

        activity_id = body.get("activity_id") if isinstance(body, dict) else None
        if not isinstance(activity_id, int) or isinstance(activity_id, bool):
            self._send_json(400, {"ok": False, "error": "activity_id must be an integer"})
            return

        supabase = get_supabase()
        if supabase is None:
            self._send_json(500, {"ok": False, "error": "missing Supabase credentials"})
            return
        rows = supabase.table("activities").select("id, external_id, source").eq("user_id", USER_ID).eq("id", activity_id).execute().data or []
        if not rows or rows[0].get("source") != "garmin" or not rows[0].get("external_id"):
            self._send_json(404, {"ok": False, "error": "activity not found"})
            return

        garmin_email = os.environ.get("GARMIN_EMAIL")
        garmin_pass = os.environ.get("GARMIN_PASSWORD")
        if not garmin_email or not garmin_pass:
            self._send_json(500, {"ok": False, "error": "missing Garmin credentials"})
            return

        try:
            garmin = Garmin(garmin_email, garmin_pass)
            garmin.login()
        except Exception as e:  # noqa: BLE001
            self._send_json(502, {"ok": False, "error": str(e)})
            return

        stored = store_activity_series(garmin, supabase, rows[0]["id"], rows[0]["external_id"])
        self._send_json(200, {"ok": True, "stored": stored})
