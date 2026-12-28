"""Read-only catalog of published VL-001 movies on the verified Linux volume."""
import json
import os
import re
import stat
from contextlib import contextmanager

from fastapi import HTTPException
from fastapi.responses import FileResponse

from vaporgrow import camera_archive

DAILY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


@contextmanager
def directory(kind):
    uuid = os.getenv("VAPORGROW_ARCHIVE_UUID")
    if not uuid:
        raise FileNotFoundError()
    flags = os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(camera_archive.MEDIA, flags)
    try:
        camera_archive._verify_media(fd, uuid)
        device = os.fstat(fd).st_dev
        for part in ("timelapse", "VL-001", kind):
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            if os.fstat(fd).st_dev != device:
                raise OSError()
        yield fd
    finally:
        os.close(fd)


def movie(folder, name):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or not info.st_size
                or info.st_dev != os.fstat(folder).st_dev):
            raise ValueError()
        attrs = json.loads(os.getxattr(fd, "user.vaporgrow"))
        fields = ("first", "last", "frames", "generated")
        if not isinstance(attrs, dict) or not all(
                type(attrs.get(k)) is int and attrs[k] > 0 for k in fields):
            raise ValueError()
        meta = {k: attrs[k] for k in fields}
        if attrs.get("daylight") is True:
            latest = attrs.get("latest_capture")
            if type(latest) is not int or latest < meta["last"]:
                raise ValueError()
            meta.update(daylight=True, latest_capture=latest)
        return fd, meta
    except Exception:
        os.close(fd)
        raise


def catalog():
    result = []
    for kind in ("rolling", "daily"):
        try:
            with directory(kind) as folder:
                names = ["latest.mp4"] if kind == "rolling" else sorted(
                    (n for n in os.listdir(folder)
                     if n.endswith(".mp4") and DAILY.fullmatch(n[:-4])), reverse=True)[:30]
                for name in names:
                    try:
                        fd, meta = movie(folder, name)
                        os.close(fd)
                        result.append(dict(meta, id="rolling" if kind == "rolling" else name[:-4]))
                    except (OSError, ValueError):
                        continue
        except (OSError, ValueError):
            continue
    return result


class PinnedMovie(FileResponse):
    """Keep byte ranges and headers on one inode even during hourly replacement."""
    def __init__(self, fd, headers):
        self.fd = fd
        super().__init__(f"/proc/self/fd/{fd}", media_type="video/mp4",
                         headers=headers, stat_result=os.fstat(fd))

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(dict(scope, extensions={}), receive, send)
        finally:
            os.close(self.fd)


def video(key, generated, headers):
    if key != "rolling" and not DAILY.fullmatch(key):
        raise HTTPException(404)
    try:
        with directory("rolling" if key == "rolling" else "daily") as folder:
            fd, meta = movie(folder, "latest.mp4" if key == "rolling" else key + ".mp4")
    except (OSError, ValueError):
        raise HTTPException(404) from None
    if meta["generated"] != generated:
        os.close(fd)
        raise HTTPException(410)
    return PinnedMovie(fd, headers)
