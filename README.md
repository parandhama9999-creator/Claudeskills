# Claude Skills

My Claude Code skills, kept here so every session can use them.

## Skills

`.claude/skills/` holds the **India Day Trader** pack (11 skills for NSE/BSE day trading, MIT licensed, see `LICENSE`):

| Skill | What it does |
|---|---|
| india-scanner | Scans NSE charts for setups (ORB, flags, oversold) |
| india-news | Corporate announcements and news monitor |
| india-entry | Entry timer (opening-range breakout) |
| india-exit | Stop and target planner |
| india-timemachine | 10,000-session replay of a trade plan |
| india-budget | Position sizing with Indian charges |
| india-risk | Risk check: PASS / BLOCK per order |
| india-broker | Zerodha Kite order tickets (paper by default) |
| india-alerts | Price, stop and market-hours alerts |
| india-analyst | Quarterly results from NSE XBRL filings |
| india-insiders | Insider (PIT) and bulk/block deal tracker |

Python 3.8+, nothing to pip install. Education and tooling only, not financial advice.

## Using them

- **Claude Code on the web:** attach this repo to the session; skills in `.claude/skills/` load automatically.
- **Your own computer:** `git clone` this repo, then `cp -r .claude/skills/* ~/.claude/skills/`.

## Upload zips for the Claude app

`zips/` has one zip per skill, ready to upload in the Claude app (**Settings → Capabilities → Skills → Upload skill**). In these copies, descriptions are shortened to fit the app's 1,024-character limit and the Claude Code-only `argument-hint` field is removed; the skills themselves are unchanged.
