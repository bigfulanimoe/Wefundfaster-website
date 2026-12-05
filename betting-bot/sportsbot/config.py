"""Per-sport settings and global defaults."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("SPORTSBOT_DATA_DIR", ROOT / "data"))
PICKS_DIR = Path(os.environ.get("SPORTSBOT_PICKS_DIR", ROOT / "picks"))

ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "")

# k: Elo update speed. hfa: home-field advantage in Elo points.
# history_days: how far back to pull results when building ratings from scratch.
# total_sd: how far a game's combined score typically lands from the prediction (for over/unders).
# alpha: how quickly scoring averages follow recent games (higher = more weight on recent games).
SPORTS = {
    "nba": {"espn": "basketball/nba", "odds": "basketball_nba", "k": 20, "hfa": 70, "history_days": 400,
            "total_sd": 18.0, "alpha": 0.08},
    "nfl": {"espn": "football/nfl", "odds": "americanfootball_nfl", "k": 20, "hfa": 48, "history_days": 500,
            "total_sd": 13.5, "alpha": 0.12},
    "nhl": {"espn": "hockey/nhl", "odds": "icehockey_nhl", "k": 8, "hfa": 35, "history_days": 400,
            "total_sd": 2.3, "alpha": 0.06},
    "mlb": {"espn": "baseball/mlb", "odds": "baseball_mlb", "k": 4, "hfa": 24, "history_days": 400,
            "total_sd": 4.4, "alpha": 0.04},
    "ncaaf": {"espn": "football/college-football", "odds": "americanfootball_ncaaf", "k": 25, "hfa": 55,
              "history_days": 500, "total_sd": 16.5, "alpha": 0.15},
    "ncaab": {"espn": "basketball/mens-college-basketball", "odds": "basketball_ncaab", "k": 22, "hfa": 80,
              "history_days": 400, "total_sd": 16.0, "alpha": 0.10},
}

# The sportsbooks you bet at, comma separated, main one first. Every pick uses the best price among them (line
# shopping); the other books are only used to work out the market's fair odds. Use the Odds API's bookmaker keys
# (fanduel, draftkings, betmgm, ...), or "any" for the best price at any US book.
BOOK = os.environ.get("SPORTSBOT_BOOK", "fanduel,draftkings").strip().lower().replace(" ", "")
BOOK_NAMES = {"fanduel": "FanDuel", "draftkings": "DraftKings", "betmgm": "BetMGM", "williamhill_us": "Caesars",
              "espnbet": "ESPN BET", "betrivers": "BetRivers", "fanatics": "Fanatics", "any": "Best available"}


def book_name(key):
    return BOOK_NAMES.get(key, key.title())
# Bet types to fetch: h2h = moneyline (who wins), totals = over/under. Each one costs one Odds API request.
MARKETS = os.environ.get("SPORTSBOT_MARKETS", "h2h,totals")

# How much to trust the model vs. the betting market (0 = market only, 1 = model only).
# Betting markets are very efficient; keep this low unless your tracked record says otherwise.
MODEL_WEIGHT = float(os.environ.get("SPORTSBOT_MODEL_WEIGHT", "0.35"))
# Minimum expected value (per $1 staked) before a game is flagged as a value bet.
MIN_EV = float(os.environ.get("SPORTSBOT_MIN_EV", "0.03"))
# Fraction of full Kelly to stake, and the hard cap per bet as a share of bankroll.
KELLY_FRACTION = float(os.environ.get("SPORTSBOT_KELLY_FRACTION", "0.25"))
MAX_STAKE_PCT = float(os.environ.get("SPORTSBOT_MAX_STAKE_PCT", "0.03"))
BANKROLL = float(os.environ.get("SPORTSBOT_BANKROLL", "1000"))

# Skip value bets and parlay legs when the bot's own chance differs from the market's by more than this.
# A gap that big usually means the bot is missing news (an injury, a resting star, a goalie change), not
# that the sportsbook is wrong.
MAX_DISAGREE = float(os.environ.get("SPORTSBOT_MAX_DISAGREE", "0.15"))

# Defaults for the settings `python -m sportsbot tune` can change. b2b: Elo points lost on the second night
# of a back-to-back. b2b_pts: share of points a team scores less on that night.
TUNABLE_DEFAULTS = {"b2b": 0.0, "b2b_pts": 0.0}


def tuned_path(sport):
    return DATA_DIR / "tuned" / f"{sport}.json"


def sport_config(sport):
    """A sport's settings: the defaults above, overridden by any settings tuning has saved and validated."""
    cfg = {**TUNABLE_DEFAULTS, **SPORTS[sport]}
    path = tuned_path(sport)
    if path.exists():
        cfg.update(json.loads(path.read_text()).get("params") or {})
    return cfg
