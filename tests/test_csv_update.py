"""Regression checks for snapshot imports and recoverable CSV writes."""

import csv
import json
import os
import shutil
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from csv_storage import SCHEMA, data_lock, read_csv
from update_csv import import_snapshot


def write_input(path, rows, fields=None):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def fixture_event(key, clock="19:00", raw_source="", source_key="", **extra):
    day = extra.pop("date", "2027-01-13")
    url = extra.pop("official_url", f"https://example.test/events/{key.rsplit(':', 1)[1]}")
    source_key = source_key or key.rsplit(":", 1)[1]
    review = dict(event_id=key, venue_id="suntory", hall="大ホール", priority="P0", venue_display_order="1",
                  date=day, start_time=clock, title="同名ピアノ公演", eligibility="ELIGIBLE", presentation_group="UNKNOWN",
                  reason="时间符合", price_text="S4,000", performers="ピアノ：テスト", program="作品 A | 作品 B",
                  program_status="PUBLISHED", program_source=url, official_url=url,
                  event_status="", status_source="", status_evidence="")
    review.update(extra)
    raw = dict(row_id=key, venue_id="suntory", date=day, hall=review["hall"], title=review["title"],
               start_time=clock, source_event_id=source_key, source_url="https://example.test/calendar",
               official_url=url, collected_at="", event_id=key, unresolved_reason="", note="",
               source_id=raw_source or "suntory", match_evidence="")
    return review, raw


def fixture_ticket(event_id, checked_at, status="AVAILABLE"):
    return dict(event_id=event_id, ticket_status=status, checked_at=checked_at,
                ticket_url="https://example.test/ticket", evidence_url="https://example.test/ticket", evidence="同场官方票务")


class CsvImportTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="concert-csv-test-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root / "data"

    def snapshot(self, run, events, status="complete", tickets=()):
        folder = self.root / run
        folder.mkdir()
        write_input(folder / "events-review.csv", [review for review, _ in events])
        write_input(folder / "raw-events.csv", [raw for _, raw in events])
        write_input(folder / "search_runs.csv", [dict(
            run_id=run, source_id="suntory", source_type="venue", venue_id="suntory", target_month="2027-01",
            scope="venue", mode="DIFF", coverage_status=status, coverage_detail="人工样本",
            source_url="https://example.test/calendar", checked_at="", page_item_count="",
            collected_count=str(len(events)), evidence_path="raw-events.csv", error="",
        )], SCHEMA["search_runs.csv"])
        if tickets:
            write_input(folder / "tickets.csv", tickets)
        return folder

    def table(self, name):
        return read_csv(self.data / name, SCHEMA[name], exact=True)

    def by_event(self):
        return {row["event_id"]: row for row in self.table("events.csv")}

    def state(self):
        return {name: (self.data / name).read_bytes() for name in SCHEMA}


    def test_incremental_changes_missing_cancelled_and_partial_coverage(self):
        first = self.snapshot("20261204T100000+0900",
                              [fixture_event(f"suntory:{key}") for key in ("move", "gone", "cancel", "steady")],
                              tickets=[fixture_ticket("suntory:steady", "2026-12-04T10:10:00+09:00")])
        import_snapshot(first, self.data)
        first_seen = self.by_event()["suntory:move"]["first_seen_at"]
        second = self.snapshot(
            "20261205T100000+0900",
            [fixture_event("suntory:move", clock="20:00"),
             fixture_event("suntory:new"),
             fixture_event("suntory:cancel", event_status="CANCELLED", status_source="https://example.test/cancel",
                           status_evidence="主办方确认取消"),
             fixture_event("suntory:steady")],
            tickets=[fixture_ticket("suntory:steady", "2026-12-05T10:10:00+09:00")],
        )
        result = import_snapshot(second, self.data)
        current = self.by_event()
        self.assertEqual(result["changes"], {"UPDATED": 2, "NEW": 1, "UNCHANGED": 1, "MISSING": 1})
        self.assertEqual(len(current), 5)
        self.assertEqual(current["suntory:move"]["first_seen_at"], first_seen)
        self.assertEqual(current["suntory:move"]["start_datetime"], "2027-01-13T20:00+09:00")
        self.assertEqual(current["suntory:gone"]["change_status"], "MISSING")
        self.assertEqual(current["suntory:cancel"]["event_status"], "CANCELLED")
        checks = [row for row in self.table("event_history.csv") if row["change_type"] == "TICKET_CHECK"]
        self.assertEqual(len(checks), 2)
        self.assertEqual(checks[1]["old_value"], checks[1]["new_value"])
        partial = self.snapshot("20261206T100000+0900", [fixture_event("suntory:move", clock="20:00")], status="partial")
        self.assertEqual(import_snapshot(partial, self.data)["changes"], {"UNCHANGED": 1})
        self.assertEqual(self.by_event()["suntory:new"]["event_status"], "SCHEDULED")

    def test_one_page_two_performances_stay_separate_on_repeat(self):
        rows = [fixture_event("suntory:page:early", clock="14:00", source_key="page", official_url="https://example.test/page"),
                fixture_event("suntory:page:late", source_key="page", official_url="https://example.test/page")]
        import_snapshot(self.snapshot("20261204T100000+0900", rows), self.data)
        result = import_snapshot(self.snapshot("20261205T100000+0900", rows), self.data)
        self.assertEqual(result["changes"], {"UNCHANGED": 2})
        self.assertEqual(result["total_events"], 2)
        self.assertEqual(result["sources"], 0)
        single = self.snapshot("20261206T100000+0900", rows[:1], status="partial")
        self.assertEqual(import_snapshot(single, self.data)["total_events"], 2)
        self.assertEqual(list(self.by_event()), ["suntory:page:early", "suntory:page:late"])

    def test_raw_list_presence_with_unresolved_detail_and_no_new_request(self):
        cafe = fixture_event("suntory:recital")
        initial = self.snapshot("20261204T100000+0900", [cafe])
        import_snapshot(initial, self.data)
        next_event = fixture_event("suntory:next")
        unresolved = dict(cafe[1], row_id="source-detail-unknown", event_id="", unresolved_reason="暂未核实详情")
        review = dict(cafe[0], event_id="run:raw-only", eligibility="REVIEW", raw_rows=unresolved["row_id"])
        later = self.snapshot("20261205T100000+0900", [next_event])
        write_input(later / "raw-events.csv", [next_event[1], unresolved])
        write_input(later / "events-review.csv", [dict(next_event[0], raw_rows=next_event[1]["row_id"]), review])
        result = import_snapshot(later, self.data)
        self.assertEqual(result["unresolved_candidates"], 1)
        self.assertEqual(self.by_event()["suntory:recital"]["event_status"], "SCHEDULED")
        self.assertEqual((self.data / "snapshots" / later.name / "events-review.csv").read_bytes(),
                         (later / "events-review.csv").read_bytes())

    def test_confirmed_cross_source_alias_and_explicit_reschedule(self):
        official = fixture_event("suntory:before")
        organiser = fixture_event("suntory:before", raw_source="organiser", source_key="alias",
                                  official_url="https://example.test/organiser/alias")[1]
        organiser.update(row_id="organiser-first", match_evidence="官方资料确认同场")
        first = self.snapshot("20261204T100000+0900", [official])
        write_input(first / "raw-events.csv", [official[1], organiser])
        import_snapshot(first, self.data)
        self.assertEqual(self.table("event_sources.csv")[0]["event_id"], "suntory:before")

        same_event = fixture_event("suntory:organiser-copy", raw_source="organiser", source_key="alias",
                                   official_url="https://example.test/organiser/alias")
        result = import_snapshot(self.snapshot("20261205T100000+0900", [same_event, official]), self.data)
        self.assertEqual(result["total_events"], 1)
        self.assertEqual(self.by_event()["suntory:before"]["official_url"], official[0]["official_url"])

        moved = fixture_event("suntory:before", source_key="after", date="2027-01-20",
                              official_url="https://example.test/events/after",
                              status_source="https://example.test/official-postponement",
                              status_evidence="官方公告明确关联两个 ID")
        moved[1]["match_evidence"] = moved[0]["status_evidence"]
        import_snapshot(self.snapshot("20261206T100000+0900", [moved]), self.data)
        later = self.snapshot("20261207T100000+0900", [fixture_event("suntory:after", date="2027-01-20")])
        self.assertEqual(import_snapshot(later, self.data)["total_events"], 1)
        self.assertEqual(self.by_event()["suntory:before"]["start_datetime"], "2027-01-20T19:00+09:00")

    def test_invalid_cancellation_and_commit_failure_leave_tables_intact(self):
        import_snapshot(self.snapshot("20261204T100000+0900", [fixture_event("suntory:a")]), self.data)
        state = self.state()
        invalid = self.snapshot("20261205T100000+0900", [fixture_event("suntory:a", event_status="CANCELLED")])
        with self.assertRaisesRegex(ValueError, "Cancellation requires"):
            import_snapshot(invalid, self.data)
        self.assertEqual(self.state(), state)
        original_replace = os.replace

        def fail_after_first_table(source, target):
            if Path(source).parent.name == "next" and Path(target).name == "event_sources.csv":
                raise OSError("test interrupt while publishing CSVs")
            return original_replace(source, target)

        good = self.snapshot("20261206T100000+0900", [fixture_event("suntory:b")])
        with patch("csv_storage.os.replace", side_effect=fail_after_first_table), self.assertRaisesRegex(OSError, "test interrupt"):
            import_snapshot(good, self.data)
        self.assertEqual(self.state(), state)
        self.assertFalse((self.data / "snapshots" / good.name).exists())
        self.assertEqual(import_snapshot(good, self.data)["total_events"], 2)

    def test_interrupted_journal_recovers_before_retry(self):
        snap = self.snapshot("20261204T100000+0900", [fixture_event("suntory:a")])
        import_snapshot(snap, self.data)
        state = self.state()
        pending = self.data / ".csv-update-pending"
        (pending / "previous").mkdir(parents=True)
        for name in SCHEMA:
            shutil.copyfile(self.data / name, pending / "previous" / name)
        (pending / "journal.json").write_text(json.dumps({
            "run": "20261205T100000+0900", "files": dict.fromkeys(SCHEMA, True), "publish_snapshot": False,
        }), encoding="utf-8")
        (self.data / "events.csv").write_text("interrupted output", encoding="utf-8")
        self.assertEqual(import_snapshot(snap, self.data)["status"], "already_imported")
        self.assertEqual(self.state(), state)
        self.assertFalse(pending.exists())

    def test_missing_table_never_initializes_or_returns_success(self):
        snap = self.snapshot("20261204T100000+0900", [fixture_event("suntory:a")])
        import_snapshot(snap, self.data)
        other = self.snapshot("20261205T100000+0900", [fixture_event("suntory:b")])
        state = self.state()
        for name in SCHEMA:
            with self.subTest(table=name):
                path = self.data / name
                path.rename(self.root / name)
                for source in (snap, other):
                    with self.assertRaisesRegex(ValueError, "Incomplete CSV store"):
                        import_snapshot(source, self.data)
                    self.assertFalse(path.exists())
                (self.root / name).rename(path)
                self.assertEqual(self.state(), state)
        for name in ("event_history.csv", "search_runs.csv"):
            path = self.data / name
            path.write_bytes(state[name].splitlines(keepends=True)[0])
            with self.assertRaises(ValueError):
                import_snapshot(other, self.data)
            path.write_bytes(state[name])
        self.assertFalse((self.data / "snapshots" / other.name).exists())

    def test_archive_rebuilds_translations_and_evidence(self):
        from render_dashboard import generate

        key = "suntory:a"
        snap = self.snapshot("20261204T100000+0900", [fixture_event(key)])
        rows = read_csv(snap / "search_runs.csv")
        rows[0]["evidence_path"] = "http/calendar.html"
        write_input(snap / "search_runs.csv", rows)
        with self.assertRaisesRegex(ValueError, "Coverage evidence missing"):
            import_snapshot(snap, self.data)
        for name in ("http", "batch", "isolated-final", "dashboard"):
            (snap / name).mkdir()
        (snap / "http/calendar.html").write_bytes(b"calendar")
        (snap / "batch/pages.jsonl").write_bytes(b'{"file":"0001.html.txt"}\n')
        (snap / "batch/0001.html.txt").write_bytes(b"page")
        (snap / "isolated-final/events.csv").write_bytes(b"test")
        (snap / "dashboard/index.html").write_bytes(b"output")
        item = {"event_id": key, "ja": ["作品 A", "作品 B"], "zh-CN": ["甲", "乙"],
                "en": ["A", "B"], "status": "LISTED", "source": "https://example.test/works"}
        (snap / "programs-i18n.json").write_text(json.dumps([item]), encoding="utf-8")
        import_snapshot(snap, self.data)
        archive = self.data / "snapshots" / snap.name
        self.assertTrue(archive.with_suffix(".manifest.json").is_file())
        for name in ("http/calendar.html", "batch/pages.jsonl", "batch/0001.html.txt", "programs-i18n.json"):
            self.assertEqual((snap / name).read_bytes(), (archive / name).read_bytes())
        for name in ("isolated-final", "dashboard"):
            self.assertFalse((archive / name).exists())
        output = self.root / "rendered"
        summary = generate(self.data, None, output)
        self.assertEqual((summary["translated"], summary["english"]), (1, 1))
        self.assertIn("http/calendar.html", (output / "coverage.md").read_text(encoding="utf-8"))
        self.assertEqual(import_snapshot(snap, self.data)["status"], "already_imported")
        (archive / "batch/0001.html.txt").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "recorded snapshot"):
            import_snapshot(snap, self.data)
        with self.assertRaisesRegex(ValueError, "Archived inputs changed"):
            generate(self.data, None, output)

    def test_in_place_inputs_are_checked_but_late_translation_is_allowed(self):
        snap = self.snapshot("20261204T100000+0900", [fixture_event("suntory:a")])
        archive = self.data / "snapshots" / snap.name
        shutil.copytree(snap, archive)
        import_snapshot(archive, self.data)
        (archive / "programs-i18n.json").write_text("[]", encoding="utf-8")
        self.assertEqual(import_snapshot(archive, self.data)["status"], "already_imported")
        (archive / "raw-events.csv").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "recorded snapshot"):
            import_snapshot(archive, self.data)

    def test_archive_manifest_rolls_back_with_tables(self):
        snap = self.snapshot("20261204T100000+0900", [fixture_event("suntory:a")])
        import_snapshot(snap, self.data)
        previous = self.state()
        second = self.snapshot("20261205T100000+0900", [fixture_event("suntory:b")])
        archive = self.data / "snapshots" / second.name
        original = os.replace

        def interrupt(source, target):
            if Path(target).name == "finished" and ".csv-stage-" in str(target):
                raise OSError("interrupted after manifest")
            return original(source, target)

        with patch("csv_storage.os.replace", side_effect=interrupt), self.assertRaisesRegex(OSError, "manifest"):
            import_snapshot(second, self.data)
        self.assertEqual(previous, self.state())
        self.assertFalse(archive.exists())
        self.assertFalse(archive.with_suffix(".manifest.json").exists())
        self.assertEqual(import_snapshot(second, self.data)["total_events"], 2)

    def test_stale_future_and_unsubstantiated_tickets(self):
        key = "suntory:a"
        snap = self.snapshot("20261204T100000+0900", [fixture_event(key)])
        ticket = fixture_ticket(key, "2026-12-04T10:01:00+09:00")
        stale = dict(ticket, checked_at="2026-12-04T09:59:59+09:00")
        for bad in (stale, dict(ticket, checked_at="9999-12-31T00:00:00+09:00"),
                    dict(ticket, evidence="  "), dict(ticket, evidence_url="not-a-url")):
            with self.subTest(bad=bad):
                write_input(snap / "tickets.csv", [bad])
                with self.assertRaisesRegex(ValueError, "[Tt]icket"):
                    import_snapshot(snap, self.data)
                self.assertFalse((self.data / "events.csv").exists())
        write_input(snap / "tickets.csv", [stale])
        import_snapshot(snap, self.data, historical=True)
        self.assertEqual(self.by_event()[key]["ticket_status"], "UNKNOWN")
        self.assertTrue(any(r["change_type"] == "TICKET_CHECK" and r["new_value"] == "AVAILABLE"
                            for r in self.table("event_history.csv")))

    def test_conflicting_alias_checks_remain_unknown(self):
        key = "suntory:a"
        first = fixture_event(key)
        alias = fixture_event("suntory:alias", raw_source="organiser", source_key="alias")
        alias[1].update(match_evidence="Same performance")
        snap = self.snapshot("20261204T100000+0900", [first])
        write_input(snap / "raw-events.csv", [first[1], dict(alias[1], event_id=key)])
        import_snapshot(snap, self.data)
        later = self.snapshot("20261205T100000+0900", [first, alias], tickets=[
            fixture_ticket(key, "2026-12-05T10:01:00+09:00", "SOLD_OUT"),
            fixture_ticket("suntory:alias", "2026-12-05T10:01:01+09:00", "AVAILABLE")])
        import_snapshot(later, self.data)
        self.assertEqual(self.by_event()[key]["ticket_status"], "UNKNOWN")
        self.assertEqual(self.by_event()[key]["ticket_url"], "")
        self.assertEqual(self.table("eligible_events.csv")[0]["presentation_group"], "UNKNOWN")
        checks = {r["new_value"] for r in self.table("event_history.csv") if r["change_type"] == "TICKET_CHECK"}
        self.assertEqual(checks, {"AVAILABLE", "SOLD_OUT"})

    def test_writer_lock_and_older_input(self):
        first = self.snapshot("20261205T100000+0900", [fixture_event("suntory:a")])
        import_snapshot(first, self.data)
        state = self.state()
        later = self.snapshot("20261206T100000+0900", [fixture_event("suntory:b")])
        with data_lock(self.data), self.assertRaisesRegex(ValueError, "Another process"):
            import_snapshot(later, self.data)
        older = self.snapshot("20261204T100000+0900", [fixture_event("suntory:c")])
        with self.assertRaisesRegex(ValueError, "time order"):
            import_snapshot(older, self.data)
        self.assertEqual(self.state(), state)


if __name__ == "__main__":
    unittest.main()
