"""Run with:  python -m unittest discover tests -v"""
import io
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cv2
import numpy as np

import verification
from app import create_app
from config import Config
from database import connect

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Rules(unittest.TestCase):
    def pred(self, name="Demoxin 5", ok=True):
        return {"name": name, "reliable": ok, "reason": "Low."}

    def test_results(self):
        self.assertEqual(verification.compare(self.pred(), "demoxin", "5 mg")[0], "match")
        self.assertEqual(verification.compare(self.pred(), "Demoxin 10")[0], "mismatch")
        self.assertEqual(verification.compare(self.pred(), "Samplol")[0], "mismatch")
        self.assertEqual(verification.compare(self.pred(ok=False), "Demoxin")[0], "unreliable")


class Site(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "t.db")
        self.app = create_app({"TESTING": True, "DATABASE": self.db,
                               "UPLOAD_FOLDER": self.tmp.name, "DESKTOP_ALERTS": False})
        self.c = self.app.test_client()
        self.c.get("/register")
        with self.c.session_transaction() as s:
            self.token = s["csrf"]
        self.post("/register", name="Asha", email="a@x.com", password="password1", confirm="password1")
        self.post("/login", email="a@x.com", password="password1")

    def tearDown(self):
        self.tmp.cleanup()

    def post(self, url, **data):
        return self.c.post(url, data={"csrf": self.token, **data})

    def test_every_page_opens(self):
        for url in ["/", "/dashboard", "/verify", "/reminders", "/history", "/pharmacy", "/profile"]:
            self.assertEqual(self.c.get(url).status_code, 200, url)

    def test_csrf_required(self):
        self.assertEqual(self.c.post("/profile", data={"name": "x"}).status_code, 400)

    def test_password_is_hashed(self):
        stored = connect(self.db).execute("SELECT password_hash FROM users").fetchone()[0]
        self.assertNotIn("password1", stored)

    def add_due_reminder(self):
        now = datetime.now()
        self.post("/reminders", name="Demoxin", strength="5 mg", start_date=str((now - timedelta(1)).date()),
                  end_date=str((now + timedelta(1)).date()), times=(now - timedelta(minutes=1)).strftime("%H:%M"))
        conn = connect(self.db)   # pretend it was created two days ago
        conn.execute("UPDATE medicine_schedules SET created_at='2000-01-01 00:00'")
        conn.commit()
        conn.close()
        return self.c.get("/api/due").get_json()[-1]["id"]

    def ack(self, rid, **body):
        return self.c.post(f"/api/reminders/{rid}/ack", json=body, headers={"X-CSRF-Token": self.token})

    def test_cannot_mark_taken_without_scan(self):
        rid = self.add_due_reminder()
        self.assertEqual(self.ack(rid, action="taken").status_code, 409)
        self.assertEqual(self.ack(rid, action="skipped").status_code, 200)

    def scan(self, data, **fields):
        return self.c.post("/api/verify", data={"image": (io.BytesIO(data), "t.jpg"), **fields},
                           headers={"X-CSRF-Token": self.token}, content_type="multipart/form-data")

    def test_bad_file(self):
        self.assertEqual(self.scan(b"hello", prescribed_name="x").status_code, 400)

    @unittest.skipUnless(os.path.exists(Config.MODEL_PATH), "train the model first")
    def test_scan_then_take(self):
        rid = self.add_due_reminder()
        with open(os.path.join(ROOT, "sample_images", "Demoxin_5.jpg"), "rb") as f:
            good = f.read()
        r = self.scan(good, reminder_id=rid).get_json()
        self.assertEqual(r["result"], "match", r)
        self.assertEqual(self.ack(rid, action="taken").status_code, 200)

    @unittest.skipUnless(os.path.exists(Config.MODEL_PATH), "train the model first")
    def test_blank_photo_rejected(self):
        blank = cv2.imencode(".jpg", np.full((400, 400, 3), 128, np.uint8))[1].tobytes()
        self.assertEqual(self.scan(blank, prescribed_name="Demoxin").get_json()["result"], "unreliable")


if __name__ == "__main__":
    unittest.main()
