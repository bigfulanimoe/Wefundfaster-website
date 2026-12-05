"""Save picks and parlays, grade them against final scores, and report the running record."""
import csv
import json
import math
from datetime import date, timedelta

from . import espn
from .config import PICKS_DIR

FIELDS = ["date", "sport", "start", "home", "away", "market", "line", "pick", "opponent", "prob", "model_prob",
          "market_prob", "model_total", "pick_odds", "bet_on", "bet_prob", "odds", "book", "ev", "stake", "value",
          "rated", "flag", "news", "result", "bet_result", "profit"]
PARLAY_FIELDS = ["date", "legs", "odds", "prob", "ev", "book", "result", "profit"]
PARLAY_STAKE = 10.0


def history_path():
    return PICKS_DIR / "history.csv"


def parlays_path():
    return PICKS_DIR / "parlays.csv"


def _read(path):
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def _write(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def read_history():
    rows = _read(history_path())
    for r in rows:  # rows saved before over/unders existed lack the newer columns, and are moneylines
        for f in FIELDS:
            r.setdefault(f, "")
        r["market"] = r["market"] or "moneyline"
    return rows


def write_history(rows):
    _write(history_path(), FIELDS, rows)


def _key(r):
    return (r["date"], r["sport"], r["home"], r["away"], r.get("market") or "moneyline")


def save_picks(picks):
    """Add picks, replacing earlier picks for the same game and bet type.

    Picks from an earlier run for games not in this run (e.g. games that had already started) are kept.
    """
    new = {_key(p) for p in picks}
    rows = [r for r in read_history() if _key(r) not in new]
    rows += [{**p, "result": "", "bet_result": "", "profit": ""} for p in picks]
    rows.sort(key=lambda r: (r["date"], r["sport"], r["start"], r["market"]))
    write_history(rows)


def save_parlay(parlay):
    """Store the day's parlay, replacing an earlier one for the same day unless that one is already graded."""
    rows = [r for r in _read(parlays_path()) if r["date"] != parlay["date"] or r["result"]]
    if any(r["date"] == parlay["date"] for r in rows):
        return
    rows.append({"date": parlay["date"], "legs": json.dumps(parlay["legs"]), "odds": parlay["odds"],
                 "prob": parlay["prob"], "ev": parlay["ev"], "book": parlay.get("book") or "", "result": "",
                 "profit": ""})
    rows.sort(key=lambda r: r["date"])
    _write(parlays_path(), PARLAY_FIELDS, rows)


def read_parlays():
    return _read(parlays_path())


def side_outcome(market, side, line, game):
    """'win', 'loss' or 'push' for one side of a bet, given the final score."""
    hs, as_ = game["home_score"], game["away_score"]
    if market == "total":
        total, line = hs + as_, float(line)
        if total == line:
            return "push"
        return "win" if (total > line) == (side == "Over") else "loss"
    if hs == as_:
        return "push"
    return "win" if (side == game["home"]) == (hs > as_) else "loss"


class _Finals:
    """Final scores by sport and date, fetched once each."""

    def __init__(self, fetch_day):
        self.fetch_day, self.cache = fetch_day, {}

    def find(self, sport, day, home, away):
        key = (sport, day)
        if key not in self.cache:
            games = []
            for offset in (0, 1):  # late games can fall on the next UTC/ESPN date
                try:
                    games += self.fetch_day(sport, day + timedelta(days=offset))
                except Exception as exc:  # network trouble: try again next run
                    print(f"  could not fetch {sport} {day + timedelta(days=offset)}: {exc}")
            self.cache[key] = [g for g in games if g["final"]]
        return next((g for g in self.cache[key] if g["home"] == home and g["away"] == away), None)


def grade(today=None, fetch_day=espn.fetch_day):
    """Fill in results for ungraded picks and parlays from before today. Returns how many picks were graded."""
    today = today or date.today()
    finals = _Finals(fetch_day)
    rows = read_history()
    graded = 0
    for r in rows:
        if r["result"] or r["date"] >= today.isoformat():
            continue
        d = date.fromisoformat(r["date"])
        game = finals.find(r["sport"], d, r["home"], r["away"])
        if game is None:
            if (today - d).days > 3:
                r["result"] = "void"  # postponed or not found
            continue
        r["result"] = side_outcome(r["market"], r["pick"], r["line"], game)
        if r["value"] == "True" and r["bet_on"]:
            stake, price = float(r["stake"]), float(r["odds"])
            out = side_outcome(r["market"], r["bet_on"], r["line"], game)
            r["bet_result"] = out
            r["profit"] = round(stake * (price - 1) if out == "win" else -stake if out == "loss" else 0.0, 2)
        graded += 1
    write_history(rows)

    parlays = read_parlays()
    for p in parlays:
        if p["result"] or p["date"] >= today.isoformat():
            continue
        d = date.fromisoformat(p["date"])
        outcomes, price = [], 1.0
        for leg in json.loads(p["legs"]):
            game = finals.find(leg["sport"], d, leg["home"], leg["away"])
            if game is None:
                outcomes.append("void" if (today - d).days > 3 else None)
                continue
            out = side_outcome(leg["market"], leg["side"], leg["line"], game)
            outcomes.append(out)
            if out == "win":
                price *= float(leg["odds"])
        if None in outcomes:
            continue  # a game isn't final yet
        if "loss" in outcomes:
            p["result"], p["profit"] = "loss", -PARLAY_STAKE
        elif "win" in outcomes:  # pushed or void legs drop out, like at the sportsbook
            p["result"], p["profit"] = "win", round(PARLAY_STAKE * (price - 1), 2)
        else:
            p["result"], p["profit"] = "push", 0.0
    if parlays:
        _write(parlays_path(), PARLAY_FIELDS, parlays)
    return graded


def record(rows=None, parlays=None):
    """Summary numbers for straight-up picks, over/unders, value bets and parlays."""
    rows = read_history() if rows is None else rows
    parlays = read_parlays() if parlays is None else parlays

    def ll(p, won):  # log loss: lower is better
        p = min(max(p, 1e-6), 1 - 1e-6)
        return -math.log(p if won else 1 - p)

    out = {}
    for market in ("moneyline", "total"):
        done = [r for r in rows if r.get("market", "moneyline") == market and r["result"] in ("win", "loss")]
        m = {"n": len(done), "wins": sum(r["result"] == "win" for r in done)}
        with_mkt = [r for r in done if r["market_prob"]]
        if with_mkt:
            m["logloss_bot"] = sum(ll(float(r["prob"]), r["result"] == "win") for r in with_mkt) / len(with_mkt)
            m["logloss_market"] = sum(ll(float(r["market_prob"]), r["result"] == "win") for r in with_mkt) / len(with_mkt)
            m["logloss_n"] = len(with_mkt)
        out[market] = m

    bets = [r for r in rows if r["bet_result"] in ("win", "loss", "push")]
    staked = sum(float(r["stake"]) for r in bets)
    profit = sum(float(r["profit"]) for r in bets)
    out.update(bets=len(bets), bet_wins=sum(r["bet_result"] == "win" for r in bets),
               bet_losses=sum(r["bet_result"] == "loss" for r in bets),
               staked=round(staked, 2), profit=round(profit, 2), roi=(profit / staked) if staked else 0.0)

    done = [p for p in parlays if p["result"] in ("win", "loss")]
    out["parlays"] = {"n": len(done), "wins": sum(p["result"] == "win" for p in done),
                      "profit": round(sum(float(p["profit"]) for p in done), 2)}
    return out


def format_record(rec):
    lines = []
    for market, label in (("moneyline", "Winners picked"), ("total", "Over/unders picked")):
        m = rec[market]
        if m["n"]:
            lines.append(f"{label}: {m['wins']}-{m['n'] - m['wins']} ({m['wins'] / m['n']:.1%})")
        else:
            lines.append(f"{label}: none graded yet")
        if "logloss_bot" in m:
            verdict = "better than" if m["logloss_bot"] < m["logloss_market"] else "NOT better than"
            lines.append(f"  Accuracy over {m['logloss_n']} games (log loss, lower is better): bot "
                         f"{m['logloss_bot']:.4f} vs market {m['logloss_market']:.4f}. The bot is {verdict} the market.")
    if rec["bets"]:
        lines.append(f"Value bets: {rec['bet_wins']}-{rec['bet_losses']}, staked ${rec['staked']:,.2f}, "
                     f"profit ${rec['profit']:+,.2f}, ROI {rec['roi']:+.1%}")
    else:
        lines.append("Value bets: none graded yet")
    p = rec["parlays"]
    if p["n"]:
        lines.append(f"Parlays: {p['wins']}-{p['n'] - p['wins']}, profit ${p['profit']:+,.2f} at "
                     f"${PARLAY_STAKE:.0f} each")
    else:
        lines.append("Parlays: none graded yet")
    if rec["bets"] < 300:
        lines.append(f"(Only {rec['bets']} value bets so far: results are mostly luck until you have several hundred.)")
    return "\n".join(lines)
