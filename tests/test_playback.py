import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from vaporgrow import camera_archive
from vaporgrow import cameras


class Playback(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(camera_archive, "MEDIA", root))
        self.verify = self.enterContext(patch.object(camera_archive, "_verify_media"))
        self.enterContext(patch.dict(os.environ, VAPORGROW_ARCHIVE_UUID="test",
                                     VAPORGROW_CAMERA_KEYS=json.dumps({"VL-001": "a"*64})))
        self.base = "/api/cameras/VL-001/timelapse"
        self.url = self.base + "/rolling.mp4?generated=30"
        self.folder = root / "timelapse/VL-001"
        for name in ("rolling/latest", "daily/2026-12-19", "daily/secret"):
            path = self.folder / (name + ".mp4")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"0123456789")
            os.setxattr(path, "user.vaporgrow", b'{"first":10,"last":20,"frames":2,"generated":30}')
        app = FastAPI()
        app.include_router(cameras.router)
        self.client = self.enterContext(TestClient(app))

    def test_daylight_metadata(self):
        path = self.folder / "rolling/latest.mp4"
        meta = dict(first=10, last=20, frames=2, generated=30, daylight=True, latest_capture=25)
        os.setxattr(path, "user.vaporgrow", json.dumps(meta).encode())
        self.assertEqual(self.client.get(self.base).json()[0], dict(meta, id="rolling"))

    def test_catalog_and_ranges(self):
        data = self.client.get(self.base).json()
        self.assertEqual([x["id"] for x in data], ["rolling", "2026-12-19"])
        self.assertEqual(self.client.head(self.url).headers["content-length"], "10")
        resp = self.client.get(self.url, headers={"Range": "bytes=2-5"})
        self.assertEqual(resp.status_code, 206)
        self.assertEqual(resp.content, b"2345")
        self.assertEqual(resp.headers["content-range"], "bytes 2-5/10")
        self.assertEqual(self.client.get(self.url.replace("rolling", "2026-12-19")).content,
                         b"0123456789")
        self.assertEqual(self.client.get(self.url.replace("30", "29")).status_code, 410)
        self.assertEqual(self.client.get(self.url.replace("rolling", "secret")).status_code, 404)

    def test_isolation(self):
        self.verify.side_effect = OSError()
        self.assertEqual(self.client.get(self.base).json(), [])
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.verify.side_effect = None
        target = self.folder / "rolling/latest.mp4"
        target.unlink()
        target.symlink_to(self.folder / "daily/secret.mp4")
        self.assertEqual(self.client.get(self.url).status_code, 404)
        os.environ.pop("VAPORGROW_CAMERA_KEYS")
        self.assertEqual(self.client.get(self.base).status_code, 404)
