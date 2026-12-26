import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient

from garden_access import signing_keys
from garden_api import garden_router
from garden_migrations import migrate
from garden_setup import setup

ISSUER = "https://example.cloudflareaccess.com"
AUD = "a" * 64
ORIGIN = "https://garden.example.org"
ME = "/api/garden/me"
ENTRIES = "/api/garden/entries"
ASSERTION = "Cf-Access-Jwt-Assertion"
CONFIG = f"""
issuer: {ISSUER}
audience: "{AUD}"
origin: {ORIGIN}
site_id: 1
bed_id: 1
users:
  owner@example.org: administrator
  helper@example.org: gardener
  reader@example.org: viewer
"""


class GardenAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.cfg = root / "access.yaml"
        self.cfg.write_text(CONFIG)
        self.enterContext(patch.dict(os.environ, VAPORGROW_GARDEN_ACCESS=str(self.cfg)))
        db = root / "db"
        with closing(sqlite3.connect(db)) as conn:
            conn.executescript("""
                CREATE TABLE readings(id INTEGER PRIMARY KEY,sensor_id,timestamp);
                CREATE TABLE power_samples(reading_id,phase);
            """)
        migrate(db, root / "legacy")
        setup(db, root / "snapshot")
        app = FastAPI()
        app.include_router(garden_router(db))
        self.client = self.enterContext(TestClient(app))
        signing_keys.cache_clear()
        self.addCleanup(signing_keys.cache_clear)
        self.fetch = self.enterContext(patch.object(jwt.PyJWKClient, "fetch_data",
                                                    return_value=self.jwks(self.key, "a")))
        self.entry = dict(site_id=1, bed_id=1, season_id=1, activity="soil_preparation",
                          local_date="2026-12-20", notes="test", request_id="one")

    def jwks(self, key, kid):
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
        return {"keys": [dict(jwk, kid=kid, alg="RS256", use="sig")]}

    def headers(self, name="helper", kid="a", key=None, **changes):
        claims = dict(iss=ISSUER, aud=[AUD], email=name+"@example.org", sub="person",
                      type="app", iat=1600000000, exp=4102444800)
        token = jwt.encode(claims | changes, key or self.key, algorithm="RS256", headers={"kid": kid})
        return {ASSERTION: token, "Origin": ORIGIN, "X-VaporGrow-Journal": "1"}

    def test_disabled_or_bad_config(self):
        for value in ("", CONFIG.replace("viewer", "editor"), CONFIG.replace(ISSUER, ORIGIN),
                      CONFIG + "  helper@example.org: administrator\n"):
            self.cfg.write_text(value)
            self.assertEqual(self.client.get(ME, headers=self.headers()).status_code, 503)
        del os.environ["VAPORGROW_GARDEN_ACCESS"]
        self.assertEqual(self.client.get(ME).status_code, 503)
        self.fetch.assert_not_called()

    def test_denied_before_input(self):
        for headers in ({}, {"Cf-Access-Authenticated-User-Email": "owner@example.org"},
                        {ASSERTION: "fake"}, self.headers(key=self.other), self.headers(exp=1),
                        self.headers(iss="https://invalid.example.org"), self.headers(aud=["b"]),
                        self.headers(sub=""), self.headers(type="org"), self.headers(kid="other")):
            response = self.client.post(ENTRIES, headers=headers, content="bad")
            self.assertEqual(response.status_code, 401)
            self.assertIn("no-store", response.headers["cache-control"])
        self.assertEqual(self.fetch.call_count, 1)
        for endpoint in (ME, ENTRIES):
            self.assertEqual(self.client.get(endpoint, headers=self.headers("unknown")).status_code, 403)

    def test_viewer_and_revocation(self):
        headers = self.headers("reader")
        self.assertFalse(self.client.get(ME, headers=headers).json()["can_write"])
        self.assertEqual(self.client.post(ENTRIES, headers=headers, json=self.entry).status_code, 403)
        self.assertEqual(self.client.get(ENTRIES, headers=headers).json()["items"], [])
        self.cfg.write_text(CONFIG.replace("reader@", "different@"))
        self.assertEqual(self.client.get(ENTRIES, headers=headers).status_code, 403)

    def test_write_guards(self):
        for field in ("Origin", "X-VaporGrow-Journal"):
            h = self.headers()
            del h[field]
            self.assertEqual(self.client.post(ENTRIES, headers=h, json=self.entry).status_code, 403)
        h = self.headers()
        self.assertEqual(self.client.post(ENTRIES, headers=h, content="test").status_code, 415)
        self.assertEqual(self.client.post(ENTRIES, headers=h, json={"notes": "x" * 66000}).status_code, 413)
        h["Origin"] = "https://other.example.org"
        self.assertEqual(self.client.post(ENTRIES, headers=h, json=self.entry).status_code, 403)
        for changes, status in ((dict(actor="fake"), 422), (dict(source="device"), 422),
                                (dict(bed_id=2), 403), (dict(site_id=2), 403), (dict(plant_id=1), 422)):
            result = self.client.post(ENTRIES, headers=self.headers(), json=self.entry | changes)
            self.assertEqual(result.status_code, status)
        self.assertEqual(self.client.get(ENTRIES, headers=self.headers()).json()["items"], [])

    def test_roles_retry_and_history(self):
        h = self.headers("HELPER")
        first = self.client.post(ENTRIES, headers=h, json=self.entry)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertTrue(first.json()["mine"])
        self.assertEqual(self.client.post(ENTRIES, headers=h, json=self.entry).json(), first.json())
        self.assertEqual(self.client.post(ENTRIES, headers=h, json=self.entry | {"notes":"new"}).status_code, 409)
        owner = self.headers("owner")
        self.assertEqual(self.client.post(ENTRIES, headers=owner, json=self.entry).status_code, 200)
        page = self.client.get(ENTRIES+"?limit=1", headers=owner).json()
        row = self.client.get(ENTRIES, params=page["next"], headers=owner).json()["items"][0]
        self.assertEqual(row["actor"], "helper@example.org")
        reader = self.client.get(ENTRIES, headers=self.headers("reader"))
        self.assertEqual(len(reader.json()["items"]), 2)
        self.assertNotIn("actor", reader.text)
        self.assertNotIn("request_id", reader.text)
        self.assertIn("no-store", reader.headers["cache-control"])
        self.assertEqual(self.client.get(ENTRIES+"?limit=101", headers=h).status_code, 422)

    def test_rotation_and_outage(self):
        with patch("garden_access.monotonic", side_effect=[1, 18, 400]):
            self.assertEqual(self.client.get(ME, headers=self.headers()).status_code, 200)
            self.fetch.return_value = self.jwks(self.other, "b")
            self.assertEqual(self.client.get(ME, headers=self.headers(key=self.other, kid="b")).status_code, 200)
            self.fetch.side_effect = jwt.PyJWKClientError("offline")
            self.assertEqual(self.client.get(ME, headers=self.headers()).status_code, 503)
