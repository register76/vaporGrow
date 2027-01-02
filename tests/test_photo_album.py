import io
import json
import os
import sqlite3
import unittest
from contextlib import closing
from datetime import datetime, timezone
from unittest.mock import patch

from PIL import Image

from backend import camera_archive, garden_photos

if __package__:
    from . import test_garden_api as fixture
else:
    import test_garden_api as fixture

ALBUM = "/api/garden/album"


class AlbumTests(unittest.TestCase):
    def setUp(self):
        fixture.GardenAPI.setUpClass()
        case = fixture.GardenAPI()
        self.addCleanup(case.doCleanups)
        case.setUp()
        self.case = case
        self.client = case.client
        self.reader = case.headers("reader")
        self.root = case.cfg.parent
        (self.root / "journal").mkdir()
        (self.root / "images").mkdir()
        self.enterContext(patch.dict(os.environ, {
            "VAPORGROW_ARCHIVE_UUID": "test", "VAPORGROW_JOURNAL_PHOTOS": "1",
            "VAPORGROW_ARCHIVE_MIN_FREE_MIB": "0",
            "VAPORGROW_CAMERA_KEYS": json.dumps({"VL-001": "a" * 64, "VL-002": "b" * 64}),
        }))
        self.enterContext(patch.object(camera_archive, "MEDIA", self.root))
        self.mount = self.enterContext(patch.object(camera_archive, "_verify_media"))

    @staticmethod
    def jpeg(stamp=None):
        buffer = io.BytesIO()
        exif = Image.Exif()
        if stamp:
            exif[36867] = stamp
        Image.new("RGB", (640, 400), "green").save(buffer, "JPEG", exif=exif)
        return buffer.getvalue()

    def journal(self, stamp=None):
        entry = self.client.post(fixture.ENTRIES, headers=self.case.headers(), json=self.case.entry)
        self.assertEqual(entry.status_code, 200, entry.text)
        eid = entry.json()["id"]
        upload = self.client.post(f"{fixture.ENTRIES}/{eid}/photos",
                                  headers=self.case.headers() | {"Content-Type": "image/jpeg"},
                                  content=self.jpeg(stamp))
        self.assertEqual(upload.status_code, 200, upload.text)
        return eid

    def frame(self, iso, camera="VL-001"):
        when = datetime.fromisoformat(iso).astimezone(timezone.utc)
        stamp = str(int(when.timestamp() * 1000))
        folder = self.root / "images" / camera / when.strftime("%Y/%m/%d")
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{camera}_{stamp}.jpg"
        path.write_bytes(self.jpeg())
        return stamp, path

    def get(self, **params):
        r = self.client.get(ALBUM, headers=self.reader, params=params)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("no-store", r.headers["cache-control"])
        return r.json()

    def test_combined_highlights_and_filtering(self):
        eid = self.journal("2026:12:26 13:24:00")
        self.journal()
        self.frame("2026-12-26T08:00:00-05:00")
        noon, _ = self.frame("2026-12-26T12:01:00-05:00")
        self.frame("2026-12-26T16:00:00-05:00")
        # Camera timestamp belongs to the previous Eastern date, despite UTC directory.
        late, _ = self.frame("2026-12-26T23:30:00-05:00", "VL-002")
        self.frame("2026-12-27T12:00:00-05:00")
        self.frame("2026-12-26T12:00:00-05:00", "VL-999")
        result = self.get()
        self.assertEqual(result["timezone"], "America/New_York")
        self.assertEqual(len(result["items"]), 5)
        day = [x for x in result["items"] if x["day"] == "2026-12-26"]
        self.assertEqual({x["source"] for x in day}, {"journal", "VL-001", "VL-002"})
        self.assertIn("camera:VL-001:" + noon, {x["id"] for x in day})
        self.assertIn("camera:VL-002:" + late, {x["id"] for x in day})
        journal = [x for x in result["items"] if x["source"] == "journal"]
        self.assertEqual({x["date_basis"] for x in journal}, {"exif", "journal"})
        fallback = next(x for x in journal if x["captured"] is None)
        self.assertEqual(fallback["day"], "2026-12-20")
        self.assertEqual(fallback["entry_id"], eid)
        self.assertNotIn("actor", str(result))
        self.assertNotIn("request_id", str(result))
        filtered = self.get(source="VL-001", mode="all", start="2026-12-26", end="2026-12-26")
        self.assertEqual(len(filtered["items"]), 3)
        self.assertEqual(len(self.get(season_id=1)["items"]), 2)
        self.assertEqual(len(self.get(source="journal", start="2026-12-26")["items"]), 1)

    def test_paging_without_duplicates(self):
        self.journal()
        for minute in range(5):
            self.frame(f"2026-12-26T12:{minute:02}:00-05:00")
        # Equal local timestamps from distinct cameras are independent.
        self.frame("2026-12-26T12:00:00-05:00", "VL-002")
        all_items = self.get(mode="all")["items"]
        ids = []
        cursor = None
        while True:
            page = self.get(mode="all", limit=2, **({"before": cursor} if cursor else {}))
            ids.extend(x["id"] for x in page["items"])
            cursor = page["next"]
            if not cursor:
                break
        self.assertEqual(ids, [x["id"] for x in all_items])
        self.assertEqual(len(set(ids)), 7)

    def test_authorization_and_read_only_image_access(self):
        eid = self.journal()
        stamp, path = self.frame("2026-12-26T12:00:00-05:00")
        before = path.read_bytes()
        stat = path.stat()
        url = ALBUM + f"/cameras/VL-001/{stamp}"
        for endpoint in (ALBUM, url + "/thumb", url + "/image", ALBUM + f"/entries/{eid}"):
            self.assertEqual(self.client.get(endpoint).status_code, 401)
            self.assertEqual(self.client.get(endpoint, headers=self.case.headers("unknown")).status_code, 403)
            self.assertIn(self.client.post(endpoint, headers=self.case.headers()).status_code, (403, 405))
        for suffix, size in (("thumb", (320, 200)), ("image", (640, 400))):
            result = self.client.get(url + "/" + suffix, headers=self.reader)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertIn("no-store", result.headers["cache-control"])
            self.assertEqual(result.headers["x-content-type-options"], "nosniff")
            with Image.open(io.BytesIO(result.content)) as photo:
                self.assertEqual(photo.size, size)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(path.stat().st_mtime_ns, stat.st_mtime_ns)
        self.assertEqual(list(path.parent.iterdir()), [path])
        linked = self.client.get(ALBUM + f"/entries/{eid}", headers=self.reader)
        self.assertEqual(linked.json()["id"], eid)
        self.assertNotIn("actor", linked.json())
        self.assertNotIn("request_id", linked.json())
        self.assertEqual(self.client.get(ALBUM + "/entries/999", headers=self.reader).status_code, 404)

    def test_scope_and_revoked_camera(self):
        self.journal()
        # Create a photo for another bed with a different entry identity.
        with closing(sqlite3.connect(self.root / "db")) as db, db:
            db.execute("INSERT INTO garden_beds(id,site_id,code) VALUES(2,1,'Other')")
            row = db.execute("SELECT actor,request_id,local_date,timezone FROM garden_entries").fetchone()
            db.execute("""INSERT INTO garden_entries(id,site_id,bed_id,season_id,activity,local_date,
                         timezone,source,actor,request_id,notes)
                         VALUES(99,1,2,1,'note',?,?,'manual',?,'other','private')""",
                       (row[2], row[3], row[0]))
            key = garden_photos._key([1, 2, 99, row[0], "other"])
        garden_photos.store(key, self.jpeg(), "image/jpeg")
        self.assertEqual(len(self.get(source="journal")["items"]), 1)
        self.assertEqual(self.client.get(ALBUM + "/entries/99", headers=self.reader).status_code, 404)
        stamp, _ = self.frame("2026-12-26T12:00:00-05:00", "VL-002")
        with patch.dict(os.environ, VAPORGROW_CAMERA_KEYS=json.dumps({"VL-001": "a" * 64})):
            self.assertTrue(all(x["source"] != "VL-002" for x in self.get()["items"]))
            self.assertEqual(self.client.get(ALBUM + f"/cameras/VL-002/{stamp}/image",
                                             headers=self.reader).status_code, 404)

    def test_media_outage_and_invalid_queries(self):
        self.mount.side_effect = OSError("mount unavailable")
        page = self.get()
        self.assertEqual(page["items"], [])
        self.assertTrue(page["warnings"])
        self.mount.side_effect = None
        for params in ({"source": "other"}, {"mode": "wrong"}, {"limit": 101},
                       {"limit": 0}, {"before": "invalid"}, {"season_id": 999},
                       {"source": "VL-001", "season_id": 1},
                       {"start": "2026-12-31", "end": "2026-12-01"}):
            result = self.client.get(ALBUM, headers=self.reader, params=params)
            self.assertEqual(result.status_code, 422, result.text)
        with patch.dict(os.environ, VAPORGROW_JOURNAL_PHOTOS="0"):
            self.assertIn("Journal photos disabled.", self.get(source="journal")["warnings"])
        self.journal()
        with patch.dict(os.environ, VAPORGROW_CAMERA_KEYS="invalid"):
            page = self.get()
            self.assertEqual(len(page["items"]), 1)
            self.assertIn("Camera configuration unavailable.", page["warnings"])

    def test_symlink_and_misplaced_archive_files_not_exposed(self):
        stamp, path = self.frame("2026-12-26T12:00:00-05:00")
        target = self.root / "external.jpg"
        target.write_bytes(self.jpeg())
        path.unlink()
        path.symlink_to(target)
        misplaced = path.parent / "VL-001_1798830907210.jpg"
        misplaced.write_bytes(self.jpeg())
        self.assertEqual(self.get(source="VL-001", mode="all")["items"], [])
        for url in (ALBUM + f"/cameras/VL-001/{stamp}/image",
                    ALBUM + "/cameras/VL-001/1798830907210/image"):
            self.assertIn(self.client.get(url, headers=self.reader).status_code, (404, 503))
        self.assertEqual(target.read_bytes(), self.jpeg())


if __name__ == "__main__":
    unittest.main()
