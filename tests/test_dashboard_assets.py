import re
import tempfile
import unittest
from pathlib import Path

from vaporgrow.dashboard_assets import version_assets


class DashboardAssets(unittest.TestCase):
    def test_dashboard_including_lazy_chart(self):
        root = Path(__file__).resolve().parents[1] / "static"
        page = (root / "index.html").read_text(encoding="utf-8")
        result = version_assets(page, root)
        assets = re.findall(r'/static/([^"]+?\.(?:css|js))\?v=[0-9a-f]{16}"', result)
        self.assertIn("journal.css", assets)
        self.assertIn("journal.js", assets)
        self.assertIn("vendor/chartjs/chart.umd.min.js", assets)
        self.assertEqual(len(assets), len(re.findall(r'/static/[^"]+\.(?:css|js)"', page)))
        self.assertEqual(version_assets(result, root), result)

    def test_only_changed_asset_gets_new_url(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            css = root / "journal.css"
            css.write_bytes(b"first")
            (root / "journal.js").write_bytes(b"stable")
            page = 'href="/static/journal.css" src="/static/journal.js" src="/static/missing.js"'
            before = version_assets(page, root)
            self.assertEqual(before, version_assets(page, root))
            css.write_bytes(b"second")
            after = version_assets(page, root)
            self.assertNotEqual(before.split()[0], after.split()[0])
            self.assertEqual(before.split()[1:], after.split()[1:])
            self.assertIn('src="/static/missing.js"', after)
