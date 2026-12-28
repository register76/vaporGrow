"""Optional latest-frame store, independent of sensor telemetry."""
import hashlib
import hmac
import io
import json
import os
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response
from PIL import Image
from starlette.concurrency import run_in_threadpool

from vaporgrow.camera_archive import archive

router = APIRouter(prefix="/api/cameras")
MAX_BYTES = 5 * 1024 * 1024
NO_CACHE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


def keys():
    try:
        mapping = json.loads(os.getenv("VAPORGROW_CAMERA_KEYS", "{}"))
        if isinstance(mapping, dict) and all(
            re.fullmatch(r"[A-Z0-9-]{1,32}", name)
            and isinstance(key, str) and re.fullmatch("[0-9a-f]{64}", key)
            for name, key in mapping.items()
        ):
            return mapping
    except ValueError:
        pass
    raise HTTPException(503, "Invalid camera configuration")


def database():
    path = os.getenv("VAPORGROW_CAMERA_DB", str(Path(__file__).resolve().parents[1] / "cameras.db"))
    db = sqlite3.connect(path, timeout=3)
    db.execute("""CREATE TABLE IF NOT EXISTS latest (
        camera TEXT PRIMARY KEY, captured INTEGER, mode TEXT, jpeg BLOB)""")
    return db


def save(camera, captured, mode, raw):
    # Re-encode pixels only so metadata and appended content never reach viewers.
    try:
        with Image.open(io.BytesIO(raw), formats=["JPEG"]) as image:
            if image.width > 4608 or image.height > 4608 or image.width * image.height > 13000000:
                raise ValueError
            out = io.BytesIO()
            image.convert("RGB").save(out, "JPEG", quality=90)
    except (OSError, ValueError, Image.DecompressionBombError, SyntaxError):
        raise HTTPException(422, "Invalid or oversized JPEG") from None

    with closing(database()) as db, db:
        result = db.execute("""INSERT INTO latest VALUES (?, ?, ?, ?)
            ON CONFLICT(camera) DO UPDATE SET captured=excluded.captured,
            mode=excluded.mode, jpeg=excluded.jpeg
            WHERE excluded.captured > latest.captured""",
            (camera, captured, mode, out.getvalue()))
        updated = bool(result.rowcount)

    # Commit the latest frame before touching optional media storage.
    response = {"updated": updated}
    if mode == "live":
        outcome = archive(camera, captured, out.getvalue())
        if outcome != "disabled":
            response["archive"] = outcome
    return response


@router.post("/{camera}/frames")
async def receive(camera: str, request: Request):
    key = keys().get(camera)
    headers = request.headers
    stamp = headers.get("x-captured-ms", "")
    mode = headers.get("x-camera-mode", "")
    signature = headers.get("x-signature", "")
    if not key or not re.fullmatch("[0-9a-f]{64}", signature):
        raise HTTPException(401, "Camera authentication failed")
    if not re.fullmatch("[0-9]{13}", stamp) or mode not in ("simulation", "live"):
        raise HTTPException(400, "Invalid frame metadata")
    if headers.get("content-type") != "image/jpeg":
        raise HTTPException(415, "Expected image/jpeg")
    if int(stamp) > time.time() * 1000 + 60000:
        raise HTTPException(400, "Check camera clock")

    mac = hmac.new(key.encode(), f"{camera}\n{stamp}\n{mode}\n".encode(), hashlib.sha256)
    raw = bytearray()
    async for part in request.stream():
        if len(raw) + len(part) > MAX_BYTES:
            raise HTTPException(413, "Frame exceeds 5 MiB")
        mac.update(part)
        raw.extend(part)
    if not hmac.compare_digest(mac.hexdigest(), signature):
        raise HTTPException(401, "Camera authentication failed")
    return await run_in_threadpool(save, camera, int(stamp), mode, raw)


@router.get("")
def status(response: Response):
    response.headers.update(NO_CACHE)
    cameras = keys()
    if not cameras:
        return []
    with closing(database()) as db:
        frames = {name: (stamp, mode) for name, stamp, mode in
                  db.execute("SELECT camera, captured, mode FROM latest")}
    return [{"id": name, "captured_ms": frames.get(name, (None, None))[0],
             "mode": frames.get(name, (None, None))[1]} for name in sorted(cameras)]


@router.get("/{camera}/latest.jpg")
def latest(camera: str, captured_ms: int):
    if camera not in keys():
        raise HTTPException(404)
    with closing(database()) as db:
        row = db.execute("SELECT jpeg FROM latest WHERE camera=? AND captured=?",
                         (camera, captured_ms)).fetchone()
    if not row:
        raise HTTPException(404)
    return Response(row[0], media_type="image/jpeg", headers=NO_CACHE)


@router.get("/VL-001/timelapse")
def movies(response: Response):
    from vaporgrow import playback

    if "VL-001" not in keys():
        raise HTTPException(404)
    response.headers.update(NO_CACHE)
    return playback.catalog()


@router.api_route("/VL-001/timelapse/{key}.mp4", methods=["GET", "HEAD"])
def movie(key: str, generated: int):
    from vaporgrow import playback

    if "VL-001" not in keys():
        raise HTTPException(404)
    return playback.video(key, generated, NO_CACHE)
