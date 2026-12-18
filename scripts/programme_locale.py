"""Labels for the three static concert pages."""

PAGES = {"zh-CN": "zh.html", "ja": "ja.html", "en": "en.html"}
LANGUAGE_NAMES = {"zh-CN": "中文", "ja": "日本語", "en": "English"}
LANGUAGES = tuple(PAGES)

TEMPLATE_LABELS = {
    "title": ("东京古典音乐会", "東京のクラシック公演", "Tokyo Classical Concerts"),
    "skip": ("跳到公演", "公演一覧へ", "Skip to concerts"),
    "snapshot": ("快照", "記録日時", "Snapshot"),
    "report": ("月报", "月報", "Monthly report"),
    "coverage": ("覆盖审计", "調査範囲", "Coverage audit"),
    "compare": ("三语曲目", "対訳曲目", "Trilingual programme"),
    "language_picker": ("页面语言", "表示言語", "Page language"),
    "months_label": ("按月份查看", "月別に表示", "Browse by month"),
    "filter_label": ("查找公演", "公演を探す", "Find concerts"),
    "search_label": ("搜索", "検索", "Search"),
    "search_placeholder": ("曲目、作曲家、演奏者", "曲目、作曲家、出演者", "Works, composers, performers"),
    "venue_label": ("场馆与厅", "会場・ホール", "Venue and hall"),
    "any_venue": ("全部场馆与厅", "すべての会場・ホール", "All venues and halls"),
    "any_ticket": ("全部票务", "すべての販売状況", "All ticket statuses"),
    "priority_label": ("优先级", "優先度", "Priority"),
    "all": ("全部", "すべて", "All"),
    "new_only": ("仅新增", "新規のみ", "New only"),
    "programme_label": ("公演列表", "公演一覧", "Concerts"),
    "view_label": ("公演状态", "公演の表示範囲", "Concert selection"),
    "eligible": ("符合条件", "条件に合う公演", "Matches"),
    "review": ("待确认", "確認待ち", "Needs review"),
    "empty": ("当前条件没有公演。", "条件に合う公演がありません。", "No concerts match these filters."),
    "reset": ("清除筛选", "絞り込みを解除", "Clear filters"),
    "noscript": ("页面已列出公演。启用浏览器的 JavaScript 后可以换月及筛选。",
                 "公演を一覧表示しています。月の切り替えや絞り込みには JavaScript を有効にしてください。",
                 "All concerts are listed below. Enable JavaScript to switch months or filter the list."),
}

EVENT_LABELS = {
    "AVAILABLE": ("在售", "販売中", "On sale"),
    "UNKNOWN": ("余票未核实", "空席未確認", "Availability unverified"),
    "NOT_ON_SALE": ("未开售", "発売前", "Not yet on sale"),
    "SOLD_OUT": ("售罄", "完売", "Sold out"),
    "FREE_NO_RESERVATION": ("免费免预约", "無料・予約不要", "Free, no booking required"),
    "tickets": ("票务", "チケット", "Tickets"),
    "historical_tickets": ("历史票务", "過去の販売状況", "Archived ticket status"),
    "historic_status": ("（历史：{}）", "（記録時：{}）", " (archived: {})"),
    "history_note": ("票务为历史记录。首次导入的场次计为新增。",
                     "販売状況は記録時のものです。初回取り込みの公演は新規として表示します。",
                     "Ticket statuses are historical. First-imported concerts are marked as new."),
    "archive_suntory": ("三得利音乐厅双厅历史快照", "サントリーホール両ホールの過去の記録",
                        "Archived Suntory Hall listings for both halls"),
    "archive": ("历史快照", "過去の記録", "Archived listings"),
    "current": ("本期核查", "今回の調査結果", "Current review"),
    "clock_unknown": ("时间待核", "開演時刻未確認", "Start time unverified"),
    "listed_at_concert": ("官方说明于现场公布曲目", "曲目は当日会場で発表されます", "The organiser will announce the programme at the concert"),
    "not_published": ("官方尚未公布曲目", "曲目は未発表です", "The organiser has not announced the programme"),
    "unverified": ("曲目尚未核实", "曲目は未確認です", "Programme not yet verified"),
    "translation_missing": ("中文未收录，展示官方曲目", "公式曲目を表示", "English translation unavailable; official programme shown"),
    "partial": ("官方仅公布部分曲目", "曲目は一部のみ発表されています", "The organiser has announced part of the programme"),
    "original": ("官方曲目原文", "公式曲目", "Official programme in Japanese"),
    "cast": ("出演者原文", "出演者", "Performer names as published"),
    "price": ("票价", "料金", "Prices"),
    "see_price": ("票价见公演详情", "料金は公演詳細を参照", "Prices in concert details"),
    "ticket_check": ("票务核查", "販売状況の確認", "Ticket check"),
    "archived_check": ("历史票务核查", "過去の販売状況の確認", "Archived ticket check"),
    "channel_check": ("购票渠道证据", "購入先の確認", "Booking channel verified"),
    "decision_reason": ("判定记录", "判定記録", "Review note"),
    "official": ("官方公演", "公式公演ページ", "Official concert page"),
    "work_source": ("曲目来源", "曲目の出典", "Programme source"),
    "ticket_source": ("票务核查来源", "販売状況の出典", "Ticket status source"),
    "channel_source": ("购票渠道来源", "購入先の出典", "Booking channel source"),
    "event_id": ("公演 ID", "公演 ID", "Concert ID"),
    "new": ("新增", "新規", "New"),
    "review": ("待确认", "確認待ち", "Needs review"),
    "excluded": ("已排除", "対象外", "Excluded"),
    "details": ("公演详情", "公演詳細", "Concert details"),
    "查看官方详情": ("查看官方详情", "公式公演ページ", "View official details"),
    "三得利票务": ("三得利票务", "サントリーホール チケット", "Suntory Hall tickets"),
    "东京都交响乐团购票": ("东京都交响乐团购票", "都響 チケット", "Tokyo Metropolitan Symphony tickets"),
    "日本爱乐购票": ("日本爱乐购票", "日本フィル チケット", "Japan Philharmonic tickets"),
    "NHK 交响乐团购票": ("NHK 交响乐团购票", "N響 チケット", "NHK Symphony tickets"),
    "Ticket Pia 购票": ("Ticket Pia 购票", "チケットぴあ", "Ticket Pia"),
    "e+ 购票": ("e+ 购票", "イープラス", "e+ tickets"),
    "teket 购票": ("teket 购票", "teket", "teket tickets"),
    "Lawson Ticket 购票": ("Lawson Ticket 购票", "ローソンチケット", "Lawson Ticket"),
    "授权购票渠道": ("授权购票渠道", "正規販売サイト", "Authorised booking site"),
}

WEEKDAYS = (
    ("周一", "周二", "周三", "周四", "周五", "周六", "周日"),
    ("月", "火", "水", "木", "金", "土", "日"),
    ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
)
MONTHS_EN = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
VENUE_NAMES = {
    "suntory": ("三得利音乐厅", "サントリーホール", "Suntory Hall"),
    "triphony": ("墨田交响音乐厅", "すみだトリフォニーホール", "Sumida Triphony Hall"),
}
HALL_NAMES = {"大ホール": ("大厅", "大ホール", "Main Hall"),
              "小ホール": ("小厅", "小ホール", "Small Hall"),
              "ブルーローズ（小ホール）": ("蓝玫瑰厅", "ブルーローズ（小ホール）", "Blue Rose")}


def month_name(number, language):
    return MONTHS_EN[number - 1] if language == "en" else f"{number}月"
