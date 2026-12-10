"""Schedules and final scores from ESPN's public scoreboard feed (no API key needed)."""
import json
import time
from datetime import date, timedelta

import requests

from .config import DATA_DIR, SPORTS

BASE = "https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard"


def parse_scoreboard(payload):
    """Turn an ESPN scoreboard payload into a list of plain game dicts."""
    games = []
    for ev in payload.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        teams = {c.get("homeAway"): c for c in comp.get("competitors", [])}
        if "home" not in teams or "away" not in teams:
            continue
        status = comp.get("status", ev.get("status", {})).get("type", {})
        home, away = teams["home"], teams["away"]

        def score(c):
            try:
                return int(float(c.get("score")))
            except (TypeError, ValueError):
                return None

        games.append({
            "id": ev.get("id"),
            "start": ev.get("date"),
            "home": home["team"]["displayName"],
            "away": away["team"]["displayName"],
            "home_score": score(home),
            "away_score": score(away),
            "final": bool(status.get("completed")),
            "neutral": bool(comp.get("neutralSite")),
            "home_line": home_line(comp, home, away),
        })
    return games


def home_line(comp, home, away):
    """The home team's point spread from ESPN's odds (-6.5 = home favoured by 6.5), or None if there isn't one.

    ESPN writes it as the favourite and its spread, e.g. "BOS -6.5", or "EVEN" for a pick'em.
    """
    for o in comp.get("odds") or []:
        details = str(o.get("details") or "").strip()
        if details.upper() in ("EVEN", "PK", "PICK", "PICK'EM", "PICKEM"):
            return 0.0
        parts = details.rsplit(" ", 1)
        if len(parts) == 2:
            try:
                n = float(parts[1])
            except ValueError:
                n = None
            abbr = parts[0].strip().upper()
            if n is not None:
                if abbr == str(home.get("team", {}).get("abbreviation") or "").upper():
                    return n
                if abbr == str(away.get("team", {}).get("abbreviation") or "").upper():
                    return -n
        spread = o.get("spread")
        if isinstance(spread, (int, float)):
            if (o.get("homeTeamOdds") or {}).get("favorite"):
                return -abs(float(spread))
            if (o.get("awayTeamOdds") or {}).get("favorite"):
                return abs(float(spread))
    return None


def fetch_day(sport, day, session=None):
    """Games for one sport on one date. Completed past days are cached on disk."""
    cache = DATA_DIR / "espn" / sport / f"{day:%Y%m%d}.json"
    if cache.exists():
        return json.loads(cache.read_text())

    http = session or requests
    params = {"dates": f"{day:%Y%m%d}", "limit": 500}
    if sport in ("ncaaf", "ncaab"):
        params["groups"] = "80" if sport == "ncaaf" else "50"  # all Division I games
    for attempt in range(4):  # ESPN occasionally drops a request; try again before giving up
        try:
            resp = http.get(BASE.format(path=SPORTS[sport]["espn"]), params=params, timeout=20)
            resp.raise_for_status()
            break
        except requests.RequestException:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)
    games = parse_scoreboard(resp.json())

    if day < date.today() and all(g["final"] for g in games):
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(games))
    return games


def fetch_range(sport, start, end, session=None):
    """All games between two dates, inclusive, in date order."""
    session = session or requests.Session()
    out, day = [], start
    while day <= end:
        out.extend(fetch_day(sport, day, session))
        day += timedelta(days=1)
    return out
