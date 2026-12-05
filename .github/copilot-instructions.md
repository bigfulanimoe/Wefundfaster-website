# Instructions for AI assistants in this repository

## About the owner

The owner is not a programmer. Explain things in simple, everyday language, give step-by-step instructions
with exact button names (for example "Settings → Secrets and variables → Actions"), and avoid jargon. When a
change is needed, say what will change and why before making it.

## What is in this repository

This repository holds two separate projects. Keep them separate.

### 1. The WeFundFaster website (everything outside `betting-bot/`)

- React + TypeScript front end in `client/`, built with Vite. Small Express server in `server/`, shared code in
  `shared/`.
- `npm run build` runs `script/build.ts`. It builds the front end into `dist/public` and the server into
  `dist/index.cjs`.
- Hosted on Netlify. `netlify.toml` tells Netlify to run `npm run build`, publish `dist/public`, and send all
  pages to `index.html`.
- The deal form posts to `/api/submit-deal`, which needs the Express server. Netlify serves only static files,
  so on Netlify that form cannot submit until the server is hosted somewhere or the form is changed.
- Netlify checks on pull requests are about the website only. They have nothing to do with the betting bot.

### 2. The sports picks bot (`betting-bot/`)

A Python bot that picks a winner for every game each day and flags "value bets".

How it works:
1. **Team ratings (Elo).** Downloads final scores from ESPN's public scoreboard (no key needed) and rates every
   team. Wins raise a rating, losses lower it, and big wins and home games are accounted for.
2. **Betting odds.** Gets moneyline odds from The Odds API using the GitHub secret `ODDS_API_KEY`. Removes the
   bookmaker's margin to get the market's fair chances, and finds the best price at any sportsbook.
3. **Blend.** Final chance = 35% ratings + 65% market (`SPORTSBOT_MODEL_WEIGHT`).
4. **Picks.** A predicted winner for every game. A value bet is flagged when expected value is at least 3%
   (`SPORTSBOT_MIN_EV`). The stake is quarter-Kelly, capped at 3% of the bankroll.
5. **Grading.** The next day it checks final scores and records results in `betting-bot/picks/history.csv`.

Files:
- `sportsbot/config.py`: settings for each sport and the defaults.
- `sportsbot/espn.py`: scores and schedules.
- `sportsbot/odds.py`: odds and market math.
- `sportsbot/elo.py`: the rating system.
- `sportsbot/picks.py`: builds the picks and the daily markdown page.
- `sportsbot/tracker.py`: saves, grades and summarizes the record.
- `sportsbot/__main__.py`: command line (`python -m sportsbot picks|grade|record|ratings`).
- `tests/test_bot.py`: tests. Run with `cd betting-bot && python -m unittest -v tests.test_bot`.
- Daily output: `betting-bot/picks/YYYY-MM-DD.md`.

Automation: `.github/workflows/daily-picks.yml` runs every day at 15:17 UTC (about 10:15 AM Eastern), and can
also be run by hand from the Actions tab. It runs the tests, grades yesterday, makes today's picks, writes
them to the run summary, and commits `betting-bot/picks/` and `betting-bot/data/ratings/`.

Settings, as GitHub repository secrets and variables:
- Secret `ODDS_API_KEY` (required for odds and value bets). The free plan allows 500 requests a month, and
  this bot uses one request per sport per day. The owner shares the key with another bot, so mind the total.
- Variable `SPORTSBOT_SPORTS` (default `nba nhl nfl`). Choices: `nba nfl nhl mlb ncaaf ncaab`.
- Variable `SPORTSBOT_BANKROLL` (default `1000`).

## Rules for changes

- Run the bot's tests after changing anything in `betting-bot/`. Never delete or skip a test to make it pass.
- Never commit API keys or other secrets. They belong in GitHub secrets.
- Don't change website files when working on the bot, or the other way round, unless asked.
- Be honest about betting: no model reliably beats sportsbooks. Don't describe picks as sure things. Point
  the owner to the record (`python -m sportsbot record`), which shows whether the bot beats the market.
  Encourage small or zero stakes until several hundred value bets have been graded.
