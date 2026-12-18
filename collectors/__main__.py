"""Offline staging for scripts/read_public_pages.py. No network or database writes."""
import argparse
import csv
import json
import re
from functools import lru_cache
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .settings import ROOT, load
from lxml import html, etree

from .calendars import TEMPLATES, calendar_rows
from .sessions import enrich, screen

RAW = "row_id venue_id date hall title start_time source_event_id source_url official_url collected_at event_id unresolved_reason note".split()


def table(path, columns, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def config(folder, name):
    return load(folder)[name]


def scope(folder, month):
    d = date.fromisoformat(month + "-01")
    for venue in config(folder, "venues")["venues"]:
        key = venue["venue_id"]
        base = venue.get("calendar_url") or ""
        template = venue.get("calendar_template", TEMPLATES.get(key, base))
        url = template.format(base=base, year=d.year, mm=month[-2:], m=d.month, month=month)
        yield venue, url
    for orchestra in config(folder, "sources")["cross_validation"]["orchestras"]:
        yield orchestra, orchestra.get("calendar_url") or ""


def index(logs):
    pages = {}
    for path in logs:
        if path.is_dir():
            path = path / "pages.jsonl"
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            entry = json.loads(line)
            entry["path"] = path.parent / (entry.get("file") or "")
            pages[entry["url"]] = entry
    return pages


def page(entry):
    if not entry:
        return None, "not_read"
    if entry.get("status") != 200:
        return None, entry.get("issue") or f"HTTP_{entry.get('status')}"
    if not entry["path"].is_file():
        return None, "missing_file"
    if entry.get("final_url", entry["url"]) != entry["url"]:
        return None, "check_redirect"
    try:
        return html.fromstring(entry["path"].read_text(encoding="utf-8")), ""
    except (etree.ParserError, ValueError):
        return None, "unreadable_page"


def collect(folder, month, calendars):
    raw, coverage = [], []
    for venue, url in scope(folder, month):
        key = venue.get("venue_id", "")
        source = calendars.get(url, {})
        rows = []
        issue = "agent_cross_check" if not key else "no_adapter"
        if key in TEMPLATES:
            root, issue = page(source)
            if root is not None:
                rows = list(calendar_rows(venue, root, month, url))
                if not rows:
                    issue = "no_matching_blocks"
                elif key == "triphony" and len(rows) < len(root.cssselect("h2")) - 1:
                    issue = "check_unparsed_headings"
                elif set(venue.get("required_halls", [])) - {r["hall"] for r in rows}:
                    issue = "check_missing_halls"
                elif key == "suntory" and len(root.cssselect(".per_box a[href]")) != sum(
                        bool(r["official_url"]) for r in rows):
                    issue = "check_unparsed_links"
        for i, r in enumerate(rows, 1):
            sid = r["source_event_id"]
            try:
                date.fromisoformat(r["date"])
            except ValueError:
                r["date"] = ""
                issue = "check_date"
            eid = ""
            if key == "suntory" and r["date"]:
                code = {"大ホール": "M", "ブルーローズ（小ホール）": "S"}.get(r["hall"])
                prefix = r["date"].replace("-", "") + f"_{code}_"
                if re.fullmatch(prefix + r"\d+", sid):
                    eid = f"{key}:{sid}"
                elif r["official_url"]:
                    issue = "check_identity"
            raw.append(dict(r, row_id=f"{key}-{month}-{i:04}", venue_id=key,
                            start_time=r["starts"][0] if len(r["starts"]) == 1 else "",
                            event_id=eid, source_url=url, collected_at=source.get("at", ""),
                            unresolved_reason="" if eid else "needs_mapping_or_notice"))
        coverage.append(dict(month=month, venue_id=key, name=venue["name"], url=url,
                             file=str(source.get("path", "")), count=len(rows),
                             status=issue or "parsed_pending_audit"))
    return raw, coverage


def sessions(raw, details, prefs, today, holidays):
    @lru_cache(maxsize=12)
    def cached_page(url):
        return page(details[url])

    for row in raw:
        url = row["official_url"]
        entry = details.get(url, {})
        info, actual, issue = {}, [], ""
        if entry and row["date"]:
            root, issue = cached_page(url)
            if root is not None:
                info, actual, issue = enrich(row, root)
        if row["venue_id"] == "triphony":
            inline = row["inline"]
            for field, label in (("programme_ja", "曲目"), ("performers", "出演"),
                                 ("price", "料金"), ("ticket_text", "チケット発売日")):
                if inline.get(label) and not info.get(field):
                    info[field] = inline[label]
        for i, start in enumerate(actual or row["starts"] or [""], 1):
            result, reason = screen(row, start, prefs, today, holidays, info, issue)
            yield dict(row_id=row["row_id"], session=i, date=row["date"], hall=row["hall"],
                       start=start, decision=result, reason=reason, detail_url=url,
                       detail_file=str(entry.get("path", "")), detail_at=entry.get("at", ""),
                       issue=issue, time_source="detail" if actual else "calendar" if start else "",
                       programme_gap=bool(entry and not info.get("programme_ja")), **info)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--month", required=True)
    p.add_argument("--config-dir", type=Path, default=ROOT)
    p.add_argument("--calendar", action="append", type=Path, default=[])
    p.add_argument("--details", action="append", type=Path, default=[])
    p.add_argument("--holidays", type=Path, help="Verified full Japanese holiday CSV (YYYY/M/D)")
    p.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(timezone(timedelta(hours=9))).date())
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args(argv)
    prefs = config(args.config_dir, "preferences")
    holidays = set()
    if args.holidays:
        for y, m, d in re.findall(rb"(?m)^(\d{4})/(\d{1,2})/(\d{1,2}),", args.holidays.read_bytes()):
            holidays.add(date(int(y), int(m), int(d)))
    raw, coverage = collect(args.config_dir, args.month, index(args.calendar))
    folder = args.out
    folder.mkdir(parents=True, exist_ok=False)
    table(folder / "coverage.csv", "month venue_id name url file count status".split(), coverage)
    table(folder / "raw-events.csv", RAW, raw)
    details = index(args.details)
    results = list(sessions(raw, details, prefs, args.as_of, holidays))
    columns = "row_id session date hall start time_source decision reason detail_url detail_file detail_at issue programme_gap programme_ja performers price ticket_text general_ticket heading"
    table(folder / "sessions.csv", columns.split(), results)
    split = {r["row_id"] for r in raw if r["venue_id"] == "geigeki"
             and r["hall"].startswith(("theater", "playhouse"))}
    urls = dict.fromkeys(r["detail_url"] for r in results if (r["decision"] != "EXCLUDED" or r["row_id"] in split)
                         and r["detail_url"] and r["detail_url"] not in details)
    (folder / "candidate-urls.txt").write_text("".join(u + "\n" for u in urls), encoding="utf-8")
    print(f"{len(coverage)} sources, {len(raw)} raw rows, {len(results)} decisions, {len(urls)} detail URLs")


if __name__ == "__main__":
    main()
