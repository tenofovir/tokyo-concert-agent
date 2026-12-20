"""Import an already reviewed concert snapshot into the local CSV tables."""

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from csv_storage import SCHEMA, data_lock, load_tables, publish, read_csv, recover_pending, same_capture


JST = timezone(timedelta(hours=9))
RUN_ID = re.compile(r"\d{8}T\d{6}\+0900")
MONTH = re.compile(r"\d{4}-(0[1-9]|1[0-2])")
RAW = "row_id venue_id date hall title start_time source_event_id source_url official_url collected_at event_id unresolved_reason note".split()
REVIEW = (
    "event_id venue_id hall priority venue_display_order date start_time title eligibility presentation_group reason "
    "price_text performers program program_status program_source official_url"
).split()
TICKETS = "event_id ticket_status checked_at ticket_url evidence_url evidence".split()
PROGRAM_STATES = {"PUBLISHED", "NOT_PUBLISHED", "UNKNOWN"}
TICKET_STATES = {"AVAILABLE", "SOLD_OUT", "NOT_ON_SALE", "UNKNOWN", "FREE_NO_RESERVATION"}
COVERAGE_STATES = {"complete", "partial", "failed", "unpublished", "confirmed_empty", "closed"}


def unique(rows, keys, name):
    result = {}
    for row in rows:
        key = tuple(row[field] for field in keys)
        if any(not value for value in key) or key in result:
            raise ValueError(f"{name}: empty or repeated key {key}")
        result[key] = row
    return result


def timestamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() != JST.utcoffset(None):
        raise ValueError(f"Expected a +09:00 timestamp: {value}")
    return parsed


def json_value(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def items(value):
    return json_value([part.strip() for part in value.split(" | ") if part.strip()])


def start_value(day, clock):
    parsed_day = date.fromisoformat(day)
    if not clock:
        return parsed_day.isoformat()
    parsed_clock = time.fromisoformat(re.sub(r"^(\d):", r"0\1:", clock))
    return datetime.combine(parsed_day, parsed_clock, JST).isoformat(timespec="minutes")


def source_data(raw):
    note = raw["note"]
    source_id = raw.get("source_id") or raw["venue_id"]
    if raw["row_id"].startswith("cross-") and " / " in note and not raw.get("source_id"):
        source_id = note.split(" / ", 1)[0]
    return source_id, raw["source_event_id"], raw["official_url"] or raw["source_url"]


def read_coverage(source, captured, earlier_runs, checked_at):
    """Use explicit coverage for new runs and read the two historical formats."""
    coverage_path = source / "search_runs.csv"
    matrix_path = source / "coverage-matrix.csv"
    markdown_path = source / "coverage.md"
    raw_counts = Counter((row["venue_id"], row["date"][:7]) for row in captured
                         if source_data(row)[0] == row["venue_id"])
    if coverage_path.exists():
        return read_csv(coverage_path, SCHEMA["search_runs.csv"], exact=True)

    entries = {}
    names = {}
    if matrix_path.exists():
        for row in read_csv(matrix_path, ("venue_id", "month", "mode", "state", "source", "collected", "note")):
            key = row["venue_id"], row["month"]
            entries[key] = (row["mode"], row["state"], row["source"], row["collected"], row["note"])
            names[key] = matrix_path.name
    elif markdown_path.exists() and {key[0] for key in raw_counts} == {"suntory"}:
        # The first scoped rehearsal recorded hall counts in this Markdown table.
        for line in markdown_path.read_text(encoding="utf-8-sig").splitlines():
            match = re.fullmatch(r"\| (\d{4}-\d{2}) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \| \[官方日历\]\((https://[^)]+)\) \|", line)
            if match:
                key = "suntory", match[1]
                count = sum(int(match[index]) for index in range(2, 6))
                if count == raw_counts.get(key):
                    entries[key] = ("", "complete", match[6], str(count), "三得利双厅历史人工核对")
                    names[key] = markdown_path.name

    official_lists = {}
    for row in captured:
        if source_data(row)[0] == row["venue_id"]:
            official_lists.setdefault((row["venue_id"], row["date"][:7]), row["source_url"])
    for key, count in raw_counts.items():
        entries.setdefault(key, ("", "partial", official_lists[key], str(count), "采集条目已保存，覆盖完整性待核"))
    last_coverage = {}
    for row in earlier_runs:
        if row["scope"] == "venue" and row["source_type"] == "venue":
            last_coverage[row["venue_id"], row["target_month"]] = row["coverage_status"]
    result = []
    for (venue, month), (mode, status, url, count, note) in sorted(entries.items()):
        baseline = last_coverage.get((venue, month)) in {"complete", "confirmed_empty"}
        result.append(dict(
            run_id=source.name, source_id=venue, source_type="venue", venue_id=venue, target_month=month,
            scope="venue", mode=mode or ("DIFF" if baseline else "FULL"), coverage_status=status,
            coverage_detail=note, source_url=url, checked_at=checked_at, page_item_count="",
            collected_count=count, evidence_path=names.get((venue, month), "raw-events.csv"), error="",
        ))
    return result


def validate_coverage(coverage, source):
    unique(coverage, ["run_id", "source_id", "target_month", "scope"], "search_runs.csv")
    if not coverage:
        raise ValueError("Snapshot has no calendar coverage")
    for row in coverage:
        evidence = Path(row["evidence_path"])
        if row["run_id"] != source.name or not MONTH.fullmatch(row["target_month"]) or (
            row["coverage_status"] not in COVERAGE_STATES
        ) or row["mode"] not in {"FULL", "DIFF"}:
            raise ValueError(f"Invalid coverage record for {row['source_id']}")
        if row["coverage_status"] in {"complete", "confirmed_empty", "closed"} and (
            not row["source_url"] or not row["evidence_path"] or evidence.is_absolute()
            or ".." in evidence.parts or not (source / evidence).is_file()
        ):
            raise ValueError(f"Coverage evidence missing for {row['source_id']} {row['target_month']}")


def alias_indexes(source_rows):
    keys = {}
    for row in source_rows:
        if row["source_event_id"]:
            key = row["source_id"], row["source_event_id"]
            if key in keys and keys[key] != row["event_id"]:
                raise ValueError(f"Conflicting source mapping: {key}")
            keys[key] = row["event_id"]
    return keys


def select_event_id(review, raw_rows, aliases, existing, shared):
    fallback = review["event_id"]
    targets = set()
    if fallback in existing:
        targets.add(fallback)
    for raw in raw_rows:
        source_id, source_event_id, _ = source_data(raw)
        if not source_event_id or (source_id, source_event_id) in shared:
            continue
        alias = aliases.get((source_id, source_event_id))
        if alias:
            targets.add(alias)
        native = f"{review['venue_id']}:{source_event_id}"
        if source_id == review["venue_id"] and fallback.startswith(native + ":"):
            continue
        if source_id == review["venue_id"] and fallback in existing and native != fallback and not (
            alias == fallback or raw.get("match_evidence") or review.get("status_evidence")
        ):
            raise ValueError(f"A different official ID needs matching evidence: {fallback} and {native}")
        if source_id == review["venue_id"] and (native in existing or not targets):
            # A collector may explicitly give an existing canonical ID for a rescheduled event.
            if native in existing:
                targets.add(native)
            else:
                fallback = native
    if len(targets) > 1:
        raise ValueError(f"Multiple canonical targets for {review['event_id']}")
    return next(iter(targets), fallback)


def event_row(review, old, capture_time, historical, ticket):
    key = review["event_id"]
    checked_at = capture_time.isoformat(timespec="seconds")
    start = start_value(review["date"], review["start_time"])
    if old and not review["start_time"] and old["start_datetime"].startswith(start + "T"):
        start = old["start_datetime"]
    end = review.get("end_datetime") or old.get("end_datetime", "")
    if old and start != old["start_datetime"] and not review.get("end_datetime"):
        end = ""
    if end:
        end = timestamp(end).isoformat(timespec="minutes")
        if "T" in start and timestamp(end) < timestamp(start):
            raise ValueError(f"End precedes start: {key}")
    program_status = review["program_status"]
    if program_status not in PROGRAM_STATES:
        raise ValueError(f"Invalid program status: {key}")
    program = items(review["program"])
    if program_status == "PUBLISHED" and (program == "[]" or not (review["program_source"] or review["official_url"])):
        raise ValueError(f"Published program lacks works or source: {key}")
    if program_status != "PUBLISHED":
        program = "[]"
    if program_status == "UNKNOWN" and old.get("program_status") in {"PUBLISHED", "NOT_PUBLISHED"}:
        program, program_status = old["program_json"], old["program_status"]

    status = review.get("event_status", "")
    if status not in {"", "SCHEDULED", "PAST", "UNKNOWN", "CANCELLED"}:
        raise ValueError(f"Invalid event status: {key}")
    if status == "CANCELLED" and not (review.get("status_source") and review.get("status_evidence")):
        raise ValueError(f"Cancellation requires official source and evidence: {key}")
    if old.get("event_status") == "CANCELLED" and status != "CANCELLED":
        if not (status == "SCHEDULED" and review.get("status_source") and review.get("status_evidence")):
            status = "CANCELLED"
    if status != "CANCELLED" and (
        date.fromisoformat(review["date"]) < capture_time.date() or (end and timestamp(end) <= capture_time)
    ):
        status = "PAST"
    status = status or ("SCHEDULED" if "T" in start else "UNKNOWN")

    ticket_status, ticket_checked_at, ticket_url = "UNKNOWN", "", ""
    if ticket and not historical:
        ticket_status, ticket_checked_at, ticket_url = ticket["ticket_status"], ticket["checked_at"], ticket["ticket_url"]
    if historical and old:
        ticket_status, ticket_checked_at, ticket_url = (old[field] for field in ("ticket_status", "ticket_checked_at", "ticket_url"))
    return dict(
        event_id=key, venue_id=review["venue_id"], hall=review["hall"], title=review["title"], start_datetime=start,
        end_datetime=end, genre=review.get("genre") or old.get("genre", ""),
        performers_json=items(review["performers"]) if review["performers"] else old.get("performers_json", "[]"),
        program_json=program, program_status=program_status, price_text=review["price_text"] or old.get("price_text", ""),
        ticket_status=ticket_status, ticket_checked_at=ticket_checked_at, official_url=review["official_url"] or old.get("official_url", ""),
        ticket_url=ticket_url, first_seen_at=old.get("first_seen_at") or checked_at, last_checked_at=checked_at,
        event_status=status, change_status="", missing_reason="" if "T" in start else "开演时间仍待核实",
    )


def make_changes(run, old, current, checked_at, review, ticket):
    span = ("event_id", "first_seen_at", "last_checked_at", "ticket_checked_at", "change_status")
    delta = {field: value for field, value in current.items() if field not in span and old.get(field) != value}
    if not current["change_status"]:
        current["change_status"] = "NEW" if not old else "UPDATED" if delta or old["change_status"] == "MISSING" else "UNCHANGED"
        if current["event_status"] == "UNKNOWN" and current["missing_reason"]:
            current["change_status"] = "INCOMPLETE"
    changes = []
    for field, value in delta.items():
        if not old and value in {"", "[]"}:
            continue
        url, note = current["official_url"], ""
        if field in {"program_json", "program_status"}:
            url = review.get("program_source") or url
        elif field in {"start_datetime", "event_status", "missing_reason"}:
            url = review.get("status_source") or url
            note = review.get("status_evidence", "")
        elif field in {"ticket_status", "ticket_url"} and ticket:
            url = ticket["evidence_url"]
        changes.append(dict(
            run_id=run, event_id=current["event_id"], checked_at=checked_at, change_type=current["change_status"],
            field=field, old_value=old.get(field, ""), new_value=value, source_url=url, note=note,
        ))
    if ticket:
        changes.append(dict(
            run_id=run, event_id=current["event_id"], checked_at=ticket["checked_at"], change_type="TICKET_CHECK",
            field="ticket_status", old_value=old.get("ticket_status", ""), new_value=ticket["ticket_status"],
            source_url=ticket["evidence_url"], note=ticket["evidence"],
        ))
    return changes


def save_aliases(source_rows, aliases, raw_rows, event, capture_time, shared):
    for raw in raw_rows:
        source_id, source_event_id, url = source_data(raw)
        if (source_id, source_event_id) in shared:
            continue  # A page-wide ID cannot name an individual performance.
        native = f"{source_id}:{source_event_id}"
        if source_id == event["venue_id"] and (
            event["event_id"] == native or event["event_id"].startswith(native + ":")
        ):
            continue
        evidence = raw.get("match_evidence") or raw["note"]
        if not (url and evidence):
            continue
        key = source_id, source_event_id
        if source_event_id:
            canonical = aliases.get(key)
            if canonical and canonical != event["event_id"]:
                raise ValueError(f"Conflicting source alias {key}")
            aliases[key] = event["event_id"]
        source_rows[(event["event_id"], source_id, source_event_id, url)] = dict(
            event_id=event["event_id"], source_id=source_id, source_event_id=source_event_id, source_url=url,
            match_evidence=evidence, checked_at=raw["collected_at"] or capture_time,
        )


def merge_confirmed_reviews(batch, tickets):
    ordered = sorted(batch, key=lambda entry: not any(source_data(row)[0] == entry[0]["venue_id"] for row in entry[1]))
    primary = ordered[0][0].copy()
    evidence = []
    ticket_checks = []
    for review, rows in ordered:
        for field in ("venue_id", "hall", "date"):
            if review[field] != primary[field]:
                raise ValueError(f"Conflicting {field} for confirmed matches {primary['event_id']} and {review['event_id']}")
        if start_value(review["date"], review["start_time"]) != start_value(primary["date"], primary["start_time"]):
            raise ValueError(f"Conflicting start times for {primary['event_id']} and {review['event_id']}")
        if primary["program_status"] == "UNKNOWN" and review["program_status"] != "UNKNOWN":
            for field in ("program", "program_status", "program_source"):
                primary[field] = review[field]
        for field in ("price_text", "performers"):
            primary[field] = primary[field] or review[field]
        evidence.extend(rows)
        ticket = tickets.get((review["event_id"],))
        if ticket:
            ticket_checks.append(ticket)
    return primary, evidence, ticket_checks


def latest_ticket(checks):
    if not checks:
        return None
    latest = max(checks, key=lambda row: timestamp(row["checked_at"]))
    if len({row["ticket_status"] for row in checks}) > 1:
        return dict(latest, ticket_status="UNKNOWN", ticket_url="", evidence="Conflicting ticket observations")
    return latest


def validate_ticket(ticket, capture_time, imported_at, historical):
    checked = timestamp(ticket["checked_at"])
    if historical:
        return
    key = ticket["event_id"]
    if not capture_time <= checked <= imported_at:
        raise ValueError(f"Ticket check outside this run: {key}")
    url = urlsplit(ticket["evidence_url"])
    if (url.scheme not in {"https", "http"} or not url.hostname or url.username is not None
            or any(c.isspace() for c in ticket["evidence_url"])):
        raise ValueError(f"Invalid ticket evidence URL: {key}")
    if ticket["ticket_status"] != "UNKNOWN" and not ticket["evidence"].strip():
        raise ValueError(f"Missing ticket evidence: {key}")


def apply_capture(source, tables, capture_time, historical):
    run = source.name
    checked_at = capture_time.isoformat(timespec="seconds")
    raw = read_csv(source / "raw-events.csv", RAW)
    reviews = read_csv(source / "events-review.csv", REVIEW)
    raw_by_id = unique(raw, ["row_id"], "raw-events.csv")
    reviewed = unique(reviews, ["event_id"], "events-review.csv")
    grouped = defaultdict(list)
    for row in raw:
        if not row["event_id"] and not row["unresolved_reason"]:
            raise ValueError(f"Raw row lacks an event or unresolved reason: {row['row_id']}")
        if row["event_id"] and (row["event_id"],) not in reviewed:
            raise ValueError(f"Raw event lacks a review: {row['row_id']}")
        date.fromisoformat(row["date"])
        if row["collected_at"]:
            timestamp(row["collected_at"])
        grouped[row["event_id"]].append(row)
    ticket_path = source / "tickets.csv"
    tickets = unique(read_csv(ticket_path, TICKETS), ["event_id"], "tickets.csv") if ticket_path.exists() else {}
    imported_at = datetime.now(JST)
    for key, ticket in tickets.items():
        if key not in reviewed or ticket["ticket_status"] not in TICKET_STATES or not ticket["evidence_url"]:
            raise ValueError(f"Invalid ticket check: {key[0]}")
        validate_ticket(ticket, capture_time, imported_at, historical)
    coverage = read_coverage(source, raw, tables["search_runs.csv"], checked_at)
    validate_coverage(coverage, source)
    covered = {(row["venue_id"], row["target_month"]): row for row in coverage if row["scope"] == "venue"
               and row["source_type"] == "venue" and row["coverage_status"] in {"complete", "confirmed_empty"}}
    events = {key[0]: row for key, row in unique(tables["events.csv"], ["event_id"], "events.csv").items()}
    source_rows = {}
    for row in tables["event_sources.csv"]:
        if row["event_id"] not in events or not row["source_id"] or not row["source_url"]:
            raise ValueError(f"Invalid saved source mapping: {row['event_id']}")
        key = tuple(row[column] for column in ("event_id", "source_id", "source_event_id", "source_url"))
        if key in source_rows:
            raise ValueError(f"Duplicate saved source mapping: {key}")
        source_rows[key] = row
    aliases = alias_indexes(source_rows.values())
    history = tables["event_history.csv"]
    projected = {}
    source_events = defaultdict(set)
    for row in raw:
        source_id, source_event_id, _ = source_data(row)
        if source_event_id and row["event_id"]:
            source_events[source_id, source_event_id].add(row["event_id"])
    shared = {key for key, ids in source_events.items() if len(ids) > 1}
    batches = defaultdict(list)
    changes = Counter()
    review_ids = []
    unresolved_candidates = []
    for original in reviews:
        input_id = original["event_id"]
        linked = grouped[input_id]
        if not linked:
            ids = [item.strip() for item in original.get("raw_rows", "").split("|") if item.strip()]
            if ids and all((item,) in raw_by_id and not raw_by_id[(item,)]["event_id"] for item in ids):
                if original["eligibility"] != "EXCLUDED":
                    unresolved_candidates.append(input_id)
                continue  # Unresolved records remain in the archived raw and review tables.
            raise ValueError(f"Review lacks underlying raw evidence: {input_id}")
        if any(row["venue_id"] != original["venue_id"] for row in linked):
            raise ValueError(f"Venue differs for linked review: {input_id}")
        event_id = select_event_id(original, linked, aliases, events, shared)
        batches[event_id].append((original, linked))

    for event_id, batch in batches.items():
        original, linked, checks = merge_confirmed_reviews(batch, tickets)
        old = events.get(event_id, {})
        if old and old["venue_id"] != original["venue_id"]:
            raise ValueError(f"Canonical ID belongs to another venue: {event_id}")
        review = dict(original, event_id=event_id)
        ticket = latest_ticket(checks)
        current = event_row(review, old, capture_time, historical, ticket)
        # A conflict is a derived state, not an extra observation by a ticket provider.
        observed = ticket if any(ticket is check for check in checks) else None
        history.extend(make_changes(run, old, current, checked_at, review, observed))
        for additional in checks:
            if additional is not ticket:
                history.extend(make_changes(run, current, current, checked_at, review, additional))
        events[event_id] = current
        save_aliases(source_rows, aliases, linked, current, checked_at, shared)
        changes[current["change_status"]] += 1
        eligibility = review["eligibility"]
        if eligibility not in {"ELIGIBLE", "EXCLUDED", "REVIEW"}:
            raise ValueError(f"Invalid eligibility: {event_id}")
        if current["event_status"] in {"CANCELLED", "PAST"}:
            eligibility = "EXCLUDED"
        group = eligibility
        if eligibility == "ELIGIBLE":
            group = "EXCLUDED" if current["ticket_status"] == "SOLD_OUT" else current["ticket_status"]
        projected[event_id] = dict(run_id=run, event_id=event_id, eligibility=eligibility, reason=review["reason"],
                                   presentation_group=group, priority=review["priority"], venue_display_order=review["venue_display_order"])
        if eligibility == "REVIEW":
            review_ids.append(event_id)

    observed_only = set()
    for row in grouped[""]:
        source_id, source_event_id, _ = source_data(row)
        if not source_event_id or (source_id, source_event_id) in shared:
            continue
        canonical = aliases.get((source_id, source_event_id))
        if source_id == row["venue_id"] and not canonical:
            canonical = f"{source_id}:{source_event_id}"
        if canonical in events and events[canonical]["venue_id"] == row["venue_id"]:
            observed_only.add(canonical)

    for event_id in events.keys() - batches.keys():
        old = events[event_id]
        start = old["start_datetime"]
        row = covered.get((old["venue_id"], start[:7]))
        if not start or old["event_status"] in {"CANCELLED", "PAST"}:
            continue
        if start[:10] < capture_time.date().isoformat():
            past = dict(old, event_status="PAST", change_status="UPDATED", ticket_status="UNKNOWN",
                        ticket_checked_at="", ticket_url="")
            history.extend(make_changes(run, old, past, checked_at, {}, None))
            events[event_id] = past
            changes["UPDATED"] += 1
            continue
        if not row:
            continue
        if event_id in observed_only:
            if old["change_status"] == "MISSING":
                current = dict(old, change_status="INCOMPLETE", missing_reason="本轮清单已找到，详情待核")
                history.extend(make_changes(run, old, current, checked_at, {"status_source": row["source_url"]}, None))
                events[event_id] = current
                changes["INCOMPLETE"] += 1
            continue
        missing = dict(old, event_status="UNKNOWN", change_status="MISSING", ticket_status="UNKNOWN", ticket_checked_at="",
                       ticket_url="", missing_reason="本轮已核对的官方日历缺少该场次")
        history.extend(make_changes(run, old, missing, checked_at, {"status_source": row["source_url"]}, None))
        events[event_id] = missing
        changes["MISSING"] += 1

    tables["events.csv"] = [events[key] for key in sorted(events, key=lambda key: (events[key]["start_datetime"], key))]
    tables["event_sources.csv"] = [source_rows[key] for key in sorted(source_rows)]
    tables["eligible_events.csv"] = sorted(projected.values(), key=lambda row: (
        row["priority"], int(row["venue_display_order"] or 0), events[row["event_id"]]["start_datetime"], row["event_id"]
    ))
    tables["search_runs.csv"].extend(coverage)
    return dict(run_id=run, status="imported", historical=historical, input_rows=len(raw), imported_events=len(batches),
                total_events=len(events), sources=len(source_rows), changes=dict(changes),
                review_count=len(review_ids) + len(unresolved_candidates),
                unresolved_candidates=len(unresolved_candidates), review_examples=(review_ids + unresolved_candidates)[:8])


def import_snapshot(source, data_dir, historical=False):
    source, data_dir = source.resolve(), data_dir.resolve()
    if not RUN_ID.fullmatch(source.name):
        raise ValueError("Snapshot folder name must be YYYYMMDDTHHMMSS+0900")
    capture_time = datetime.strptime(source.name, "%Y%m%dT%H%M%S%z")
    data_dir.mkdir(parents=True, exist_ok=True)
    with data_lock(data_dir):
        recover_pending(data_dir)
        archive = data_dir / "snapshots" / source.name
        archive.parent.mkdir(exist_ok=True)
        tables = load_tables(data_dir)
        previous = {row["run_id"] for row in tables["search_runs.csv"]}
        if source.name in previous:
            coverage = [row for row in tables["search_runs.csv"] if row["run_id"] == source.name]
            if not archive.is_dir() or not same_capture(source, archive, coverage):
                raise ValueError(f"Run {source.name} does not match its recorded snapshot")
            return dict(run_id=source.name, status="already_imported", total_events=len(tables["events.csv"]))
        if previous and source.name < max(previous):
            raise ValueError("Import snapshots in time order to protect newer event and ticket data")
        summary = apply_capture(source, tables, capture_time, historical)
        publish(data_dir, tables, source, archive)
        return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="Reviewed snapshot directory with a JST run ID as its name")
    parser.add_argument("--data-dir", type=Path, default=Path(__file__).resolve().parent.parent / "data")
    parser.add_argument("--historical", action="store_true", help="Keep ticket checks in history; do not set current availability from them")
    args = parser.parse_args()
    try:
        summary = import_snapshot(args.snapshot, args.data_dir, args.historical)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"CSV import failed: {error}\n")
    print(json_value(summary))


if __name__ == "__main__":
    main()
