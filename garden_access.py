"""Cloudflare Access authentication for the garden only."""
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from threading import Lock
from time import monotonic

import jwt
import yaml
from fastapi import HTTPException

ROLES = {"administrator", "gardener", "viewer"}


@dataclass(frozen=True)
class Access:
    issuer: str
    audience: str
    origin: str
    site_id: int
    bed_id: int
    users: dict[str, str]


@dataclass(frozen=True)
class User:
    email: str
    role: str
    access: Access

    @property
    def can_write(self):
        return self.role in {"gardener", "administrator"}


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError("Duplicate settings")
        return result


def load_access(path):
    try:
        if not path or not Path(path).is_absolute():
            raise ValueError
        cfg = yaml.load(Path(path).read_text(encoding="utf-8"), Loader=UniqueLoader)
        if not isinstance(cfg, dict) or set(cfg) != set(Access.__annotations__):
            raise ValueError
        if not re.fullmatch(r"https://[a-z0-9-]+\.cloudflareaccess\.com", cfg["issuer"]):
            raise ValueError
        if not re.fullmatch(r"[0-9a-f]{64}", cfg["audience"]):
            raise ValueError
        if not re.fullmatch(r"https://[a-z0-9.-]+", cfg["origin"]):
            raise ValueError
        for field in ("site_id", "bed_id"):
            if type(cfg[field]) is not int or not 0 < cfg[field] < 2**63:
                raise ValueError
        users = {}
        for email, role in cfg["users"].items():
            if not re.fullmatch(r"[^@\s]+@[^@\s]+", email) or role not in ROLES:
                raise ValueError
            if email.casefold() in users:
                raise ValueError
            users[email.casefold()] = role
        return Access(**{**cfg, "users": users})
    except (OSError, ValueError, TypeError, AttributeError, yaml.YAMLError):
        raise HTTPException(503, "Garden access unavailable") from None


class SigningKeys:
    """Bound discovery traffic even when clients send arbitrary key IDs."""
    def __init__(self, issuer):
        self.client = jwt.PyJWKClient(issuer + "/cdn-cgi/access/certs",
                                     cache_jwk_set=False, timeout=4)
        self.lock = Lock()
        self.keys = {}
        self.expires = self.retry = 0

    def resolve(self, kid):
        with self.lock:
            now = monotonic()
            if now >= self.expires or kid not in self.keys:
                if now >= self.retry:
                    self.retry = now + 15
                    keys = self.client.get_signing_keys()
                    self.keys = {k.key_id: k.key for k in keys if k.algorithm_name == "RS256"}
                    self.expires = now + 300
                if now >= self.expires:
                    raise HTTPException(503, "Garden access unavailable")
            return self.keys.get(kid)


@lru_cache(maxsize=4)
def signing_keys(issuer):
    return SigningKeys(issuer)


def authenticate(cfg, assertions):
    denied = HTTPException(401, "Valid Access login required")
    if len(assertions) != 1 or len(assertions[0]) > 16384:
        raise denied
    token = assertions[0]
    try:
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        if header.get("alg") != "RS256" or not isinstance(kid, str) or not kid:
            raise denied
        key = signing_keys(cfg.issuer).resolve(kid)
        if key is None:
            raise denied
        claims = jwt.decode(token, key, algorithms=["RS256"], issuer=cfg.issuer,
                            audience=cfg.audience, options={"require": [
                                "iss", "aud", "exp", "iat", "sub", "type", "email"]})
        if claims["type"] != "app" or not claims["sub"].strip():
            raise denied
        email = claims["email"]
        if not isinstance(email, str) or not email.strip():
            raise denied
    except (jwt.PyJWKClientError, jwt.PyJWKSetError, OSError):
        raise HTTPException(503, "Garden access unavailable") from None
    except (jwt.PyJWTError, ValueError, TypeError, AttributeError, OverflowError):
        raise denied from None
    role = cfg.users.get(email.casefold())
    if not role:
        raise HTTPException(403, "Garden access denied")
    return User(email.casefold(), role, cfg)
