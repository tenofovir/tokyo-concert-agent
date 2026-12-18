# Running the project with another agent

Use a local workspace where your agent can read files, run Python and write reports. Live collection also needs internet access and a local Chrome installation. A chat window with no access to the checkout can explain a report, but it cannot run the local workflow on its own.

| Client | Setup | Monthly search | Verification |
| --- | --- | --- | --- |
| Codex | `$concert-setup` | `$monthly-concert-search` | Development environment. The offline demo and Python tests have run here. |
| Claude Code | `/concert-setup` | `/monthly-concert-search` | Repository entry points provided. No end-to-end run in Claude Code yet. |
| Google Antigravity | Ask for setup in your language | Ask for a month by name | Uses the shared skills directory. No end-to-end run in Antigravity yet. |
| Other agents | Read the setup file below | Read the search file below | Depends on local tools and permissions. |

## If the agent cannot find a skill

Ask it to read [AGENTS.md](../AGENTS.md), then give it **one** task.

- Setup only. “Read `.agents/skills/concert-setup/SKILL.md` and help me configure my venues. Keep the first run offline.”
- Live search. “Follow `.agents/skills/monthly-concert-search/SKILL.md` for next month. Keep the reports on this computer.”

[Claude Code project skills](https://code.claude.com/docs/en/skills) live under `.claude/skills/`. The two short commands here point to the shared workflow. [CLAUDE.md](../CLAUDE.md) imports the same [project rules](https://code.claude.com/docs/en/memory). [Antigravity](https://antigravity.google/docs/commands/learn/) can discover project instructions and skills under `.agents/skills/`. Check that hidden directories survived the download.

## When a site fails

The reader starts headless Chrome via Scrapling. A separate browser integration is optional. For missing information, check the saved HTML first. If your agent has an authorized browser tool, it can check the affected public page. Otherwise use other official evidence and record what's still missing. Stop when a site restricts access. Never send login cookies to an agent.

## Scheduling

Use the [monthly prompt](../automation/MONTHLY_PROMPT.md) with a scheduler that can run your agent in this project folder. Confirm that the scheduler can reach the same Python environment, local profile and Chrome. A scheduler that can only run Python can process saved pages, but the workflow still needs an agent to review sources and interpret ticket sales. If your client has no scheduler, run the prompt manually.
