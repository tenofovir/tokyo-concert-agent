"""Offline checks for the optional local reader. No live requests."""
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import read_public_pages as reader


class ReaderTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name) / "pages"
        self.urls = ["https://example.org/a", "https://example.org/b"]

    def rows(self):
        return [json.loads(line) for line in
                (self.out / "pages.jsonl").read_text("utf-8").splitlines()]

    def test_failure_keeps_unattempted_urls_and_prevents_overwrite(self):
        with patch.object(reader, "fetch", side_effect=RuntimeError("unavailable")) as call:
            self.assertEqual(reader.run(self.urls, "main", self.out), 1)
            self.assertEqual(call.call_count, 1)
            with self.assertRaises(FileExistsError):
                reader.run(self.urls, "main", self.out)
        self.assertIn("unavailable", self.rows()[0]["issue"])
        self.assertIn("not_attempted", self.rows()[1]["issue"])

    def test_denial_stops_batch(self):
        with patch.object(reader, "fetch") as call:
            call.return_value.status = 403
            call.return_value.url = self.urls[0]
            call.return_value.css.return_value.get.return_value = "Access Denied"
            self.assertEqual(reader.run(self.urls, "main", self.out), 1)
            self.assertEqual(call.call_count, 1)
        self.assertEqual([r["issue"] for r in self.rows()],
                         ["http_403", "not_attempted_after_http_403"])

    def test_empty_selection_and_notices(self):
        try:
            from scrapling.engines.toolbelt.custom import Response
        except ModuleNotFoundError as error:
            if error.name == "scrapling":
                self.skipTest("Install requirements-scrapling.txt for HTML parsing")
            raise
        pages = [
            Response(url, content.encode(), 200, "OK", {}, {}, {})
            for url, content in zip(self.urls, [
                "<html><title>Calendar</title><body>Loading</body></html>",
                '<div class="hall"><a href="/event"> Concert </a><span>休館日</span></div>',
            ])
        ]
        with patch.object(reader, "fetch", side_effect=pages), patch.object(reader.time, "sleep"):
            self.assertEqual(reader.run(self.urls, ".hall a, .hall span", self.out), 1)
        empty, valid = self.rows()
        self.assertEqual(empty["issue"], "empty_selection")
        self.assertEqual(valid["blocks"][0]["links"], ["https://example.org/event"])
        self.assertEqual(valid["blocks"][1]["parent"], "hall")
        self.assertEqual(valid["blocks"][1]["text"], "休館日")
        self.assertTrue((self.out / valid["file"]).exists())
