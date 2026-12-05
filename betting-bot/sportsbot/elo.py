"""Elo team ratings with home advantage, margin-of-victory scaling, back-to-back fatigue and off-season regression."""
import json
import math
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

START = 1500.0
OFFSEASON_GAP_DAYS = 60
OFFSEASON_REGRESSION = 0.25
LOCAL = ZoneInfo("America/New_York")


def expected(rating_a, rating_b):
    return 1 / (1 + 10 ** ((rating_b - rating_a) / 400))


def game_day(ts):
    """The US Eastern calendar day a game is played on."""
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(LOCAL).date()


class Fatigue:
    """Remembers the day each team last played, to spot the second game of a back-to-back."""

    def __init__(self, last_played=None):
        self.last_played = dict(last_played or {})

    def tired(self, team, day):
        last = self.last_played.get(team)
        return last is not None and day - date.fromisoformat(last) == timedelta(days=1)

    def played(self, team, day):
        self.last_played[team] = day.isoformat()


class Elo:
    def __init__(self, k, hfa, ratings=None, last_game=None, games=0, b2b=0.0, last_played=None):
        self.k = k
        self.hfa = hfa
        self.b2b = b2b  # Elo points a team loses when playing on the second night of a back-to-back
        self.ratings = dict(ratings or {})
        self.last_game = last_game  # ISO timestamp of the latest game applied
        self.games = games
        self.fatigue = Fatigue(last_played)

    def rating(self, team):
        return self.ratings.get(team, START)

    def home_win_prob(self, home, away, neutral=False, home_tired=False, away_tired=False):
        edge = (0 if neutral else self.hfa) - self.b2b * home_tired + self.b2b * away_tired
        return expected(self.rating(home) + edge, self.rating(away))

    def win_prob_on(self, home, away, day, neutral=False):
        """Home win chance for a game on `day`, counting back-to-backs."""
        return self.home_win_prob(home, away, neutral, self.fatigue.tired(home, day), self.fatigue.tired(away, day))

    def _maybe_regress(self, when):
        if self.last_game and when:
            gap = (_parse(when) - _parse(self.last_game)).days
            if gap > OFFSEASON_GAP_DAYS:
                self.ratings = {t: r + (START - r) * OFFSEASON_REGRESSION for t, r in self.ratings.items()}

    def predict(self, game):
        """Home win chance for a game before it is applied (what the bot would have said beforehand)."""
        day = game_day(game["start"]) if game.get("start") else None
        if day is None:
            return self.home_win_prob(game["home"], game["away"], game.get("neutral"))
        return self.win_prob_on(game["home"], game["away"], day, game.get("neutral"))

    def update(self, game):
        """Apply one finished game (in date order). Returns the home win chance the bot gave beforehand."""
        if not game.get("final") or game.get("home_score") is None:
            return None
        self._maybe_regress(game.get("start"))
        home, away = game["home"], game["away"]
        hs, as_ = game["home_score"], game["away_score"]
        p_home = self.predict(game)
        result = 1.0 if hs > as_ else 0.0 if hs < as_ else 0.5

        # Margin-of-victory multiplier, damped when the favourite wins (FiveThirtyEight's form).
        fav_edge = 400 * math.log10(p_home / (1 - p_home)) if 0 < p_home < 1 else 0.0
        winner_diff = fav_edge if result == 1 else -fav_edge if result == 0 else 0
        mov = math.log(abs(hs - as_) + 1) * (2.2 / (winner_diff * 0.001 + 2.2)) if hs != as_ else 1.0

        shift = self.k * mov * (result - p_home)
        self.ratings[home] = self.rating(home) + shift
        self.ratings[away] = self.rating(away) - shift
        if game.get("start"):
            day = game_day(game["start"])
            self.fatigue.played(home, day)
            self.fatigue.played(away, day)
        self.last_game = game.get("start") or self.last_game
        self.games += 1
        return p_home

    def params(self):
        return {"k": self.k, "hfa": self.hfa, "b2b": self.b2b}

    def to_json(self):
        return json.dumps({"ratings": self.ratings, "last_game": self.last_game, "games": self.games,
                           "last_played": self.fatigue.last_played, "params": self.params()}, indent=1)

    @classmethod
    def from_json(cls, text, k, hfa, b2b=0.0):
        d = json.loads(text)
        return cls(k, hfa, d.get("ratings"), d.get("last_game"), d.get("games", 0), b2b, d.get("last_played"))


def saved_params(text):
    """The settings a saved ratings file was built with ({} for files from before settings were saved)."""
    return json.loads(text).get("params") or {}


def _parse(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))
