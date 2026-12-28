"""Hourly VL-001 renderer. All timestamps outside calendar selection are UTC ms."""
import json
import os
import stat
import subprocess
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from vaporgrow import camera_archive as archive
from vaporgrow import solar

ZONE = solar.ZONE
CAMERA = "VL-001"
ATTR = "user.vaporgrow"
LIMIT = 128 * 1024**2
DAY = 86400000


def windows(now):
    midnight = datetime.fromtimestamp(now / 1000, ZONE).replace(
        hour=0, minute=0, second=0, microsecond=0)
    yesterday = midnight - timedelta(days=1)
    return {"daily": (int(yesterday.timestamp()*1000), int(midnight.timestamp()*1000)),
            "rolling": (now - DAY, now)}


def checked(root, relative):
    path = root / relative
    if path.resolve(strict=True) != path or path.stat().st_dev != root.stat().st_dev:
        raise OSError("unexpected media path")
    return path


def frames(root, start, end):
    day = datetime.fromtimestamp(start / 1000, timezone.utc).date()
    last = datetime.fromtimestamp((end-1) / 1000, timezone.utc).date()
    result = {}
    while day <= last:
        folder = Path("images") / CAMERA / day.strftime("%Y/%m/%d")
        if (root / folder).exists():
            for image in checked(root, folder).glob(f"{CAMERA}_*.jpg"):
                stamp = image.stem.split("_")[1]
                if stamp.isascii() and stamp.isdigit() and start <= int(stamp) < end:
                    if not stat.S_ISREG(image.lstat().st_mode):
                        raise OSError("invalid frame")
                    result[int(stamp)] = checked(root, image.relative_to(root))
        day += timedelta(days=1)
    return sorted(result.items())


def daylight_frames(items):
    site = solar.location()
    for stamp, path in items:
        day = datetime.fromtimestamp(stamp / 1000, ZONE).date()
        rise, setting = solar.daylight(day, *site)
        if rise * 1000 <= stamp < setting * 1000:
            yield stamp, path


def encode(work, items):
    for i, (_, image) in enumerate(items):
        (work / f"{i:06}.jpg").symlink_to(image)
    movie = work / "video.mp4"
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-framerate", "6",
        "-i", str(work / "%06d.jpg"), "-vf", "scale=1920:1080:flags=lanczos,setsar=1",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-threads", "2",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", "-fs", str(LIMIT),
        str(movie)], check=True, timeout=600)
    count = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=nb_frames", "-of", "csv=p=0", str(movie)], timeout=30)
    if int(count) != len(items) or not 0 < movie.stat().st_size <= LIMIT:
        raise ValueError("incomplete video")
    return movie


def render(root, kind, start, end):
    folder = checked(root, Path("timelapse") / CAMERA / kind)
    name = (datetime.fromtimestamp(start / 1000, ZONE).date().isoformat()
            if kind == "daily" else "latest")
    target = folder / (name + ".mp4")
    if kind == "daily" and target.exists():
        return
    items = frames(root, start, end)
    mode = os.getenv("VAPORGROW_TIMELAPSE_MODE", "all")
    if mode not in ("all", "daylight"):
        raise ValueError("Expected all or daylight for VAPORGROW_TIMELAPSE_MODE")
    if mode == "daylight":
        latest_capture = items[-1][0] if items else None
        items = list(daylight_frames(items))
    if len(items) < 2:
        print(kind, "insufficient frames", len(items))
        return
    reserve = int(os.getenv("VAPORGROW_ARCHIVE_MIN_FREE_MIB", "2048")) * 1024**2
    space = os.statvfs(root)
    if reserve < 0 or space.f_bavail * space.f_frsize < reserve + 2 * LIMIT:
        raise OSError("free-space reserve reached")
    # Keep link and replace within one mount in the systemd namespace.
    with tempfile.TemporaryDirectory(dir=folder, prefix=".render-") as tmp:
        movie = encode(Path(tmp), items)
        data = dict(first=items[0][0], last=items[-1][0], frames=len(items),
                    generated=time.time_ns() // 1000000)
        if mode == "daylight":
            data.update(daylight=True, latest_capture=latest_capture)
        # The ext4 attribute travels with the inode through atomic replacement.
        os.setxattr(movie, ATTR, json.dumps(data).encode())
        movie.chmod(0o640)
        with movie.open("rb") as stream:
            os.fsync(stream.fileno())
        if kind == "daily":
            os.link(movie, target)
        else:
            movie.replace(target)
        print(kind, target.name, data)


def main():
    import fcntl

    root = archive.MEDIA
    fd = os.open(root, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        archive._verify_media(fd, os.environ["VAPORGROW_ARCHIVE_UUID"])
        lock = os.open(checked(root, "timelapse"), os.O_DIRECTORY)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            failed = False
            for kind, bounds in windows(time.time_ns() // 1000000).items():
                try:
                    render(root, kind, *bounds)
                except (OSError, ValueError, subprocess.SubprocessError) as exc:
                    print(kind, "failed", exc)
                    failed = True
            return int(failed)
        finally:
            os.close(lock)
    finally:
        os.close(fd)


if __name__ == "__main__":
    raise SystemExit(main())
