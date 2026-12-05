"""The data file the picks app reads: today's games with odds, the parlay and the record."""
import json
from datetime import datetime, timezone

from . import odds
from .config import BOOK, book_name
from .picks import describe, total_detail, unit


def _num(v):
    return None if v in ("", None) else float(v)


def _american(v):
    v = _num(v)
    return odds.american(v) if v and v > 1 else None


def _book_prices(r, side):
    """Each of your sportsbooks' price for one side, best first: [{"book", "odds", "line", "best"}]."""
    out = []
    for book, p in (r.get("prices") or {}).items():
        if not p.get(side):
            continue
        same_line = r["market"] != "total" or float(p.get("line", "nan")) == float(r["line"])
        out.append({"book": book, "odds": odds.american(p[side]), "decimal": p[side],
                    "line": None if r["market"] != "total" else p.get("line"), "same_line": same_line})
    out.sort(key=lambda x: (not x["same_line"], -x["decimal"]))
    if len([x for x in out if x["same_line"]]) > 1 and out[0]["decimal"] > out[1]["decimal"]:
        out[0]["best"] = True
    return out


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
                         "books": _book_prices(r, r["home"]),
                         "model": _num(r.get("model_home_prob")), "market": _num(r.get("market_home_prob"))},
                "away": {"odds": _american(r.get("away_price")), "books": _book_prices(r, r["away"]),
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
                "over": {"odds": _american(r.get("over_price")), "prob": _num(r.get("over_prob")),
                         "books": _book_prices(r, "Over")},
                "under": {"odds": _american(r.get("under_price")), "prob": _num(r.get("under_prob")),
                          "books": _book_prices(r, "Under")},
                "value": value, "flag": r.get("flag", ""),
            }
    return sorted(games.values(), key=lambda g: (g["start"] or "", g["sport"], g["home"]))


def build(day, by_sport, parlay, record):
    picks = [p for ps in by_sport.values() for p in ps]
    par = None
    if parlay:
        par = {"odds": odds.american(parlay["odds"]), "decimal": parlay["odds"], "prob": parlay["prob"],
               "book": parlay.get("book"),
               "other_books": [{"book": k, "odds": odds.american(v), "pays_on_10": round(10 * v, 2)}
                               for k, v in (parlay.get("by_book") or {}).items() if k != parlay.get("book")],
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
        "book": book_name("any") if BOOK == "any" else " + ".join(book_name(b) for b in BOOK.split(",") if b),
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
