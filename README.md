# Tokyo Concert Agent

[English](#quick-start) · Find classical concerts in Tokyo that fit your schedule.<br>
[简体中文](docs/README.zh-CN.md) · 查查东京有哪些你能赶上的古典音乐会。<br>
[日本語](docs/README.ja.md) · 東京で、予定に合うクラシックの公演を探せます。

An open-source AI agent for discovering classical concerts in Tokyo, designed for OpenAI Codex, Claude Code and Google Antigravity.

Tokyo Concert Agent uses a dedicated agent harness to search official concert calendars, cross-check performance details and ticket availability, and build a personalised, searchable dashboard.

## Features

- **Multi-source search** — Checks official calendars for 11 venues and 8 orchestras by default.
- **Cross-verification** — Checks programmes, performers, ticket prices and availability against official sources.
- **Personalised discovery** — Choose venues, set their display priority and specify your earliest weekday start time and search period.
- **Source transparency** — Keeps source links and verification timestamps, and flags details that could not be confirmed.
- **Token-efficient design** — Uses local Python tools and incremental updates to reduce unnecessary LLM processing.
- **Interactive dashboard** — Search and filter concerts by composer, work or performer on desktop and mobile.
- **Multilingual support** — English, Simplified Chinese and Japanese.
- **Monthly automation** — Schedule recurring searches with a compatible agent scheduler.

## Dashboard preview

[![Desktop programme with three concerts, prices and ticket status](docs/images/desktop.png)](docs/images/desktop.png)

<details>
<summary>See the phone layout</summary>

<img src="docs/images/mobile.png" width="360" alt="Mobile filters and a concert listing with a booking link">

</details>

The demo uses fictional concerts and ticket information. Try searching for Chopin, then switch to Japanese to see the original programme. The search stays in place.

## How a search works

```mermaid
flowchart TD
    A[Read your profile and target month] --> B[Official venue calendars]
    A --> C[Orchestra calendars]
    B --> D[Read public pages with Scrapling]
    C --> D
    D --> E[Save raw listings before filtering]
    D -->|Missing pages| F[Agent checks other official sources]
    F -->|Recovered| E
    F -->|Still missing| G[Record coverage gaps]
    E --> H[Split performances and match duplicates]
    H --> I[Apply time and genre preferences]
    I --> J[Read programmes and official ticket details]
    J --> K{Sales status clear?}
    K -->|Yes| L[Record evidence and time checked]
    K -->|No| M[Match authorized ticket listings]
    M -->|Confirmed| L
    M -->|Unclear| N[Keep status unknown]
    L --> O[Review results and coverage]
    N --> O
    G --> O
    O --> P[Save local CSV history]
    P --> Q[Build the trilingual dashboard]
```

The default list covers 11 venues and eight orchestras. Some calendars need a manual check. If the agent can't verify a listing or ticket status, the report shows the gap. One seller running out of tickets doesn't mean the whole concert has sold out.

## Quick start

Download or clone the repository and open the folder in your agent. Keep the hidden `.agents` and `.claude` folders. To start, send this message.

> Set up Tokyo Concert Agent in English. Show me the venues so I can pick my favourites. Run the offline demo first.

```mermaid
flowchart TD
    A[Open the project in your agent] --> B[Choose a language]
    B --> C[Check Python and dependencies]
    C --> D[Select venues, priorities and start times]
    D --> E[Confirm and save your local profile]
    E --> F[Preview the offline demo]
```

When you're ready to check live listings, try a specific request.

> Find concerts next month that start at or after 7 pm on weekdays, or any time on weekends. Show me the programme and where you checked ticket availability.

Open `dashboard/index.html` after a search. Check the time of the last ticket update and follow the official link before making plans. The agent never buys tickets.

## Agent compatibility

| Agent | How to start | What's been checked |
| --- | --- | --- |
| OpenAI Codex | Ask in plain English or use `$concert-setup` | Development environment. Offline tests passed. |
| Claude Code | Use `/concert-setup` | Project commands included. Not tested in Claude Code yet. |
| Google Antigravity | Ask for setup in your language | Uses the shared skills folder. Not tested in Antigravity yet. |
| Other coding agents | Ask the agent to read `AGENTS.md` | Requires local file access and a terminal. |

See [agent instructions and fallback options](docs/agent-compatibility.md) if your client doesn't find the skills. Live searches use Scrapling with headless Chrome. Your agent reviews exceptions, translates programmes and checks ticket evidence. Your provider may charge for usage.

## Personal settings

Ask your agent to change your settings whenever you like. It saves them in `config/user/profile.yaml`, which Git ignores. Updating the [defaults](config/defaults) leaves this file alone.

| Setting | Default | What you can change |
| --- | --- | --- |
| Language | English | English, Simplified Chinese or Japanese |
| Venues | [All configured halls](config/defaults/venues.yaml) | Choose the venues you want to check |
| Priority | Set per venue | P0 appears first, followed by P1 and P2. Every selected venue gets checked. |
| Earliest start | 18:00 JST on weekdays | Choose a time. Weekends and Japanese statutory holidays include the whole day. |
| Manual search | This month and the next two | Choose 1–12 months or name a month in your request |
| Monthly schedule | Off | [Set up a recurring search](automation/MONTHLY_PROMPT.md) |

For example, this profile checks two venues, lists Sumida Triphony Hall first and skips weekday performances before 7 pm.

```yaml
language: en
venues: [triphony, suntory]
priorities: {triphony: P0, suntory: P1}
weekday_start: "19:00"
months: 2
```

## Manual installation

We tested these commands on Windows with Python 3.14 and uv. Open PowerShell in the project folder. If you already have a profile, skip the line with `--init`. Install desktop Chrome before your first live search.

```powershell
uv venv --python 3.14 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.\.venv\Scripts\python.exe -m collectors.settings --init en
.\.venv\Scripts\python.exe scripts/demo.py
```

Use `--init zh-CN` or `--init ja` to start in Chinese or Japanese. On macOS and Linux, the interpreter path is `.venv/bin/python`. We haven't tested those platforms.

## Offline preview

Open `runs/demo/dashboard/index.html` locally to try the filters. To run the demo again, add `--out runs/demo-2` to the last command and use a fresh folder each time. The demo leaves your real archive alone and makes no requests to venues.

Keep `config/user/`, `runs/`, `data/` and `dashboard/` private. They may contain preferences, browsing records or copies of third-party pages.

## Development

Run `python -m unittest discover -s tests -v` in the project environment. The tests use synthetic data and mocked reads. This is a 1.0 release candidate. Live coverage across all venues hasn't been verified.

[Snapshot format](docs/SNAPSHOTS.md) · [Search workflow](.agents/skills/monthly-concert-search/SKILL.md) · [Changelog](CHANGELOG.md)

The [MIT License](LICENSE) applies to the code. Concert listings, programmes and ticket information belong to their respective sources.
