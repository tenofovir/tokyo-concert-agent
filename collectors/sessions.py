"""Extract evidence and screen sessions. Ticket interpretation belongs to the Skill."""
import re
from datetime import date

from .calendars import text, times

NOTICE = re.compile(r"休館日|関係者のみ|^リハーサル$|^非公開$|^休館$")
OTHER = re.compile(r"劇場ツアー|セミナー|受講生募集|書道|作品展|写真展|墨展|ミュージカル|音楽劇|ミュージ軽|演劇|ジャズ|ロックフェス")
CLASSICAL = re.compile(
    r"クラシック|交響|管弦楽|オーケストラ|室内楽|フィルハーモ|弦楽|吹奏楽|合唱団|音楽コンクール|"
    r"協奏曲|三重奏曲|四重奏|ソナタ|変奏曲|オペラ(?!シティ)|パイプオルガン|クァルテット|ベートーヴェン|モーツァルト|"
    r"(?:ピアノ|ヴァイオリン|バイオリン|チェロ|ソプラノ|フルート|ギター|名曲)\s*(?:・\s*)?(?:リサイタル|独奏|演奏会)"
)


def fields(root, key):
    """Keep only labelled sections. Unlabelled prose remains in the saved HTML."""
    selectors = {
        "suntory": "dl.perform_info dt",
        "geigeki": "main dt",
        "kioi": "th.p-concert-detail-host__info-table-head",
        "operacity": ".p-details__dt, .p-ticket__dt",
        "hamarikyu": ".info_box h3, .main_info h3",
    }
    data = {}
    for label in root.cssselect(selectors.get(key, "main dt, main th")):
        value = label.getnext()
        if value is not None and value.tag in ("dd", "td", "div", "p", "ul"):
            name = text(label).replace(" ", "")
            body = text(value)
            if key == "operacity" and name == "出演":
                body = body.split("略語表")[0].strip()
            data.setdefault(name, body)
    program = data.get("曲目") or data.get("プログラム", "")
    content = data.get("内容", "")
    if not program and "演奏曲目" in content:
        program = content.split("演奏曲目", 1)[1].strip()
    if key == "hamarikyu" and not program and re.search(r"曲|ソナタ|Op\.", content):
        program = text(root, "#eventContent dt")
    evidence = {
        "programme_ja": program,
        "performers": data.get("出演", "") or data.get("出演者", ""),
        "price": next((v for k, v in data.items() if k.startswith(
            ("料金", "チケット料金", "チケット価格", "チケット（税込）"))), ""),
        "ticket_text": text(root, ".ticket_container, .p-concert-detail-host__ticket-container"),
        "general_ticket": text(root, ".ticket_container li.general_ticket"),
    }
    return data, evidence


def geigeki_times(root, day):
    cells = root.cssselect(f'main td[data-date="{day}"]')
    if cells:
        return times(" ".join(text(cell) for cell in cells))
    d = date.fromisoformat(day)
    body = text(root, "main").replace("：", ":")
    md = rf"(?<!\d)0?{d.month}月0?{d.day}日"
    explicit = re.findall(rf"{d.year}年{md}[^\d]{{0,15}}(\d{{1,2}}:\d\d)\s*開演", body)
    if explicit:
        return times(" ".join(explicit))
    common = re.search(r"各(?:回)?\s*(\d{1,2})(?::(\d\d)|時)\s*開演", body)
    if common and re.search(md, body) and f"{d.year}年" in body:
        return times(f"{common[1]}:{common[2] or '00'}")
    return []


def enrich(row, root):
    key, day = row["venue_id"], row["date"]
    labels, info = fields(root, key)
    if key == "suntory":
        d = date.fromisoformat(day)
        when = labels.get("日時", "")
        if (not re.search(rf"{d.year}年0?{d.month}月0?{d.day}日", when)
                or row["hall"] != labels.get("会場")
                or not row["starts"] or times(when)[:1] != row["starts"]):
            return {}, [], "identity_unverified"
        if not info["general_ticket"]:
            return info, [], "general_section_missing"
    if key == "geigeki" and (row["hall"] == "concert" or row["hall"].startswith(("theater", "playhouse"))):
        actual = geigeki_times(root, day)
        if actual:
            info["heading"] = text(root, "main").split("日程")[0][:250]
            return info, actual, ""
        return {}, [], "schedule_unverified"
    return info, [], ""


def screen(row, start, prefs, today, holidays, info, issue):
    title = row["title"]
    if not row["date"] or not title or not row["hall"]:
        return "REVIEW", "missing_calendar_fields"
    day = date.fromisoformat(row["date"])
    if row["venue_id"] == "triphony":
        if row["hall"] == "外":
            return "EXCLUDED", "external_hall"
        if title in ("保守点検", "大ホール公演同時利用", "小ホール公演同時利用"):
            return "EXCLUDED", "notice"
        if title == "公演予定":
            return "REVIEW", "unpublished_details"
    if NOTICE.search(title):
        return "EXCLUDED", "notice"
    if day < today and prefs["window"]["exclude_ended_from_recommendation"]:
        return "EXCLUDED", "past_date"
    if row["hall"] == "other" and "都民音楽フェスティバル" in title:
        return "EXCLUDED", "series_index"
    if OTHER.search(title + " " + info.get("heading", "")) or (row["hall"].startswith("gallery") and "展" in title):
        return "EXCLUDED", "non_classical"
    if (issue and issue != "general_section_missing") or row["hall"] == "外":
        return "REVIEW", issue or "external_hall"
    if day.weekday() >= 5:
        reason = "weekend"
    elif day in holidays:
        reason = "holiday"
    elif start and start >= prefs["time_filter"]["weekday_start_inclusive"]:
        reason = "evening"
    elif start and any(h.year == day.year for h in holidays):
        return "EXCLUDED", "weekday_daytime"
    else:
        reason = "check_holiday_or_start"
    signals = " ".join([title, info.get("heading", ""), info.get("programme_ja", "")])
    if not CLASSICAL.search(signals):
        if not info and row["official_url"]:
            return "REVIEW", "check_genre_in_detail"
        if prefs["genre"]["ambiguous"] == "exclude_from_recommendation":
            return "EXCLUDED", "genre_unconfirmed"
    if not start or day == today or reason == "check_holiday_or_start":
        return "REVIEW", "check_holiday_or_start"
    return "CANDIDATE", reason
