"""Moneyline and over/under odds from The Odds API (https://the-odds-api.com, free tier available)."""
import requests

from .config import BOOK, MARKETS, ODDS_API_KEY, SPORTS

URL = "https://api.the-odds-api.com/v4/sports/{key}/odds"


def american(decimal_odds):
    if not decimal_odds or decimal_odds <= 1:
        return "–"  # no real price (books show 1.00 on games that are all but decided)
    if decimal_odds >= 2:
        return f"+{round((decimal_odds - 1) * 100)}"
    return f"{round(-100 / (decimal_odds - 1))}"


def fetch_odds(sport, api_key=None, regions="us", markets=MARKETS):
    key = api_key or ODDS_API_KEY
    if not key:
        return []
    resp = requests.get(
        URL.format(key=SPORTS[sport]["odds"]),
        params={"apiKey": key, "regions": regions, "markets": markets, "oddsFormat": "decimal"},
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json()


def _books(book):
    return [b for b in book.split(",") if b]


def _is_book(bookmaker, book):
    """True if `bookmaker` is one of yours. `book` is a key, comma-separated keys, or "any"."""
    keys = _books(book)
    return "any" in keys or bookmaker.get("key", "").lower() in keys


def _title(bm):
    from .config import book_name
    return book_name(bm.get("key", "").lower()) if bm.get("key") else bm.get("title", "")


def _rank(bm, book):
    """Your main book first (it sets the over/under line), then the others in the order you listed them."""
    keys = _books(book)
    k = bm.get("key", "").lower()
    return keys.index(k) if k in keys else len(keys)


def _markets(event, key):
    """(bookmaker, market) pairs for one market type across every bookmaker."""
    for bm in event.get("bookmakers", []):
        for m in bm.get("markets", []):
            if m.get("key") == key:
                yield bm, m


def summarize_market(event, book=BOOK):
    """Moneyline: the market's fair win chances (vig removed, averaged over all books) and the price at `book`.

    Prices are (decimal_odds, book_title) for the best price among your books; (0.0, None) when none has a
    line. "by_book" has each of your books' prices ({title: {team: price}}), for comparing them. Returns None
    when no bookmaker offers a two-way moneyline for the game.
    """
    home, away = event["home_team"], event["away_team"]
    fair = {home: [], away: []}
    best = {home: (0.0, None), away: (0.0, None)}
    by_book = {}
    for bm, market in _markets(event, "h2h"):
        prices = {o["name"]: float(o["price"]) for o in market.get("outcomes", [])}
        if set(prices) != {home, away}:
            continue  # skip 3-way markets or mismatched names
        if min(prices.values()) <= 1.0:
            continue  # not a real price: the game is live and all but decided, or the market is suspended
        implied = {t: 1 / p for t, p in prices.items()}
        total = sum(implied.values())  # > 1 because of the bookmaker's margin
        if _is_book(bm, book) and "any" not in _books(book):
            by_book[_title(bm)] = {home: prices[home], away: prices[away]}
        for team in (home, away):
            fair[team].append(implied[team] / total)
            if _is_book(bm, book) and prices[team] > best[team][0]:
                best[team] = (prices[team], _title(bm))
    if not fair[home]:
        return None
    return {
        "home_prob": sum(fair[home]) / len(fair[home]),
        "away_prob": sum(fair[away]) / len(fair[away]),
        "home_best": best[home],
        "away_best": best[away],
        "by_book": by_book,
        "books": len(fair[home]),
    }


def summarize_totals(event, book=BOOK):
    """Over/under at your main book's line: the best price on each side among your books at that line, and the
    market's fair over chance at that same line.

    The fair chance averages every book that offers the same line (vig removed). "by_book" has each of your
    books' own line and prices ({title: {"line", "Over", "Under"}}): a book on a different line is shown but
    not used for the best price. Returns None when none of your books has an over/under for the game.
    """
    lines = []  # (bookmaker, point, over_price, under_price)
    for bm, market in _markets(event, "totals"):
        sides = {o.get("name"): o for o in market.get("outcomes", [])}
        if "Over" not in sides or "Under" not in sides:
            continue
        point = sides["Over"].get("point")
        if point is None or sides["Under"].get("point") != point:
            continue
        if float(sides["Over"]["price"]) <= 1.0 or float(sides["Under"]["price"]) <= 1.0:
            continue
        lines.append((bm, float(point), float(sides["Over"]["price"]), float(sides["Under"]["price"])))

    mine = sorted((ln for ln in lines if _is_book(ln[0], book)), key=lambda ln: _rank(ln[0], book))
    if not mine:
        return None
    by_book = {} if "any" in _books(book) else {
        _title(bm): {"line": p, "Over": o, "Under": u} for bm, p, o, u in mine}
    # With "any", take the most common line; otherwise your main book's line. Best price on each side of it.
    if "any" in _books(book):
        common = max({ln[1] for ln in mine}, key=lambda p: sum(ln[1] == p for ln in mine))
        mine = [ln for ln in mine if ln[1] == common]
    point = mine[0][1]
    mine = [ln for ln in mine if ln[1] == point]
    over = max(mine, key=lambda ln: ln[2])
    under = max(mine, key=lambda ln: ln[3])

    fair = []
    for _, p, o, u in lines:
        if p == point:
            fair.append((1 / o) / (1 / o + 1 / u))
    over_prob = sum(fair) / len(fair)
    return {
        "line": point,
        "over_prob": over_prob,
        "under_prob": 1 - over_prob,
        "over_price": (over[2], _title(over[0])),
        "under_price": (under[3], _title(under[0])),
        "by_book": by_book,
        "books": len(fair),
    }
