"""Per-sport settings and global defaults."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("SPORTSBOT_DATA_DIR", ROOT / "data"))
PICKS_DIR = Path(os.environ.get("SPORTSBOT_PICKS_DIR", ROOT / "picks"))

ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "")

# k: Elo update speed. hfa: home-field advantage in Elo points.
# history_days: how far back to pull results when building ratings from scratch.
SPORTS = {
    "nba": {"espn": "basketball/nba", "odds": "basketball_nba", "k": 20, "hfa": 70, "history_days": 400},
    "nfl": {"espn": "football/nfl", "odds": "americanfootball_nfl", "k": 20, "hfa": 48, "history_days": 500},
    "nhl": {"espn": "hockey/nhl", "odds": "icehockey_nhl", "k": 8, "hfa": 35, "history_days": 400},
    "mlb": {"espn": "baseball/mlb", "odds": "baseball_mlb", "k": 4, "hfa": 24, "history_days": 400},
    "ncaaf": {"espn": "football/college-football", "odds": "americanfootball_ncaaf", "k": 25, "hfa": 55, "history_days": 500},
    "ncaab": {"espn": "basketball/mens-college-basketball", "odds": "basketball_ncaab", "k": 22, "hfa": 80, "history_days": 400},
}

# How much to trust the model vs. the betting market (0 = market only, 1 = model only).
# Betting markets are very efficient; keep this low unless your tracked record says otherwise.
MODEL_WEIGHT = float(os.environ.get("SPORTSBOT_MODEL_WEIGHT", "0.35"))
# Minimum expected value (per $1 staked) before a game is flagged as a value bet.
MIN_EV = float(os.environ.get("SPORTSBOT_MIN_EV", "0.03"))
# Fraction of full Kelly to stake, and the hard cap per bet as a share of bankroll.
KELLY_FRACTION = float(os.environ.get("SPORTSBOT_KELLY_FRACTION", "0.25"))
MAX_STAKE_PCT = float(os.environ.get("SPORTSBOT_MAX_STAKE_PCT", "0.03"))
BANKROLL = float(os.environ.get("SPORTSBOT_BANKROLL", "1000"))
