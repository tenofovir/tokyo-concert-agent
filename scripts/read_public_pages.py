"""Batch-read public pages locally. Save evidence for the monthly skill, never edit event tables."""
import argparse
import json
import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit

JST = timezone(timedelta(hours=9))


def fetch(url):
    from scrapling.fetchers import DynamicFetcher

    return DynamicFetcher.fetch(
        url, headless=True, real_chrome=True, google_search=False,
        wait=3500, timeout=22000, retries=1,
    )


def extract(page, selector):
    """Keep DOM order, containing classes and link targets, including unlinked notices."""
    blocks = []
    for node in page.css(selector):
        text = " ".join(node.get_all_text(" ", strip=True).split())
        hrefs = [node.attrib.get("href"), *node.xpath(".//a/@href").getall()]
        links = [urljoin(page.url, href) for href in hrefs if href]
        if text or links:
            blocks.append({
                "class": node.attrib.get("class", ""),
                "parent": node.parent.attrib.get("class", "") if node.parent is not None else "",
                "text": text, "links": links,
            })
    return blocks


def read_one(url, selector, folder, number):
    row = {"url": url, "at": datetime.now(JST).isoformat(timespec="seconds")}
    try:
        page = fetch(url)
        row.update(status=page.status, final_url=page.url, title=page.css("title::text").get())
        if not 200 <= page.status < 300:
            row["issue"] = f"http_{page.status}"
        else:
            path = folder / f"{number:04d}.html.txt"
            body = page.body
            path.write_bytes(body.encode("utf-8") if isinstance(body, str) else body)
            row["file"] = path.name
            row["blocks"] = extract(page, selector)
            if not row["blocks"]:
                row["issue"] = "empty_selection"
    except Exception as exc:
        # One failed URL must not erase the other results or be treated as an empty calendar.
        row["issue"] = f"{type(exc).__name__}: {str(exc)[:300]}"
    return row


def run(urls, selector, folder):
    folder.mkdir(parents=True, exist_ok=False)
    issues = 0
    stop = None
    with (folder / "pages.jsonl").open("x", encoding="utf-8") as log:
        for number, url in enumerate(urls, 1):
            if stop:
                row = {"url": url, "issue": f"not_attempted_after_{stop}"}
            else:
                if number > 1:
                    time.sleep(1.3)
                row = read_one(url, selector, folder, number)
                if row.get("status") in (401, 403, 429):
                    stop = row["issue"]
            if "issue" in row:
                issues += 1
                if number == 1 and "status" not in row:
                    stop = "initial_fetch_error"
            print(json.dumps(row, ensure_ascii=False), file=log, flush=True)
    print(f"urls={len(urls)} issues_or_skipped={issues} evidence={folder / 'pages.jsonl'}")
    return 1 if issues else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--url", action="append")
    source.add_argument("--url-file", type=Path, help="One public URL per line")
    parser.add_argument("--select", required=True, help="CSS selector for compact evidence")
    parser.add_argument("--out", type=Path, required=True, help="New directory within this run")
    args = parser.parse_args()
    lines = args.url or args.url_file.read_text(encoding="utf-8-sig").splitlines()
    urls = list(dict.fromkeys(line.strip() for line in lines if line.strip()))
    if not urls:
        parser.error("No URLs supplied")
    for url in urls:
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None:
            parser.error("Use public HTTP(S) page URLs without credentials")
    if args.out.exists():
        parser.error("Choose a new output folder to preserve previous evidence")
    return run(urls, args.select, args.out)


if __name__ == "__main__":
    # Keep successful page-by-page logs out of the model context.
    logging.disable(logging.INFO)
    raise SystemExit(main())
