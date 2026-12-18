# Tokyo Concert Agent

**[English](#quick-start)** · Find Tokyo classical concerts with Codex and build a local programme.<br>
**[简体中文](docs/README.zh-CN.md)** · 用 Codex 查找东京古典音乐会，生成本地三语节目单。<br>
**[日本語](docs/README.ja.md)** · Codex で東京のクラシック公演を探し、手元で読める公演リストを作成します。

Pick the halls you visit and the earliest time you can get there after work. The agent checks official calendars, matches performances to public ticket information and builds a searchable HTML dashboard. You can switch between languages without losing the original Japanese programme.

**1.0 release candidate.** The default collection lists 11 Tokyo venues and eight orchestras. Some sources need manual review. Live coverage across all venues has not been verified.

## Quick start

1. Download or clone this repository. Open the **repository folder** in Codex, including the hidden `.agents` directory.
2. Send the message below. Codex can guide you through local setup and check dependencies.
3. Review your choices. Try the fictional offline demo before making live requests.

> Use $concert-setup in English. Show me the default venues and help me choose my favourites. Start with the offline demo.

When ready, try a search.

> Use $monthly-concert-search for next month. Show me concerts that start after work or take place on weekends. Include the programme, public ticket evidence and any gaps.

The project uses Codex for orchestration, programme translation, exception handling and ticket interpretation. The Python tools handle local reading, parsing, screening, history and rendering. Live reads use Scrapling with headless Chrome. No venue login is required. Codex usage and network access may incur costs.

## Personal settings

Run setup again to change your preferences. Your profile lives in `config/user/profile.yaml` and is ignored by Git. Updates to the shared [defaults](config/defaults) leave it in place.

| Setting | Default | Choices |
| --- | --- | --- |
| Language | English | English, 简体中文, 日本語 |
| Venues | [All configured halls](config/defaults/venues.yaml) | Select by venue ID |
| Priority | Per venue | P0 first, then P1 and P2. All selected venues are checked. |
| Weekday start | 18:00 JST inclusive | Any 24-hour time. Weekends and Japanese statutory holidays are all day. |
| Manual search | Current month plus two | 1–12 months or a specific month in your prompt |
| Scheduling | Off | [Optional monthly prompt](automation/MONTHLY_PROMPT.md) |

For example, this profile selects two venues and puts Sumida Triphony Hall first.

```yaml
language: en
venues: [triphony, suntory]
priorities: {triphony: P0, suntory: P1}
weekday_start: "19:00"
months: 2
```

## Manual installation and offline preview

The reference environment is Windows with Python 3.14 and uv. Install desktop Chrome for live reads. Run these commands from the repository root in PowerShell.

```powershell
uv venv --python 3.14 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.\.venv\Scripts\python.exe -m collectors.settings --init en
.\.venv\Scripts\python.exe scripts/demo.py
```

Use `zh-CN` or `ja` in place of `en` for another language. Skip --init if you already have a profile. On macOS or Linux the virtual environment interpreter is `.venv/bin/python`. Other platforms have not been verified.

Open **runs/demo/dashboard/index.html**. The fictional concert and ticket status are only examples. To repeat the demo, add `--out runs/demo-2` with an unused folder. The demo does not contact venues or modify your real concert archive.

## Reading a report

Open **dashboard/index.html** after a live run. Check the coverage report for missing calendars and unverified dates. A ticket check records what a seller showed at that time. A single channel running out does not establish a complete sellout. Confirm availability on the linked official page before travelling. The agent never purchases tickets.

Keep `config/user/`, `runs/`, `data/` and `dashboard/` private. These folders may reveal preferences, browsing records and third-party content. Review any files before sharing.

## Development

Run `python -m unittest discover -s tests -v` in the project environment. Tests use synthetic data and mocked reads. See the [snapshot contract](docs/SNAPSHOTS.md), [search workflow](.agents/skills/monthly-concert-search/SKILL.md) and [changelog](CHANGELOG.md).

[MIT License](LICENSE) for the project code. Concert listings, programmes and ticket information belong to their respective sources.
