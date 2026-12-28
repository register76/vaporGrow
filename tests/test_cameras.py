import hashlib
import hmac
import io
import os
import tempfile
from pathlib import Path
from vaporgrow import camera_archive
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from vaporgrow import cameras


class CameraTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, {
            "VAPORGROW_CAMERA_KEYS": '{"VL-001":"' + "a"*64 + '","VL-002":"' + "b"*64 + '"}',
            "VAPORGROW_CAMERA_DB": temp.name + "/frames.db",
        })
        env.start()
        os.environ.pop("VAPORGROW_ARCHIVE_UUID", None)
        self.media = Path(temp.name) / "media"
        (self.media / "images").mkdir(parents=True)
        self.enterContext(patch.object(camera_archive, "MEDIA", self.media))
        self.addCleanup(env.stop)
        app = FastAPI()
        app.include_router(cameras.router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        image = io.BytesIO()
        Image.new("RGB", (16, 9)).save(image, "JPEG")
        self.jpeg = image.getvalue()

    def send(self, stamp=1700000000000, body=None, key="a"*64, camera="VL-001", mode="simulation"):
        data = self.jpeg if body is None else body
        signed = f"{camera}\n{stamp}\n{mode}\n".encode() + data
        return self.client.post(f"/api/cameras/{camera}/frames", content=data, headers={
            "Content-Type": "image/jpeg", "X-Captured-Ms": str(stamp),
            "X-Camera-Mode": mode,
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

    def enable_archive(self):
        os.environ["VAPORGROW_ARCHIVE_UUID"] = "12345678-abcd-4321-9876-123456789abc"
        os.environ["VAPORGROW_ARCHIVE_MIN_FREE_MIB"] = "0"
        return self.enterContext(patch.object(camera_archive, "_verify_media"))

    def test_archive_eligibility(self):
        self.assertEqual(self.send(mode="live").json(), {"updated": True})
        check = self.enable_archive()
        self.assertEqual(self.send().status_code, 200)
        self.assertEqual(self.send(mode="live", key="wrong").status_code, 401)
        self.assertEqual(self.send(mode="live", body=b"invalid").status_code, 422)
        check.assert_not_called()

    def test_archive_utc_duplicate_and_backfill(self):
        self.enable_archive()
        with self.assertLogs("uvicorn.error", level="INFO") as logs:
            result = self.send(mode="live", body=self.jpeg + b"private").json()
        self.assertEqual(result, {"updated": True, "archive": "stored"})
        self.assertIn("Archive stored", logs.output[0])
        path = self.media / "images/VL-001/2023/11/14/VL-001_1700000000000.jpg"
        url = "/api/cameras/VL-001/latest.jpg?captured_ms=1700000000000"
        frame = self.client.get(url).content
        self.assertEqual(path.read_bytes(), frame)
        self.assertNotIn(b"private", frame)
        inode = path.stat().st_ino
        self.assertEqual(self.send(mode="live").json()["archive"], "duplicate")
        self.assertEqual(path.stat().st_ino, inode)
        older = self.send(1699900000000, mode="live").json()
        self.assertEqual(older, {"updated": False, "archive": "stored"})
        self.assertEqual(self.client.get(url).content, frame)
        self.send(mode="live", camera="VL-002", key="b"*64)
        self.assertEqual(len(list(self.media.rglob("*.jpg"))), 3)

    def test_unmounted_directory_rejected(self):
        os.environ["VAPORGROW_ARCHIVE_UUID"] = "00000000-0000-0000-0000-000000000000"
        with self.assertLogs("uvicorn.error", level="ERROR"):
            result = self.send(mode="live").json()
        self.assertEqual(result, {"updated": True, "archive": "failed"})
        self.assertFalse(list((self.media / "images").iterdir()))
        self.assertEqual(self.client.get("/api/cameras").json()[0]["mode"], "live")

    def test_archive_reserve_and_write_failure(self):
        self.enable_archive()
        for limit in ("-1", "invalid", "999999999999"):
            os.environ["VAPORGROW_ARCHIVE_MIN_FREE_MIB"] = limit
            with self.assertLogs("uvicorn.error", level="ERROR"):
                self.assertEqual(self.send(mode="live").json()["archive"], "failed")
        os.environ["VAPORGROW_ARCHIVE_MIN_FREE_MIB"] = "0"
        with patch("vaporgrow.camera_archive.os.link", side_effect=OSError("disk full")), \
                self.assertLogs("uvicorn.error", level="ERROR"):
            self.assertEqual(self.send(mode="live").json()["archive"], "failed")
        self.assertFalse(list(self.media.rglob("*.tmp")))
        self.assertFalse(list(self.media.rglob("*.jpg")))
        self.assertEqual(self.send(mode="live").json()["archive"], "stored")

    def test_archive_refuses_symlink(self):
        self.enable_archive()
        (self.media / "images/VL-001").symlink_to(self.media.parent)
        with self.assertLogs("uvicorn.error", level="ERROR"):
            self.assertEqual(self.send(mode="live").json()["archive"], "failed")
        self.assertFalse((self.media.parent / "2023").exists())
