"""Render a reviewed run as three offline concert pages and Markdown reports."""

import argparse
import csv
import json
import os
import re
from collections import Counter
from datetime import date, datetime
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import quote, urlsplit

from csv_storage import same_capture
from programme_locale import EVENT_LABELS, HALL_NAMES, LANGUAGE_NAMES, LANGUAGES, PAGES, TEMPLATE_LABELS, VENUE_NAMES, WEEKDAYS, month_name


ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates" / "programme"
TICKET_STATES = ("AVAILABLE", "UNKNOWN", "NOT_ON_SALE", "SOLD_OUT", "FREE_NO_RESERVATION")
PROGRAMME_MESSAGES = {"AT_CONCERT": "listed_at_concert", "NOT_PUBLISHED": "not_published", "UNKNOWN": "unverified"}
COVERAGE_STATES = {
    "complete": "完整核对", "partial": "部分核对", "failed": "访问失败",
    "unpublished": "尚未发布", "confirmed_empty": "确认无公演", "closed": "休馆",
}
VENUES = {"suntory": "三得利音乐厅", "triphony": "すみだトリフォニーホール"}
HALLS = {"大ホール": "大厅", "ブルーローズ（小ホール）": "蓝玫瑰厅"}
ROLES = {
    "指揮": "指挥", "ピアノ": "钢琴", "ヴァイオリン": "小提琴", "バイオリン": "小提琴",
    "チェロ": "大提琴", "ヴィオラ": "中提琴", "ソプラノ": "女高音", "メゾ・ソプラノ": "女中音",
    "アルト": "女低音", "テノール": "男高音", "バリトン": "男中音", "バス": "男低音",
    "オルガン": "管风琴", "フルート": "长笛", "オーボエ": "双簧管", "司会": "主持",
}
PERFORMERS = {
    "五嶋みどり": "五嶋绿",
    "サー・アンドラーシュ・シフ": "安德拉斯·席夫",
    "日本フィルハーモニー交響楽団": "日本爱乐交响乐团",
    "新日本フィルハーモニー交響楽団": "新日本爱乐交响乐团",
    "東京交響楽団": "东京交响乐团",
    "東京フィルハーモニー交響楽団": "东京爱乐交响乐团",
    "東京都交響楽団": "东京都交响乐团",
    "読売日本交響楽団": "读卖日本交响乐团",
    "NHK交響楽団": "NHK 交响乐团",
    "ジャパン・ナショナル・オーケストラ": "日本国家管弦乐团",
}
EN_ROLES = dict(zip(ROLES, (
    "Conductor", "Piano", "Violin", "Violin", "Cello", "Viola", "Soprano", "Mezzo-soprano",
    "Alto", "Tenor", "Baritone", "Bass", "Organ", "Flute", "Oboe", "Host",
), strict=True))
EN_PERFORMERS = {
    "五嶋みどり": "Midori",
    "サー・アンドラーシュ・シフ": "Sir András Schiff",
    "沖澤のどか": "Nodoka Okisawa",
    "阪田知樹": "Tomoki Sakata",
    "日本フィルハーモニー交響楽団": "Japan Philharmonic Orchestra",
    "新日本フィルハーモニー交響楽団": "New Japan Philharmonic",
    "東京交響楽団": "Tokyo Symphony Orchestra",
    "東京フィルハーモニー交響楽団": "Tokyo Philharmonic Orchestra",
    "東京都交響楽団": "Tokyo Metropolitan Symphony Orchestra",
    "読売日本交響楽団": "Yomiuri Nippon Symphony Orchestra",
    "NHK交響楽団": "NHK Symphony Orchestra",
    "ジャパン・ナショナル・オーケストラ": "Japan National Orchestra",
}


def read_rows(folder, name, optional=False):
    path = folder / name
    if optional and not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file, strict=True))


def index_rows(rows, field):
    indexed = {}
    for row in rows:
        key = row[field]
        if not key or key in indexed:
            raise ValueError(f"Duplicate or missing {field}: {key}")
        indexed[key] = row
    return indexed


def programme_translations(path):
    """Read each translation from its own event ID in the saved bilingual programme."""
    if not path.is_file():
        return {}
    translations = {}
    content = path.read_text(encoding="utf-8-sig")
    for section in re.split(r"^### ", content, flags=re.M)[1:]:
        header = re.search(r"`([a-zA-Z0-9_.:-]+)`", section.partition("**")[0])
        program = re.search(r"^\*\*中文曲目\*\*[^\S\n]*(.*(?:\n(?!\s*$|>).+)*)", section, re.M)
        if header and program:
            event_id = header[1]
            if event_id in translations:
                raise ValueError(f"Duplicate Chinese translation: {event_id}")
            translations[event_id] = [
                item.strip() for line in program[1].splitlines()
                for item in line.removeprefix("- ").split("；") if item.strip()
            ]
    return translations


def read_trilingual(path):
    if not path.is_file():
        return {}
    items = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(items, list):
        raise ValueError("Expected an array of programmes")
    programmes = index_rows(items, "event_id")
    for event_id, item in programmes.items():
        if any(not isinstance(item[language], list) or
               any(not isinstance(work, str) or not work.strip() for work in item[language])
               for language in LANGUAGES):
            raise ValueError(f"Invalid language fields: {event_id}")
        if (item["en"] or item["zh-CN"]) and not item["ja"]:
            raise ValueError(f"Missing original works: {event_id}")
        if item["status"] not in {"LISTED", "PARTIAL", *PROGRAMME_MESSAGES} or (
            bool(item["ja"]) != (item["status"] in {"LISTED", "PARTIAL"})
        ):
            raise ValueError(f"Programme status mismatch: {event_id}")
        if not isinstance(item["source"], str) or (item["source"] and not public_url(item["source"])):
            raise ValueError(f"Invalid programme URL: {event_id}")
    return programmes


def clock_time(value):
    return value.partition("T")[2][:5] if "T" in value else ""


def public_url(url):
    if not url or any(character.isspace() for character in url):
        return ""
    try:
        parsed = urlsplit(url)
    except ValueError:
        return ""
    return url if parsed.scheme in {"https", "http"} and parsed.hostname and not parsed.username else ""


def is_direct_ticket(url, official_url):
    if not public_url(url) or url == official_url:
        return False
    route = urlsplit(url).path.rstrip("/").lower()
    # The input ticket_url is per-event evidence. General booking indexes are reference links.
    return route not in {"", "/ticket", "/tickets", "/concert", "/schedule", "/suntoryhall/ticket",
                         "/suntoryhall/schedule", "/suntoryhall/list/on_sale.jsp"}


def channel_name(url):
    parsed = urlsplit(url)
    hostname = parsed.hostname or ""
    if hostname == "md.pia.jp" and parsed.path.startswith("/suntoryhall/"):
        return "三得利票务"
    if hostname.endswith(".ka-ruku.com") and parsed.path.startswith("/tmso-s/"):
        return "东京都交响乐团购票"
    for domain, name in {
        "japanphil.or.jp": "日本爱乐购票", "nhkso.pia.jp": "NHK 交响乐团购票",
        "t.pia.jp": "Ticket Pia 购票", "eplus.jp": "e+ 购票", "teket.jp": "teket 购票",
        "l-tike.com": "Lawson Ticket 购票", "suntory.co.jp": "三得利票务",
    }.items():
        if hostname == domain or hostname.endswith("." + domain):
            return name
    return "授权购票渠道"


def same_performance(review, event):
    return (review and review["venue_id"] == event["venue_id"] and review["hall"] == event["hall"]
            and review["date"] == event["start_datetime"][:10]
            and review["start_time"].zfill(5) == clock_time(event["start_datetime"]))


def ticket_details(event, observation, old_review, historical):
    """Use archive links for inspection while keeping the current status tied to the main table."""
    status = event["ticket_status"]
    checked = event["ticket_checked_at"]
    event_url = event["official_url"]
    active = event.get("event_status") not in {"CANCELLED", "PAST"}
    href = event["ticket_url"] if active else ""
    link_checked = checked
    evidence_url = ""
    channel_evidence = ""
    observed_status = ""
    if observation:
        evidence_url = observation["evidence_url"]
        observed_status = observation["ticket_status"]
        if historical and active:
            href = observation["ticket_url"]
            link_checked = observation["checked_at"]
    if historical and active and not is_direct_ticket(href, event_url) and same_performance(old_review, event):
        if is_direct_ticket(old_review["ticket_url"], event_url):
            href = old_review["ticket_url"]
            link_checked = old_review["ticket_checked_at"]
            channel_evidence = old_review["ticket_evidence"]
    direct = is_direct_ticket(href, event_url)
    if direct:
        button = channel_name(href)
    else:
        href = public_url(event_url)
        button = "查看官方详情"
    return {
        "status": status, "href": href, "button": button, "direct": direct,
        "checked": (observation["checked_at"] if historical and observation else checked),
        "link_checked": link_checked if direct else "", "evidence": public_url(evidence_url),
        "channel_evidence": public_url(channel_evidence),
        "observed_status": observed_status if historical else "",
        "filter": (observed_status if historical else status) or "UNKNOWN",
    }


def local_performer(name, language="zh-CN"):
    if language == "ja":
        return name
    labels, performers = (EN_ROLES, EN_PERFORMERS) if language == "en" else (ROLES, PERFORMERS)
    role, sep, person = name.partition("：")
    if sep:
        delimiter = ": " if language == "en" else sep
        return labels.get(role, role) + delimiter + performers.get(person, person)
    return performers.get(name, name)


def local_timestamp(value):
    return f"{value[:10]} {value[11:16]} JST" if value else ""


def link(href, label, css="", external=False):
    if not href:
        return ""
    attributes = (' class="' + escape(css) + '"') if css else ""
    target = ' target="_blank" rel="noopener noreferrer"' if external else ""
    return f'<a href="{escape(href)}"{attributes}{target}>{escape(label)}</a>'


def list_items(values, css, language):
    return f'<ul class="{css}" lang="{language}">' + "".join(f"<li>{escape(item)}</li>" for item in values) + "</ul>"


def programme_message(event, audit):
    if event["program_status"] == "NOT_PUBLISHED":
        evidence = audit.get("evidence", "")
        return "listed_at_concert" if any(word in evidence for word in ("现场", "舞台", "台上")) else "not_published"
    return "unverified"


def place_names(record, language):
    event = record["event"]
    locale = LANGUAGES.index(language)
    venue = VENUE_NAMES.get(event["venue_id"])
    hall = HALL_NAMES.get(event["hall"])
    return (venue[locale] if venue else record["venue"], hall[locale] if hall else record["hall"])


def render_event(record, language):
    event = record["event"]
    decision = record["decision"]
    ticket = record["ticket"]
    name = escape(event["title"])
    start = event["start_datetime"]
    day = date.fromisoformat(start[:10])
    locale = LANGUAGES.index(language)
    def label(key):
        return escape(EVENT_LABELS[key][locale])

    dow = WEEKDAYS[locale][day.weekday()]
    clock = clock_time(start) or label("clock_unknown")
    place = " / ".join(value for value in place_names(record, language) if value)
    original = record["original"]
    local = {"zh-CN": record["translated"], "en": record["english"], "ja": original}[language]
    work_language = language if local else "ja"
    message = label(record["program_message"])
    performance = (list_items(local or original, "works", work_language) if original or local
                   else f'<p class="unknown-work">{message}</p>')
    if original and not local and language != "ja":
        performance += f'<p class="note">{label("translation_missing")}</p>'
    if record["partial"]:
        performance += f'<p class="note">{label("partial")}</p>'
    for_state = label(ticket["status"] if ticket["status"] in TICKET_STATES else "UNKNOWN")
    observed = ticket["observed_status"]
    if observed in TICKET_STATES and observed != ticket["status"]:
        for_state += label("historic_status").format(label(observed))
    price = event["price_text"]
    details = [
        f'<h3>{label("original")}</h3>',
        list_items(original, "original-works", "ja") if original else f'<p>{message}</p>',
    ]
    people = record["performers_original"]
    if people:
        details += [f'<h3>{label("cast")}</h3>', '<p lang="ja">' + escape("、".join(people)) + '</p>']
    if len(price) > 115:
        details += [f'<h3>{label("price")}</h3>', f'<p lang="ja">{escape(price)}</p>']
        price = EVENT_LABELS["see_price"][locale]
    if ticket["checked"]:
        checked = label("archived_check" if record["historical"] else "ticket_check")
        details.append(f'<p class="note">{checked} {escape(local_timestamp(ticket["checked"]))}</p>')
    if ticket["link_checked"] and ticket["link_checked"] != ticket["checked"]:
        details.append(f'<p class="note">{label("channel_check")} {escape(local_timestamp(ticket["link_checked"]))}</p>')
    if record["view"] != "eligible":
        details.append(f'<p class="note">{label("decision_reason")} <span>{escape(decision["reason"])}</span></p>')
    links = (
        link(public_url(event["official_url"]), EVENT_LABELS["official"][locale], external=True)
        + link(record["program_source"], EVENT_LABELS["work_source"][locale], external=True)
        + link(ticket["evidence"], EVENT_LABELS["ticket_source"][locale], external=True)
        + link(ticket["channel_evidence"], EVENT_LABELS["channel_source"][locale], external=True)
    )
    if links:
        details += [f'<div class="source-links">{links}</div>']
    details += [f'<p class="note">{label("event_id")} <code>{escape(event["event_id"])}</code></p>']
    search = " ".join([event["title"], event["event_id"], *record["translated"], *original, *record["english"],
                       *(name for version in LANGUAGES for name in place_names(record, version)),
                       *(local_performer(person, version) for version in LANGUAGES for person in people)])
    new = f'<span class="new-note">{label("new")}</span>' if event["change_status"] == "NEW" and not record["historical"] else ""
    if record["view"] != "eligible":
        new += f'<span class="decision-note">{label(record["view"])}</span>'
    separator = "; " if language == "en" else "、"
    cast = separator.join(local_performer(person, language) for person in people)
    return (
        f'<article class="event" id="{escape(event["event_id"])}" data-month="{start[:7]}" data-venue="{escape(event["venue_id"])}" '
        f'data-hall="{escape(event["hall"])}" data-ticket="{ticket["filter"]}" data-view="{record["view"]}" '
        f'data-priority="{escape(decision["priority"])}" data-new="{int(event["change_status"] == "NEW")}" data-search="{escape(search)}">'
        '<div class="event-date"><time datetime="' + escape(start) + '"><span class="day">' + str(day.day)
        + f'</span><span class="weekday">{dow}</span><strong class="clock">{clock}</strong></time></div>'
        + '<div class="event-content"><p class="venue">' + escape(place) + new + '</p>' + performance
        + (f'<p class="performers">{escape(cast)}</p>' if cast else "")
        + f'<p class="official-name" lang="ja">{name}</p>'
        + f'<details><summary>{label("details")}</summary><div class="event-detail">{"".join(details)}</div></details></div>'
        + '<div class="event-ticket">'
        + (f'<p class="price">{escape(price)}</p>' if price else "")
        + f'<p class="ticket-status">{for_state}</p>'
        + link(ticket["href"], EVENT_LABELS[ticket["button"]][locale],
               "ticket-button" if ticket["direct"] and record["view"] == "eligible" else "detail-button", True)
        + '</div></article>'
    )


def relative_link(path, output):
    return quote(Path(os.path.relpath(path, output)).as_posix(), safe="/.+-")


def make_reports(records, coverage, snapshot, output, historical, language):
    idx = LANGUAGES.index(language)
    page = PAGES[language]
    labels = {key: values[idx] for key, values in TEMPLATE_LABELS.items()}
    note = ("仅代表核查时的票务状态", "チケットは確認時点の情報です", "Ticket information reflects the time of the check")[idx]
    report = [f"# {labels['title']}", "", f"`{snapshot.name}` · {note}", "",
              f"[{labels['title']}]({page}) · [{labels['coverage']}](coverage.md)", ""]
    for record in records:
        if record["view"] == "excluded":
            continue
        event = record["event"]
        fragment = quote(event["event_id"], safe=":")
        venue = " / ".join(filter(None, place_names(record, language)))
        state = EVENT_LABELS[record["ticket"]["status"]][idx]
        if record["view"] == "review":
            state = EVENT_LABELS["review"][idx] + " · " + state
        works = (record["translated"], record["original"], record["english"])[idx] or record["original"]
        programme = " · ".join(works) or EVENT_LABELS[record["program_message"]][idx]
        if record["partial"]:
            programme += " · " + EVENT_LABELS["partial"][idx]
        report.extend([f"## {event['start_datetime'][:10]} {clock_time(event['start_datetime'])} · {venue}",
                       "", f"[{escape(event['title'])}]({page}#{fragment}) · {state}", "", escape(programme), ""])
    headings = ("来源 | 月份 | 状态 | 数量 | 证据 | 备注", "出典 | 月 | 状況 | 件数 | 記録 | 備考",
                "Source | Month | Status | Count | Evidence | Notes")[idx]
    audit = [f"# {labels['coverage']}", "", f"`{snapshot.name}`", "", f"| {headings} |", "|---|---|---|---:|---|---|"]
    for row in coverage:
        source = snapshot / row["evidence_path"]
        evidence = "—"
        if source.is_file() and source.resolve().is_relative_to(snapshot):
            evidence = f"[{source.name}]({relative_link(source, output)})"
        detail = escape(row["error"] or row["coverage_detail"]).replace("|", " / ").replace("\n", " ")
        audit.append(f'| {row["source_id"]} | {row["target_month"]} | {row["coverage_status"]} '
                     f'| {row["collected_count"] or "—"} | {evidence} | {detail} |')
    return "\n".join(report) + "\n", "\n".join(audit) + "\n"


def make_comparison(records, run):
    lines = [
        "# 三语曲目 / 曲目対訳 / Trilingual programme", "",
        f"`{run}` · [中文](zh.html) · [日本語](ja.html) · [English](en.html)", "",
        "Japanese entries retain the source wording. Translations are specific to each performance.", "",
    ]
    for record in records:
        event = record["event"]
        event_id = event["event_id"]
        fragment = quote(event_id, safe=":")
        start = event["start_datetime"]
        lines += [f'## {start[:10]} {clock_time(start)} · {event["title"]}', "",
                  f'`{event_id}` · [中文](zh.html#{fragment}) · [日本語](ja.html#{fragment}) · [English](en.html#{fragment})']
        if record["program_source"]:
            lines[-1] += f' · [Official source](<{record["program_source"]}>)'
        if record["partial"]:
            lines += ["", "官方仅公布部分曲目 · 一部発表 · Partially announced"]
        for index, (language, works) in enumerate((
            ("日本語 · 官方原文", record["original"]), ("中文", record["translated"]), ("English", record["english"]),
        )):
            lines += ["", f"### {language}", ""]
            if works:
                lines.extend(f"- {work}" for work in works)
            else:
                key = "translation_missing" if record["original"] else record["program_message"]
                lines.append(EVENT_LABELS[key][(1, 0, 2)[index]])
        lines.append("")
    return "\n".join(lines) + "\n"


def make_controls(months, records, language):
    labels = {}
    for record in records:
        event = record["event"]
        labels[event["venue_id"], event["hall"]] = " / ".join(filter(None, place_names(record, language)))
    month_buttons = "".join(
        f'<button type="button" data-month-select="{month}" aria-pressed="{"true" if position == 0 else "false"}">'
        f'<span>{month_name(int(month[5:]), language)}</span><small>{month[:4]}</small></button>'
        for position, month in enumerate(months)
    )
    venue_options = "".join(f'<option value="{escape(venue + "|" + hall)}">{escape(label)}</option>'
                            for (venue, hall), label in sorted(labels.items(), key=lambda entry: entry[1]))
    return month_buttons, venue_options


def render_page(template, styles, script, language, months, records, run, scope, compare_url, historical):
    locale = LANGUAGES.index(language)
    month_buttons, venue_options = make_controls(months, records, language)
    sections = []
    for priority in sorted({record["decision"]["priority"] for record in records}):
        group = "".join(render_event(record, language) for record in records if record["decision"]["priority"] == priority)
        sections.append(f'<section class="programme-group" data-group="{escape(priority)}">'
                        f'<h2 class="priority">{escape(priority)}</h2>{group}</section>')
    language_links = []
    for version, page in PAGES.items():
        selected = ' aria-current="page"' if version == language else ""
        language_links.append(f'<a href="{page}" data-language-page="{page}" lang="{version}"{selected}>'
                              f'{LANGUAGE_NAMES[version]}</a>')
    timestamp = datetime.strptime(run, "%Y%m%dT%H%M%S%z").isoformat()
    labels = {key: escape(versions[locale]) for key, versions in TEMPLATE_LABELS.items()}
    return template.substitute(
        **labels, language=language, language_links="".join(language_links),
        month_buttons=month_buttons, venue_options=venue_options, event_sections="".join(sections),
        ticket_options="".join(f'<option value="{key}">{escape(EVENT_LABELS[key][locale])}</option>' for key in TICKET_STATES),
        timestamp=escape(local_timestamp(timestamp)), scope=escape(EVENT_LABELS[scope][locale]),
        history_note=f'<p class="sample-note">{escape(EVENT_LABELS["history_note"][locale])}</p>' if historical else "",
        ticket_label=escape(EVENT_LABELS["historical_tickets" if historical else "tickets"][locale]),
        compare_link=link(compare_url, TEMPLATE_LABELS["compare"][locale]),
        styles=styles, script=script,
    )


def generate(data, snapshot, output, historical=False, old_ticket_snapshot=None, language=None):
    import sys
    sys.path.insert(0, str(ROOT))
    from collectors.settings import load
    settings = load()
    language = language or settings["preferences"]["display"]["language"]
    venue_names = {v["venue_id"]: v["name"] for v in settings["venues"]["venues"]}
    data, output = data.resolve(), output.resolve()
    decisions = read_rows(data, "eligible_events.csv")
    runs = read_rows(data, "search_runs.csv")
    run_ids = {row["run_id"] for row in decisions}
    if len(run_ids) > 1:
        raise ValueError("Multiple run IDs in decisions")
    run = next(iter(run_ids), None) or max((row["run_id"] for row in runs), default="")
    if not run:
        raise ValueError("Import a reviewed snapshot first")
    snapshot = (snapshot or data / "snapshots" / run).resolve()
    if snapshot.name != run or not snapshot.is_dir():
        raise ValueError(f"Snapshot must match run {run}")
    if old_ticket_snapshot and not historical:
        raise ValueError("Old ticket sources require historical mode")

    coverage = [row for row in runs if row["run_id"] == run]
    if snapshot.with_suffix(".manifest.json").is_file() and not same_capture(snapshot, snapshot, coverage):
        raise ValueError(f"Archived inputs changed for run {run}")
    months = sorted({row["target_month"] for row in coverage})
    if not months:
        raise ValueError("No coverage months for this run")
    events = index_rows(read_rows(data, "events.csv"), "event_id")
    reviews = index_rows(read_rows(snapshot, "events-review.csv", optional=True), "event_id")
    tickets = index_rows(read_rows(snapshot, "tickets.csv", optional=True), "event_id")
    programmes = index_rows(read_rows(snapshot, "program-audit.csv", optional=True), "event_id")
    compare_file = snapshot / "programs-i18n.json"
    trilingual = read_trilingual(compare_file)
    legacy = programme_translations(snapshot / "programs-zh.md") if not compare_file.is_file() else {}
    old_tickets = index_rows(read_rows(old_ticket_snapshot, "events-review.csv"), "event_id") if old_ticket_snapshot else {}
    records = []
    for decision in decisions:
        event_id = decision["event_id"]
        if event_id not in events:
            raise ValueError(f"Missing event: {event_id}")
        event = events[event_id]
        if event["start_datetime"][:7] not in months:
            raise ValueError(f"Month missing from coverage: {event_id}")
        review = reviews.get(event_id, {})
        audit = programmes.get(event_id, {})
        original = json.loads(event["program_json"] or "[]")
        item = trilingual.get(event_id)
        matched = item if item is not None and item["ja"] == original else {}
        people = json.loads(event["performers_json"] or "[]")
        ticket = ticket_details(event, tickets.get(event_id), old_tickets.get(event_id), historical)
        view = {"ELIGIBLE": "eligible", "REVIEW": "review", "EXCLUDED": "excluded"}[decision["eligibility"]]
        if decision["presentation_group"] == "EXCLUDED" or (
            historical and view == "eligible" and ticket["filter"] == "SOLD_OUT"
        ):
            view = "excluded"
        records.append(dict(
            event=event, decision=decision, view=view, historical=historical, ticket=ticket,
            venue=review.get("venue") or venue_names.get(event["venue_id"], event["venue_id"]),
            hall=HALLS.get(event["hall"], event["hall"]),
            original=original, translated=matched.get("zh-CN", legacy.get(event_id, [])), english=matched.get("en", []),
            performers_original=people,
            program_source=public_url(matched.get("source") or audit.get("program_source") or review.get("program_source", "")),
            program_message=PROGRAMME_MESSAGES.get(matched.get("status")) or programme_message(event, audit),
            partial=(matched["status"] == "PARTIAL" if matched else audit.get("publication_detail") == "PARTIAL"),
        ))
    records.sort(key=lambda record: (
        record["decision"]["priority"], int(record["decision"]["venue_display_order"] or 0),
        record["event"]["start_datetime"], record["event"]["event_id"]
    ))

    scope = ("archive_suntory" if historical and {r["venue_id"] for r in coverage} == {"suntory"}
             else "archive" if historical else "current")
    template = Template((TEMPLATES / "index.html").read_text(encoding="utf-8"))
    styles = (TEMPLATES / "style.css").read_text(encoding="utf-8")
    script = (TEMPLATES / "filters.js").read_text(encoding="utf-8")
    compare_url = "programmes.md"
    pages = {path: render_page(template, styles, script, language, months, records, run, scope, compare_url, historical)
             for language, path in PAGES.items()}
    pages["index.html"] = pages[PAGES[language]]
    report, audit = make_reports(records, coverage, snapshot, output, historical, language)
    output.mkdir(parents=True, exist_ok=True)
    reports = {"report.md": report, "coverage.md": audit, compare_url: make_comparison(records, run)}
    for name, content in (pages | reports).items():
        (output / name).write_text(content, encoding="utf-8")
    return {
        "run_id": run, "months": months, "events": dict(Counter(record["view"] for record in records)),
        "translated": sum(bool(record["translated"]) for record in records),
        "english": sum(bool(record["english"]) for record in records),
        "ticket_links": sum(record["ticket"]["direct"] for record in records),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--language", choices=LANGUAGES)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dashboard")
    parser.add_argument("--historical", action="store_true")
    parser.add_argument("--channel-snapshot", type=Path, help="Optional earlier source for historical per-show purchase links")
    args = parser.parse_args()
    try:
        result = generate(args.data_dir, args.snapshot, args.output_dir, args.historical, args.channel_snapshot, args.language)
    except (OSError, ValueError, KeyError, csv.Error) as error:
        parser.exit(1, f"Dashboard error: {error}\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
