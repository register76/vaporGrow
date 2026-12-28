"""Private journal JPEGs. No mounted directory is served as static content."""
import hashlib
import io
import json
import os
import re
import sqlite3
import stat
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException
from PIL import Image, ImageOps

import pillow_heif

from vaporgrow import camera_archive

MAX_BYTES = 12 * 1024 * 1024
MAX_PHOTOS = 12
HEIF = {"image/heic", "image/heif"}
TYPES = dict.fromkeys(HEIF, "HEIF") | {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
NAME = re.compile(r"([0-9a-f]{64})-(\d{14}|unknown)\.jpg")
FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def enabled():
    return os.getenv("VAPORGROW_JOURNAL_PHOTOS") == "1" and bool(os.getenv("VAPORGROW_ARCHIVE_UUID"))


def entry_key(database, entry, access):
    if not enabled():
        raise HTTPException(503, "Journal photos disabled")
    uri = Path(database).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        row = db.execute("""SELECT site_id, bed_id, id, actor, request_id FROM garden_entries
            WHERE id=? AND site_id=? AND bed_id=?""", (entry, access.site_id, access.bed_id)).fetchone()
    if not row:
        raise HTTPException(404, "Entry unavailable")
    # Bind to the original submission even if a database rollback reuses its numeric ID.
    return _key(row)


def _key(identity):
    return hashlib.sha256(json.dumps(identity).encode()).hexdigest()


def _open_photo(data, mime):
    # Some phone pickers advertise JPEG even when the payload is a HEIF still.
    if data[4:8] == b"ftyp" and mime in HEIF | {"image/jpeg"}:
        raw = bytes(data)
        if pillow_heif.get_file_mimetype(raw) not in HEIF:
            raise ValueError("unsupported container")
        photo = pillow_heif.open_heif(raw, thumbnails=False, depth_images=False, aux_images=False)
        width, height = photo.size
        if width * height > 26000000:
            raise HTTPException(422, "Image exceeds 26 MP")
        return photo.to_pillow()
    fmt = "JPEG" if mime in HEIF else TYPES[mime]
    return Image.open(io.BytesIO(data), formats=[fmt])


def normalize(data, mime):
    try:
        with _open_photo(data, mime) as image:
            if image.width * image.height > 26000000:
                raise HTTPException(422, "Image exceeds 26 MP")
            # MPO can represent a still photograph with an auxiliary image.
            # Use only its primary JPEG, never iterate over the extra frames.
            if image.format != "MPO" and getattr(image, "is_animated", False):
                raise ValueError()
            stamp = "unknown"
            try:
                exif = image.getexif()
                raw = exif.get_ifd(34665).get(36867) or exif.get(36867)
                if raw:
                    stamp = datetime.strptime(raw, "%Y:%m:%d %H:%M:%S").strftime("%Y%m%d%H%M%S")
            except (ValueError, TypeError, KeyError, OSError, SyntaxError):
                pass
            image.draft("RGB", (2560, 2560))
            image.thumbnail((2560, 2560))
            rgb = ImageOps.exif_transpose(image).convert("RGB")
            rgb.info.clear()
            full, thumb = io.BytesIO(), io.BytesIO()
            rgb.save(full, "JPEG", quality=90)
            rgb.thumbnail((320, 320))
            rgb.save(thumb, "JPEG", quality=82)
            return stamp, full.getvalue(), thumb.getvalue()
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError, OverflowError, EOFError, RuntimeError):
        raise HTTPException(422, "Could not decode a still photo. Try exporting as JPEG.") from None


@contextmanager
def _journal_root(write=False):
    import fcntl
    root = os.open(camera_archive.MEDIA, FLAGS)
    try:
        camera_archive._verify_media(root, os.environ["VAPORGROW_ARCHIVE_UUID"])
        if write:
            fcntl.flock(root, fcntl.LOCK_EX)
        base = os.open("journal", FLAGS, dir_fd=root)
        try:
            device = os.fstat(root).st_dev
            if os.fstat(base).st_dev != device:
                raise OSError("Unexpected media directory")
            yield base, device
        finally:
            os.close(base)
    finally:
        os.close(root)


@contextmanager
def _entry_folder(base, device, key, write=False):
    if write:
        try:
            os.mkdir(key, 0o700, dir_fd=base)
            os.fsync(base)
        except FileExistsError:
            pass
    try:
        fd = os.open(key, FLAGS, dir_fd=base)
    except FileNotFoundError:
        if write:
            raise
        yield None
        return
    try:
        if os.fstat(fd).st_dev != device:
            raise OSError("Unexpected photo directory")
        yield fd
    finally:
        os.close(fd)


@contextmanager
def folder(key, write=False):
    with _journal_root(write) as (base, device):
        with _entry_folder(base, device, key, write) as fd:
            yield fd


def add_counts(rows):
    """Count published photos for one authorized page without opening images."""
    if not rows or not enabled():
        return
    try:
        with _journal_root() as (base, device):
            for row in rows:
                key = _key([row[name] for name in ("site_id", "bed_id", "id", "actor", "request_id")])
                try:
                    with _entry_folder(base, device, key) as fd:
                        row["photo_count"] = len(catalog(fd))
                except OSError:
                    continue  # Leave an unavailable count unknown.
    except (OSError, ValueError, KeyError):
        return  # Journal text remains available during a media outage.


def catalog(fd):
    if fd is None:
        return {}
    return {m[1]: m[2] for name in os.listdir(fd) if (m := NAME.fullmatch(name))}


def photos(key):
    with folder(key) as fd:
        return [{"id": digest, "captured": None if stamp == "unknown" else
                 datetime.strptime(stamp, "%Y%m%d%H%M%S").isoformat()}
                for digest, stamp in sorted(catalog(fd).items(), key=lambda pair: pair[1])]


def store(key, data, mime):
    digest = hashlib.sha256(data).hexdigest()
    stamp, full, thumb = normalize(data, mime)
    with folder(key, True) as fd:
        existing = catalog(fd)
        if digest in existing:
            return {"id": digest}
        if len(existing) >= MAX_PHOTOS:
            raise HTTPException(409, "Photo limit reached")
        reserve = max(0, int(os.getenv("VAPORGROW_ARCHIVE_MIN_FREE_MIB", "2048")))
        space = os.fstatvfs(fd)
        if space.f_bavail * space.f_frsize < reserve * 1024**2 + len(full) + len(thumb) + 16384:
            raise HTTPException(507, "Media reserve reached")
        # Only the full image publishes a catalog entry.
        small = digest + ".thumb"
        try:
            os.unlink(small, dir_fd=fd)
        except FileNotFoundError:
            pass
        camera_archive._publish(fd, small, thumb)
        camera_archive._publish(fd, f"{digest}-{stamp}.jpg", full)
        return {"id": digest}


def read(key, digest, size):
    with folder(key) as fd:
        stamp = catalog(fd).get(digest)
        if not stamp or size not in ("thumb", "image"):
            raise HTTPException(404, "Photo unavailable")
        name = digest + ".thumb" if size == "thumb" else f"{digest}-{stamp}.jpg"
        with os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd), "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise OSError("Unexpected media file")
            return stream.read()
