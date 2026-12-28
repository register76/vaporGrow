"""Content versions for local assets in the trusted dashboard template."""
import hashlib
import re
from functools import lru_cache

_ASSET = re.compile(r'((?:href|src)="/static/)([\w/-][\w./-]*\.(?:css|js))"')


@lru_cache(maxsize=64)
def _version(path, mtime_ns, size, inode):
    # Metadata is the local cache key. Only content determines the public URL.
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def version_assets(page, directory):
    def replace(match):
        path = directory / match[2]
        try:
            info = path.stat()
            token = _version(path, info.st_mtime_ns, info.st_size, info.st_ino)
        except OSError:
            # A missing optional script should not take down the entire dashboard.
            return match[0]
        return f'{match[1]}{match[2]}?v={token}"'

    return _ASSET.sub(replace, page)
