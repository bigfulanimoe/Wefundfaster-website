"""Turn ratings and market odds into daily picks."""
import difflib
import os
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from . import espn, odds
from .config import (BANKROLL, DATA_DIR, KELLY_FRACTION, MAX_STAKE_PCT, MIN_EV, MODEL_WEIGHT, SPORTS)
from .elo import Elo

TZ = ZoneInfo(os.environ.get("SPORTSBOT_TZ", "America/New_York"))


# ---------- ratings ----------

def ratings_path(sport):
    return DATA_DIR / "ratings" / f"{sport}.json"


def load_ratings(sport, today=None, fetch=None):
    """Load saved ratings and bring them up to date with every finished game through yesterday."""
    cfg = SPORTS[sport]
    fetch = fetch or espn.fetch_range
    today = today or datetime.now(TZ).date()
    path = ratings_path(sport)
    through_file = path.with_suffix(".through")

    if path.exists() and through_file.exists():
        elo = Elo.from_json(path.read_text(), cfg["k"], cfg["hfa"])
        start = date.fromisoformat(through_file.read_text().strip()) + timedelta(days=1)
    else:
        elo = Elo(cfg["k"], cfg["hfa"])
        start = today - timedelta(days=cfg["history_days"])

    end = today - timedelta(days=1)
    if start <= end:
        games = sorted(fetch(sport, start, end), key=lambda g: g.get("start") or "")
        for g in games:
            elo.update(g)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(elo.to_json())
        through_file.write_text(end.isoformat())
    return elo


# ---------- helpers ----------

def _norm(name):
    return re.sub(r"[^a-z0-9 ]", "", name.lower().replace("&", "and")).strip()


def match_team(name, known):
    """Map a bookmaker team name onto the ESPN name used in the ratings."""
    lookup = {_norm(k): k for k in known}
    n = _norm(name)
    if n in lookup:
        return lookup[n]
    close = difflib.get_close_matches(n, lookup.keys(), n=1, cutoff=0.8)
    return lookup[close[0]] if close else name


def kelly_stake(prob, decimal_odds, bankroll=BANKROLL):
    if decimal_odds <= 1:
        return 0.0
    full = (prob * decimal_odds - 1) / (decimal_odds - 1)
    if full <= 0:
        return 0.0
    return round(min(full * KELLY_FRACTION, MAX_STAKE_PCT) * bankroll, 2)


def blend(model_p, market_p, weight=MODEL_WEIGHT):
    if market_p is None:
        return model_p
    return weight * model_p + (1 - weight) * market_p


def _local_day(iso_ts):
    return datetime.fromisoformat(iso_ts.replace("Z", "+00:00")).astimezone(TZ).date()


# ---------- picks ----------

def make_picks(sport, day=None, elo=None, odds_events=None, schedule=None):
    """One pick per game on `day`: the side the blended model favours, with value-bet details.

    `odds_events` / `schedule` can be passed in (used by tests); otherwise they are fetched.
    """
    day = day or datetime.now(TZ).date()
    elo = elo or load_ratings(sport, today=day)
    known = set(elo.ratings)
    if odds_events is None:
        odds_events = odds.fetch_odds(sport)

    games = []
    for ev in odds_events:
        if _local_day(ev["commence_time"]) != day:
            continue
        mkt = odds.summarize_market(ev)
        games.append({
            "start": ev["commence_time"],
            "home": match_team(ev["home_team"], known),
            "away": match_team(ev["away_team"], known),
            "neutral": False,
            "market": mkt,
        })

    if not games:  # no odds key or no lines posted: fall back to the ESPN schedule, model only
        if schedule is None:
            schedule = espn.fetch_day(sport, day)
        games = [{**g, "market": None} for g in schedule if not g["final"]]

    picks = []
    for g in games:
        home, away, mkt = g["home"], g["away"], g["market"]
        p_home_model = elo.home_win_prob(home, away, g["neutral"])
        p_home_mkt = mkt["home_prob"] if mkt else None
        p_home = blend(p_home_model, p_home_mkt)

        side_home = p_home >= 0.5
        pick, opp = (home, away) if side_home else (away, home)
        prob = p_home if side_home else 1 - p_home
        model_p = p_home_model if side_home else 1 - p_home_model
        market_p = None if mkt is None else (p_home_mkt if side_home else 1 - p_home_mkt)

        row = {
            "date": day.isoformat(), "sport": sport, "start": g["start"], "home": home, "away": away,
            "pick": pick, "opponent": opp, "prob": round(prob, 4), "model_prob": round(model_p, 4),
            "market_prob": "" if market_p is None else round(market_p, 4),
            "odds": "", "book": "", "ev": "", "stake": 0.0, "value": False,
            "rated": home in known and away in known,
        }

        row["bet_on"] = ""
        row["pick_odds"] = ""
        if mkt:
            # Check both sides: an underdog can be the better bet even when it isn't the predicted winner.
            sides = [(home, p_home, *mkt["home_best"]), (away, 1 - p_home, *mkt["away_best"])]
            row["pick_odds"] = (sides[0] if side_home else sides[1])[2]
            team, p, price, book = max(sides, key=lambda s: s[1] * s[2])
            ev_ = p * price - 1
            if ev_ >= MIN_EV and row["rated"]:
                row.update(value=True, bet_on=team, odds=price, book=book, ev=round(ev_, 4),
                           stake=kelly_stake(p, price))
            else:
                _, _, price, book = sides[0] if side_home else sides[1]
                row.update(odds=price, book=book, ev=round(prob * price - 1, 4))
        picks.append(row)

    picks.sort(key=lambda r: (not r["value"], -r["prob"]))
    return picks


def render_markdown(day, by_sport):
    lines = [f"# Picks for {day:%A, %B %d, %Y}", ""]
    lines.append(f"_Model weight {MODEL_WEIGHT:.0%} vs. market; value bets need EV ≥ {MIN_EV:.0%}; "
                 f"stakes are {KELLY_FRACTION:g}× Kelly on a ${BANKROLL:,.0f} bankroll, capped at {MAX_STAKE_PCT:.0%}._")
    lines.append("")
    for sport, picks in by_sport.items():
        lines.append(f"## {sport.upper()}")
        if not picks:
            lines += ["No games.", ""]
            continue
        value = [p for p in picks if p["value"]]
        if value:
            lines.append("**Value bets**")
            lines.append("")
            lines.append("| Bet | vs | Win prob | Best odds | Book | EV | Stake |")
            lines.append("|---|---|---|---|---|---|---|")
            for p in value:
                opp = p["away"] if p["bet_on"] == p["home"] else p["home"]
                prob = p["prob"] if p["bet_on"] == p["pick"] else round(1 - p["prob"], 4)
                lines.append(f"| {p['bet_on']} | {opp} | {prob:.1%} | {odds.american(p['odds'])} | "
                             f"{p['book']} | {p['ev']:+.1%} | ${p['stake']:.2f} |")
            lines.append("")
        lines.append("**Every game: predicted winner**")
        lines.append("")
        lines.append("| Winner | over | Win prob | Model | Market | Odds |")
        lines.append("|---|---|---|---|---|---|")
        for p in picks:
            mk = f"{p['market_prob']:.1%}" if p["market_prob"] != "" else "–"
            od = odds.american(p["pick_odds"]) if p["pick_odds"] else "–"
            flag = "" if p["rated"] else " ⚠"
            lines.append(f"| {p['pick']}{flag} | {p['opponent']} | {p['prob']:.1%} | {p['model_prob']:.1%} | {mk} | {od} |")
        lines.append("")
    lines.append("⚠ = a team has no rating yet, so the model is guessing. "
                 "Odds move; check the price before betting. Bet only what you can afford to lose.")
    return "\n".join(lines) + "\n"
