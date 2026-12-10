"""Team scoring ratings for over/unders: how much each team scores and allows, weighted toward recent games."""
import json
import math
from datetime import datetime

from .elo import Fatigue, game_day

OFFSEASON_GAP_DAYS = 60
OFFSEASON_REGRESSION = 0.33


class Scoring:
    def __init__(self, alpha, offense=None, defense=None, league=None, last_game=None, games=0, b2b=0.0,
                 last_played=None):
        self.alpha = alpha
        self.b2b = b2b  # share of its points a team loses on the second night of a back-to-back (0.02 = 2%)
        self.fatigue = Fatigue(last_played)
        self.offense = dict(offense or {})  # average points scored
        self.defense = dict(defense or {})  # average points allowed
        self.league = league  # average points per team per game
        self.last_game = last_game
        self.games = games

    def _off(self, team):
        return self.offense.get(team, self.league)

    def _def(self, team):
        return self.defense.get(team, self.league)

    def league_avg(self):
        """Average points per team per game: the mean of every team's scoring rating."""
        if self.offense:
            return sum(self.offense.values()) / len(self.offense)
        return self.league

    def expected_scores(self, home, away, home_tired=False, away_tired=False):
        """Predicted (home points, away points), or None before any games have been seen."""
        if not self.league:
            return None
        lg = self.league_avg()
        home_pts = self._off(home) * self._def(away) / lg * (1 - self.b2b * home_tired)
        away_pts = self._off(away) * self._def(home) / lg * (1 - self.b2b * away_tired)
        return home_pts, away_pts

    def expected_total(self, home, away, home_tired=False, away_tired=False):
        """Predicted combined score, or None before any games have been seen."""
        scores = self.expected_scores(home, away, home_tired, away_tired)
        return None if scores is None else sum(scores)

    def predict_scores(self, game):
        """Predicted (home points, away points) for a game before it is applied."""
        if not game.get("start"):
            return self.expected_scores(game["home"], game["away"])
        day = game_day(game["start"])
        return self.expected_scores(game["home"], game["away"], self.fatigue.tired(game["home"], day),
                                    self.fatigue.tired(game["away"], day))

    def expected_on(self, home, away, day):
        """Predicted combined score for a game on `day`, counting back-to-backs."""
        return self.expected_total(home, away, self.fatigue.tired(home, day), self.fatigue.tired(away, day))

    def predict(self, game):
        """Predicted total for a game before it is applied."""
        if not game.get("start"):
            return self.expected_total(game["home"], game["away"])
        return self.expected_on(game["home"], game["away"], game_day(game["start"]))

    def update(self, game):
        """Apply one finished game (in date order). Returns the total the bot predicted beforehand."""
        if not game.get("final") or game.get("home_score") is None or game.get("away_score") is None:
            return None
        hs, as_ = float(game["home_score"]), float(game["away_score"])
        if self.league is None:
            self.league = (hs + as_) / 2
        self._maybe_regress(game.get("start"))
        predicted = self.predict(game)
        a, lg = self.alpha, self.league_avg()
        home, away = game["home"], game["away"]
        day = game_day(game["start"]) if game.get("start") else None
        if day and self.b2b:  # a tired team's score understates its usual level
            hs /= 1 - self.b2b * self.fatigue.tired(home, day)
            as_ /= 1 - self.b2b * self.fatigue.tired(away, day)
        # Adjust for the opponent: 110 points against a stingy defence counts for more than against a weak one.
        before = {t: (self._off(t), self._def(t)) for t in (home, away)}
        for team, opp, scored, allowed in ((home, away, hs, as_), (away, home, as_, hs)):
            off_opp, def_opp = before[opp]
            off_t, def_t = before[team]
            self.offense[team] = off_t + a * (scored * lg / def_opp - off_t)
            self.defense[team] = def_t + a * (allowed * lg / off_opp - def_t)
        self.league = self.league_avg()  # starting point for teams not seen yet
        if day:
            self.fatigue.played(home, day)
            self.fatigue.played(away, day)
        self.last_game = game.get("start") or self.last_game
        self.games += 1
        return predicted

    def _maybe_regress(self, when):
        if self.last_game and when:
            gap = (_parse(when) - _parse(self.last_game)).days
            if gap > OFFSEASON_GAP_DAYS:
                lg = self.league_avg()
                pull = lambda v: v + (lg - v) * OFFSEASON_REGRESSION  # noqa: E731
                self.offense = {t: pull(v) for t, v in self.offense.items()}
                self.defense = {t: pull(v) for t, v in self.defense.items()}

    def params(self):
        return {"alpha": self.alpha, "b2b_pts": self.b2b}

    def to_json(self):
        return json.dumps({"offense": self.offense, "defense": self.defense, "league": self.league,
                           "last_game": self.last_game, "games": self.games,
                           "last_played": self.fatigue.last_played, "params": self.params()}, indent=1)

    @classmethod
    def from_json(cls, text, alpha, b2b=0.0):
        d = json.loads(text)
        return cls(alpha, d.get("offense"), d.get("defense"), d.get("league"), d.get("last_game"), d.get("games", 0),
                   b2b, d.get("last_played"))


def over_prob(expected, line, sd):
    """Chance the combined score goes over `line`, from a normal curve around the prediction.

    Scores are whole numbers, so "over 5.5" and "over 5" both mean 6 or more... except "over 5" pushes on
    exactly 5. Using the half-point boundary handles both: P(score >= floor(line) + 1).
    """
    boundary = math.floor(line) + 0.5
    return 1 - _norm_cdf((boundary - expected) / sd)


def under_prob(expected, line, sd):
    """Chance the combined score goes under `line`: P(score <= ceil(line) - 1)."""
    boundary = math.ceil(line) - 0.5
    return _norm_cdf((boundary - expected) / sd)


def _norm_cdf(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def _parse(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))
