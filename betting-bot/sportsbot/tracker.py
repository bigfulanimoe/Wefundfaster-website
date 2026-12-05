"""Save picks, grade them against final scores, and report the running record."""
import csv
import math
from datetime import date, timedelta

from . import espn
from .config import PICKS_DIR

FIELDS = ["date", "sport", "start", "home", "away", "pick", "opponent", "prob", "model_prob", "market_prob",
          "pick_odds", "bet_on", "odds", "book", "ev", "stake", "value", "rated", "result", "bet_result", "profit"]


def history_path():
    return PICKS_DIR / "history.csv"


def read_history():
    path = history_path()
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def write_history(rows):
    path = history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def save_picks(picks):
    """Add today's picks, replacing any earlier run for the same date and sport."""
    keys = {(p["date"], p["sport"]) for p in picks}
    rows = [r for r in read_history() if (r["date"], r["sport"]) not in keys]
    rows += [{**p, "result": "", "bet_result": "", "profit": ""} for p in picks]
    rows.sort(key=lambda r: (r["date"], r["sport"], r["start"]))
    write_history(rows)


def _outcome(team, game):
    if game["home_score"] == game["away_score"]:
        return "push"
    home_won = game["home_score"] > game["away_score"]
    return "win" if (team == game["home"]) == home_won else "loss"


def grade(today=None, fetch_day=espn.fetch_day):
    """Fill in results for ungraded picks from before today. Returns how many were graded."""
    today = today or date.today()
    rows = read_history()
    finals = {}
    graded = 0
    for r in rows:
        if r["result"] or r["date"] >= today.isoformat():
            continue
        d = date.fromisoformat(r["date"])
        key = (r["sport"], d)
        if key not in finals:
            games = []
            for offset in (0, 1):  # late games can fall on the next UTC/ESPN date
                try:
                    games += fetch_day(r["sport"], d + timedelta(days=offset))
                except Exception as exc:  # network trouble: try again next run
                    print(f"  could not fetch {r['sport']} {d + timedelta(days=offset)}: {exc}")
            finals[key] = [g for g in games if g["final"]]
        game = next((g for g in finals[key] if g["home"] == r["home"] and g["away"] == r["away"]), None)
        if game is None:
            if (today - d).days > 3:
                r["result"] = "void"  # postponed or not found
            continue
        r["result"] = _outcome(r["pick"], game)
        if r["value"] == "True" and r["bet_on"]:
            stake, price = float(r["stake"]), float(r["odds"])
            out = _outcome(r["bet_on"], game)
            r["bet_result"] = out
            r["profit"] = round(stake * (price - 1) if out == "win" else -stake if out == "loss" else 0.0, 2)
        graded += 1
    write_history(rows)
    return graded


def record(rows=None):
    """Summary numbers for every graded pick and for the value bets."""
    rows = read_history() if rows is None else rows
    done = [r for r in rows if r["result"] in ("win", "loss")]
    out = {"picks": len(done), "pick_wins": sum(r["result"] == "win" for r in done)}

    # Log loss: lower is better. Compare our blended probability against the market's alone.
    def ll(p, won):
        p = min(max(p, 1e-6), 1 - 1e-6)
        return -math.log(p if won else 1 - p)

    with_mkt = [r for r in done if r["market_prob"]]
    if with_mkt:
        out["logloss_bot"] = sum(ll(float(r["prob"]), r["result"] == "win") for r in with_mkt) / len(with_mkt)
        out["logloss_market"] = sum(ll(float(r["market_prob"]), r["result"] == "win") for r in with_mkt) / len(with_mkt)
        out["logloss_n"] = len(with_mkt)

    bets = [r for r in rows if r["bet_result"] in ("win", "loss", "push")]
    staked = sum(float(r["stake"]) for r in bets)
    profit = sum(float(r["profit"]) for r in bets)
    out.update(bets=len(bets), bet_wins=sum(r["bet_result"] == "win" for r in bets),
               bet_losses=sum(r["bet_result"] == "loss" for r in bets),
               staked=round(staked, 2), profit=round(profit, 2), roi=(profit / staked) if staked else 0.0)
    return out


def format_record(rec):
    lines = []
    if rec["picks"]:
        lines.append(f"Straight-up picks: {rec['pick_wins']}-{rec['picks'] - rec['pick_wins']} "
                     f"({rec['pick_wins'] / rec['picks']:.1%})")
    else:
        lines.append("Straight-up picks: none graded yet")
    if "logloss_bot" in rec:
        verdict = "better than" if rec["logloss_bot"] < rec["logloss_market"] else "NOT better than"
        lines.append(f"Probability accuracy over {rec['logloss_n']} games (log loss, lower is better): "
                     f"bot {rec['logloss_bot']:.4f} vs market {rec['logloss_market']:.4f}. The bot is {verdict} the market.")
    if rec["bets"]:
        lines.append(f"Value bets: {rec['bet_wins']}-{rec['bet_losses']}, staked ${rec['staked']:,.2f}, "
                     f"profit ${rec['profit']:+,.2f}, ROI {rec['roi']:+.1%}")
    else:
        lines.append("Value bets: none graded yet")
    if rec["bets"] < 300:
        lines.append(f"(Only {rec['bets']} bets so far: results are mostly luck until you have several hundred.)")
    return "\n".join(lines)
