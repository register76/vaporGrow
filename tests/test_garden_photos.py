import io
import os
import unittest
from unittest.mock import patch

from PIL import Image
if __package__:
    from . import test_garden_api as fixture
else:
    import test_garden_api as fixture


class PhotoTests(unittest.TestCase):
    def setUp(self):
        fixture.GardenAPI.setUpClass()
        case = fixture.GardenAPI()
        self.addCleanup(case.doCleanups)
        case.setUp()
        self.root = case.cfg.parent
        (self.root / "journal").mkdir()
        self.enterContext(patch.dict(os.environ, VAPORGROW_ARCHIVE_UUID="test",
                                     VAPORGROW_JOURNAL_PHOTOS="1", VAPORGROW_ARCHIVE_MIN_FREE_MIB="0"))
        self.enterContext(patch("vaporgrow.camera_archive.MEDIA", self.root))
        self.mount = self.enterContext(patch("vaporgrow.camera_archive._verify_media"))
        self.client = case.client
        self.h = case.headers() | {"Content-Type": "image/jpeg"}
        self.reader = case.headers("reader") | {"Content-Type": "image/jpeg"}
        entry = self.client.post(fixture.ENTRIES, headers=case.headers(), json=case.entry).json()
        self.url = fixture.ENTRIES + "/" + str(entry["id"]) + "/photos"
        photo = io.BytesIO()
        exif = Image.Exif()
        exif[36867] = "2026:12:26 13:24:00"
        exif[274] = 6
        exif[315] = "private"
        Image.new("RGB", (640, 400), "green").save(photo, "JPEG", exif=exif)
        self.data = photo.getvalue()

    def post(self):
        return self.client.post(self.url, headers=self.h, content=self.data)

    def test_upload_retry_thumbnail_and_privacy(self):
        first = self.post()
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.json(), self.post().json())
        result = self.client.get(self.url, headers=self.reader)
        self.assertEqual(result.json(), [first.json() | {"captured": "2026-12-26T13:24:00"}])
        for size, expected in (("thumb", (200, 320)), ("image", (400, 640))):
            path = self.url + "/" + first.json()["id"] + "/" + size
            self.assertEqual(self.client.get(path).status_code, 401)
            r = self.client.get(path, headers=self.reader)
            self.assertIn("no-store", r.headers["cache-control"])
            with Image.open(io.BytesIO(r.content)) as img:
                self.assertEqual(img.size, expected)
                self.assertFalse(img.getexif())

    def test_auth_and_validation(self):
        for headers, expected in (({}, 401), (self.reader, 403),
                                  (self.h | {"Origin": "https://other.example"}, 403),
                                  (self.h | {"Content-Type": "text/plain"}, 415),
                                  (self.h, 422)):
            r = self.client.post(self.url, headers=headers, content=b"invalid")
            self.assertEqual(r.status_code, expected)
        self.assertEqual(self.client.get(fixture.ENTRIES + "/999/photos", headers=self.h).status_code, 404)
        self.assertEqual(list((self.root / "journal").iterdir()), [])

    def test_history_counts_published_photos_without_requiring_media(self):
        def entry():
            result = self.client.get(fixture.ENTRIES, headers=self.reader)
            self.assertEqual(result.status_code, 200)
            self.assertNotIn("request_id", result.text)
            return result.json()["items"][0]

        self.assertEqual(entry()["photo_count"], 0)
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(entry()["photo_count"], 1)
        self.mount.side_effect = OSError()
        self.assertNotIn("photo_count", entry())
        self.mount.reset_mock()
        with patch.dict(os.environ, VAPORGROW_JOURNAL_PHOTOS="0"):
            self.assertNotIn("photo_count", entry())
        self.mount.assert_not_called()

    def test_media_failure(self):
        self.mount.side_effect = OSError()
        self.assertEqual(self.post().status_code, 503)
        self.mount.side_effect = None
        with patch.dict(os.environ, VAPORGROW_ARCHIVE_MIN_FREE_MIB="999999999"):
            self.assertEqual(self.post().status_code, 507)
        self.assertEqual(self.client.get(self.url, headers=self.reader).json(), [])
        with patch.dict(os.environ, VAPORGROW_JOURNAL_PHOTOS="0"):
            self.assertEqual(self.post().status_code, 503)

    def test_scope_and_limit(self):
        from types import SimpleNamespace
        from fastapi import HTTPException
        from vaporgrow import garden_photos
        with self.assertRaises(HTTPException) as error:
            garden_photos.entry_key(self.root / "db", 1, SimpleNamespace(site_id=1, bed_id=2))
        self.assertEqual(error.exception.status_code, 404)
        with patch.object(garden_photos, "MAX_BYTES", 10):
            self.assertEqual(self.post().status_code, 413)
        with patch.object(garden_photos, "MAX_PHOTOS", 0):
            self.assertEqual(self.post().status_code, 409)

    def test_iphone_heif_still_and_jpeg_label(self):
        import pillow_heif
        photo = io.BytesIO()
        exif = Image.Exif()
        exif[36867] = "2026:12:27 13:02:00"
        exif[315] = "private"
        pillow_heif.from_pillow(Image.new("RGB", (480, 640), "green")).save(photo, exif=exif.tobytes())
        self.data = photo.getvalue()
        for mime in ("image/heic", "image/heif", "image/jpeg"):
            self.h["Content-Type"] = mime
            result = self.post()
            self.assertEqual(result.status_code, 200, result.text)
        listing = self.client.get(self.url, headers=self.reader).json()
        self.assertEqual(len(listing), 1)
        self.assertEqual(listing[0]["captured"], "2026-12-27T13:02:00")
        path = self.url + "/" + listing[0]["id"] + "/image"
        with Image.open(io.BytesIO(self.client.get(path, headers=self.reader).content)) as img:
            self.assertEqual((img.format, img.size), ("JPEG", (480, 640)))
            self.assertFalse(img.getexif())

    def test_primary_mpo_and_bad_heic(self):
        photo = io.BytesIO()
        primary = Image.new("RGB", (640, 480))
        primary.save(photo, "MPO", save_all=True, append_images=[Image.new("RGB", (80, 60))])
        self.data = photo.getvalue()
        self.assertEqual(self.post().status_code, 200)
        self.h["Content-Type"] = "image/heic"
        self.data = b"\x00\x00\x00\x18ftypheic" + bytes(30)
        self.assertEqual(self.post().status_code, 422)
