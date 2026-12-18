import hashlib
import hmac
import io
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

import cameras


class CameraTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, {
            "VAPORGROW_CAMERA_KEYS": '{"VL-001":"' + "a"*64 + '","VL-002":"' + "b"*64 + '"}',
            "VAPORGROW_CAMERA_DB": temp.name + "/frames.db",
        })
        env.start()
        self.addCleanup(env.stop)
        app = FastAPI()
        app.include_router(cameras.router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        image = io.BytesIO()
        Image.new("RGB", (16, 9)).save(image, "JPEG")
        self.jpeg = image.getvalue()

    def send(self, stamp=1700000000000, body=None, key="a"*64, camera="VL-001"):
        data = self.jpeg if body is None else body
        signed = f"{camera}\n{stamp}\nsimulation\n".encode() + data
        return self.client.post(f"/api/cameras/{camera}/frames", content=data, headers={
            "Content-Type": "image/jpeg", "X-Captured-Ms": str(stamp),
            "X-Camera-Mode": "simulation",
            "X-Signature": hmac.new(key.encode(), signed, hashlib.sha256).hexdigest(),
        })

    def test_disabled(self):
        os.environ.pop("VAPORGROW_CAMERA_KEYS")
        self.assertEqual(self.client.get("/api/cameras").json(), [])
        self.assertEqual(self.send().status_code, 401)

    def test_rejected(self):
        self.assertEqual(self.send(camera="VL-002").status_code, 401)
        self.assertEqual(self.send(key="wrong").status_code, 401)
        self.assertEqual(self.send(body=b"invalid").status_code, 422)
        self.assertEqual(self.send(9999999999999).status_code, 400)
        with patch.object(cameras, "MAX_BYTES", 10):
            self.assertEqual(self.send().status_code, 413)

    def test_latest_and_isolation(self):
        self.assertTrue(self.send().json()["updated"])
        self.assertFalse(self.send().json()["updated"])
        self.assertFalse(self.send(1699999999999).json()["updated"])
        first, second = self.client.get("/api/cameras").json()
        self.assertEqual(first["mode"], "simulation")
        self.assertIsNone(second["captured_ms"])
        url = "/api/cameras/VL-001/latest.jpg?captured_ms=1700000000000"
        frame = self.client.get(url)
        self.assertIn("no-store", frame.headers["cache-control"])
        self.assertEqual(Image.open(io.BytesIO(frame.content)).size, (16, 9))
        self.assertTrue(self.send(1700000000001).json()["updated"])
        self.assertEqual(self.client.get(url).status_code, 404)
