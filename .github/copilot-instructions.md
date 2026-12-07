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

A Python bot that picks a winner and an over/under for every game each day, builds a 2-pick parlay (one team
to win plus one over/under from a different game), and flags "value bets". The owner bets on FanDuel.

How it works:
1. **Team ratings (Elo).** Downloads final scores from ESPN's public scoreboard (no key needed) and rates every
   team. Wins raise a rating, losses lower it, and big wins, home games and back-to-backs (second night in a
   row) are accounted for.
2. **Scoring ratings.** Rates how much each team scores and allows (adjusted for opponent, weighted to recent
   games) to predict each game's total for over/unders (`sportsbot/scoring.py`).
3. **Betting odds.** Gets moneyline and over/under odds from The Odds API using the GitHub secret
   `ODDS_API_KEY`. All US books set the market's fair chances; prices quoted are FanDuel's (`SPORTSBOT_BOOK`).
4. **Blend.** Final chance = 35% ratings + 65% market (`SPORTSBOT_MODEL_WEIGHT`).
5. **Picks.** A predicted winner for every game. A value bet is flagged when expected value is at least 3%
   (`SPORTSBOT_MIN_EV`). The stake is quarter-Kelly, capped at 3% of the bankroll. If the ratings and the market
   differ by more than 15 points (`SPORTSBOT_MAX_DISAGREE`), the pick is flagged 🚩 (`flag` = `disagree`) and
   kept out of value bets and the parlay: the bot is probably missing news.
6. **Parlay.** Best team to win + best over/under from another game, favourites only; graded at $10.
7. **Grading.** The next day it checks final scores and records results in `betting-bot/picks/history.csv`
   and `betting-bot/picks/parlays.csv`.
8. **Tuning.** `python -m sportsbot tune` replays ~2 seasons from ESPN, picks settings on older games and keeps
   them only if they also beat the current settings on the most recent games. Saved to
   `betting-bot/data/tuned/<sport>.json`, read via `config.sport_config()`. Saved ratings record the settings they
   were built with and are rebuilt when those change. Workflow: `.github/workflows/tune.yml` (monthly + by hand).
9. **News check.** `sportsbot/news.py`: one Perplexity Agent API request a day (secret `PERPLEXITY_API_KEY`,
   optional) about the ~6 likeliest parlay games. Games with worrying news (`news` = `concern`) are kept out of
   the parlay; results cached in `betting-bot/picks/news/<date>.json`. Never let it fail the picks run. The
   owner chose this instead of the Replit bot (Replit charges for everything), and doesn't want Telegram.
   Late check: `python -m sportsbot latenews` via `.github/workflows/late-news.yml` (daily ~6:15 PM ET, weekends
   also ~12:15 PM ET) re-asks about upcoming parlay/value-bet games, adds `late_news` to `latest.json`, appends to
   the day's markdown, and redeploys the app. No odds requests; it warns but doesn't change the parlay.

Files:
- `sportsbot/config.py`: settings for each sport and the defaults.
- `sportsbot/espn.py`: scores and schedules.
- `sportsbot/odds.py`: odds and market math.
- `sportsbot/elo.py`: the win rating system.
- `sportsbot/scoring.py`: scoring ratings for over/unders.
- `sportsbot/picks.py`: builds the picks and the daily markdown page.
- `sportsbot/tracker.py`: saves, grades and summarizes the record.
- `sportsbot/tune.py`: tunes settings on past seasons.
- `sportsbot/__main__.py`: command line (`python -m sportsbot picks|grade|record|ratings|tune`).
- `tests/test_bot.py`: tests. Run with `cd betting-bot && python -m unittest -v tests.test_bot`.
- Daily output: `betting-bot/picks/YYYY-MM-DD.md`, and `betting-bot/picks/latest.json` for the app.
- `sportsbot/app_data.py`: builds `latest.json` (one entry per game: moneyline and over/under side by side).
- `sportsbot/card.py`: the daily social media image (`picks/card.html`, screenshotted to `picks/card.png` by headless
  Chrome in the daily workflow and published with the app; shared from the app's "Share today's picks image").
  Always show the real record, losses included, and the 21+ / 1-800-GAMBLER line.
- `app/index.html`: the picks app, a single self-contained page (no build step) that reads `latest.json`. It has
  a game dropdown, the parlay, every game, and the record. The owner cares how it looks: keep it polished and
  mobile-first. The workflow's `app` job publishes it to GitHub Pages.

Automation: `.github/workflows/daily-picks.yml` runs every day at 15:17 UTC (about 10:15 AM Eastern), and can
also be run by hand from the Actions tab. It runs the tests, grades yesterday, makes today's picks, writes
them to the run summary, and commits `betting-bot/picks/` and `betting-bot/data/ratings/`.

Settings, as GitHub repository secrets and variables:
- Secret `PERPLEXITY_API_KEY` (optional, for the news check; about one request a day).
- Secret `ODDS_API_KEY` (required for odds and value bets). The free plan allows 500 requests a month, and
  this bot uses two per sport per day (moneyline + over/under). The owner shares the key with another bot, so mind the total.
- Variable `SPORTSBOT_SPORTS` (default `nba nhl nfl ncaab ncaaf`; about 62 odds requests a month per sport). Choices: `nba nfl nhl mlb ncaaf ncaab`.
- Variable `SPORTSBOT_BANKROLL` (default `1000`).
- Variable `SPORTSBOT_BOOK` (default `fanduel,draftkings`: the owner has both apps; picks use the better price,
  the parlay names the one book paying more for both legs), `SPORTSBOT_MARKETS` (default `h2h,totals`).

## Rules for changes

- Run the bot's tests after changing anything in `betting-bot/`. Never delete or skip a test to make it pass.
- Never commit API keys or other secrets. They belong in GitHub secrets.
- Don't change website files when working on the bot, or the other way round, unless asked.
- Be honest about betting: no model reliably beats sportsbooks. Don't describe picks as sure things. Point
  the owner to the record (`python -m sportsbot record`), which shows whether the bot beats the market.
  Encourage small or zero stakes until several hundred value bets have been graded.
