"""The data file the picks app reads: today's games with odds, the parlay and the record."""
import json
from datetime import datetime, timezone

from . import odds
from .config import BOOK
from .picks import describe, total_detail, unit


def _num(v):
    return None if v in ("", None) else float(v)


def _american(v):
    v = _num(v)
    return odds.american(v) if v and v > 1 else None


def game_cards(picks):
    """One entry per game, with its moneyline and over/under side by side."""
    games = {}
    for r in picks:
        key = (r["sport"], r["home"], r["away"])
        g = games.setdefault(key, {
            "id": f"{r['sport']}-{r['away']}-at-{r['home']}".lower().replace(" ", "-").replace(".", ""),
            "sport": r["sport"], "start": r["start"], "home": r["home"], "away": r["away"],
            "rated": bool(r["rated"]), "moneyline": None, "total": None, "news": None,
        })
        if r.get("news"):
            g["news"] = {"status": r["news"], "summary": r.get("news_summary", ""),
                         "sources": r.get("news_sources", [])[:3]}
        value = None
        if r["value"]:
            value = {"side": r["bet_on"], "prob": _num(r["bet_prob"]), "odds": _american(r["odds"]),
                     "ev": _num(r["ev"]), "stake": _num(r["stake"]),
                     "desc": describe(r, r["bet_on"])}
        if r["market"] == "moneyline":
            g["moneyline"] = {
                "pick": r["pick"],
                "home": {"odds": _american(r.get("home_price")), "prob": _num(r.get("home_prob")),
                         "model": _num(r.get("model_home_prob")), "market": _num(r.get("market_home_prob"))},
                "away": {"odds": _american(r.get("away_price")),
                         "prob": None if r.get("home_prob") in ("", None) else round(1 - float(r["home_prob"]), 4),
                         "model": None if r.get("model_home_prob") in ("", None) else round(1 - float(r["model_home_prob"]), 4),
                         "market": None if r.get("market_home_prob") in ("", None) else round(1 - float(r["market_home_prob"]), 4)},
                "value": value, "flag": r.get("flag", ""),
            }
        else:
            g["total"] = {
                "line": _num(r["line"]), "predicted": _num(r["model_total"]), "unit": unit(r["sport"]),
                "gap": round(float(r["model_total"]) - float(r["line"]), 1), "lean": r["pick"],
                "detail": total_detail(r),
                "over": {"odds": _american(r.get("over_price")), "prob": _num(r.get("over_prob"))},
                "under": {"odds": _american(r.get("under_price")), "prob": _num(r.get("under_prob"))},
                "value": value, "flag": r.get("flag", ""),
            }
    return sorted(games.values(), key=lambda g: (g["start"] or "", g["sport"], g["home"]))


def build(day, by_sport, parlay, record):
    picks = [p for ps in by_sport.values() for p in ps]
    par = None
    if parlay:
        par = {"odds": odds.american(parlay["odds"]), "decimal": parlay["odds"], "prob": parlay["prob"],
               "ev": parlay["ev"], "pays_on_10": round(10 * parlay["odds"], 2),
               "legs": [{"sport": leg["sport"], "desc": leg["desc"], "detail": leg.get("detail", ""),
                         "odds": odds.american(leg["odds"]), "prob": leg["prob"],
                         "game": f"{leg['away']} at {leg['home']}",
                         # Plain fields for other programs reading this file (e.g. the news-check helper).
                         "market": leg["market"], "side": leg["side"], "line": leg["line"] or None,
                         "home": leg["home"], "away": leg["away"], "start": leg.get("start"),
                         "news": leg.get("news") or None, "news_summary": leg.get("news_summary", "")}
                        for leg in parlay["legs"]]}
    return {
        "date": day.isoformat(),
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "book": "Best available" if BOOK == "any" else BOOK.title().replace("Fanduel", "FanDuel"),
        "sports": list(by_sport),
        "games": game_cards(picks),
        "parlay": par,
        "record": {
            "winners": record["moneyline"], "totals": record["total"],
            "value_bets": {"n": record["bets"], "wins": record["bet_wins"], "losses": record["bet_losses"],
                           "profit": record["profit"], "roi": record["roi"]},
            "parlays": record["parlays"],
        },
    }


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1))
