import json
import os
import shutil
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import timelapse as tl


class Movies(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for part in ("tmp", "images/VL-001/2026/12/20", "timelapse/VL-001/daily",
                     "timelapse/VL-001/rolling"):
            (self.root / part).mkdir(parents=True)
        self.start = 1797784524645
        self.folder = self.root / "images/VL-001/2026/12/20"
        self.target = self.root / "timelapse/VL-001/rolling/latest.mp4"
        for i in (2, 0, 1):
            Image.new("RGB", (160, 90), (i*80, 0, 0)).save(
                self.folder / f"VL-001_{self.start+i}.jpg")
        self.enterContext(patch.dict(os.environ, VAPORGROW_ARCHIVE_MIN_FREE_MIB="0"))

    def test_dst(self):
        for day, hours in (("2026-03-09", 23), ("2026-11-02", 25)):
            now = int(datetime.fromisoformat(day).replace(tzinfo=tl.ZONE).timestamp()*1000)
            a, b = tl.windows(now)["daily"]
            self.assertEqual(b-a, hours*3600000)
            self.assertEqual(tl.windows(now)["rolling"], (now-tl.DAY, now))

    def test_bounds(self):
        items = tl.frames(self.root, self.start, self.start+2)
        self.assertEqual([t for t, _ in items], [self.start, self.start+1])
        tl.render(self.root, "rolling", self.start, self.start+1)
        self.assertFalse(self.target.exists())

    def test_staging_inside_each_destination(self):
        # Separate systemd writable paths can share st_dev but reject link/rename.
        for kind in ("daily", "rolling"):
            folder = self.root / "timelapse/VL-001" / kind

            def interrupt(work, items):
                self.assertEqual(work.parent, folder)
                (work / "video.mp4").write_bytes(b"partial")
                raise ValueError("interrupted")

            with patch.object(tl, "encode", interrupt), self.assertRaisesRegex(ValueError, "interrupted"):
                tl.render(self.root, kind, self.start, self.start+2)
            self.assertEqual(list(folder.iterdir()), [])

    def test_protect(self):
        self.target.write_bytes(b"old")
        with patch.object(tl, "encode", side_effect=ValueError), self.assertRaises(ValueError):
            tl.render(self.root, "rolling", self.start, self.start+2)
        with patch.dict(os.environ, VAPORGROW_ARCHIVE_MIN_FREE_MIB="999999999"), self.assertRaises(OSError):
            tl.render(self.root, "rolling", self.start, self.start+2)
        self.assertEqual(self.target.read_bytes(), b"old")
        self.assertFalse([p for p in self.target.parent.iterdir() if p != self.target])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
    def test_real_movies(self):
        for kind in ("rolling", "daily"):
            tl.render(self.root, kind, self.start, self.start+3)
        self.assertEqual(json.loads(os.getxattr(self.target, tl.ATTR))["frames"], 3)
        with patch.object(tl, "encode", side_effect=AssertionError):
            tl.render(self.root, "daily", self.start, self.start+3)
