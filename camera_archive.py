"""Optional Linux media archive for validated physical camera frames."""
import logging
import os
import secrets
import stat
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

MEDIA = Path("/var/lib/vaporgrow-media")
LOG = logging.getLogger("uvicorn.error")


def _verify_media(fd, uuid):
    device = Path("/dev/disk/by-uuid") / str(UUID(uuid))
    expected = device.stat()
    actual = os.fstat(fd).st_dev
    if (not stat.S_ISBLK(expected.st_mode) or actual != expected.st_rdev
            or actual == MEDIA.parent.stat().st_dev or not MEDIA.is_mount()):
        raise OSError("wrong or missing media mount")


def _publish(directory, name, jpeg):
    # Link only a complete file. An existing timestamp always wins.
    tmp = f".{secrets.token_hex(16)}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640, dir_fd=directory)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(jpeg)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(tmp, name, src_dir_fd=directory, dst_dir_fd=directory)
    finally:
        os.unlink(tmp, dir_fd=directory)
    os.fsync(directory)


def _store(camera, captured, jpeg, uuid):
    import fcntl

    reserve = int(os.getenv("VAPORGROW_ARCHIVE_MIN_FREE_MIB", "2048"))
    if reserve < 0:
        raise ValueError("negative free-space reserve")
    when = datetime.fromtimestamp(captured // 1000, timezone.utc)
    name = f"{camera}_{captured}.jpg"
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as stack:
        root = os.open(MEDIA, flags)
        stack.callback(os.close, root)
        _verify_media(root, uuid)
        # Serialize space checks across workers. Keep every operation anchored
        # to the opened filesystem even if the mount changes mid-request.
        fcntl.flock(root, fcntl.LOCK_EX)
        parent = root
        for part in ("images", camera, *when.strftime("%Y/%m/%d").split("/")):
            if part != "images":
                try:
                    os.mkdir(part, 0o750, dir_fd=parent)
                except FileExistsError:
                    pass
            parent = os.open(part, flags, dir_fd=parent)
            stack.callback(os.close, parent)
            if os.fstat(parent).st_dev != os.fstat(root).st_dev:
                raise OSError("unexpected nested mount")
        try:
            existing = os.stat(name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            if not stat.S_ISREG(existing.st_mode):
                raise OSError("invalid archive destination")
            return "duplicate"
        space = os.fstatvfs(parent)
        free = space.f_bavail * space.f_frsize
        if free - len(jpeg) < reserve * 1024**2:
            raise OSError("free-space reserve reached")
        _publish(parent, name, jpeg)
        return "stored"


def archive(camera, captured, jpeg):
    uuid = os.getenv("VAPORGROW_ARCHIVE_UUID")
    if not uuid:
        return "disabled"
    try:
        outcome = _store(camera, captured, jpeg, uuid)
    except (OSError, ValueError, ImportError) as error:
        LOG.error("Archive failed camera=%s captured_ms=%d reason=%s", camera, captured, error)
        return "failed"
    LOG.info("Archive %s camera=%s captured_ms=%d", outcome, camera, captured)
    return outcome
