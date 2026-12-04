"""Moneyline odds from The Odds API (https://the-odds-api.com, free tier available)."""
import requests

from .config import ODDS_API_KEY, SPORTS

URL = "https://api.the-odds-api.com/v4/sports/{key}/odds"


def american(decimal_odds):
    if decimal_odds >= 2:
        return f"+{round((decimal_odds - 1) * 100)}"
    return f"{round(-100 / (decimal_odds - 1))}"


def fetch_odds(sport, api_key=None, regions="us"):
    key = api_key or ODDS_API_KEY
    if not key:
        return []
    resp = requests.get(
        URL.format(key=SPORTS[sport]["odds"]),
        params={"apiKey": key, "regions": regions, "markets": "h2h", "oddsFormat": "decimal"},
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json()


def summarize_market(event):
    """Average no-vig win probability for each team, plus the best price available.

    Returns None if no bookmaker offers a two-way moneyline for the game.
    """
    home, away = event["home_team"], event["away_team"]
    fair = {home: [], away: []}
    best = {home: (0.0, None), away: (0.0, None)}
    for book in event.get("bookmakers", []):
        for market in book.get("markets", []):
            if market.get("key") != "h2h":
                continue
            prices = {o["name"]: float(o["price"]) for o in market.get("outcomes", [])}
            if set(prices) != {home, away}:
                continue  # skip 3-way markets or mismatched names
            implied = {t: 1 / p for t, p in prices.items()}
            total = sum(implied.values())  # > 1 because of the bookmaker's margin
            for team in (home, away):
                fair[team].append(implied[team] / total)
                if prices[team] > best[team][0]:
                    best[team] = (prices[team], book.get("title", book.get("key")))
    if not fair[home]:
        return None
    return {
        "home_prob": sum(fair[home]) / len(fair[home]),
        "away_prob": sum(fair[away]) / len(fair[away]),
        "home_best": best[home],
        "away_best": best[away],
        "books": len(fair[home]),
    }
