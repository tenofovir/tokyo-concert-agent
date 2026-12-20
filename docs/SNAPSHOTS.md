# Reviewed snapshots

Use a fresh folder named with the actual JST run ID, such as `runs/review/20270101T080000+0900`. Store UTF-8 CSV with headers. See [the offline demo](../scripts/demo.py) for a complete synthetic example. Keep the detailed source evidence inside the reviewed folder or provide stable public links. Never put personal data in a shared example.

| File | Contents |
| --- | --- |
| raw-events.csv | Every source row. Required columns are RAW in [update_csv.py](../scripts/update_csv.py). Keep a unique row_id, ISO date and event_id or unresolved_reason. Preserve unassignable dates in the staging evidence and coverage notes. Split multiple shows into linked rows. Optional source_id and match_evidence support cross-checks. |
| events-review.csv | One row per resolved performance with the REVIEW columns. Use effective priority and display order, ELIGIBLE / REVIEW / EXCLUDED and a reason. Use PUBLISHED, NOT_PUBLISHED or UNKNOWN for program_status. Separate performer and programme entries with ` | ` (space, pipe, space). Retain source URLs. |
| tickets.csv | TICKETS columns. One reviewed result per checked ID with source text, evidence URL and ISO timestamp with offset. Keep per-channel findings in the evidence folder. |
| search_runs.csv | Use the exact [SCHEMA](../scripts/csv_storage.py) columns. One row per planned source and month. Record venue or orchestra, FULL or DIFF, and complete, partial, failed, unpublished, confirmed_empty or closed. Missing evidence cannot establish complete coverage. |
| programs-i18n.json | Array of objects with event_id, source, status and arrays ja, zh-CN, en. Match ja to the imported works in order. Use LISTED, PARTIAL, AT_CONCERT, NOT_PUBLISHED or UNKNOWN. |

Before import, verify mappings by day, hall, start and identity. Keep old snapshots unchanged. Import in chronological order. The importer archives the snapshot and updates the local CSV tables. The dashboard shows the latest imported run.

```sh
python scripts/update_csv.py runs/review/20270101T080000+0900
python scripts/render_dashboard.py
```

Use actual run paths. Open `dashboard/index.html`, verify the language switch, counts, works, evidence and ticket links. Keep the report local. To preserve a specific dashboard, supply a fresh directory with --output-dir.

## Import safeguards

For live imports, check tickets between the JST run start and import time. Use an HTTP or HTTPS evidence URL and include the observed text for every definite status. Reconcile channels before writing one row per ID. When IDs for the same show merge and their observations disagree, the current status becomes UNKNOWN. The history keeps both observations. Use `--historical` for old checks that should stay out of current availability.

Finish translations before importing an external snapshot. Place local evidence under `http/`, `evidence/` or a batch directory containing `pages.jsonl`. Each nonempty evidence_path must identify a file inside the snapshot. Avoid symbolic links and junctions. New imports save a SHA-256 manifest next to the archive in `data/snapshots/`. It covers inputs present at import time. For older archives missing evidence or translations, pass the original complete folder to the renderer with `--snapshot`.

If a table is missing after transaction recovery, stop and restore all five CSVs from a consistent backup. Keep the original snapshot intact.
