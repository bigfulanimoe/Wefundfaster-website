"""Schedules and final scores from ESPN's public scoreboard feed (no API key needed)."""
import json
import time
from datetime import date, timedelta

import requests

from .config import DATA_DIR, SPORTS

BASE = "https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard"
SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/{path}/summary"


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


def summary_line(data):
    """The home spread from an ESPN game page (its "pickcenter" odds), or None."""
    comp = ((data.get("header") or {}).get("competitions") or [{}])[0]
    teams = {c.get("homeAway"): c for c in comp.get("competitors", [])}
    if "home" not in teams or "away" not in teams:
        return None
    return home_line({"odds": data.get("pickcenter") or data.get("odds") or []}, teams["home"], teams["away"])


def fetch_line(sport, game_id, session=None):
    """Home spread for one finished game from its ESPN game page, cached on disk. None if there's none.

    The scoreboard drops the sportsbook lines once games finish; each game's own page keeps them.
    """
    cache = DATA_DIR / "espn" / sport / "lines" / f"{game_id}.json"
    if cache.exists():
        return json.loads(cache.read_text())["home_line"]
    try:
        resp = (session or requests).get(SUMMARY.format(path=SPORTS[sport]["espn"]), params={"event": game_id},
                                         timeout=20)
        resp.raise_for_status()
        line = summary_line(resp.json())
    except (requests.RequestException, ValueError):
        return None  # not cached: a later run can try again
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"home_line": line}))
    return line


def describe_page(sport, game_id, session=None):
    """One line about what an ESPN game page holds, for the log when no spreads are found."""
    try:
        resp = (session or requests).get(SUMMARY.format(path=SPORTS[sport]["espn"]), params={"event": game_id},
                                         timeout=20)
        data = resp.json() if resp.ok else {}
        pick = (data.get("pickcenter") or [None])[0]
        odds = (data.get("odds") or [None])[0] if isinstance(data.get("odds"), list) else data.get("odds")
        return (f"game {game_id}: HTTP {resp.status_code}; keys {sorted(data)[:25]}; "
                f"pickcenter[0] {json.dumps(pick)[:400] if pick else None}; odds[0] {json.dumps(odds)[:300] if odds else None}")
    except Exception as exc:  # only for the log
        return f"game {game_id}: lookup failed: {exc!r}"


def fill_lines(sport, games, session=None, probe=60, log=print, workers=8):
    """Add the home spread from game pages to games that don't have one. Returns how many were found.

    Looks up the newest `probe` games first and stops if none has a line (the feed has none for this sport),
    logging what a game page holds; the rest are looked up a few at a time to keep it quick.
    """
    from concurrent.futures import ThreadPoolExecutor

    session = session or requests.Session()
    missing = [g for g in games if g.get("home_line") is None and g.get("id")][::-1]  # newest first
    first = missing[:probe]
    for g in first:
        g["home_line"] = fetch_line(sport, g["id"], session)
    found = sum(g["home_line"] is not None for g in first)
    if first and not found:
        log(f"[{sport}] no spreads on the newest {len(first)} game pages; skipping the rest.")
        log(f"[{sport}] " + describe_page(sport, first[0]["id"], session))
        return 0
    rest = missing[probe:]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for g, line in zip(rest, pool.map(lambda g: fetch_line(sport, g["id"], session), rest)):
            g["home_line"] = line
            found += line is not None
    log(f"[{sport}] spreads from game pages: {found} of {len(missing)} games looked up.")
    return found
