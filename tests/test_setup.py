import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copytree

from collectors.settings import ROOT, PROFILE, initialize, load
from collectors.__main__ import scope

sys.path.insert(0, str(ROOT.parent / "scripts"))
from demo import demo


class SetupTests(unittest.TestCase):
    def test_private_overlay(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            copytree(ROOT / "defaults", folder / "defaults")
            before = load(folder)
            initialize(folder, "ja")
            with self.assertRaises(FileExistsError):
                initialize(folder, "en")
            profile = folder / PROFILE
            profile.write_text('language: ja\nvenues: [triphony]\npriorities: {triphony: P0}\nweekday_start: "19:30"\n', encoding="utf-8")
            selected = load(folder)
            self.assertEqual(selected["preferences"]["display"]["language"], "ja")
            self.assertEqual(selected["preferences"]["time_filter"]["weekday_start_inclusive"], "19:30")
            venues = [(v["priority"], u) for v, u in scope(folder, "2027-01") if "venue_id" in v]
            self.assertEqual(venues, [("P0", "https://www.triphony.com/concert/202701list.html")])
            for bad in ("venues: []", "venues: [unknown]", "weekday_start: 25:00", "language: invalid"):
                profile.write_text(bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    load(folder)
            self.assertEqual(before, load(folder / "defaults"))

    def test_demo(self):
        with TemporaryDirectory() as tmp:
            for lang in ("en", "ja", "zh-CN"):
                out = Path(tmp) / lang
                demo(out, lang)
                page = out / "dashboard/index.html"
                self.assertIn(f'<html lang="{lang}">', page.read_text(encoding="utf-8"))
                for name in ("en.html", "ja.html", "zh.html", "coverage.md", "report.md", "programmes.md"):
                    self.assertTrue((page.parent / name).is_file())
