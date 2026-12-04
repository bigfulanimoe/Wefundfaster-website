# Sports picks bot

Each day it picks a winner for every game and flags the few games where it thinks the betting odds are wrong
("value bets"), with a suggested stake. It grades its own picks the next day and keeps a running record, so you
can see whether it is actually beating the books before you trust it with real money.

Sports: NBA, NFL, NHL, MLB, college football (`ncaaf`), men's college basketball (`ncaab`).

## Read this first

No model reliably beats sportsbooks. The odds already contain the views of professional bettors, and the book's
margin (the "vig") means a coin-flip bettor loses about 4.5% of every dollar staked. Picking winners is easy;
picking them **at prices that pay more than they should** is the hard part, and that's the only thing that
makes money. So:

- Treat the first few hundred value bets as a test. Track them with small or zero stakes.
- `python -m sportsbot record` compares the bot's probabilities with the market's. If the bot's log loss
  isn't lower than the market's after a few hundred games, it has no edge. Stop or retune.
- Bet only what you can afford to lose. If gambling stops being fun, call or text **1-800-GAMBLER** (US).
- Check that sports betting is legal where you live.

## How it works

1. **Team ratings (Elo).** It downloads every final score from ESPN's public scoreboard (no key needed) for the
   past season or so and builds Elo ratings, with home advantage, bigger updates for bigger wins, and a pull
   back toward average between seasons. After the first run it fetches only new days.
2. **Market odds.** With an [Odds API](https://the-odds-api.com) key, it pulls moneylines from US sportsbooks,
   strips out the vig to get the market's fair probability, and finds the best available price for each side.
3. **Blend.** Final probability = 35% model + 65% market (`SPORTSBOT_MODEL_WEIGHT`). The market gets more
   weight because it's usually right.
4. **Value bets.** A side is flagged when *probability × best decimal odds − 1* ≥ 3% (`SPORTSBOT_MIN_EV`).
   That can be the underdog even when the favourite is the predicted winner.
5. **Stake.** Quarter-Kelly, capped at 3% of bankroll per bet.
6. **Grading.** Next day, each pick is marked win/loss from ESPN's final scores, and value bets get a profit
   figure. Everything is in `picks/history.csv`.

Without an odds key, it still predicts winners from the ratings alone, but it can't find value bets.

## Setup (your computer)

Needs Python 3.10+.

```bash
cd betting-bot
pip install -r requirements.txt
export ODDS_API_KEY=your_key_here     # free at https://the-odds-api.com (500 requests/month)
export SPORTSBOT_BANKROLL=500         # optional, default 1000

python -m sportsbot picks nba nhl nfl # today's picks; also writes picks/YYYY-MM-DD.md
python -m sportsbot grade             # grade past picks and show the record
python -m sportsbot record            # just the record
python -m sportsbot ratings nba       # current team ratings
python -m sportsbot picks nba --date 2026-12-25
```

The first run for each sport takes a few minutes while it downloads a season of scores. After that it's quick.

Each sport uses one Odds API request per run, so 3 sports daily ≈ 90 requests a month, well within the free tier.

## Run it automatically every day (GitHub Actions)

`.github/workflows/daily-picks.yml` runs every morning (about 10:15 AM Eastern). It grades yesterday's picks,
makes today's, shows them on the run's summary page, and commits them to `betting-bot/picks/`.

1. Merge this into the repository's default branch. GitHub only runs scheduled workflows from there.
2. In the repository on GitHub: **Settings → Secrets and variables → Actions**.
   - **Secrets** tab → New secret `ODDS_API_KEY`.
   - Optional **Variables**: `SPORTSBOT_SPORTS` (e.g. `nba nfl ncaab`), `SPORTSBOT_BANKROLL`.
3. To run it right away: **Actions → Daily sports picks → Run workflow**.

Each day's picks are then in the run summary and in `betting-bot/picks/`.

## Settings

All are environment variables.

| Variable | Default | Meaning |
|---|---|---|
| `ODDS_API_KEY` | – | Odds API key. Without it: winners only, no value bets |
| `SPORTSBOT_MODEL_WEIGHT` | `0.35` | Weight on the model vs. the market (0–1) |
| `SPORTSBOT_MIN_EV` | `0.03` | Minimum expected value to flag a bet |
| `SPORTSBOT_KELLY_FRACTION` | `0.25` | Fraction of the Kelly stake |
| `SPORTSBOT_MAX_STAKE_PCT` | `0.03` | Largest stake as a share of bankroll |
| `SPORTSBOT_BANKROLL` | `1000` | Bankroll in dollars |
| `SPORTSBOT_TZ` | `America/New_York` | Which calendar day counts as "today" |

Elo settings for each sport (update speed, home advantage) are in `sportsbot/config.py`.

## Limits

- It doesn't know about injuries, rest days, starting pitchers/goalies, trades or weather. Those are already in
  the odds, which is one reason the market gets most of the weight.
- Odds change. Check the live price before betting. If it has moved against you, the edge may be gone.
- A ⚠ next to a team means it has no rating yet (e.g. a small college), so that pick is close to a guess.

## Tests

```bash
python -m unittest -v tests.test_bot
```
