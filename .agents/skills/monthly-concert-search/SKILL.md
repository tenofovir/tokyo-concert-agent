---
name: monthly-concert-search
description: Discover Tokyo classical concerts for a requested month or a scheduled window, check public ticket evidence, reconcile saved concert records and produce local multilingual reports.
---

# Monthly concert search

Read AGENTS.md. Run commands from the project root in the local environment. Read `python -m collectors.settings` and use the selected language throughout. Manual runs use requested calendar months or the configured window from the current JST month. Scheduled runs use the explicitly approved window. Never change settings or create schedules during a run.

## Establish scope

Use a fresh working folder under runs/ with a JST run ID like 20270101T080000+0900. Plan each month with `python -m collectors --month YYYY-MM --out runs/RUN/MONTH-plan`. Review coverage.csv against every selected venue and relevant hall, plus the configured orchestras. Resolve missing URLs from official sites. Check for closure notices and pagination. Orchestra listings cross-check selected venues only. Revisit overlapping calendars for additions, changes and missing records. Use FULL for new or incomplete months, DIFF only with a trusted baseline. Never rely on scattered search hits to establish completeness.

## Collect and reconcile

- For each site and page type, supply verified public URLs to `python scripts/read_public_pages.py --url-file URLS --select 'CSS' --out NEW_FOLDER`. The reader uses headless Chrome. Inspect issues, unattempted URLs and missing logs. A successful HTTP response alone proves nothing about coverage. Process pages.jsonl and HTML locally. Send only counts, exceptions and relevant fields to the model.
- Pass the resulting directories with repeatable --calendar to the planning command, choosing a new --out folder. Supply --holidays PATH for a verified full-year Japanese Cabinet Office CSV with YYYY/M/D dates. Without it, review weekday daytime starts. Save all calendar blocks before filtering, including rehearsals, restricted events, notices and duplicates. Compare actual days, halls, counts, links and unlinked blocks to the official page. Record omitted blocks manually.
- Review raw-events.csv and sessions.csv. Check candidate-urls.txt against real source links. Group requests by venue, skip unnecessary detail reads, and read missing fields or unresolved schedules with the same reader. Replay calendars in another new folder with repeatable --details. Last log wins per URL. Keep evidence of each attempt. Never import staging files directly.
- Check shared pages against date, hall, title and actual start. Split matinees, evenings and series by performance. Keep a stable event ID, using venue ID plus official event ID where unique. For shared IDs include date and start. Reconcile existing aliases before assigning an ID. Do not delete a missing event or infer cancellation. Record unresolved reasons.
- Use official sources to verify exceptions. If the reader fails, check saved HTML first. Only use an authorized browser or alternative official source for gaps. Respect access restrictions. For maintenance, repeated 502s or widespread missing sales sections, stop that path, keep valid fields and list the affected scope for a later rerun. Never equate a failed page with an empty calendar.

## Venue specifics

- Suntory Hall. Select `.per_box .day, .per_box a[href], .per_box .inside` for calendars. Use .event_title and the actual start, excluding pre-concert times. Read `dl.perform_info, .ticket_container` together. Match li.general_ticket within the same performance. Keep member presales separate. A subscription offer does not establish single-ticket availability.
- Tokyo Metropolitan Theatre. Check all data-venue sections and each date cell. Use the day-specific detail timetable, distinguish doors from curtain time, verify dates in series, and avoid counting festival indexes as performances.
- Sumida Triphony Hall. Parse /concert/YYYYMMlist.html with h2, dt, dd and compare both halls day by day to /concert/YYYYMM.html. Keep 公演予定 unresolved. Exclude external locations from the venue count. Verify inline programme, performers, prices and sales evidence before following links.
- Other venues. Verify all related halls and secondary listings. Missing adapters require manual official calendar review. Never assume that a parsed list covers every hall.

## Screen and enrich

Apply the configured cutoff to starts, not doors. Weekends and statutory holidays are all day. Keep unknown times or uncertain same-day endings under review. Exclude confirmed cancelled, past, restricted and non-performance items. Verify genre from title, programme and performers. A hall name alone is insufficient. Retain ambiguous items in the raw data and exclude them from recommendations if classical content remains unconfirmed. Never impose unrequested price or composer filters.

For candidates capture the exact official programme, versions, selections, keys and catalogue numbers. Check 曲目 and 内容 / 演奏曲目. Follow missing items to organizer or orchestra sources. Distinguish partial, explicitly unannounced, announced at the concert and unverified. Translate verified works into English and Simplified Chinese, preserving the Japanese original. Reuse translations only if the original is unchanged.

## Ticket evidence

Refresh future candidates every run. Match date, actual start, venue, hall and performance. Prefer explicit current official detail evidence over generic lists. Stop once confirmed. For gaps, batch-match authorized seller listings by hall and month, then inspect only the specific public sales page as needed. Do not log in, select seats, inspect individual price categories or buy tickets.

- On e+, match each a.ticket-item and read visible .ticket-item__status .ticket-status__item. On details, match article.block-ticket-article and its relevant section.block-ticket for 一般発売 or 一般販売. Read visible .block-ticket__status .ticket-status__item. Ignore filters, select options, hidden nodes, class names, blank placeholders and 発券中. Check all matching nodes for conflict.
- Space e+ requests at least five seconds apart after completion using separate single-URL calls. Retry only temporary 503, timeout or missing dynamic content after other sources, then check coverage. One final pass on remaining gaps before reporting, followed by another coverage check. Maximum three attempts per URL. Stop on access restrictions including 401, 403 and 429.
- AVAILABLE requires explicit applicable current sales evidence. Dates, prices, buttons and generic sales periods are insufficient. 予定枚数終了 is channel-specific. 販売終了 and 受付終了 only close that offer. SOLD_OUT requires explicit show-wide evidence. Record NOT_ON_SALE for confirmed future openings and FREE_NO_RESERVATION only for confirmed walk-in admission. Otherwise use UNKNOWN. Record source, original text, time and unresolved conflicts. Recommend available or confirmed walk-in events, list future sales and unknowns separately.

## Deliver

Follow [the snapshot contract](../../../docs/SNAPSHOTS.md). Check every raw row, decision, evidence link, planned source and rendered ID. State missing coverage, partial reports and unverified fields explicitly. Link to the preferred local dashboard and coverage report. Report actual tools and timing, and usage only when available. Never publish or transmit outputs without a separate request.
