"""Elo team ratings with home advantage, margin-of-victory scaling and off-season regression."""
import json
import math
from datetime import datetime

START = 1500.0
OFFSEASON_GAP_DAYS = 60
OFFSEASON_REGRESSION = 0.25


def expected(rating_a, rating_b):
    return 1 / (1 + 10 ** ((rating_b - rating_a) / 400))


class Elo:
    def __init__(self, k, hfa, ratings=None, last_game=None, games=0):
        self.k = k
        self.hfa = hfa
        self.ratings = dict(ratings or {})
        self.last_game = last_game  # ISO timestamp of the latest game applied
        self.games = games

    def rating(self, team):
        return self.ratings.get(team, START)

    def home_win_prob(self, home, away, neutral=False):
        edge = 0 if neutral else self.hfa
        return expected(self.rating(home) + edge, self.rating(away))

    def _maybe_regress(self, when):
        if self.last_game and when:
            gap = (_parse(when) - _parse(self.last_game)).days
            if gap > OFFSEASON_GAP_DAYS:
                self.ratings = {t: r + (START - r) * OFFSEASON_REGRESSION for t, r in self.ratings.items()}

    def update(self, game):
        """Apply one finished game. Games must be fed in chronological order."""
        if not game.get("final") or game.get("home_score") is None:
            return
        self._maybe_regress(game.get("start"))
        home, away = game["home"], game["away"]
        hs, as_ = game["home_score"], game["away_score"]
        p_home = self.home_win_prob(home, away, game.get("neutral"))
        result = 1.0 if hs > as_ else 0.0 if hs < as_ else 0.5

        diff = (self.rating(home) + (0 if game.get("neutral") else self.hfa)) - self.rating(away)
        winner_diff = diff if result == 1 else -diff if result == 0 else 0
        mov = math.log(abs(hs - as_) + 1) * (2.2 / (winner_diff * 0.001 + 2.2)) if hs != as_ else 1.0

        shift = self.k * mov * (result - p_home)
        self.ratings[home] = self.rating(home) + shift
        self.ratings[away] = self.rating(away) - shift
        self.last_game = game.get("start") or self.last_game
        self.games += 1

    def to_json(self):
        return json.dumps({"ratings": self.ratings, "last_game": self.last_game, "games": self.games}, indent=1)

    @classmethod
    def from_json(cls, text, k, hfa):
        d = json.loads(text)
        return cls(k, hfa, d.get("ratings"), d.get("last_game"), d.get("games", 0))


def _parse(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))
