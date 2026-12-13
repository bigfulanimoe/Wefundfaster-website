import os
import random
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

_tmp = tempfile.mkdtemp()
os.environ["SPORTSBOT_DATA_DIR"] = os.path.join(_tmp, "data")
os.environ["SPORTSBOT_PICKS_DIR"] = os.path.join(_tmp, "picks")
os.environ["SPORTSBOT_BOOK"] = "any"  # most tests use made-up sportsbooks; FanDuel-only tests pass book= directly
# Most tests make value bets from deliberately huge bot/market gaps, so the "something's wrong" filter is off
# here. DisagreementTests switch it on.
os.environ["SPORTSBOT_MAX_DISAGREE"] = "1.0"

from unittest import mock  # noqa: E402

from sportsbot import config  # noqa: E402
from sportsbot import elo as E  # noqa: E402
import json  # noqa: E402

from sportsbot import app_data, card, espn, news, odds, picks, tracker, tune  # noqa: E402
from sportsbot import scoring as SC  # noqa: E402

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


def odds_event(home, away, home_price, away_price, when="2026-12-05T00:30:00Z", total=None, dk_line=None):
    """Two books: FanDuel, and DraftKings paying 0.05 more on the away side (and the under), 0.05 less at home.

    total=(line, over_price, under_price) adds over/unders; dk_line gives DraftKings a different total line."""
    def book(key, title, shift):
        markets = [{"key": "h2h", "outcomes": [
            {"name": home, "price": home_price - shift}, {"name": away, "price": away_price + shift}]}]
        if total:
            line, o, u = total
            if shift and dk_line is not None:
                line = dk_line
            markets.append({"key": "totals", "outcomes": [
                {"name": "Over", "price": o - shift, "point": line}, {"name": "Under", "price": u + shift, "point": line}]})
        return {"key": key, "title": title, "markets": markets}
    return {"commence_time": when, "home_team": home, "away_team": away,
            "bookmakers": [book("fanduel", "FanDuel", 0.0), book("draftkings", "DraftKings", 0.05)]}


def scoring_season(n_days=200, seed=2):
    """Fake results where scoring is known: games involving High go high, games involving Low go low."""
    rng = random.Random(seed)
    pace = {"High": 120, "Low": 90, "Mid": 105, "Mid Two": 105}
    teams = list(pace)
    games, start = [], datetime(2026, 5, 1, tzinfo=timezone.utc)
    for d in range(n_days):
        h, a = rng.sample(teams, 2)
        mean = (pace[h] + pace[a]) / 2
        games.append({"start": (start + timedelta(days=d)).isoformat(), "home": h, "away": a,
                      "home_score": round(rng.gauss(mean, 3)), "away_score": round(rng.gauss(mean, 3)),
                      "final": True, "neutral": False})
    return games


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
        self.assertEqual(m["home_best"], (1.50, "FanDuel"))
        self.assertEqual(m["away_best"], (2.75, "DraftKings"))

    def test_fanduel_prices_only(self):
        ev = odds_event("H", "A", 1.50, 2.70)
        m = odds.summarize_market(ev, book="fanduel")
        self.assertEqual(m["away_best"], (2.70, "FanDuel"))  # DraftKings pays more, but only FanDuel counts
        self.assertEqual(m["books"], 2)  # both books still set the fair price
        m = odds.summarize_market(ev, book="betmgm")
        self.assertEqual(m["home_best"], (0.0, None))

    def test_totals_summary(self):
        t = odds.summarize_totals(odds_event("H", "A", 1.9, 1.9, total=(224.5, 1.95, 1.87)), book="fanduel")
        self.assertEqual(t["line"], 224.5)
        self.assertEqual(t["over_price"], (1.95, "FanDuel"))
        self.assertAlmostEqual(t["over_prob"] + t["under_prob"], 1.0)
        self.assertIsNone(odds.summarize_totals(odds_event("H", "A", 1.9, 1.9), book="fanduel"))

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
        # The sportsbooks' "Los Angeles Clippers" is ESPN's "LA Clippers", never the Lakers.
        nba = {"LA Clippers", "Los Angeles Lakers"}
        self.assertEqual(picks.match_team("Los Angeles Clippers", nba), "LA Clippers")
        self.assertEqual(picks.match_team("Los Angeles Clippers", {"Los Angeles Lakers"}), "Los Angeles Clippers")
        self.assertEqual(picks.match_team("Los Angeles Lakers", nba), "Los Angeles Lakers")

    def test_one_team_never_used_for_two_games(self):
        elo = E.Elo(20, 50, {"Los Angeles Lakers": 1600, "Minnesota Timberwolves": 1500, "Oklahoma City Thunder": 1700})
        ev = [odds_event("Minnesota Timberwolves", "LA Lakers", 1.9, 1.9),  # both names match the Lakers
              odds_event("Oklahoma City Thunder", "Los Angeles Lakers", 1.5, 2.6)]
        rows = picks.make_picks("nba", DAY, elo, ev)
        # The doubtful name doesn't borrow the Lakers' rating (it shows as unrated); the exact one keeps it.
        self.assertEqual({r["away"]: r["rated"] for r in rows}, {"LA Lakers": False, "Los Angeles Lakers": True})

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
        self.assertEqual((rec["moneyline"]["n"], rec["moneyline"]["wins"], rec["bets"], rec["bet_wins"]), (1, 1, 1, 1))
        self.assertAlmostEqual(rec["profit"], ps[0]["stake"] * 1.0, places=2)  # +100 odds
        self.assertIn("Value bets: 1-0", tracker.format_record(rec))


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.sc = SC.Scoring(0.08)
        for g in scoring_season():
            self.sc.update(g)

    def test_learns_scoring(self):
        high = self.sc.expected_total("High", "Mid")
        low = self.sc.expected_total("Low", "Mid")
        average = 2 * self.sc.league_avg()
        self.assertGreater(high, average + 8)
        self.assertLess(low, average - 8)
        self.assertIsNone(SC.Scoring(0.1).expected_total("A", "B"))

    def test_over_under_probabilities(self):
        self.assertAlmostEqual(SC.over_prob(224.5, 224.5, 18), 0.5, places=6)
        self.assertAlmostEqual(SC.over_prob(220, 224.5, 18) + SC.under_prob(220, 224.5, 18), 1.0, places=6)
        # a whole-number line can push, so over + under < 1
        self.assertLess(SC.over_prob(6, 6, 2.3) + SC.under_prob(6, 6, 2.3), 1.0)

    def test_roundtrip(self):
        back = SC.Scoring.from_json(self.sc.to_json(), 0.08)
        self.assertAlmostEqual(back.expected_total("High", "Low"), self.sc.expected_total("High", "Low"))


class TotalsAndParlayTests(unittest.TestCase):
    def setUp(self):
        self.elo = E.Elo(20, 50)
        self.sc = SC.Scoring(0.08)
        for g in season(300):
            self.elo.update(g)
        for g in scoring_season():
            self.sc.update(g)

    def test_under_value_when_line_too_high(self):
        # Low-scoring teams with a line far too high: the under should be the lean and a value bet.
        ev = [odds_event("Low", "Mid", 1.9, 1.9, total=(215.5, 1.91, 1.91))]
        rows = picks.make_picks("nba", DAY, self.elo, ev, scoring=self.sc)
        (tot,) = [r for r in rows if r["market"] == "total"]
        self.assertEqual(tot["pick"], "Under")
        self.assertTrue(tot["value"])
        self.assertEqual(tot["bet_on"], "Under")
        self.assertLess(tot["model_total"], 215.5)

    def test_no_totals_without_scoring_or_line(self):
        rows = picks.make_picks("nba", DAY, self.elo, [odds_event("Low", "Mid", 1.9, 1.9, total=(200.5, 1.9, 1.9))])
        self.assertEqual([r["market"] for r in rows], ["moneyline"])
        rows = picks.make_picks("nba", DAY, self.elo, [odds_event("Low", "Mid", 1.9, 1.9)], scoring=self.sc)
        self.assertEqual([r["market"] for r in rows], ["moneyline"])

    def test_parlay_is_one_winner_and_one_total_from_different_games(self):
        ev = [odds_event("Strong", "Weak", 1.60, 2.40, total=(205.5, 1.91, 1.91)),
              odds_event("Low", "Mid", 1.9, 1.9, total=(215.5, 1.91, 1.91))]
        rows = picks.make_picks("nba", DAY, self.elo, ev, scoring=self.sc)
        par = picks.build_parlay(rows)
        markets = sorted(leg["market"] for leg in par["legs"])
        self.assertEqual(markets, ["moneyline", "total"])
        games = {(leg["home"], leg["away"]) for leg in par["legs"]}
        self.assertEqual(len(games), 2)
        self.assertAlmostEqual(par["odds"], par["legs"][0]["odds"] * par["legs"][1]["odds"], places=3)
        self.assertTrue(all(leg["prob"] >= 0.5 for leg in par["legs"]))
        md = picks.render_markdown(DAY, {"nba": rows}, par)
        self.assertIn("2-pick parlay", md)
        self.assertIn("a $10 bet pays", md)
        self.assertIn("Over/unders", md)
        self.assertIn("By how much", md)
        self.assertIn("| Winner | Beats |", md)
        total_leg = next(leg for leg in par["legs"] if leg["market"] == "total")
        self.assertIn("bot predicts", total_leg["detail"])
        self.assertIn(total_leg["detail"], md)

    def test_total_detail_says_how_far_from_the_line(self):
        row = {"sport": "nhl", "line": 6.5, "model_total": 7.3}
        self.assertEqual(picks.total_detail(row), "line 6.5, bot predicts 7.3 goals: 0.8 over the line")
        row = {"sport": "nba", "line": 224.5, "model_total": 221.9}
        self.assertEqual(picks.total_detail(row), "line 224.5, bot predicts 221.9 points: 2.6 under the line")

    def test_parlay_needs_two_games(self):
        rows = picks.make_picks("nba", DAY, self.elo, [odds_event("Strong", "Weak", 1.6, 2.4)], scoring=self.sc)
        self.assertIsNone(picks.build_parlay(rows))


class AppDataTests(unittest.TestCase):
    def test_game_cards_combine_moneyline_and_total(self):
        from sportsbot import app_data
        elo, sc = E.Elo(20, 50), SC.Scoring(0.08)
        for g in season(300):
            elo.update(g)
        for g in scoring_season():
            sc.update(g)
        ev = [odds_event("Strong", "Weak", 1.60, 2.40, total=(205.5, 1.91, 1.91)),
              odds_event("Low", "Mid", 1.9, 1.9, total=(215.5, 1.91, 1.91))]
        rows = picks.make_picks("nba", DAY, elo, ev, scoring=sc)
        rec = tracker.record(rows=[], parlays=[])
        data = app_data.build(DAY, {"nba": rows}, picks.build_parlay(rows), rec)
        self.assertEqual(len(data["games"]), 2)
        g = next(g for g in data["games"] if g["home"] == "Low")
        self.assertEqual(g["moneyline"]["home"]["odds"], "-111")
        self.assertAlmostEqual(g["moneyline"]["home"]["prob"] + g["moneyline"]["away"]["prob"], 1.0, places=3)
        self.assertEqual(g["total"]["line"], 215.5)
        self.assertEqual(g["total"]["lean"], "Under")
        self.assertLess(g["total"]["gap"], 0)
        self.assertEqual(g["total"]["over"]["odds"], "-110")
        self.assertEqual(len(data["parlay"]["legs"]), 2)
        self.assertEqual(data["parlay"]["pays_on_10"], round(10 * data["parlay"]["decimal"], 2))
        import json
        json.dumps(data)  # must be valid JSON for the app


class GradingTests(unittest.TestCase):
    def setUp(self):
        for f in (tracker.history_path(), tracker.parlays_path()):
            if f.exists():
                f.unlink()

    def test_side_outcomes(self):
        g = {"home": "H", "away": "A", "home_score": 110, "away_score": 105}
        self.assertEqual(tracker.side_outcome("moneyline", "H", "", g), "win")
        self.assertEqual(tracker.side_outcome("moneyline", "A", "", g), "loss")
        self.assertEqual(tracker.side_outcome("total", "Under", "220.5", g), "win")
        self.assertEqual(tracker.side_outcome("total", "Over", "215", g), "push")

    def test_grades_totals_and_parlay(self):
        elo, sc = E.Elo(20, 50), SC.Scoring(0.08)
        for g in season(300):
            elo.update(g)
        for g in scoring_season():
            sc.update(g)
        ev = [odds_event("Strong", "Weak", 1.60, 2.40, total=(205.5, 1.91, 1.91)),
              odds_event("Low", "Mid", 1.9, 1.9, total=(215.5, 1.91, 1.91))]
        rows = picks.make_picks("nba", DAY, elo, ev, scoring=sc)
        tracker.save_picks(rows)
        par = picks.build_parlay(rows)
        tracker.save_parlay(par)
        finals = [{"home": "Strong", "away": "Weak", "home_score": 104, "away_score": 99, "final": True},
                  {"home": "Low", "away": "Mid", "home_score": 95, "away_score": 99, "final": True}]
        tracker.grade(today=DAY + timedelta(days=1), fetch_day=lambda s, d: finals if d == DAY else [])
        rec = tracker.record()
        self.assertEqual(rec["total"]["n"], 2)
        self.assertEqual(rec["moneyline"]["n"], 2)
        (p,) = tracker.read_parlays()
        legs_won = all(tracker.side_outcome(leg["market"], leg["side"], leg["line"],
                                            finals[0] if leg["home"] == "Strong" else finals[1]) == "win"
                       for leg in par["legs"])
        self.assertEqual(p["result"], "win" if legs_won else "loss")
        self.assertIn("Parlays: 1-0" if legs_won else "Parlays: 0-1", tracker.format_record(rec))

    def test_rerun_keeps_games_that_already_started(self):
        elo = E.Elo(20, 50)
        early = picks.make_picks("nba", DAY, elo, [odds_event("Strong", "Weak", 1.6, 2.4),
                                                   odds_event("Low", "Mid", 1.9, 1.9)])
        tracker.save_picks(early)
        later = picks.make_picks("nba", DAY, elo, [odds_event("Low", "Mid", 1.8, 2.0)])
        tracker.save_picks(later)
        hist = tracker.read_history()
        self.assertEqual(sorted(r["home"] for r in hist), ["Low", "Strong"])

    def test_reads_history_saved_before_totals_existed(self):
        path = tracker.history_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("date,sport,start,home,away,pick,opponent,prob,model_prob,market_prob,pick_odds,bet_on,"
                        "odds,book,ev,stake,value,rated,result,bet_result,profit\n"
                        "2026-12-04,nba,2026-12-05T00:30Z,H,A,H,A,0.6,0.6,,,,,,,0.0,False,True,,,\n")
        n = tracker.grade(today=DAY + timedelta(days=1), fetch_day=lambda s, d: [
            {"home": "H", "away": "A", "home_score": 1, "away_score": 0, "final": True}])
        self.assertEqual(n, 1)
        (r,) = tracker.read_history()
        self.assertEqual((r["market"], r["result"]), ("moneyline", "win"))


def b2b_season(n_days=500, seed=3, elo_penalty=80, pts_drop=0.06):
    """Fake NBA-style results where teams on the second night of a back-to-back play worse and score less."""
    rng = random.Random(seed)
    teams = [f"T{i}" for i in range(8)]
    strength = {t: rng.gauss(0, 4) for t in teams}  # points better than average
    last, games = {}, []
    start = datetime(2025, 1, 1, 17, 0, tzinfo=timezone.utc)  # noon Eastern
    for d in range(n_days):
        when = start + timedelta(days=d)
        playing = rng.sample(teams, 4)
        for h, a in ((playing[0], playing[1]), (playing[2], playing[3])):
            tired = {t: last.get(t) == d - 1 for t in (h, a)}
            pts = {}
            for t, o in ((h, a), (a, h)):
                mean = 105 + strength[t] - strength[o] / 2 + (1.5 if t == h else 0)
                mean -= elo_penalty / 28 * tired[t]  # roughly 28 Elo points per point of margin
                pts[t] = round(rng.gauss(mean * (1 - pts_drop * tired[t]), 9))
            if pts[h] == pts[a]:
                pts[h] += 1
            games.append({"start": when.isoformat(), "home": h, "away": a, "home_score": pts[h],
                          "away_score": pts[a], "final": True, "neutral": False})
            last[h] = last[a] = d
    return games


class FatigueTests(unittest.TestCase):
    def test_back_to_back_lowers_win_chance(self):
        elo = E.Elo(20, 50, b2b=40)
        elo.update({"start": "2026-12-03T17:00:00Z", "home": "A", "away": "C", "home_score": 100, "away_score": 100,
                    "final": True})
        fresh = elo.home_win_prob("A", "B")
        self.assertLess(elo.win_prob_on("A", "B", date(2026, 12, 4)), fresh)  # A played yesterday
        self.assertAlmostEqual(elo.win_prob_on("A", "B", date(2026, 12, 5)), fresh)  # a day of rest
        self.assertAlmostEqual(E.Elo(20, 50).win_prob_on("A", "B", DAY), 0.5715, places=3)

    def test_game_day_is_eastern(self):
        self.assertEqual(E.game_day("2026-12-05T00:30:00Z"), date(2026, 12, 4))  # 7:30 PM Eastern on the 4th

    def test_back_to_back_lowers_predicted_total(self):
        sc = SC.Scoring(0.1, b2b=0.05)
        for g in scoring_season(50):
            sc.update(g)
        last = scoring_season(50)[-1]
        day = E.game_day(last["start"]) + timedelta(days=1)
        self.assertLess(sc.expected_on(last["home"], last["away"], day), sc.expected_total(last["home"], last["away"]))

    def test_fatigue_survives_save_and_load(self):
        elo = E.Elo(20, 50, b2b=30)
        sc = SC.Scoring(0.1, b2b=0.02)
        for g in season(10):
            elo.update(g)
            sc.update(g)
        elo2 = E.Elo.from_json(elo.to_json(), 20, 50, 30)
        sc2 = SC.Scoring.from_json(sc.to_json(), 0.1, 0.02)
        self.assertEqual(elo2.fatigue.last_played, elo.fatigue.last_played)
        self.assertEqual(sc2.fatigue.last_played, sc.fatigue.last_played)
        self.assertEqual(E.saved_params(elo.to_json()), {"k": 20, "hfa": 50, "b2b": 30})


class DisagreementTests(unittest.TestCase):
    def setUp(self):
        self.elo = E.Elo(20, 50)
        self.sc = SC.Scoring(0.08)
        for g in season(300):
            self.elo.update(g)
        for g in scoring_season():
            self.sc.update(g)
        patcher = mock.patch.object(picks, "MAX_DISAGREE", 0.15)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_big_disagreement_is_flagged_not_bet(self):
        # The bot thinks Strong is a big favourite; the market calls it a coin flip. Probably news the bot lacks.
        (p,) = picks.make_picks("nba", DAY, self.elo, [odds_event("Strong", "Weak", 2.00, 1.90)])
        self.assertEqual(p["flag"], "disagree")
        self.assertFalse(p["value"])
        self.assertIn("🚩", picks.render_markdown(DAY, {"nba": [p]}))

    def test_small_disagreement_still_bets(self):
        # Even teams; the market leans 12 points less toward the home side than the bot. Close enough to trust.
        market = self.elo.home_win_prob("Mid", "Mid Two") - 0.12
        (p,) = picks.make_picks("nba", DAY, self.elo,
                                [odds_event("Mid", "Mid Two", round(0.97 / market, 2), round(0.97 / (1 - market), 2))])
        self.assertEqual(p["flag"], "")
        self.assertTrue(p["value"])

    def test_flagged_picks_stay_out_of_the_parlay(self):
        ev = [odds_event("Strong", "Weak", 2.00, 1.90, total=(205.5, 1.91, 1.91)),
              odds_event("Mid", "Mid Two", 1.9, 1.9, total=(210.5, 1.91, 1.91)),
              odds_event("Low", "High", 1.9, 1.9, total=(210.5, 1.91, 1.91))]
        rows = picks.make_picks("nba", DAY, self.elo, ev, scoring=self.sc)
        flagged = {(r["home"], r["market"]) for r in rows if r["flag"]}
        self.assertIn(("Strong", "moneyline"), flagged)
        par = picks.build_parlay(rows)
        self.assertIsNotNone(par)
        for leg in par["legs"]:
            self.assertNotIn((leg["home"], leg["market"]), flagged)


class TuningTests(unittest.TestCase):
    def tearDown(self):
        for sport in ("nba", "nhl"):
            config.tuned_path(sport).unlink(missing_ok=True)

    def test_finds_back_to_back_effect_and_saves_it(self):
        games = b2b_season()
        result = tune.run("nba", today=date(2026, 6, 1), fetch=lambda *a: games)
        p, rep = result["params"], result["report"]
        self.assertTrue(rep["wins"]["adopted"])
        self.assertGreater(p["b2b"], 0)
        self.assertTrue(rep["totals"]["adopted"])
        self.assertGreater(p["b2b_pts"], 0)
        self.assertLess(abs(p["total_sd"] - 9 * 2 ** 0.5), 3)  # two scores, each with spread 9
        self.assertEqual(config.sport_config("nba")["b2b"], p["b2b"])
        self.assertIn("NBA", tune.describe(result))

    def test_keeps_current_settings_without_a_real_improvement(self):
        games = b2b_season(elo_penalty=0, pts_drop=0)
        result = tune.tune_sport("nba", games)
        # No tiredness in this data, so no back-to-back penalty should survive the check on recent games.
        self.assertEqual((result["params"]["b2b"], result["params"]["b2b_pts"]), (0, 0))

    def test_refuses_without_enough_history(self):
        with self.assertRaises(ValueError):
            tune.tune_sport("nba", season(50))

    def test_new_settings_rebuild_saved_ratings(self):
        calls = []

        def fetch(sport, start, end):
            calls.append(start)
            return season(100)

        elo, _ = picks.load_models("nhl", today=DAY, fetch=fetch)
        self.assertEqual(len(calls), 1)
        picks.load_models("nhl", today=DAY, fetch=fetch)
        self.assertEqual(len(calls), 1)  # already up to date: nothing fetched
        path = config.tuned_path("nhl")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"params": {"b2b": 25.0}}')
        elo, _ = picks.load_models("nhl", today=DAY, fetch=fetch)
        self.assertEqual(len(calls), 2)  # settings changed: rebuilt from scratch
        self.assertEqual(elo.b2b, 25.0)
        self.assertEqual(elo.games, 100)


class FakeResponse:
    def __init__(self, status, data=None):
        self.status_code, self._data = status, data or {}
        self.ok = 200 <= status < 300
        self.text = json.dumps(self._data)

    def json(self):
        return self._data

    def raise_for_status(self):
        if not self.ok:
            raise __import__("requests").HTTPError(self.status_code)


def responses_reply(games):
    """A Responses-style answer: JSON text in output[].content[], with a cited link."""
    text = json.dumps({"games": games})
    return {"output": [{"type": "search_results", "results": [{"url": "https://example.com/injury"}]},
                       {"type": "message", "content": [{"type": "output_text", "text": "Here you go: " + text,
                                                        "annotations": [{"url": "https://example.com/b"}]}]}]}


class NewsTests(unittest.TestCase):
    def setUp(self):
        self.elo = E.Elo(20, 50)
        self.sc = SC.Scoring(0.08)
        for g in season(300):
            self.elo.update(g)
        for g in scoring_season():
            self.sc.update(g)
        self.day = DAY + timedelta(days=30)  # its own day, so the news cache doesn't leak between tests
        self.addCleanup(lambda: news.news_path(self.day).unlink(missing_ok=True))
        ev = [odds_event("Strong", "Weak", 1.60, 2.40, when="2027-01-04T00:30:00Z", total=(205.5, 1.91, 1.91)),
              odds_event("Low", "Mid", 1.9, 1.9, when="2027-01-04T00:30:00Z", total=(215.5, 1.91, 1.91)),
              odds_event("High", "Mid Two", 1.8, 2.0, when="2027-01-04T00:30:00Z", total=(225.5, 1.91, 1.91))]
        self.rows = picks.make_picks("nba", self.day, self.elo, ev, scoring=self.sc)

    def test_tries_request_forms_until_one_works(self):
        sent = []

        def post(path, body):
            sent.append((path, body))
            return FakeResponse(400) if len(sent) < 3 else FakeResponse(200, responses_reply(
                [{"n": 1, "concern": False, "summary": "No major news found."}]))

        text, urls, _ = news.ask("q", post)
        self.assertEqual(len(sent), 3)
        self.assertIn('"concern": false', text)
        self.assertEqual(urls, ["https://example.com/injury", "https://example.com/b"])
        self.assertTrue(all(b["tools"][0]["type"] == "web_search" for _, b in sent))

    def test_game_with_bad_news_is_kept_out_of_the_parlay(self):
        before = picks.build_parlay(self.rows)
        bad = next(leg for leg in before["legs"] if leg["market"] == "moneyline")
        cands = picks.parlay_candidates(self.rows)
        self.assertLessEqual(len(cands), 6)
        answers = [{"n": i, "concern": (g["home"] == bad["home"]),
                    "summary": "Star guard ruled out [1]." if g["home"] == bad["home"] else "No major news found."}
                   for i, g in enumerate(cands, 1)]
        found = news.check(self.day, cands, post=lambda p, b: FakeResponse(200, responses_reply(answers)))
        picks.apply_news(self.rows, found)
        after = picks.build_parlay(self.rows)
        self.assertNotIn(bad["home"], [leg["home"] for leg in after["legs"]])
        self.assertTrue(all(leg["news"] == "clear" for leg in after["legs"]))
        md = picks.render_markdown(self.day, {"nba": self.rows}, after)
        self.assertIn("Star guard ruled out.", md)  # citation marker removed
        self.assertIn("✅ News check", md)
        data = app_data.build(self.day, {"nba": self.rows}, after, tracker.record())
        flagged = [g for g in data["games"] if g["news"] and g["news"]["status"] == "concern"]
        self.assertEqual([g["home"] for g in flagged], [bad["home"]])

    def test_one_request_a_day(self):
        cands = picks.parlay_candidates(self.rows)
        calls = []

        def post(path, body):
            calls.append(path)
            return FakeResponse(200, responses_reply([{"n": 1, "concern": False, "summary": "Nothing."}]))

        first = news.check(self.day, cands, post=post)
        second = news.check(self.day, cands, post=post)
        self.assertEqual(len(calls), 1)
        self.assertEqual(first, second)
        self.assertEqual(sum(v["status"] == "unknown" for v in first.values()), len(cands) - 1)

    def test_failure_never_stops_the_picks(self):
        cands = picks.parlay_candidates(self.rows)
        self.assertEqual(news.check(self.day, cands, post=lambda p, b: FakeResponse(401, {"error": "bad key"})), {})
        self.assertEqual(news.check(self.day, cands, post=lambda p, b: FakeResponse(200, {"output": []}))
                         [news.game_key(cands[0])]["status"], "unknown")

    def test_each_game_gets_its_own_source(self):
        cands = picks.parlay_candidates(self.rows)[:3]
        reply = responses_reply([
            {"n": 1, "concern": True, "summary": "A out.", "source": "https://example.com/one"},
            {"n": 2, "concern": True, "summary": "B out."},
            {"n": 3, "concern": False, "summary": "No major news found.", "source": "https://example.com/three"}])
        found = news.check(self.day, cands, post=lambda p, b: FakeResponse(200, reply))
        got = [found[news.game_key(g)]["sources"] for g in cands]
        # Game 2 has news but no source of its own, and two games had news, so no guessed link.
        self.assertEqual(got, [["https://example.com/one"], [], ["https://example.com/three"]])

    def test_no_key_means_no_request(self):
        news.news_path(self.day).unlink(missing_ok=True)
        with mock.patch.object(news, "API_KEY", ""), mock.patch.object(news, "_post") as post:
            self.assertEqual(news.check(self.day, picks.parlay_candidates(self.rows)), {})
            post.assert_not_called()


class LateNewsTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 5, 23, 13, tzinfo=timezone.utc)
        self.addCleanup(lambda: news.news_path(date(2026, 12, 5), self.now).unlink(missing_ok=True))
        leg = lambda h, a, start: {"sport": "nba", "home": h, "away": a, "start": start, "desc": h}  # noqa: E731
        self.data = {
            "date": "2026-12-05",
            "parlay": {"legs": [leg("Late", "L2", "2026-12-06T00:30:00Z"), leg("Early", "E2", "2026-12-05T23:00:00Z")]},
            "games": [{"sport": "nba", "home": "Late", "away": "L2", "start": "2026-12-06T00:30:00Z",
                       "moneyline": None, "total": None},
                      {"sport": "nba", "home": "Early", "away": "E2", "start": "2026-12-05T23:00:00Z",
                       "moneyline": None, "total": None},
                      {"sport": "nba", "home": "Value", "away": "V2", "start": "2026-12-06T02:00:00Z",
                       "moneyline": {"value": {"side": "Value"}}, "total": None},
                      {"sport": "nba", "home": "Other", "away": "O2", "start": "2026-12-06T02:00:00Z",
                       "moneyline": {"value": None}, "total": None}],
        }

    def test_checks_upcoming_parlay_and_value_games_only(self):
        asked = []

        def post(path, body):
            asked.append(body["input"])
            return FakeResponse(200, responses_reply([
                {"n": 1, "concern": True, "summary": "Starting center ruled out."},
                {"n": 2, "concern": False, "summary": "No major news found."}]))

        results = news.late_check(self.data, self.now, post=post)
        self.assertEqual(len(asked), 1)
        self.assertIn("last 12 hours", asked[0])
        self.assertIn("L2 at Late", asked[0])
        self.assertIn("V2 at Value", asked[0])
        self.assertNotIn("Early", asked[0])  # already started
        self.assertNotIn("Other", asked[0])  # not a bet
        self.assertEqual(len(results), 2)
        late_leg = self.data["parlay"]["legs"][0]["late_news"]
        self.assertEqual((late_leg["status"], late_leg["checked"]), ("concern", self.now.isoformat()))
        self.assertNotIn("late_news", self.data["parlay"]["legs"][1])
        self.assertEqual(self.data["games"][2]["late_news"]["status"], "clear")

    def test_nothing_to_check_makes_no_request(self):
        later = datetime(2026, 12, 6, 5, 0, tzinfo=timezone.utc)  # every game has started
        self.assertEqual(news.late_check(self.data, later, post=lambda *a: self.fail("asked")), {})


class PriceCompareTests(unittest.TestCase):
    BOOKS = "fanduel,draftkings"

    def test_best_price_from_either_book(self):
        m = odds.summarize_market(odds_event("H", "A", 1.50, 2.70), book=self.BOOKS)
        self.assertEqual(m["home_best"], (1.50, "FanDuel"))
        self.assertEqual(m["away_best"], (2.75, "DraftKings"))
        self.assertEqual(m["by_book"], {"FanDuel": {"H": 1.50, "A": 2.70}, "DraftKings": {"H": 1.45, "A": 2.75}})

    def test_totals_use_main_books_line(self):
        t = odds.summarize_totals(odds_event("H", "A", 1.9, 1.9, total=(224.5, 1.95, 1.87)), book=self.BOOKS)
        self.assertEqual((t["line"], t["under_price"][1]), (224.5, "DraftKings"))
        self.assertAlmostEqual(t["under_price"][0], 1.92)
        # DraftKings on another line: shown, but not used for the best price.
        t = odds.summarize_totals(odds_event("H", "A", 1.9, 1.9, total=(224.5, 1.95, 1.87), dk_line=225.5),
                                  book=self.BOOKS)
        self.assertEqual((t["line"], t["under_price"]), (224.5, (1.87, "FanDuel")))
        self.assertEqual(t["by_book"]["DraftKings"]["line"], 225.5)

    def test_parlay_placed_at_the_book_paying_more_and_shown(self):
        elo, sc = E.Elo(20, 50), SC.Scoring(0.08)
        for g in season(300):
            elo.update(g)
        for g in scoring_season():
            sc.update(g)
        ev = [odds_event("Strong", "Weak", 1.60, 2.40, total=(205.5, 1.91, 1.91)),
              odds_event("Low", "Mid", 1.9, 1.9, total=(215.5, 1.91, 1.91))]
        rows = picks.make_picks("nba", DAY, elo, ev, scoring=sc)
        for r in rows:  # the module default book is "any" in tests; give the rows both books' prices
            src = odds.summarize_market if r["market"] == "moneyline" else odds.summarize_totals
            e = next(x for x in ev if x["home_team"] == r["home"])
            r["prices"] = src(e, book=self.BOOKS)["by_book"]
        par = picks.build_parlay(rows)
        self.assertIn(par["book"], ("FanDuel", "DraftKings"))
        self.assertEqual(set(par["by_book"]), {"FanDuel", "DraftKings"})
        self.assertEqual(par["odds"], max(par["by_book"].values()))
        md = picks.render_markdown(DAY, {"nba": rows}, par)
        self.assertIn(f"Place it at **{par['book']}**", md)
        self.assertRegex(md, r"\| -?\+?\d+ (FD|DK) \((FD|DK) ")  # e.g. "| -167 FD (DK -182)"
        data = app_data.build(DAY, {"nba": rows}, par, tracker.record())
        ml = next(g for g in data["games"] if g["home"] == "Strong")["moneyline"]
        self.assertEqual([b["book"] for b in ml["away"]["books"]], ["DraftKings", "FanDuel"])
        self.assertTrue(ml["away"]["books"][0]["best"])
        self.assertEqual(len(data["parlay"]["other_books"]), 1)


class LiveGameTests(unittest.TestCase):
    def test_price_of_one_is_ignored_not_a_crash(self):
        ev = odds_event("H", "A", 1.0, 15.0)  # in play, all but decided
        self.assertIsNone(odds.summarize_market(ev, book="fanduel,draftkings"))
        self.assertEqual(odds.american(1.0), "–")
        tot = odds_event("H", "A", 1.9, 1.9, total=(5.5, 1.0, 12.0))
        self.assertIsNone(odds.summarize_totals(tot, book="fanduel"))

    def test_games_already_started_are_skipped(self):
        elo = E.Elo(20, 50)
        ev = [odds_event("Strong", "Weak", 1.6, 2.4, when="2026-12-04T18:00:00Z"),
              odds_event("Mid", "Mid Two", 1.9, 1.9, when="2026-12-05T00:30:00Z")]
        now = datetime(2026, 12, 4, 20, 0, tzinfo=timezone.utc)
        rows = picks.make_picks("nba", DAY, elo, ev, now=now)
        self.assertEqual([r["home"] for r in rows], ["Mid"])


class CardTests(unittest.TestCase):
    def data(self, parlay=True):
        legs = [{"sport": "ncaab", "desc": "Tennessee Volunteers to win", "game": "NC State at Tennessee", "odds": "-213",
                 "prob": 0.69, "home": "Tennessee"},
                {"sport": "nfl", "desc": "Over 36.5 (Texans @ Steelers)", "game": "Texans at Steelers", "odds": "-105",
                 "prob": 0.55, "home": "Steelers"}]
        return {"date": "2026-12-06",
                "parlay": {"legs": legs, "odds": "+187", "pays_on_10": 28.66, "book": "FanDuel"} if parlay else None,
                "games": [{"sport": "nba", "home": "Wolves", "away": "Clippers", "moneyline": {
                    "value": {"desc": "Clippers to win", "odds": "+150", "prob": 0.45, "ev": 0.12}}, "total": None},
                          {"sport": "nfl", "home": "Steelers", "away": "Texans", "moneyline": None, "total": {
                              "value": {"desc": "Over 36.5 (Texans @ Steelers)", "odds": "-105", "prob": .55, "ev": .07}}}],
                "record": {"winners": {"n": 18, "wins": 16}, "totals": {"n": 14, "wins": 10},
                           "parlays": {"n": 1, "wins": 0}}}

    def test_card_shows_parlay_value_plays_and_real_record(self):
        page = card.build_html(self.data())
        for text in ("Sunday, December 6", "Tennessee Volunteers to win", "+187", "$28.66", "at FanDuel",
                     "Clippers to win", "16–2", "10–4", "0–1", "1-800-GAMBLER"):
            self.assertIn(text, page)
        self.assertEqual(page.count("Over 36.5"), 1)  # a value play already in the parlay isn't repeated

    def test_card_without_a_parlay(self):
        self.assertIn("No parlay today", card.build_html(self.data(parlay=False)))


if __name__ == "__main__":
    unittest.main()


def spread_season(n_games=1200, seed=5, line="fair"):
    """Fake basketball results where each team's true strength in points is known, with a sportsbook spread.

    line="fair": the spread is the true expected margin (can't be beaten). line="zero": every game is a pick'em
    (easy to beat by backing the stronger team)."""
    rng = random.Random(seed)
    strength = {f"Team {i}": s for i, s in enumerate((-12, -8, -4, -1, 1, 4, 8, 12))}
    teams = list(strength)
    games, start = [], datetime(2024, 11, 1, tzinfo=timezone.utc)
    for n in range(n_games):
        h, a = rng.sample(teams, 2)
        expected = strength[h] - strength[a] + 3
        margin = round(rng.gauss(expected, 10)) or 1
        base = round(rng.gauss(105, 6))
        games.append({"start": (start + timedelta(hours=8 * n)).isoformat(), "home": h, "away": a,
                      "home_score": base + max(margin, 0), "away_score": base + max(-margin, 0),
                      "final": True, "neutral": False,
                      "home_line": -round(expected * 2) / 2 if line == "fair" else 0.0})
    return games


class SpreadTests(unittest.TestCase):
    PARAMS = {"k": 20, "hfa": 70, "b2b": 0, "alpha": 0.08, "b2b_pts": 0}

    def test_reads_espn_spread(self):
        def comp(details=None, **odds):
            o = dict(odds)
            if details is not None:
                o["details"] = details
            return {"odds": [o]}
        home = {"team": {"abbreviation": "BOS"}}
        away = {"team": {"abbreviation": "NY"}}
        self.assertEqual(espn.home_line(comp("BOS -6.5"), home, away), -6.5)
        self.assertEqual(espn.home_line(comp("NY -3"), home, away), 3.0)
        self.assertEqual(espn.home_line(comp("EVEN"), home, away), 0.0)
        self.assertEqual(espn.home_line(comp(spread=4.5, awayTeamOdds={"favorite": True}), home, away), 4.5)
        self.assertIsNone(espn.home_line({}, home, away))

    def test_cover_chances(self):
        from sportsbot import spreads
        home, away = spreads.cover_probs(10.0, -6.5, 12.0)  # bot expects home by 10; line home -6.5
        self.assertGreater(home, 0.5)
        self.assertAlmostEqual(home + away, 1.0, places=6)  # half-point line: no push
        home, away = spreads.cover_probs(3.0, -3.0, 12.0)  # whole-number line: a push takes a slice
        self.assertLess(home + away, 1.0)

    def _run(self, line):
        from sportsbot import spreads
        games = spread_season(line=line)
        return spreads.backtest(games, self.PARAMS, tune._split(len(games)))

    def test_beats_a_lazy_line(self):
        result = self._run("zero")
        self.assertTrue(result["enabled"])
        self.assertGreater(result["report"]["recent"]["win_share"], 0.6)

    def test_cannot_beat_a_fair_line(self):
        result = self._run("fair")
        self.assertFalse(result["enabled"])
        miss = result["report"]["avg_miss_recent"]
        self.assertGreaterEqual(miss["bot"], miss["sportsbook"] - 0.5)

    def test_tuning_saves_the_spread_test(self):
        from sportsbot import spreads
        games = spread_season(line="zero")
        result = tune.tune_sport("nba", games)
        self.assertIn("spread", result["params"])
        self.assertTrue(result["params"]["spread"]["enabled"])
        text = tune.describe(result)
        self.assertIn("PASSED", text)
        self.assertIn("Spreads (NBA)", text)
        self.assertNotIn("spread", tune.tune_sport("nhl", games)["params"])
        self.assertIn("nba", spreads.SPREAD_SPORTS)


class SpreadLineLookupTests(unittest.TestCase):
    def test_reads_spread_from_game_page(self):
        page = {"header": {"competitions": [{"competitors": [
                    {"homeAway": "home", "team": {"abbreviation": "DAL"}},
                    {"homeAway": "away", "team": {"abbreviation": "SEA"}}]}]},
                "pickcenter": [{"details": "SEA -3.5", "spread": 3.5}]}
        self.assertEqual(espn.summary_line(page), 3.5)
        self.assertIsNone(espn.summary_line({}))

    def test_fill_lines_caches_and_gives_up_when_there_are_none(self):
        calls = []

        class Session:
            def get(self, url, params=None, timeout=None):
                calls.append(params["event"])
                return FakeResponse(200, {"header": {"competitions": [{"competitors": [
                    {"homeAway": "home", "team": {"abbreviation": "H"}},
                    {"homeAway": "away", "team": {"abbreviation": "A"}}]}]}, "pickcenter": []})

        games = [{"id": f"x{i}"} for i in range(100)]
        self.assertEqual(espn.fill_lines("nba", games, Session(), probe=10, log=lambda m: None), 0)
        self.assertEqual(len(calls), 11)  # 10 probes, plus one more to describe the page in the log
        espn.fill_lines("nba", games[-5:], Session(), probe=10, log=lambda m: None)
        self.assertEqual(len(calls), 12)  # the 5 lines come from the cache; only the log description is new
