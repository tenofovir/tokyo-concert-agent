# 东京古典音乐会助手

[English](../README.md) · 简体中文 · [日本語](README.ja.md)

Tokyo Concert Agent 是一个专门用于搜索东京古典音乐会的开源 AI Agent，面向 OpenAI Codex、Claude Code 和 Google Antigravity 设计。

它通过专门设计的 Agent Harness 系统地检索官方演出日历，交叉核对演出及票务信息，并根据个人偏好生成可搜索的交互式节目单。

## 主要功能

- **多来源搜索** — 默认检索 11 个场馆和 8 个乐团的官方演出日历。
- **信息交叉核对** — 根据官方来源核对曲目、演奏者、票价及售票状态。
- **个性化搜索** — 自选音乐厅，设置展示优先级、工作日最早开演时间及搜索范围。
- **信息可追溯** — 保留来源链接和核实时间，标注未能确认的信息。
- **Token 使用优化** — 通过本地 Python 工具和增量更新，减少不必要的大模型处理。
- **交互式节目单** — 支持电脑和手机浏览，可按作曲家、曲目或演奏者搜索和筛选。
- **多语言支持** — 支持英语、简体中文和日语。
- **每月自动更新** — 可通过兼容的定时任务系统配置每月自动搜索。

## 节目单预览

[![电脑端节目单，展示三场音乐会的曲目、票价和售票状态](images/desktop.png)](images/desktop.png)

<details>
<summary>查看手机版</summary>

<img src="images/mobile.png" width="360" alt="手机上的筛选栏和公演信息">

</details>

图中的演出和售票信息均为虚构。打开离线示例后，可以试着搜一下 Chopin，再切换到日语看曲目原文。切换语言后，搜索条件会保留。

## 一次搜索是怎么完成的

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

默认名单包括 11 个场馆和 8 个乐团。部分日历需要逐项核对。哪几天没查到、哪些场次还不能确认有票，报告里会单独注明。某个渠道显示「予定枚数終了」，只说明这个渠道的配额用完了。

## 快速开始

下载或克隆仓库，用 AI 编程助手打开项目根目录。请保留隐藏目录 `.agents` 和 `.claude`。第一次使用时，可以直接发这句话。

> 请用简体中文设置东京古典音乐会助手。先列出场馆让我选，再生成离线示例。

```mermaid
flowchart TD
    A[Open the project in your agent] --> B[Choose a language]
    B --> C[Check Python and dependencies]
    C --> D[Select venues, priorities and start times]
    D --> E[Confirm and save your local profile]
    E --> F[Preview the offline demo]
```

准备好查真实公演后，可以这样问。

> 帮我查下个月的音乐会。工作日晚上七点起，周末全天都行。请列出曲目，附上核实售票情况的链接。

打开 `dashboard/index.html` 查看结果。余票随时可能变化，出发前记得核对查询时间，点进官网再看一眼。程序不会自动购票。

## 兼容性

| AI 编程助手 | 启动方式 | 验证情况 |
| --- | --- | --- |
| OpenAI Codex | 直接对话或输入 `$concert-setup` | 开发环境，已通过离线测试 |
| Claude Code | 输入 `/concert-setup` | 已提供项目命令，尚未在 Claude Code 中实测 |
| Google Antigravity | 直接说想用哪种语言初始化 | 沿用公共 Skill 目录，尚未在 Antigravity 中实测 |
| 其他编程助手 | 请它先读 `AGENTS.md` | 需要能读写本地文件并运行终端命令 |

如果助手找不到 Skill，请看[接入与故障处理说明](agent-compatibility.md)。查询官网时，Scrapling 会在后台运行 Chrome。助手负责翻译曲目、核实票务和处理异常。使用 AI 服务可能产生费用。

## 个人设置

随时可以通过对话修改偏好。Git 会忽略你的 `config/user/profile.yaml`，更新[默认配置](../config/defaults)时会保留这份文件。

| 设置项 | 默认值 | 可选范围 |
| --- | --- | --- |
| 语言 | 英语 | 英语、简体中文、日语 |
| 场馆 | [配置中的全部场馆](../config/defaults/venues.yaml) | 自选场馆 |
| 优先级 | 按场馆设定 | 按 P0、P1、P2 排序，所有选中的场馆都会查 |
| 最早开演时间 | 工作日日本时间 18:00 起 | 可改时间，周末和日本法定节假日全天 |
| 手动查询 | 本月和之后两个月 | 1 至 12 个月，也可在对话中指定月份 |
| 定时查询 | 关闭 | [可选的每月任务](../automation/MONTHLY_PROMPT.md) |

例如，只查錦糸町和三得利，优先展示錦糸町，工作日只看晚上七点及以后开演的场次。

```yaml
language: zh-CN
venues: [triphony, suntory]
priorities: {triphony: P0, suntory: P1}
weekday_start: "19:00"
months: 2
```

## 手动安装

以下命令在 Windows、Python 3.14 和 uv 环境下验证过。在项目根目录打开 PowerShell。如果已有个人配置，跳过含 `--init` 的那一行。首次实查前请安装桌面版 Chrome。

```powershell
uv venv --python 3.14 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.\.venv\Scripts\python.exe -m collectors.settings --init zh-CN
.\.venv\Scripts\python.exe scripts/demo.py
```

英文和日文分别使用 `--init en` 和 `--init ja`。macOS 和 Linux 的解释器路径为 `.venv/bin/python`，这两个平台还没实测。

## 离线示例

打开 `runs/demo/dashboard/index.html` 试用筛选功能。再次生成时，在最后一条命令末尾加上 `--out runs/demo-2`，每次换一个新目录。示例不会访问场馆官网，也不会改动正式演出记录。

请将 `config/user/`、`runs/`、`data/` 和 `dashboard/` 留在本地。这些目录可能包含个人偏好、浏览记录或第三方网页副本。

## 开发

在项目环境中运行 `python -m unittest discover -s tests -v`。测试使用合成数据和模拟请求。当前为 V1.0 候选版，尚未完成全部场馆的实网验证。

[快照格式](SNAPSHOTS.md) · [搜索流程](../.agents/skills/monthly-concert-search/SKILL.md) · [更新记录](../CHANGELOG.md)

项目代码采用 [MIT 许可证](../LICENSE)。公演、曲目及票务资料的权利归各来源方所有。
