"""Venue-specific HTML boundaries. Never filter calendar entries by preference."""
import re
from urllib.parse import urljoin, urlsplit
from pathlib import PurePosixPath

TEMPLATES = {
    "suntory": "{base}{year}{mm}/",
    "triphony": "{base}{year}{mm}list.html",
    "hamarikyu": "{base}{year}/{mm}/",
    "geigeki": "https://www.geigeki.jp/calendar/?cy={year}&cm={m}",
    "kioi": "https://nipponsteel-kioihall.jp/concert/?tab=tab-calendar&ym={month}",
    "toppan": "https://www.toppanhall.com/concert/list.html?ym={month}",
    "operacity": "https://www.operacity.jp/contents/performance?lang=ja&past=0&year={year}&month={m}&presented_only=0&calendar=0",
    "oji": "https://www.ojihall.jp/concert/calendar/{year}_{mm}cal.html",
    "nhk": "https://www.nhk-fdn.or.jp/nhk_hall/event.html",
}


def text(node, selector=None):
    nodes = node.cssselect(selector) if selector else [node]
    return " ".join(" ".join(t for n in nodes for t in n.itertext()).split())


def times(value):
    value = value.replace("：", ":")
    matches = re.findall(r"(?<!\d)([01]?\d|2[0-3])[:時]([0-5]\d)分?(?!\d|\s*開場)", value)
    return list(dict.fromkeys(f"{int(h):02}:{m}" for h, m in matches))


def triphony_blocks(root):
    """Find the smallest single-event container with a day and a hall."""
    for heading in root.cssselect("h2"):
        title = text(heading)
        if not title or re.fullmatch(r"\d{4}年\s*\d+月", title):
            continue
        for block in heading.iterancestors():
            if len(block.cssselect("h2")) != 1:
                break
            before = text(block).partition(title)[0]
            day = re.search(r"(?<!\d)([0-3]?\d)\s*日?\s*[（(][月火水木金土日]", before)
            if not day:
                continue
            halls = [h for h in ("大ホール", "小ホール") if h in before]
            if len(halls) == 1 or "ホール" in before:
                yield block, int(day[1]), halls[0] if len(halls) == 1 else "外", title, before
                break


def calendar_rows(venue, root, month, url):
    year, m = map(int, month.split("-"))
    name = venue["name"]
    key = venue["venue_id"]
    headers = {"suntory": "title, h2", "triphony": "h1, h2", "hamarikyu": "dt.bold",
               "kioi": ".p-concert__selector-now", "oji": "title"}
    if key in headers and not re.search(rf"{year}年\s*0?{m}月", text(root, headers[key])):
        return

    def row(node, day, hall, title, clock="", link="a[href]", sid=""):
        links = node.cssselect(link) if link else []
        href = urljoin(url, links[0].get("href")) if links else ""
        if urlsplit(href).scheme not in ("http", "https"):
            href = ""
        if sid is True:
            sid = PurePosixPath(urlsplit(href).path).stem
        starts = times(clock)
        return dict(date=day, hall=hall, title=title, starts=starts, official_url=href,
                    source_event_id=sid, note=text(node))

    def day_of(value):
        match = re.search(r"(\d+)[月/](\d+)", value)
        if not match or int(match[1]) != m:
            return ""
        return f"{month}-{int(match[2]):02}"

    if key == "suntory":
        for cell in root.cssselect(".per_box"):
            number = re.match(r"\d+", text(cell, ".day"))
            day = f"{month}-{int(number[0]):02}" if number else ""
            for n in cell.cssselect(".event_container > div"):
                classes = n.classes
                hall = ("大ホール" if "bighall_event" in classes else
                        "ブルーローズ（小ホール）" if "smallhall_event" in classes else "")
                for a in n.cssselect("a.primary, .inside"):
                    result = row(n, day, hall, text(a, ".event_title") or text(a),
                                 text(a, ".event_time").split("（")[0], None)
                    if a.get("href") and urlsplit(urljoin(url, a.get("href"))).scheme in ("http", "https"):
                        result["official_url"] = urljoin(url, a.get("href"))
                        result["source_event_id"] = PurePosixPath(urlsplit(result["official_url"]).path).stem
                    yield result
    elif key == "triphony":
        for block, day, hall, title, before in triphony_blocks(root):
            result = row(block, f"{month}-{day:02}", hall, title, before, "h2 a[href]")
            result["inline"] = {
                text(label): text(label.getnext()) for label in block.cssselect("dt")
                if label.getnext() is not None and label.getnext().tag == "dd"
            }
            clock = result["inline"].get("時間", "")
            explicit = re.findall(r"(\d{1,2}[:：]\d{2})\s*開演", clock)
            if explicit:
                result["starts"] = times(" ".join(explicit))
            yield result
    elif key == "geigeki":
        for cell in root.cssselect("tbody tr td[data-date]"):
            day = cell.get("data-date")
            if day.startswith(month + "-"):
                for n in cell.cssselect("div[data-venue]"):
                    hall = n.get("data-venue")
                    clock = text(n, "dd") if hall == "concert" or hall.startswith(("theater", "playhouse")) else ""
                    yield row(n, day, hall, text(n, "dt"), clock, sid=True)
    elif key == "hamarikyu":
        for n in root.cssselect(".eventEntry"):
            d = n.xpath("ancestor::td[1]/span/@date")
            day = f"{month}-{int(d[0]):02}" if d and d[0].isdigit() else ""
            yield row(n, day, name, text(n, "a") or text(n), text(n, ".time"), sid=True)
    elif key == "kioi":
        for parent in root.cssselect(".p-concert-list__item"):
            day = day_of(text(parent, ".p-concert-list__date"))
            for n in parent.cssselect(".p-concert-list__child-item"):
                code = text(n, ".c-label-hole")
                hall = {"紀": name, "小": "紀尾井小ホール"}.get(code, code)
                yield row(n, day, hall, text(n, ".p-concert-list__child-title") or text(n),
                          text(n, ".p-concert-list__child-time"), sid=True)
    elif key == "toppan":
        for n in root.cssselect(".list_cnts > ul > li"):
            if n.cssselect(".txt01") and text(n, ".txt01") != str(year):
                continue
            yield row(n, day_of(text(n, ".txt02")), name, text(n, ".hl") or text(n),
                      text(n, ".txt04"), sid=True)
    elif key == "operacity":
        for n in root.cssselect(".c-calendar__list"):
            title = ".c-calendar__list__texts__title"
            yield row(n, day_of(text(n, ".c-calendar__lists__box__date")),
                      text(n, ".c-calendar__list__label__place"), text(n, title),
                      text(n, ".c-calendar__list__label__time"), title + " a[href]")
    elif key == "oji":
        for n in root.cssselect("#calendar_table td"):
            clock = text(n, ".calendar_date")
            yield row(n, day_of(clock), name, text(n, ".slide"), clock, 'a[href*="lineup/"]', True)
    elif key == "nhk":
        for box in root.cssselect(".eventBox"):
            if not box.cssselect(f'h3 img[alt="{year}年{m}月"]'):
                continue
            for n in box.xpath('.//tr[td[@class="celName"]]'):
                day = day_of(f"{m}月" + text(n, ".dayText"))
                yield row(n, day, name, text(n, ".celName"), text(n, ".celStart"), ".celName a[href]")
