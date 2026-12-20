"""CSV schema and recoverable publication for a single concert data directory."""

import csv
import hashlib
import json
import os
import re
import shutil
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


SCHEMA = {
    "events.csv": (
        "event_id venue_id hall title start_datetime end_datetime genre performers_json program_json "
        "program_status price_text ticket_status ticket_checked_at official_url ticket_url first_seen_at "
        "last_checked_at event_status change_status missing_reason"
    ).split(),
    "event_sources.csv": "event_id source_id source_event_id source_url match_evidence checked_at".split(),
    "event_history.csv": "run_id event_id checked_at change_type field old_value new_value source_url note".split(),
    "search_runs.csv": (
        "run_id source_id source_type venue_id target_month scope mode coverage_status coverage_detail "
        "source_url checked_at page_item_count collected_count evidence_path error"
    ).split(),
    "eligible_events.csv": "run_id event_id eligibility reason presentation_group priority venue_display_order".split(),
}


def read_csv(path, required=(), exact=False):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields) or not set(required).issubset(fields) or (exact and fields != required):
            raise ValueError(f"{path.name}: invalid CSV header")
        rows = list(reader)
        if any(None in row or any(value is None for value in row.values()) for row in rows):
            raise ValueError(f"{path.name}: row does not match CSV header")
        return rows


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    if read_csv(path, fields, exact=True) != rows:
        raise ValueError(f"{path.name}: CSV round trip differs")


@contextmanager
def data_lock(data_dir):
    with (data_dir / ".csv-update.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise ValueError("Another process is updating this data directory") from error
        yield


def load_tables(data_dir):
    """Called under the writer lock after pending transaction recovery."""
    present = {name for name in SCHEMA if (data_dir / name).is_file()}
    if not present and not any((data_dir / "snapshots").glob("*.manifest.json")):
        return {name: [] for name in SCHEMA}
    missing = SCHEMA.keys() - present
    if missing:
        raise ValueError(f"Incomplete CSV store. Restore missing tables: {', '.join(sorted(missing))}")
    tables = {name: read_csv(data_dir / name, fields, exact=True) for name, fields in SCHEMA.items()}
    if not tables["search_runs.csv"] and any(tables.values()):
        raise ValueError("Missing run history in existing CSV store")
    if bool(tables["events.csv"]) != bool(tables["event_history.csv"]):
        raise ValueError("Events and event history are inconsistent")
    return tables


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def capture_manifest(root, coverage):
    """Keep source material, never follow links or copy nested test stores."""
    root = root.resolve()
    files = set()
    for row in coverage:
        if row["evidence_path"]:
            rel = Path(row["evidence_path"])
            if rel.anchor or ".." in rel.parts or ":" in str(rel):
                raise ValueError(f"Unsafe evidence path: {rel}")
            files.add(rel)

    def visit(folder, evidence=False):
        evidence = evidence or (folder / "pages.jsonl").is_file()
        for item in folder.iterdir():
            if item.is_symlink() or item.is_junction():
                raise ValueError(f"Linked snapshot entry: {item.name}")
            if item.is_dir():
                if (item.name.startswith((".", "isolated-")) or item.name in
                        {"data", "dashboard", "snapshots", "__pycache__"} or
                        (item / ".csv-update.lock").exists()):
                    continue
                visit(item, evidence or item.name in {"http", "evidence"})
            elif item.is_file() and (
                (folder == root and item.suffix.lower() in {".csv", ".md", ".json", ".jsonl", ".txt", ".html"})
                or (evidence and item.suffix.lower() in {
                    ".html", ".htm", ".txt", ".json", ".jsonl", ".csv", ".md", ".png", ".jpg", ".jpeg", ".pdf"
                })
            ):
                files.add(item.relative_to(root))

    visit(root)
    result = {}
    for rel in sorted(files):
        item = root / rel
        if not item.is_file() or not item.resolve().is_relative_to(root):
            raise ValueError(f"Missing or unsafe snapshot evidence: {rel}")
        result[rel.as_posix()] = file_digest(item)
    return result


def same_capture(source, archive, coverage):
    current = capture_manifest(archive, coverage)
    manifest = archive.with_suffix(".manifest.json")
    if manifest.is_file():
        expected = json.loads(manifest.read_text(encoding="utf-8"))
        if not isinstance(expected, dict) or not {"raw-events.csv", "events-review.csv"} <= expected.keys():
            raise ValueError("Invalid snapshot manifest")
        # Reports and translations may first be produced after an in-place import.
        if any(current.get(name) != digest for name, digest in expected.items()):
            return False
        if any(name in current and name not in expected for name in ("tickets.csv", "search_runs.csv")):
            return False
    return source == archive or current == capture_manifest(source, coverage)


def _finish_transaction(pending, scratch):
    os.replace(pending, scratch / "finished")


def recover_pending(data_dir):
    pending = data_dir / ".csv-update-pending"
    if not pending.exists():
        return
    journal = json.loads((pending / "journal.json").read_text(encoding="utf-8"))
    if set(journal["files"]) != set(SCHEMA) or not re.fullmatch(r"\d{8}T\d{6}\+0900", journal["run"]):
        raise ValueError("Invalid CSV recovery journal")
    with TemporaryDirectory(prefix=".csv-recovery-", dir=data_dir) as scratch_path:
        scratch = Path(scratch_path)
        for name, existed in journal["files"].items():
            target = data_dir / name
            if existed:
                backup = pending / "previous" / name
                if not target.exists() or target.read_bytes() != backup.read_bytes():
                    replacement = scratch / name
                    shutil.copyfile(backup, replacement)
                    os.replace(replacement, target)
            elif target.exists():
                target.unlink()
        archive = data_dir / "snapshots" / journal["run"]
        manifest = archive.with_suffix(".manifest.json")
        if journal.get("publish_manifest") and manifest.exists() and not (pending / "manifest").exists():
            os.replace(manifest, pending / "manifest")
        if journal["publish_snapshot"] and archive.exists() and not (pending / "snapshot").exists():
            if archive.resolve().parent != (data_dir / "snapshots").resolve():
                raise ValueError("Snapshot recovery path escapes the data directory")
            os.replace(archive, pending / "snapshot")
        _finish_transaction(pending, scratch)


def publish(data_dir, tables, source, archive):
    pending = data_dir / ".csv-update-pending"
    if archive.resolve().parent != (data_dir / "snapshots").resolve():
        raise ValueError("Snapshot path escapes the data directory")
    manifest = archive.with_suffix(".manifest.json")
    if manifest.exists() or (archive.exists() and source != archive):
        raise ValueError(f"Run {source.name} already has an archive. Check the run history")
    coverage = [r for r in tables["search_runs.csv"] if r["run_id"] == source.name]
    hashes = capture_manifest(source, coverage)

    with TemporaryDirectory(prefix=".csv-stage-", dir=data_dir) as scratch_path:
        scratch = Path(scratch_path)
        stage = scratch / "staged"
        (stage / "previous").mkdir(parents=True)
        (stage / "next").mkdir()
        existed = {}
        for name, rows in tables.items():
            write_csv(stage / "next" / name, SCHEMA[name], rows)
            current = data_dir / name
            existed[name] = current.exists()
            if existed[name]:
                shutil.copyfile(current, stage / "previous" / name)
        create_archive = not archive.exists()
        if create_archive:
            for rel, digest in hashes.items():
                target = stage / "snapshot" / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / rel, target)
                if file_digest(target) != digest:
                    raise ValueError(f"Snapshot changed during copy: {rel}")
        (stage / "manifest").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
        journal = {"run": archive.name, "files": existed, "publish_snapshot": create_archive,
                   "publish_manifest": True}
        (stage / "journal.json").write_text(json.dumps(journal), encoding="utf-8")
        os.replace(stage, pending)
        try:
            for name in tables:
                os.replace(pending / "next" / name, data_dir / name)
            if create_archive:
                os.replace(pending / "snapshot", archive)
            os.replace(pending / "manifest", manifest)
            _finish_transaction(pending, scratch)
        except BaseException:
            recover_pending(data_dir)
            raise
