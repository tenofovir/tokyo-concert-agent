"""Generate one fictional concert without using the network or the user's archive."""
import argparse
import csv
import json
from pathlib import Path

from csv_storage import SCHEMA
from update_csv import RAW, REVIEW, TICKETS, import_snapshot
from render_dashboard import generate


def write(folder, name, columns, **row):
    with (folder / name).open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerow(row)


def demo(folder, language=None):
    folder.mkdir(parents=True, exist_ok=False)
    run = "20270101T080000+0900"
    source = folder / run
    source.mkdir()
    url = "https://example.org/fictional-concert"
    at = "2027-01-01T08:00:00+09:00"
    event = dict(event_id="demo:01", venue_id="demo", hall="小ホール", date="2027-02-06",
                 start_time="14:00", title="Demo · 架空のピアノ演奏会", official_url=url)
    write(source, "raw-events.csv", RAW, **event, row_id="1", source_event_id="01", source_url=url, collected_at=at)
    works = ["モーツァルト：ピアノ・ソナタ ハ長調 K. 545"]
    write(source, "events-review.csv", REVIEW, **event, priority="P1", venue_display_order="1",
          eligibility="ELIGIBLE", presentation_group="UNKNOWN", reason="Synthetic example", price_text="¥2,000",
          performers="ピアノ：演奏者A", program=works[0], program_status="PUBLISHED", program_source=url)
    write(source, "tickets.csv", TICKETS, event_id="demo:01", checked_at=at, ticket_status="UNKNOWN",
          evidence_url=url, evidence="Fictional example")
    write(source, "search_runs.csv", SCHEMA["search_runs.csv"], run_id=run, source_id="demo", source_type="venue",
          venue_id="demo", target_month="2027-02", scope="venue", mode="FULL", coverage_status="partial",
          coverage_detail="Synthetic example", source_url=url, checked_at=at, collected_count="1",
          evidence_path="raw-events.csv")
    translations = [{"event_id": "demo:01", "ja": works, "status": "LISTED", "source": url,
                     "en": ["Mozart · Piano Sonata in C major, K. 545"],
                     "zh-CN": ["莫扎特《C大调钢琴奏鸣曲》K. 545"]}]
    (source / "programs-i18n.json").write_text(json.dumps(translations, ensure_ascii=False), encoding="utf-8")
    import_snapshot(source, folder / "data")
    return generate(folder / "data", source, folder / "dashboard", language=language)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/demo"))
    args = parser.parse_args()
    demo(args.out)
    print(args.out / "dashboard/index.html")
