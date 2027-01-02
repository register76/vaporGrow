"""Read-only album over the existing journal and physical camera archives."""
import heapq
import io
import os
import re
import sqlite3
import stat
from contextlib import closing, contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Request
from fastapi.responses import Response
from PIL import Image

from backend import camera_archive, cameras, garden_photos

FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
CAMERA = re.compile(r"[A-Z0-9-]{1,32}")
STAMP = re.compile(r"[0-9]{13}")
MAX_IMAGE_BYTES = 32 * 1024 * 1024


@contextmanager
def directory(parent, name, device):
    """Keep all media reads anchored to the verified mount; never follow links."""
    fd = os.open(name, FLAGS, dir_fd=parent)
    try:
        if os.fstat(fd).st_dev != device:
            raise OSError("Unexpected media directory")
        yield fd
    finally:
        os.close(fd)


@contextmanager
def archive_root():
    uuid = os.getenv("VAPORGROW_ARCHIVE_UUID")
    if not uuid:
        raise OSError("Archive disabled")
    root = os.open(camera_archive.MEDIA, FLAGS)
    try:
        camera_archive._verify_media(root, uuid)
        device = os.fstat(root).st_dev
        with directory(root, "images", device) as images:
            yield images, device
    finally:
        os.close(root)


def components(fd, pattern):
    """Enumerate only real directories of the expected form."""
    with os.scandir(fd) as entries:
        for item in entries:
            if re.fullmatch(pattern, item.name) and item.is_dir(follow_symlinks=False):
                yield item.name


def in_range(day, start, end):
    return (start is None or start <= day) and (end is None or day <= end)


def camera_frames(camera, zone, start, end):
    """Yield metadata only; never load pixels to construct the catalog."""
    with archive_root() as (images, device):
        # A configured camera may not have captured its first live frame yet.
        try:
            with directory(images, camera, device) as cam:
                for year in components(cam, r"[0-9]{4}"):
                    if (start and int(year) < start.year - 1 or
                            end and int(year) > end.year + 1):
                        continue
                    with directory(cam, year, device) as y:
                        for month in components(y, r"[0-9]{2}"):
                            with directory(y, month, device) as m:
                                for day in components(m, r"[0-9]{2}"):
                                    try:
                                        utc_day = date(int(year), int(month), int(day))
                                    except ValueError:
                                        continue
                                    # Local day may differ from UTC by one day.
                                    if (start and utc_day.toordinal() < start.toordinal() - 1 or
                                            end and utc_day.toordinal() > end.toordinal() + 1):
                                        continue
                                    with directory(m, day, device) as folder:
                                        yield from day_frames(folder, camera, utc_day, zone, start, end)
        except FileNotFoundError:
            if camera in os.listdir(images):
                raise


def day_frames(folder, camera, utc_day, zone, start, end):
    pattern = re.compile(re.escape(camera) + r"_([0-9]{13})\.jpg")
    device = os.fstat(folder).st_dev
    with os.scandir(folder) as entries:
        for file in entries:
            match = pattern.fullmatch(file.name)
            if not match or not file.is_file(follow_symlinks=False):
                continue
            try:
                if file.stat(follow_symlinks=False).st_dev != device:
                    continue
            except FileNotFoundError:
                continue
            instant = datetime.fromtimestamp(int(match[1]) / 1000, timezone.utc)
            if instant.date() != utc_day:  # Ignore inconsistent or misplaced files.
                continue
            local = instant.astimezone(zone)
            if not in_range(local.date(), start, end):
                continue
            path = f"/api/garden/album/cameras/{camera}/{match[1]}"
            yield {
                "id": f"camera:{camera}:{match[1]}",
                "source": camera, "day": local.date().isoformat(),
                "captured": local.isoformat(timespec="milliseconds"),
                "date_basis": "camera", "thumbnail": path + "/thumb",
                "image": path + "/image", "entry_id": None,
            }


def highlights(items):
    """One camera photo per local day, closest to local noon (ties: newest)."""
    selected = {}
    for item in items:
        instant = datetime.fromisoformat(item["captured"])
        seconds = instant.hour * 3600 + instant.minute * 60 + instant.second + instant.microsecond / 1e6
        rank = (abs(seconds - 43200), -instant.timestamp(), item["id"])
        day = item["day"]
        if day not in selected or rank < selected[day][0]:
            selected[day] = rank, item
    return (item for _, item in selected.values())


def journal_frames(db, access, season, start, end):
    with garden_photos._journal_root() as (base, device):
        rows = db.execute("""SELECT site_id, bed_id, id, actor, request_id,
                local_date, activity, season_id FROM garden_entries
            WHERE site_id=? AND bed_id=? AND (? IS NULL OR season_id=?)""",
                          (access.site_id, access.bed_id, season, season))
        for row in rows:
            key = garden_photos._key(tuple(row)[:5])
            with garden_photos._entry_folder(base, device, key) as folder:
                if folder is None:
                    continue
                for digest, stamp in garden_photos.catalog(folder).items():
                    # EXIF is an unzoned camera wall clock. An unknown capture date
                    # uses the journal event date only for sorting/filtering.
                    captured = None
                    if stamp != "unknown":
                        try:
                            captured = datetime.strptime(stamp, "%Y%m%d%H%M%S").isoformat()
                        except ValueError:
                            continue
                    day = captured[:10] if captured else row["local_date"]
                    if not in_range(date.fromisoformat(day), start, end):
                        continue
                    full = f"{digest}-{stamp}.jpg"
                    if not all(regular(folder, name) for name in (full, digest + ".thumb")):
                        continue
                    path = f"/api/garden/entries/{row['id']}/photos/{digest}"
                    yield {
                        "id": f"journal:{row['id']}:{digest}",
                        "source": "journal", "day": day, "captured": captured,
                        "date_basis": "exif" if captured else "journal",
                        "thumbnail": path + "/thumb", "image": path + "/image",
                        "entry_id": row["id"], "activity": row["activity"],
                        "season_id": row["season_id"],
                    }


def regular(folder, name):
    try:
        info = os.stat(name, dir_fd=folder, follow_symlinks=False)
        return stat.S_ISREG(info.st_mode) and info.st_dev == os.fstat(folder).st_dev
    except FileNotFoundError:
        return False


def sort_key(item):
    # Compare wall-clock times without inventing a timezone for manual EXIF dates.
    captured = item["captured"]
    # An unknown time sorts below known times on the same day; this does not
    # create an observation timestamp. Preserve camera millisecond precision.
    clock = "0" if captured is None else "1" + datetime.fromisoformat(captured).time().isoformat(timespec="milliseconds")
    return "|".join((item["day"], clock, item["id"]))


def catalog(database, access, source, mode, start, end, season, limit, before):
    if start and end and start > end:
        raise HTTPException(422, "Invalid date range")
    if not 1 <= limit <= 100 or (before is not None and
                                not re.fullmatch(r"[0-9-]{10}\|(?:0|1[0-9:]{8}\.[0-9]{3})\|[A-Za-z0-9:-]{1,100}", before)):
        raise HTTPException(422, "Invalid album page")
    try:
        camera_ids = sorted(cameras.keys())
    except HTTPException:
        # Keep a usable journal when camera configuration is unavailable.
        camera_ids = []
        camera_warning = "Camera configuration unavailable."
    else:
        camera_warning = None
    if source not in ["all", "journal", *camera_ids]:
        raise HTTPException(422, "Unknown album source")
    if season is not None and source not in ("all", "journal"):
        raise HTTPException(422, "Season filters apply to journal photos only")
    warnings = []
    with closing(sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        site = db.execute("""SELECT s.timezone FROM garden_sites s JOIN garden_beds b ON s.id=b.site_id
                            WHERE s.id=? AND b.id=?""", (access.site_id, access.bed_id)).fetchone()
        if not site:
            raise HTTPException(403, "Garden scope unavailable")
        zone = ZoneInfo(site["timezone"])
        seasons = [dict(row) for row in db.execute("SELECT id, name FROM garden_seasons WHERE site_id=? ORDER BY name",
                                                  (access.site_id,))]
        if season is not None and season not in {item["id"] for item in seasons}:
            raise HTTPException(422, "Unknown garden season")

        def items():
            if source in ("all", "journal"):
                if not garden_photos.enabled():
                    warnings.append("Journal photos disabled.")
                else:
                    try:
                        yield from journal_frames(db, access, season, start, end)
                    except (OSError, ValueError, KeyError):
                        warnings.append("Journal photo storage unavailable.")
            if source != "journal" and season is None:
                if camera_warning:
                    warnings.append(camera_warning)
                for camera in camera_ids if source == "all" else [source]:
                    try:
                        frames = camera_frames(camera, zone, start, end)
                        yield from highlights(frames) if mode == "highlights" else frames
                    except (OSError, ValueError, KeyError):
                        warnings.append(f"{camera} archive unavailable.")

        page = heapq.nlargest(limit + 1, (item for item in items()
                                        if before is None or sort_key(item) < before), key=sort_key)
    return {
        "items": page[:limit], "next": sort_key(page[limit - 1]) if len(page) > limit else None,
        "sources": [{"id": "journal", "name": "Journal photos"}] +
                   [{"id": camera, "name": camera} for camera in camera_ids],
        "seasons": seasons, "timezone": zone.key, "warnings": warnings,
    }


def camera_image(camera, stamp, size):
    if not CAMERA.fullmatch(camera) or camera not in cameras.keys() or not STAMP.fullmatch(stamp):
        raise HTTPException(404, "Photo unavailable")
    instant = datetime.fromtimestamp(int(stamp) / 1000, timezone.utc)
    try:
        with archive_root() as (images, device):
            with directory(images, camera, device) as cam:
                with directory(cam, instant.strftime("%Y"), device) as year:
                    with directory(year, instant.strftime("%m"), device) as month:
                        with directory(month, instant.strftime("%d"), device) as folder:
                            name = f"{camera}_{stamp}.jpg"
                            with os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                                                   dir_fd=folder), "rb") as stream:
                                info = os.fstat(stream.fileno())
                                if (not stat.S_ISREG(info.st_mode) or info.st_dev != device or
                                        info.st_size > MAX_IMAGE_BYTES):
                                    raise HTTPException(404, "Photo unavailable")
                                data = stream.read(MAX_IMAGE_BYTES + 1)
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(404, "Photo unavailable")
    except FileNotFoundError:
        raise HTTPException(404, "Photo unavailable") from None
    if size == "thumb":
        try:
            with Image.open(io.BytesIO(data), formats=["JPEG"]) as image:
                if image.width > 4608 or image.height > 4608 or image.width * image.height > 13000000:
                    raise ValueError("Oversized frame")
                image.draft("RGB", (320, 320))
                image.thumbnail((320, 320))
                output = io.BytesIO()
                image.convert("RGB").save(output, "JPEG", quality=82)
                data = output.getvalue()
        except (OSError, ValueError, Image.DecompressionBombError, SyntaxError):
            raise HTTPException(404, "Photo unavailable") from None
    return Response(data, media_type="image/jpeg", headers=cameras.NO_CACHE)


def install(router, database):
    @router.get("/album")
    def list_album(request: Request, source: str = "all",
                   mode: Literal["highlights", "all"] = "highlights", start: date | None = None,
                   end: date | None = None, season_id: int | None = None, limit: int = 48,
                   before: str | None = None):
        return catalog(database, request.state.gardener.access, source, mode, start, end,
                       season_id, limit, before)

    @router.get("/album/cameras/{camera}/{stamp}/{size}")
    def archived_image(request: Request, camera: str, stamp: str, size: Literal["thumb", "image"]):
        return camera_image(camera, stamp, size)
