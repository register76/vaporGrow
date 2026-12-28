"""Exercise startup in a disposable checkout, away from real data."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class BackendPaths(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "checkout"
        shutil.copytree(ROOT / "backend", self.root / "backend",
                        ignore=shutil.ignore_patterns("__pycache__", "*.db*"))
        shutil.copytree(ROOT / "static", self.root / "static")

    def check_startup(self, **overrides):
        env = {k: v for k, v in os.environ.items() if not k.startswith("VAPORGROW_") and k != "PYTHONOPTIMIZE"}
        env.update(overrides)
        env["PYTHONPATH"] = str(self.root)
        result = subprocess.run(
            [sys.executable, "-c", """
from contextlib import closing
from fastapi.testclient import TestClient
from pathlib import Path
import sys
from backend import main, cameras

root, readings, camera = map(Path, sys.argv[1:])
assert main.DB_PATH == readings and readings.is_file(), main.DB_PATH
with closing(cameras.database()) as db:
    actual = Path(db.execute("PRAGMA database_list").fetchone()[2])
    assert actual == camera, actual
assert main.STATIC_DIR == root / "static"
with TestClient(main.app) as client:
    page = client.get("/dashboard")
    assert page.status_code == 200 and "/static/journal.js?v=" in page.text
    script = client.get("/static/journal.js")
    assert script.status_code == 200
    assert script.content == (root / "static/journal.js").read_bytes()
""", str(self.root), overrides.get("VAPORGROW_DB_PATH", str(self.root / "vaporgrow.db")),
             overrides.get("VAPORGROW_CAMERA_DB", str(self.root / "cameras.db"))],
            cwd=self.root.parent, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(list((self.root / "backend").glob("*.db")), [])

    def test_repository_defaults_from_another_working_directory(self):
        self.check_startup()

    def test_explicit_database_paths_leave_defaults_unused(self):
        self.check_startup(VAPORGROW_DB_PATH=str(self.root.parent / "telemetry.db"),
                           VAPORGROW_CAMERA_DB=str(self.root.parent / "frames.db"))
        self.assertEqual(list(self.root.glob("*.db")), [])
