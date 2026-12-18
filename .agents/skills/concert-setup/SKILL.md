---
name: concert-setup
description: Set up Tokyo Concert Agent for the first time or change report language, venue selection, priority order, weekday cutoff or search window. Use for configuration and offline previews.
---

# Concert setup

Work in the project root. Reply in the user's requested language. If unknown, offer English, 简体中文 and 日本語 before other questions. Carry the choice through setup, future summaries and dashboard defaults. Use en, zh-CN or ja internally.

1. Check Python, uv and the project virtual environment. Use a local environment only. See README.md for commands. Confirm before installing dependencies if installation was not requested. A desktop Chrome installation is needed for live reads only. Do not install extensions, request credentials or change global settings.
2. Run `python -m collectors.settings` in that environment. If config/user/profile.yaml exists, show the effective choices and ask only about requested changes. Preserve unrelated settings. If the user wants a fresh start, keep a backup in config/user/ before changing an existing file.
3. Offer the defaults in one short message. All listed venues, weekday starts from 18:00 JST inclusive, weekends and Japanese statutory holidays all day, three calendar months including this month for manual searches. Priority only changes display order. Offer a numbered venue list on request. Translate venue names for clarity but keep their configured IDs. A user may select a subset, choose P0/P1/P2 and set order within a tier. Explain that adding a new website requires source review.
4. On approval, if no profile exists run `python -m collectors.settings --init en` with the chosen code. Edit only config/user/profile.yaml. Valid keys are language, venues (ordered nonempty list of IDs), priorities (map of ID to tier), weekday_start (quoted HH:MM), months (1–12). Omit venues to follow the default list on update. Never overwrite defaults or put identity, credentials or contact details in a profile.
5. Run `python -m collectors.settings` again and compare the effective venue IDs, order, time, language and window against the request. Correct invalid values before reporting success. Offer the offline demo with a fresh --out path and give the local dashboard link. Never start live collection or schedule a job just because setup completed. For explicit scheduling requests see automation/MONTHLY_PROMPT.md.
