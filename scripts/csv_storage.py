"""CSV schema and recoverable publication for a single concert data directory."""

import csv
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


def capture_files(path):
    return sorted(p for p in path.iterdir() if p.is_file() and not p.is_symlink()
                  and p.suffix.lower() in (".csv", ".md"))


def same_capture(source, archive):
    left = capture_files(source)
    right = capture_files(archive)
    return [p.name for p in left] == [p.name for p in right] and all(
        p.read_bytes() == (archive / p.name).read_bytes() for p in left
    )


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
        if journal["publish_snapshot"] and archive.exists() and not (pending / "snapshot").exists():
            if archive.resolve().parent != (data_dir / "snapshots").resolve():
                raise ValueError("Snapshot recovery path escapes the data directory")
            os.replace(archive, pending / "snapshot")
        _finish_transaction(pending, scratch)


def publish(data_dir, tables, source, archive):
    pending = data_dir / ".csv-update-pending"
    if archive.resolve().parent != (data_dir / "snapshots").resolve():
        raise ValueError("Snapshot path escapes the data directory")
    if archive.exists() and not same_capture(source, archive):
        raise ValueError(f"Run {source.name} already has a different snapshot")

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
            (stage / "snapshot").mkdir()
            for item in capture_files(source):
                shutil.copyfile(item, stage / "snapshot" / item.name)
        journal = {"run": archive.name, "files": existed, "publish_snapshot": create_archive}
        (stage / "journal.json").write_text(json.dumps(journal), encoding="utf-8")
        os.replace(stage, pending)
        try:
            for name in tables:
                os.replace(pending / "next" / name, data_dir / name)
            if create_archive:
                os.replace(pending / "snapshot", archive)
            _finish_transaction(pending, scratch)
        except BaseException:
            recover_pending(data_dir)
            raise
