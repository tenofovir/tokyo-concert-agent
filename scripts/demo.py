"""Build an offline example with fictional concerts and no live ticket links."""
import argparse
import csv
import json
from datetime import datetime
from pathlib import Path

from csv_storage import SCHEMA
from update_csv import JST, RAW, REVIEW, TICKETS, import_snapshot
from render_dashboard import generate


# Day, start, venue, hall, title, performer, price, illustrative status, works (ja, en, zh-CN).
SHOWS = [
    (6, "14:00", "suntory", "大ホール", "冬の交響曲シリーズ", "Tokyo Festival Players", "¥4,000",
     "AVAILABLE", [
         ("モーツァルト：歌劇《フィガロの結婚》序曲 K. 492", "Mozart · The Marriage of Figaro, Overture, K. 492", "莫扎特《费加罗的婚礼》序曲 K. 492"),
         ("ブラームス：交響曲第2番 ニ長調 作品73", "Brahms · Symphony No. 2 in D major, Op. 73", "勃拉姆斯《D大调第二交响曲》作品73")]),
    (11, "18:30", "triphony", "小ホール", "ピアノの夕べ", "Mio Aoki · Piano", "¥2,500",
     "NOT_ON_SALE", [
         ("ドビュッシー：《ベルガマスク組曲》より「月の光」", "Debussy · Clair de lune from Suite bergamasque", "德彪西《贝加莫组曲》选曲《月光》"),
         ("ショパン：バラード第1番 ト短調 作品23", "Chopin · Ballade No. 1 in G minor, Op. 23", "肖邦《G小调第一叙事曲》作品23")]),
    (20, "15:00", "suntory", "ブルーローズ（小ホール）", "午後の室内楽", "Hibiki Quartet", "¥3,000",
     "UNKNOWN", [
         ("ラヴェル：弦楽四重奏曲 ヘ長調", "Ravel · String Quartet in F major", "拉威尔《F大调弦乐四重奏》")]),
    (27, "14:00", "triphony", "大ホール", "週末の名曲コンサート", "Sumida Chamber Players", "¥3,500",
     "SOLD_OUT", [
         ("ベートーヴェン：交響曲第7番 イ長調 作品92", "Beethoven · Symphony No. 7 in A major, Op. 92", "贝多芬《A大调第七交响曲》作品92")]),
]


def write(folder, name, columns, rows):
    with (folder / name).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def demo(folder, language=None):
    folder.mkdir(parents=True, exist_ok=False)
    # Keep the fictional observation before the shows and never ahead of the local clock.
    observed = min(datetime.now(JST), datetime(2027, 1, 1, 8, tzinfo=JST))
    run = observed.strftime("%Y%m%dT%H%M%S%z")
    source = folder / run
    source.mkdir()
    at = observed.isoformat(timespec="seconds")
    raw, reviews, tickets, coverage, translations = [], [], [], [], []
    for n, (day, start, venue, hall, title, artist, price, status, works) in enumerate(SHOWS, 1):
        key = f"{venue}:demo-{n}"
        url = f"https://example.org/demo/{n}"
        event = dict(event_id=key, venue_id=venue, hall=hall, date=f"2027-02-{day:02}",
                     start_time=start, title=f"Demo · {title}", official_url=url)
        raw.append(dict(event, row_id=n, source_event_id=f"demo-{n}", source_url=url, collected_at=at))
        ja, en, zh = zip(*works)
        reviews.append(dict(event, priority="P1", venue_display_order="1", eligibility="ELIGIBLE",
                            presentation_group=status, reason="Fictional example", price_text=price,
                            performers=artist, program=" | ".join(ja), program_status="PUBLISHED", program_source=url))
        tickets.append(dict(event_id=key, checked_at=at, ticket_status=status, evidence_url=url,
                            ticket_url=url + "/tickets" if status == "AVAILABLE" else "", evidence="Demo only"))
        translations.append({"event_id": key, "ja": ja, "status": "LISTED", "source": url, "en": en, "zh-CN": zh})
    for venue in sorted({r["venue_id"] for r in raw}):
        coverage.append(dict(run_id=run, source_id=venue, source_type="venue", venue_id=venue,
                             target_month="2027-02", scope="venue", mode="FULL", coverage_status="partial",
                             coverage_detail="Synthetic example", source_url="https://example.org/demo",
                             checked_at=at, collected_count=sum(r["venue_id"] == venue for r in raw),
                             evidence_path="raw-events.csv"))
    write(source, "raw-events.csv", RAW, raw)
    write(source, "events-review.csv", REVIEW, reviews)
    write(source, "tickets.csv", TICKETS, tickets)
    write(source, "search_runs.csv", SCHEMA["search_runs.csv"], coverage)
    (source / "programs-i18n.json").write_text(json.dumps(translations, ensure_ascii=False), encoding="utf-8")
    import_snapshot(source, folder / "data")
    return generate(folder / "data", None, folder / "dashboard", language=language)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/demo"))
    args = parser.parse_args()
    demo(args.out)
    print(args.out / "dashboard/index.html")
