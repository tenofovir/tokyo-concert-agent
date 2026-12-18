import tempfile
import unittest
from datetime import date
from pathlib import Path

import yaml
from lxml import html

from collectors.__main__ import collect, config
from collectors.sessions import enrich, screen

CONFIG = Path(__file__).resolve().parents[1] / "config/defaults"
TODAY = date(2026, 12, 18)
PREF = config(CONFIG, "preferences")


class Offline(unittest.TestCase):
    def test_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("sources", "venues", "preferences"):
                data = config(CONFIG, name)
                if name == "venues":
                    data["venues"].append(dict(venue_id="test", name="Test", calendar_url=None))
                (folder / f"{name}.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
            original = collect(CONFIG, "2027-01", {})[1]
            extended = collect(folder, "2027-01", {})[1]
            self.assertEqual((len(original), len(extended)), (19, 20))
            self.assertEqual([x for x in extended if x["venue_id"] != "test"], original)
            self.assertEqual(extended[11]["status"], "no_adapter")

    def test_blank_and_mismatch(self):
        row = dict(venue_id="suntory", date="2027-01-01", hall="大ホール", starts=["18:00"])
        page = html.fromstring('<div><dl class="perform_info"><dt>日時</dt><dd>2027年1月1日 18:00開演</dd>'
                               '<dt>会場</dt><dd>大ホール</dd><dt>曲目</dt><dd></dd></dl>'
                               '<select><option>発売中</option></select></div>')
        fields, _, issue = enrich(row, page)
        self.assertEqual((fields["programme_ja"], fields["general_ticket"], issue),
                         ("", "", "general_section_missing"))
        self.assertEqual(enrich(dict(row, starts=["19:00"]), page)[2], "identity_unverified")

    def test_time_and_genre(self):
        row = dict(venue_id="geigeki", date="2027-01-11", title="交響楽団", hall="concert", official_url="")
        def check(clock, holidays=()):
            return screen(row, clock, PREF, TODAY, holidays, {}, "")[0]
        self.assertEqual(check("17:59"), "REVIEW")
        self.assertEqual(check("17:59", [date(2027, 1, 1)]), "EXCLUDED")
        self.assertEqual(check("17:59", [date(2027, 1, 11)]), "CANDIDATE")
        self.assertEqual(check("18:00"), "CANDIDATE")
        row["title"] = "新春イベント"
        self.assertEqual(check("19:00"), "EXCLUDED")

    def test_empty_calendar(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "page.html"
            path.write_text("<div>Maintenance</div>", encoding="utf8")
            url = "https://www.suntory.co.jp/suntoryhall/schedule/202701/"
            raw, coverage = collect(CONFIG, "2027-01", {url: dict(url=url, path=path, status=200)})
            self.assertFalse(raw)
            self.assertEqual(coverage[0]["status"], "no_matching_blocks")
