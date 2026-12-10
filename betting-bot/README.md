# Sports picks bot

Each day it picks a winner and an over/under for every game, builds a 2-pick parlay (one team to win plus one
over/under, from two different games), and flags the few bets where it thinks the odds are wrong ("value bets"),
with a suggested stake. Prices come from FanDuel by default, so every pick is one you can place there. It grades its own picks the next day and keeps a running record, so you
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
   past season or so and builds Elo ratings, with home advantage, bigger updates for bigger wins, a pull
   back toward average between seasons, and a penalty for the second night of a back-to-back. After the first
   run it fetches only new days.
2. **Scoring ratings (over/unders).** From the same scores it rates how much each team scores and allows,
   adjusted for the opponent and weighted toward recent games, and predicts each game's combined score (a bit
   lower when a team is on the second night of a back-to-back).
3. **Market odds.** With an [Odds API](https://the-odds-api.com) key, it pulls moneylines and over/unders from
   all US sportsbooks and strips out the vig to get the market's fair chances. The prices it quotes are your
   sportsbooks' (`SPORTSBOT_BOOK`, default FanDuel and DraftKings), and each pick uses whichever pays more
   ("line shopping"), so a value bet is one you can actually place. Over/unders use FanDuel's line; DraftKings
   is compared on the same line, and shown separately when its line differs.
4. **Blend.** Final probability = 35% model + 65% market (`SPORTSBOT_MODEL_WEIGHT`). The market gets more
   weight because it's usually right.
5. **Value bets.** A side is flagged when *probability × best decimal odds − 1* ≥ 3% (`SPORTSBOT_MIN_EV`).
   That can be the underdog even when the favourite is the predicted winner.
   **Except** when the bot's own chance and the market's differ by more than 15 points
   (`SPORTSBOT_MAX_DISAGREE`): then the pick gets a 🚩 and is left out of value bets and the parlay. A gap that
   big usually means news the bot can't see (an injury, a resting star, a goalie change), not a mistake by the
   sportsbook.
6. **Stake.** Quarter-Kelly, capped at 3% of bankroll per bet.
7. **Parlay.** The best team to win and the best over/under from a different game, favourites only (at least
   a 50% chance each). It shows the combined odds, what $10 pays and the chance both hit. Two legs at 60% each
   both hit only about 36% of the time, and the sportsbook takes its cut on each leg.
8. **Grading.** Next day, each pick is marked win/loss/push from ESPN's final scores, value bets get a profit
   figure, and the parlay is graded at $10. Picks are in `picks/history.csv`, parlays in `picks/parlays.csv`.

9. **News check (optional).** With a Perplexity key, once a day it asks Perplexity (a search AI) about
   injuries, resting stars, goalie or quarterback changes for the ~6 games the parlay is most likely to use.
   A game with worrying news is left out of the parlay, and the app shows what was found with source links.
   One request a day; if it fails, the picks still go out. Results are saved in `picks/news/`.
   **Late check:** the **Late news check** workflow asks again about the parlay and value-bet games that
   haven't started yet, at about 6:15 PM Eastern every day and also about 12:15 PM on weekends, for final injury
   reports and scratches. Bad news shows as "🚩 Late news — think twice" in the app. The parlay itself isn't
   changed then, since you may already have bet it. No odds requests (`python -m sportsbot latenews`).

Without an odds key, it still predicts winners from the ratings alone, but it can't find value bets.

## Setup (your computer)

Needs Python 3.10+.

```bash
cd betting-bot
pip install -r requirements.txt
export ODDS_API_KEY=your_key_here     # free at https://the-odds-api.com (500 requests/month)
export SPORTSBOT_BANKROLL=500         # optional, default 1000

python -m sportsbot picks nba nhl nfl ncaab ncaaf # today's picks; also writes picks/YYYY-MM-DD.md
python -m sportsbot grade             # grade past picks and show the record
python -m sportsbot record            # just the record
python -m sportsbot ratings nba       # current team ratings
python -m sportsbot picks nba --date 2026-12-25
```

The first run for each sport takes a few minutes while it downloads a season of scores. After that it's quick.

Each sport uses 2 Odds API requests per run (moneyline + over/under), so the default 5 sports daily ≈ 310 requests a month.
The free tier allows 500. Set `SPORTSBOT_MARKETS=h2h` to drop over/unders and halve that.

## Run it automatically every day (GitHub Actions)

`.github/workflows/daily-picks.yml` runs every morning (about 10:15 AM Eastern). It grades yesterday's picks,
makes today's, shows them on the run's summary page, and commits them to `betting-bot/picks/`.

1. Merge this into the repository's default branch. GitHub only runs scheduled workflows from there.
2. In the repository on GitHub: **Settings → Secrets and variables → Actions**.
   - **Secrets** tab → New secret `ODDS_API_KEY`.
   - Optional **Variables**: `SPORTSBOT_SPORTS` (e.g. `nba nfl ncaab`), `SPORTSBOT_BANKROLL`.
3. To run it right away: **Actions → Daily sports picks → Run workflow**.

Each day's picks are then in the run summary and in `betting-bot/picks/`.

## Tuning on past seasons

`python -m sportsbot tune nba nhl nfl ncaab ncaaf` downloads about two seasons of results and replays them, predicting every
game before looking at its result, with many combinations of settings (how fast ratings move, home advantage,
the back-to-back penalties, how much recent games count for totals). It chooses the best combination on the
older games, then checks it on the most recent third, which played no part in choosing it. New settings are
kept only if they also do better there; otherwise the current ones stay. It also measures how far real totals
land from the bot's prediction, which sets how confident the over/under chances are.

Results go in `data/tuned/<sport>.json` and the daily picks use them automatically (ratings are rebuilt once
with the new settings). The **Tune the picks bot** workflow runs this on GitHub on the 2nd of each month, or by
hand from the Actions tab. It uses ESPN only, so no Odds API requests.

### Point spread test (basketball and football)

Tuning also tests point spreads against real sportsbook lines (the closing spreads in ESPN's feed). Before
each past game the bot predicts the winning margin from its Elo rating gap and its predicted score; the weights
and the confidence needed to pick a side are chosen on older games, and the verdict comes only from the most
recent games. Spreads pay about -110, so picks must win 52.4% to break even; the test needs 53.4% over at least
100 recent picks to pass. The result is saved as `spread` in `data/tuned/<sport>.json` (`enabled` is true only
if it passed). Daily spread picks are not built yet: they'll only be added for a sport that passes, since
fetching spread odds costs one more Odds API request per sport per run.

## The picks app

`app/index.html` is a phone-friendly page: today's parlay at the top, a dropdown to pick any of today's games
and see FanDuel's moneyline and over/under for it (with the bot's chances, predicted total and how far it is
from the line), a list of every game, and the bot's record. It reads `picks/latest.json`, which the bot writes
on every run.

The daily workflow publishes it to GitHub Pages after each run. Turn Pages on once: repository
**Settings → Pages → Build and deployment → Source: GitHub Actions**. The app's address is then shown on that
page, usually `https://<owner>.github.io/<repo>/`. On an iPhone, open it in Safari, tap Share, then
**Add to Home Screen** to get an app icon. The repository is public, so so is the page.

**Social media image.** Each morning the bot also makes `picks/card.png` (1080×1350, the size Instagram, X and
TikTok show well): today's parlay, up to three value plays, and the real graded record, losses included, with a
21+ / responsible-betting line. The app's **Share today's picks image** button opens your phone's share sheet
with it. To put your handle on it, add the repository variable `SPORTSBOT_HANDLE` (e.g. `@yourname`).

To preview it on your computer: `cd betting-bot && cp picks/latest.json app/ && python -m http.server -d app`.

## Settings

All are environment variables.

| Variable | Default | Meaning |
|---|---|---|
| `ODDS_API_KEY` | – | Odds API key. Without it: winners only, no value bets |
| `PERPLEXITY_API_KEY` | – | Perplexity key for the daily news check. Without it: no news check |
| `SPORTSBOT_NEWS_GAMES` | `6` | How many games the daily news check covers |
| `SPORTSBOT_BOOK` | `fanduel,draftkings` | Your sportsbooks, main one first. Each pick uses the better price among them, and the parlay is placed at the one paying more for both legs (`betmgm`, ... or `any` for the best price anywhere) |
| `SPORTSBOT_MARKETS` | `h2h,totals` | Bet types: `h2h` = moneyline, `totals` = over/under |
| `SPORTSBOT_MODEL_WEIGHT` | `0.35` | Weight on the model vs. the market (0–1) |
| `SPORTSBOT_MIN_EV` | `0.03` | Minimum expected value to flag a bet |
| `SPORTSBOT_KELLY_FRACTION` | `0.25` | Fraction of the Kelly stake |
| `SPORTSBOT_MAX_STAKE_PCT` | `0.03` | Largest stake as a share of bankroll |
| `SPORTSBOT_BANKROLL` | `1000` | Bankroll in dollars |
| `SPORTSBOT_TZ` | `America/New_York` | Which calendar day counts as "today" |
| `SPORTSBOT_MAX_DISAGREE` | `0.15` | Skip value bets and parlay legs when bot and market differ by more than this |

Starting settings for each sport are in `sportsbot/config.py`; tuned ones in `data/tuned/` override them.

## Limits

- It doesn't know about injuries, starting pitchers/goalies, trades or weather. Those are already in the odds,
  which is one reason the market gets most of the weight, and why big disagreements are flagged instead of bet.
  The only rest it knows about is back-to-backs.
- Odds change. Check the live price before betting. If it has moved against you, the edge may be gone.
- A ⚠ next to a team means it has no rating yet (e.g. a small college), so that pick is close to a guess.

## Tests

```bash
python -m unittest -v tests.test_bot
```
