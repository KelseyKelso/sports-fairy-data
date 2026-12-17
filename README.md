# sports-fairy-data
Research feed for the Sports Fairy lab. A GitHub Action saves the NBA injury list, the official NBA injury report PDF,
ESPN NBA news headlines, the scoreboard, NFL files and recent box scores into `data/`.
Public data only; no logins, no betting accounts.

## How it stays fresh
- **On demand (main way):** the lab starts a refresh whenever it needs data. It takes under a minute.
  `gh workflow run feed.yml` or Actions > feed > Run workflow.
- **Game nights:** run it with `watch_until` (Eastern time, e.g. `21:15`) and it refreshes every 15 minutes until then.
- **Schedule:** a helper only. GitHub delays and skips scheduled jobs; Dec 3 to 17 2026 it ran 2 to 4 times a day instead of 56.

`data/last_run.json` says when the data was last refreshed and what worked.
