import os
import random
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

_tmp = tempfile.mkdtemp()
os.environ["SPORTSBOT_DATA_DIR"] = os.path.join(_tmp, "data")
os.environ["SPORTSBOT_PICKS_DIR"] = os.path.join(_tmp, "picks")

from sportsbot import elo as E  # noqa: E402
from sportsbot import espn, odds, picks, tracker  # noqa: E402

DAY = date(2026, 12, 4)


def season(n_days=120, seed=1):
    """Fake results where team strength is known: Strong > Mid > Weak."""
    rng = random.Random(seed)
    strength = {"Strong": 1700, "Mid": 1500, "Weak": 1300, "Mid Two": 1500}
    teams = list(strength)
    games, start = [], datetime(2026, 8, 1, tzinfo=timezone.utc)
    for d in range(n_days):
        h, a = rng.sample(teams, 2)
        p = E.expected(strength[h] + 50, strength[a])
        home_win = rng.random() < p
        games.append({"start": (start + timedelta(days=d)).isoformat(), "home": h, "away": a,
                      "home_score": 100 + (8 if home_win else 0), "away_score": 100 + (0 if home_win else 8),
                      "final": True, "neutral": False})
    return games


def odds_event(home, away, home_price, away_price, when="2026-12-05T00:30:00Z"):
    return {"commence_time": when, "home_team": home, "away_team": away, "bookmakers": [
        {"title": "BookA", "markets": [{"key": "h2h", "outcomes": [
            {"name": home, "price": home_price}, {"name": away, "price": away_price}]}]},
        {"title": "BookB", "markets": [{"key": "h2h", "outcomes": [
            {"name": home, "price": home_price - 0.05}, {"name": away, "price": away_price + 0.05}]}]},
    ]}


class EloTests(unittest.TestCase):
    def test_learns_true_order(self):
        elo = E.Elo(20, 50)
        for g in season():
            elo.update(g)
        self.assertGreater(elo.rating("Strong"), elo.rating("Mid"))
        self.assertGreater(elo.rating("Mid"), elo.rating("Weak"))
        self.assertAlmostEqual(sum(elo.ratings.values()), 1500 * 4, places=6)  # zero-sum

    def test_home_advantage(self):
        elo = E.Elo(20, 50)
        self.assertGreater(elo.home_win_prob("A", "B"), 0.5)
        self.assertEqual(elo.home_win_prob("A", "B", neutral=True), 0.5)

    def test_offseason_regression(self):
        elo = E.Elo(0, 0, {"A": 1600, "B": 1400}, last_game="2026-03-01T00:00:00Z")  # k=0: regression only
        elo.update({"start": "2026-10-01T00:00:00Z", "home": "A", "away": "B", "home_score": 1,
                    "away_score": 1, "final": True})
        self.assertAlmostEqual(elo.rating("A"), 1575, places=6)

    def test_roundtrip(self):
        elo = E.Elo(20, 50, {"A": 1510.5})
        self.assertEqual(E.Elo.from_json(elo.to_json(), 20, 50).ratings, {"A": 1510.5})


class OddsTests(unittest.TestCase):
    def test_devig_and_best_price(self):
        m = odds.summarize_market(odds_event("H", "A", 1.50, 2.70))
        self.assertAlmostEqual(m["home_prob"] + m["away_prob"], 1.0)
        self.assertEqual(m["home_best"], (1.50, "BookA"))
        self.assertEqual(m["away_best"], (2.75, "BookB"))

    def test_american(self):
        self.assertEqual(odds.american(2.5), "+150")
        self.assertEqual(odds.american(1.5), "-200")


class EspnTests(unittest.TestCase):
    def test_parse(self):
        payload = {"events": [{"id": "1", "date": "2026-12-04T00:00Z", "competitions": [{
            "neutralSite": False, "status": {"type": {"completed": True}},
            "competitors": [
                {"homeAway": "home", "score": "110", "team": {"displayName": "Boston Celtics"}},
                {"homeAway": "away", "score": "99", "team": {"displayName": "New York Knicks"}}]}]}]}
        (g,) = espn.parse_scoreboard(payload)
        self.assertEqual((g["home"], g["away"], g["home_score"], g["final"]), ("Boston Celtics", "New York Knicks", 110, True))


class PickTests(unittest.TestCase):
    def setUp(self):
        self.elo = E.Elo(20, 50)
        for g in season(300):
            self.elo.update(g)

    def test_value_bet_on_underpriced_favourite(self):
        # Market says roughly 50/50, model is confident Strong wins: should be a value bet on Strong.
        ev = [odds_event("Strong", "Weak", 2.00, 1.90)]
        (p,) = picks.make_picks("nba", DAY, self.elo, ev)
        self.assertEqual(p["pick"], "Strong")
        self.assertTrue(p["value"])
        self.assertEqual(p["bet_on"], "Strong")
        self.assertGreater(p["stake"], 0)
        self.assertLessEqual(p["stake"], 30.0)  # 3% cap of $1000

    def test_value_bet_can_be_underdog(self):
        # Two even teams, but the market prices the home side as a heavy favourite: the away price is too long.
        ev = [odds_event("Mid", "Mid Two", 1.10, 8.0)]
        (p,) = picks.make_picks("nba", DAY, self.elo, ev)
        self.assertEqual(p["pick"], "Mid")
        self.assertTrue(p["value"])
        self.assertEqual(p["bet_on"], "Mid Two")

    def test_no_value_when_fairly_priced(self):
        fair = self.elo.home_win_prob("Mid", "Mid Two")
        ev = [odds_event("Mid", "Mid Two", round(0.97 / fair, 2), round(0.97 / (1 - fair), 2))]
        (p,) = picks.make_picks("nba", DAY, self.elo, ev)
        self.assertFalse(p["value"])
        self.assertEqual(p["stake"], 0.0)

    def test_skips_other_days_and_falls_back_to_schedule(self):
        ev = [odds_event("Strong", "Weak", 2.0, 1.9, when="2026-12-07T00:30:00Z")]
        sched = [{"start": "2026-12-05T00:00Z", "home": "Weak", "away": "Strong", "neutral": False, "final": False,
                  "home_score": None, "away_score": None}]
        (p,) = picks.make_picks("nba", DAY, self.elo, ev, schedule=sched)
        self.assertEqual(p["pick"], "Strong")
        self.assertEqual(p["market_prob"], "")

    def test_team_name_matching(self):
        self.assertEqual(picks.match_team("LA Clippers", {"LA Clippers", "Los Angeles Lakers"}), "LA Clippers")
        self.assertEqual(picks.match_team("St. Louis Blues", {"St Louis Blues"}), "St Louis Blues")

    def test_markdown_renders(self):
        ps = picks.make_picks("nba", DAY, self.elo, [odds_event("Strong", "Weak", 2.0, 1.9)])
        md = picks.render_markdown(DAY, {"nba": ps, "nhl": []})
        self.assertIn("Value bets", md)
        self.assertIn("No games.", md)

    def test_table_shows_price_of_predicted_winner(self):
        (p,) = picks.make_picks("nba", DAY, self.elo, [odds_event("Mid", "Mid Two", 1.10, 8.0)])
        self.assertEqual((p["pick"], p["bet_on"], p["pick_odds"], p["odds"]), ("Mid", "Mid Two", 1.10, 8.05))
        self.assertIn("| Mid | Mid Two | ", picks.render_markdown(DAY, {"nba": [p]}))
        self.assertIn("-1000 |", picks.render_markdown(DAY, {"nba": [p]}))


class TrackerTests(unittest.TestCase):
    def test_grade_and_record(self):
        elo = E.Elo(20, 50)
        for g in season(300):
            elo.update(g)
        ps = picks.make_picks("nba", DAY, elo, [odds_event("Strong", "Weak", 2.00, 1.90)])
        tracker.save_picks(ps)
        tracker.save_picks(ps)  # re-running the same day must not duplicate
        self.assertEqual(len(tracker.read_history()), 1)

        final = {"home": "Strong", "away": "Weak", "home_score": 5, "away_score": 2, "final": True}
        n = tracker.grade(today=DAY + timedelta(days=1), fetch_day=lambda s, d: [final] if d == DAY else [])
        self.assertEqual(n, 1)
        rec = tracker.record()
        self.assertEqual((rec["picks"], rec["pick_wins"], rec["bets"], rec["bet_wins"]), (1, 1, 1, 1))
        self.assertAlmostEqual(rec["profit"], ps[0]["stake"] * 1.0, places=2)  # +100 odds
        self.assertIn("Value bets: 1-0", tracker.format_record(rec))


if __name__ == "__main__":
    unittest.main()
