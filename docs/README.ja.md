# 東京クラシック公演ガイド

[English](../README.md) · [简体中文](README.zh-CN.md) · 日本語

来月、仕事帰りに間に合うコンサートはあるでしょうか。よく行くホールと、何時なら着けるかを AI コーディングエージェントに伝えてください。公式の公演カレンダーを調べて、手元のパソコンに公演リストを作ります。作曲家や曲名、出演者で検索できます。

## 公演リストのプレビュー

[![パソコン版の公演リスト。3公演の曲目、料金、チケットの販売状況を表示](images/desktop.png)](images/desktop.png)

<details>
<summary>スマートフォンでの表示を見る</summary>

<img src="images/mobile.png" width="360" alt="スマートフォン版の絞り込み欄と公演情報">

</details>

デモの公演とチケット情報は架空のものです。オフラインデモで Chopin と検索してから、日本語に切り替えて曲目の原文を確認してみてください。検索条件はそのまま残ります。

## 公演を探す仕組み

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

初期設定の調査対象は 11 会場と 8 楽団です。一部のカレンダーは個別の確認が必要です。調べられなかった日程や販売状況がわからない公演は、レポートに明記します。あるプレイガイドで「予定枚数終了」と表示されても、ほかの窓口で購入できる場合があります。

## はじめに

リポジトリをダウンロードまたはクローンし、AI コーディングエージェントでプロジェクトのルートフォルダーを開きます。隠しフォルダーの `.agents` と `.claude` も残してください。最初に、次のように依頼します。

> 東京クラシック公演ガイドの初期設定を日本語でお願いします。会場の一覧から行きたいホールを選んだあと、オフラインデモを作ってください。

```mermaid
flowchart TD
    A[Open the project in your agent] --> B[Choose a language]
    B --> C[Check Python and dependencies]
    C --> D[Select venues, priorities and start times]
    D --> E[Confirm and save your local profile]
    E --> F[Preview the offline demo]
```

実際の公演を調べるときは、次のように依頼できます。

> 来月のコンサートを探してください。平日は19時開演以降、土日は何時でも構いません。曲目と、チケットの販売状況を確認したページへのリンクもお願いします。

検索結果は `dashboard/index.html` で確認できます。残席状況は変わるため、お出かけ前に確認日時と公式サイトの最新情報をご覧ください。自動購入は行いません。

## 対応状況

| エージェント | 始め方 | 確認状況 |
| --- | --- | --- |
| OpenAI Codex | 会話で依頼するか `$concert-setup` を入力 | 開発環境でオフラインテスト済み |
| Claude Code | `/concert-setup` を入力 | プロジェクト用コマンドを用意。Claude Code での動作は未確認 |
| Google Antigravity | 希望の言語で初期設定を依頼 | 共通のスキルフォルダーを使用。Antigravity での動作は未確認 |
| その他のコーディングエージェント | `AGENTS.md` を読むように依頼 | ローカルファイルの読み書きとターミナルの操作が必要 |

スキルが見つからない場合は[設定とトラブル対処の手順](agent-compatibility.md)をご覧ください。実際の検索では Scrapling が Chrome をバックグラウンドで起動します。エージェントは曲目の翻訳、販売状況の確認、取得できなかった情報の調査を担当します。AI サービスの利用料がかかる場合があります。

## 個人設定

設定はいつでも会話で変更できます。個人設定ファイル `config/user/profile.yaml` は Git の管理対象外です。[既定の設定](../config/defaults)を更新しても残ります。

| 項目 | 初期値 | 変更できる内容 |
| --- | --- | --- |
| 言語 | 英語 | 英語、簡体字中国語、日本語 |
| 会場 | [登録された全会場](../config/defaults/venues.yaml) | 調べたい会場を選択 |
| 優先順位 | 会場ごとに設定 | P0、P1、P2 の順に表示。選んだ会場はすべて検索 |
| 開演時刻 | 平日は日本時間の18時以降 | 時刻を変更可能。土日と日本の祝日は終日 |
| 手動検索 | 当月を含む3か月 | 1〜12か月。会話で特定の月を指定することも可能 |
| 定期実行 | 無効 | [月次タスクの設定例](../automation/MONTHLY_PROMPT.md) |

たとえば次の設定では、すみだトリフォニーホールとサントリーホールだけを調べ、すみだトリフォニーホールを先に表示します。平日は19時以降に開演する公演が対象です。

```yaml
language: ja
venues: [triphony, suntory]
priorities: {triphony: P0, suntory: P1}
weekday_start: "19:00"
months: 2
```

## 手動インストール

以下のコマンドは Windows、Python 3.14、uv の環境で確認しました。プロジェクトのルートで PowerShell を開きます。すでに個人設定がある場合は `--init` の行を省いてください。実際の公演を調べる前にデスクトップ版 Chrome をインストールしてください。

```powershell
uv venv --python 3.14 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.\.venv\Scripts\python.exe -m collectors.settings --init ja
.\.venv\Scripts\python.exe scripts/demo.py
```

英語は `--init en`、簡体字中国語は `--init zh-CN` を指定します。macOS と Linux の Python のパスは `.venv/bin/python` です。両環境での動作は未確認です。

## オフラインデモ

`runs/demo/dashboard/index.html` を開いて絞り込みをお試しください。もう一度作成する場合は、最後のコマンドに `--out runs/demo-2` を追加し、毎回新しいフォルダーを指定します。デモは会場のサイトに接続せず、実際の公演履歴も変更しません。

`config/user/`、`runs/`、`data/`、`dashboard/` には、個人設定や閲覧履歴、第三者のウェブページのコピーが含まれる場合があります。公開せず、お手元で管理してください。

## 開発

プロジェクトの環境で `python -m unittest discover -s tests -v` を実行します。テストには架空のデータと模擬リクエストを使います。現在は V1.0 のリリース候補です。全会場を対象とした実際のサイトでの検証はまだ行っていません。

[スナップショットの形式](SNAPSHOTS.md) · [検索手順](../.agents/skills/monthly-concert-search/SKILL.md) · [変更履歴](../CHANGELOG.md)

コードには [MIT ライセンス](../LICENSE) が適用されます。公演、曲目、チケット情報の権利は各提供元に帰属します。
