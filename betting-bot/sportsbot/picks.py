"""Turn ratings and market odds into daily picks: winners, over/unders and a 2-pick parlay."""
import difflib
import os
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from . import espn, odds
from .config import (BANKROLL, BOOK, DATA_DIR, KELLY_FRACTION, MAX_DISAGREE, MAX_STAKE_PCT, MIN_EV, MODEL_WEIGHT,
                     sport_config)
from .elo import Elo, saved_params
from .scoring import Scoring, over_prob, under_prob

TZ = ZoneInfo(os.environ.get("SPORTSBOT_TZ", "America/New_York"))


# ---------- ratings ----------

def ratings_path(sport):
    return DATA_DIR / "ratings" / f"{sport}.json"


def scoring_path(sport):
    return DATA_DIR / "ratings" / f"{sport}.scoring.json"


def load_models(sport, today=None, fetch=None):
    """Load the win ratings and scoring ratings and bring both up to date through yesterday.

    If either is missing, or was built with different settings (e.g. after tuning), both are rebuilt from scratch.
    """
    cfg = sport_config(sport)
    fetch = fetch or espn.fetch_range
    today = today or datetime.now(TZ).date()
    path, spath = ratings_path(sport), scoring_path(sport)
    through_file = path.with_suffix(".through")

    fresh_elo = Elo(cfg["k"], cfg["hfa"], b2b=cfg["b2b"])
    fresh_scoring = Scoring(cfg["alpha"], b2b=cfg["b2b_pts"])
    if (path.exists() and spath.exists() and through_file.exists()
            and saved_params(path.read_text()) == fresh_elo.params()
            and saved_params(spath.read_text()) == fresh_scoring.params()):
        elo = Elo.from_json(path.read_text(), cfg["k"], cfg["hfa"], cfg["b2b"])
        scoring = Scoring.from_json(spath.read_text(), cfg["alpha"], cfg["b2b_pts"])
        start = date.fromisoformat(through_file.read_text().strip()) + timedelta(days=1)
    else:
        elo, scoring = fresh_elo, fresh_scoring
        start = today - timedelta(days=cfg["history_days"])

    end = today - timedelta(days=1)
    if start <= end:
        games = sorted(fetch(sport, start, end), key=lambda g: g.get("start") or "")
        for g in games:
            elo.update(g)
            scoring.update(g)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(elo.to_json())
        spath.write_text(scoring.to_json())
        through_file.write_text(end.isoformat())
    return elo, scoring


def load_ratings(sport, today=None, fetch=None):
    return load_models(sport, today, fetch)[0]


# ---------- helpers ----------

def _norm(name):
    n = re.sub(r"[^a-z0-9 ]", "", name.lower().replace("&", "and")).strip()
    return re.sub(r"^los angeles ", "la ", n)  # ESPN says "LA Clippers", the sportsbooks "Los Angeles Clippers"


def match_team(name, known):
    """Map a bookmaker team name onto the ESPN name used in the ratings.

    A near match must share the team's nickname (last word), so "Los Angeles Clippers" can never become the
    "Los Angeles Lakers". No match: the name is kept as is (the team shows as unrated rather than mistaken).
    """
    lookup = {_norm(k): k for k in known}
    n = _norm(name)
    if n in lookup:
        return lookup[n]
    nickname = n.split()[-1] if n else ""
    same_nickname = [k for k in lookup if k.split() and k.split()[-1] == nickname]
    close = difflib.get_close_matches(n, same_nickname, n=1, cutoff=0.8)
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


UNITS = {"nhl": "goals", "mlb": "runs"}


def unit(sport):
    return UNITS.get(sport, "points")


def total_detail(row):
    """e.g. 'line 6.5, bot predicts 7.3 goals: 0.8 over the line'."""
    line, predicted = float(row["line"]), float(row["model_total"])
    gap = predicted - line
    where = "over" if gap > 0 else "under" if gap < 0 else "right on"
    by = f"{abs(gap):.1f} {where} the line" if gap else "right on the line"
    return f"line {line:g}, bot predicts {predicted:.1f} {unit(row['sport'])}: {by}"


def describe(row, side=None):
    """Plain description of a bet, e.g. 'Boston Celtics to win' or 'Under 224.5 (Pistons @ Celtics)'."""
    side = side or row["pick"]
    if row.get("market") == "total":
        return f"{side} {float(row['line']):g} ({row['away']} @ {row['home']})"
    return f"{side} to win"


def _disagrees(model_p, market_p):
    """True when the bot and the market are so far apart that the bot is probably missing news."""
    return market_p not in ("", None) and abs(float(model_p) - float(market_p)) > MAX_DISAGREE


def _value_check(row, sides):
    """sides: [(name, prob, price, book)]. Flag the best-EV side as a value bet, else record the lean's price.

    No value bet when the row is flagged as a big bot/market disagreement.
    """
    priced = [s for s in sides if s[2]]
    lean = next((s for s in sides if s[0] == row["pick"]), None)
    if lean and lean[2]:
        row["pick_odds"], row["pick_book"] = lean[2], lean[3]
    if not priced:
        return
    name, p, price, book = max(priced, key=lambda s: s[1] * s[2])
    ev = p * price - 1
    if ev >= MIN_EV and row["rated"] and not row["flag"]:
        row.update(value=True, bet_on=name, bet_prob=round(p, 4), odds=price, book=book, ev=round(ev, 4),
                   stake=kelly_stake(p, price))
    elif lean and lean[2]:
        row.update(odds=lean[2], book=lean[3], ev=round(lean[1] * lean[2] - 1, 4))


def _base_row(day, sport, g, rated):
    return {"date": day.isoformat(), "sport": sport, "start": g["start"], "home": g["home"], "away": g["away"],
            "market": "moneyline", "line": "", "opponent": "", "market_prob": "", "model_total": "",
            "pick_odds": "", "pick_book": "", "prices": {}, "bet_on": "", "bet_prob": "", "odds": "", "book": "", "ev": "", "stake": 0.0,
            "value": False, "rated": rated, "flag": ""}


# ---------- picks ----------

def make_picks(sport, day=None, elo=None, odds_events=None, schedule=None, scoring=None, now=None):
    """Picks for every game on `day`: a moneyline row and, where there's a line, an over/under row.

    `odds_events` / `schedule` / ratings can be passed in (used by tests); otherwise they are loaded.
    `now`: skip games that have already started (their odds are live in-game odds). Earlier picks for those
    games stay in the history.
    """
    day = day or datetime.now(TZ).date()
    if elo is None:
        elo, scoring = load_models(sport, today=day)
    known = set(elo.ratings)
    if odds_events is None:
        odds_events = odds.fetch_odds(sport)

    games = []
    for ev in odds_events:
        if _local_day(ev["commence_time"]) != day:
            continue
        if now and datetime.fromisoformat(ev["commence_time"].replace("Z", "+00:00")) <= now:
            continue
        games.append({
            "start": ev["commence_time"],
            "home": match_team(ev["home_team"], known),
            "away": match_team(ev["away_team"], known),
            "raw": {"home": ev["home_team"], "away": ev["away_team"]},
            "neutral": False,
            "market": odds.summarize_market(ev),
            "totals": odds.summarize_totals(ev),
        })

    # One team can't play twice on the same day: if two bookmaker names were matched to the same rated team,
    # undo those matches (the teams then show as unrated instead of using someone else's rating).
    seen = {}
    for g in games:
        for side in ("home", "away"):
            seen.setdefault(g[side], []).append((g, side))
    for uses in seen.values():
        if len(uses) > 1:
            for g, side in uses:
                g[side] = g["raw"][side]

    if not games:  # no odds key or no lines posted: fall back to the ESPN schedule, model only
        if schedule is None:
            schedule = espn.fetch_day(sport, day)
        games = [{**g, "market": None, "totals": None} for g in schedule if not g["final"]
                 and not (now and g.get("start")
                          and datetime.fromisoformat(g["start"].replace("Z", "+00:00")) <= now)]

    picks = []
    for g in games:
        home, away, mkt = g["home"], g["away"], g["market"]

        # Moneyline: who wins.
        p_home_model = elo.win_prob_on(home, away, day, g["neutral"])
        p_home_mkt = mkt["home_prob"] if mkt else None
        p_home = blend(p_home_model, p_home_mkt)
        side_home = p_home >= 0.5
        row = _base_row(day, sport, g, home in known and away in known)
        row.update(
            pick=home if side_home else away,
            opponent=away if side_home else home,
            prob=round(p_home if side_home else 1 - p_home, 4),
            model_prob=round(p_home_model if side_home else 1 - p_home_model, 4),
            market_prob="" if mkt is None else round(p_home_mkt if side_home else 1 - p_home_mkt, 4),
            # Both sides, for the app.
            home_prob=round(p_home, 4), model_home_prob=round(p_home_model, 4),
            market_home_prob="" if mkt is None else round(p_home_mkt, 4),
            home_price=(mkt["home_best"][0] or "") if mkt else "",
            away_price=(mkt["away_best"][0] or "") if mkt else "",
            prices=mkt.get("by_book", {}) if mkt else {},
            flag="disagree" if _disagrees(p_home_model, p_home_mkt) else "",
        )
        if mkt:
            _value_check(row, [(home, p_home, *mkt["home_best"]), (away, 1 - p_home, *mkt["away_best"])])
        picks.append(row)

        # Over/under: total points.
        tot = g["totals"]
        expected = scoring.expected_on(home, away, day) if scoring else None
        if tot and expected is not None:
            sd, line = sport_config(sport)["total_sd"], tot["line"]
            p_over = blend(over_prob(expected, line, sd), tot["over_prob"])
            p_under = blend(under_prob(expected, line, sd), tot["under_prob"])
            lean_over = p_over >= p_under
            row = _base_row(day, sport, g, home in scoring.offense and away in scoring.offense)
            row.update(
                market="total", line=line, model_total=round(expected, 1),
                pick="Over" if lean_over else "Under",
                prob=round(p_over if lean_over else p_under, 4),
                model_prob=round((over_prob if lean_over else under_prob)(expected, line, sd), 4),
                market_prob=round(tot["over_prob"] if lean_over else tot["under_prob"], 4),
                # Both sides, for the app.
                over_prob=round(p_over, 4), under_prob=round(p_under, 4),
                over_price=tot["over_price"][0] or "", under_price=tot["under_price"][0] or "",
                prices=tot.get("by_book", {}),
            )
            row["flag"] = "disagree" if _disagrees(row["model_prob"], row["market_prob"]) else ""
            _value_check(row, [("Over", p_over, *tot["over_price"]), ("Under", p_under, *tot["under_price"])])
            picks.append(row)

    picks.sort(key=lambda r: (not r["value"], r["market"], -r["prob"]))
    return picks


# ---------- parlay ----------

def _legs(picks):
    """Best bettable side of each pick: its value bet if that's a favourite, else the side it leans to."""
    out = []
    for r in picks:
        if not r["rated"] or r.get("flag") or r.get("news") == "concern":
            continue
        if r["value"] and float(r["bet_prob"]) >= 0.5:
            side, p, price = r["bet_on"], float(r["bet_prob"]), float(r["odds"])
        elif r["pick_odds"]:
            side, p, price = r["pick"], float(r["prob"]), float(r["pick_odds"])
        else:
            continue
        out.append({"row": r, "side": side, "prob": p, "odds": price, "ev": p * price - 1,
                    "game": (r["sport"], r["home"], r["away"])})
    return out


def leg_price(row, side, book):
    """`book`'s decimal price for one side of a pick, or None (no price, or a different over/under line)."""
    p = (row.get("prices") or {}).get(book)
    if not p:
        return None
    if row["market"] == "total" and float(p.get("line", "nan")) != float(row["line"]):
        return None
    return p.get(side)


BOOK_ABBR = {"FanDuel": "FD", "DraftKings": "DK"}


def price_compare(row, side):
    """e.g. '-135 DK (FD -150)': best price first, then your other books. '–' when there's no price."""
    prices = []
    for book, p in (row.get("prices") or {}).items():
        if row["market"] == "total" and float(p.get("line", "nan")) != float(row["line"]):
            if p.get(side):
                prices.append((0, f"{BOOK_ABBR.get(book, book)} {side[0]} {float(p['line']):g} {odds.american(p[side])}"))
            continue
        if p.get(side):
            prices.append((p[side], f"{BOOK_ABBR.get(book, book)} {odds.american(p[side])}"))
    if not prices:
        best = row.get("pick_odds") if side == row.get("pick") else None
        return odds.american(best) if best else "–"
    prices.sort(key=lambda x: -x[0])
    head, rest = prices[0][1], [t for _, t in prices[1:]]
    head = " ".join(reversed(head.split(" ", 1)))  # '-135 DK'
    return head + (f" ({', '.join(rest)})" if rest else "")


def parlay_candidates(picks, n_each=3):
    """The games the parlay is most likely to use: the top few for a team to win and for an over/under."""
    legs = sorted(_legs(picks), key=lambda leg: -leg["ev"])
    games = []
    for market in ("moneyline", "total"):
        added = 0
        for leg in legs:
            g = leg["row"]
            if g["market"] != market or added == n_each:
                continue
            added += 1
            if not any((x["sport"], x["home"], x["away"]) == leg["game"] for x in games):
                games.append({"sport": g["sport"], "home": g["home"], "away": g["away"]})
    return games


def apply_news(picks, news_by_game):
    """Copy news check results onto every pick for those games (a worrying one keeps the game out of the parlay)."""
    from .news import game_key
    for r in picks:
        info = news_by_game.get(game_key(r))
        if info:
            r.update(news=info["status"], news_summary=info["summary"], news_sources=info.get("sources", []))


def build_parlay(picks):
    """Two legs from two different games: the best team to win plus the best over/under.

    Falls back to the best two legs of any kind if one kind is missing. Legs are favourites only
    (win chance of at least 50%), ranked by expected value. Returns None with fewer than two legs.
    """
    legs = sorted(_legs(picks), key=lambda leg: -leg["ev"])
    ml = [leg for leg in legs if leg["row"]["market"] == "moneyline"]
    tot = [leg for leg in legs if leg["row"]["market"] == "total"]
    chosen = None
    if ml and tot:
        pairs = [(a, b) for a in ml[:5] for b in tot[:5] if a["game"] != b["game"]]
        if pairs:
            chosen = max(pairs, key=lambda ab: ab[0]["prob"] * ab[0]["odds"] * ab[1]["prob"] * ab[1]["odds"])
    if chosen is None:
        for i, a in enumerate(legs):
            b = next((b for b in legs[i + 1:] if b["game"] != a["game"]), None)
            if b:
                chosen = (a, b)
                break
    if chosen is None:
        return None
    a, b = chosen
    # A parlay is placed at one sportsbook: use the one paying the most for both legs together.
    by_book = {}
    for book in set(a["row"].get("prices") or {}) & set(b["row"].get("prices") or {}):
        pa, pb = leg_price(a["row"], a["side"], book), leg_price(b["row"], b["side"], book)
        if pa and pb:
            by_book[book] = (pa, pb)
    parlay_book = max(by_book, key=lambda k: by_book[k][0] * by_book[k][1]) if by_book else None
    if parlay_book:
        a, b = {**a, "odds": by_book[parlay_book][0]}, {**b, "odds": by_book[parlay_book][1]}
    price = a["odds"] * b["odds"]
    prob = a["prob"] * b["prob"]
    return {
        "book": parlay_book,
        "by_book": {k: round(pa * pb, 4) for k, (pa, pb) in by_book.items()},
        "date": a["row"]["date"],
        "legs": [{"sport": leg["row"]["sport"], "market": leg["row"]["market"], "start": leg["row"]["start"],
                  "home": leg["row"]["home"],
                  "away": leg["row"]["away"], "side": leg["side"], "line": leg["row"]["line"],
                  "prob": round(leg["prob"], 4), "odds": leg["odds"], "desc": describe(leg["row"], leg["side"]),
                  "detail": total_detail(leg["row"]) if leg["row"]["market"] == "total" else "",
                  "book": parlay_book or leg["row"]["book"] or BOOK, "news": leg["row"].get("news", ""),
                  "news_summary": leg["row"].get("news_summary", ""),
                  "news_sources": leg["row"].get("news_sources", [])} for leg in (a, b)],
        "odds": round(price, 4),
        "prob": round(prob, 4),
        "ev": round(prob * price - 1, 4),
    }


# ---------- output ----------

def _book_label():
    from .config import book_name
    if BOOK == "any":
        return "the best price at any US sportsbook"
    return "the better price of " + " and ".join(book_name(b) for b in BOOK.split(",") if b)


def render_markdown(day, by_sport, parlay=None):
    lines = [f"# Picks for {day:%A, %B %d, %Y}", ""]
    lines.append(f"_Using {_book_label()}. Model weight {MODEL_WEIGHT:.0%} vs. market; value bets need EV ≥ "
                 f"{MIN_EV:.0%}; stakes are {KELLY_FRACTION:g}× Kelly on a ${BANKROLL:,.0f} bankroll, capped at "
                 f"{MAX_STAKE_PCT:.0%}._")
    lines.append("")

    lines.append("## Today's 2-pick parlay")
    lines.append("")
    if parlay:
        for i, leg in enumerate(parlay["legs"], 1):
            detail = f" ({leg['detail']})" if leg.get("detail") else ""
            lines.append(f"{i}. **{leg['desc']}** ({leg['sport'].upper()}): {odds.american(leg['odds'])}, "
                         f"{leg['prob']:.0%} chance{detail}")
            if leg.get("news") in ("clear", "unknown"):
                mark = "✅ News check" if leg["news"] == "clear" else "News check"
                lines.append(f"   - {mark}: {leg['news_summary']}")
        verdict = ("The bot thinks this pays more than it should." if parlay["ev"] >= MIN_EV else
                   "Not a value bet: the best two picks today, but the payout isn't better than fair.")
        lines.append("")
        if parlay.get("book"):
            others = ", ".join(f"{k} {odds.american(v)}" for k, v in parlay["by_book"].items() if k != parlay["book"])
            lines.append(f"Place it at **{parlay['book']}**" + (f" (it pays more than {others})." if others else "."))
            lines.append("")
        lines.append(f"Parlay odds **{odds.american(parlay['odds'])}**: a $10 bet pays "
                     f"**${10 * parlay['odds']:.2f}** back (${10 * (parlay['odds'] - 1):.2f} profit). "
                     f"Chance both hit: **{parlay['prob']:.0%}**. {verdict}")
    else:
        lines.append("Not enough games with odds today to build one.")
    lines.append("")

    worrying = [p for ps in by_sport.values() for p in ps if p.get("news") == "concern" and p["market"] == "moneyline"]
    if worrying:
        lines.append("**📰 Left out of the parlay because of news**")
        lines.append("")
        for p in worrying:
            src = p.get("news_sources") or []
            link = f" ([source]({src[0]}))" if src else ""
            lines.append(f"- {p['away']} @ {p['home']}: {p['news_summary']}{link}")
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
            lines.append("| Bet | Chance | Odds | Book | EV | Stake |")
            lines.append("|---|---|---|---|---|---|")
            for p in value:
                if p["market"] == "moneyline":
                    opp = p["away"] if p["bet_on"] == p["home"] else p["home"]
                    desc = f"{p['bet_on']} to win vs {opp}"
                else:
                    desc = f"{describe(p, p['bet_on'])}: {total_detail(p)}"
                lines.append(f"| {desc} | {float(p['bet_prob']):.1%} | {odds.american(p['odds'])} | "
                             f"{p['book']} | {p['ev']:+.1%} | ${p['stake']:.2f} |")
            lines.append("")
        ml = [p for p in picks if p["market"] == "moneyline"]
        lines.append("**Every game: predicted winner**")
        lines.append("")
        lines.append("| Winner | Beats | Win prob | Model | Market | Odds |")
        lines.append("|---|---|---|---|---|---|")
        for p in ml:
            mk = f"{p['market_prob']:.1%}" if p["market_prob"] != "" else "–"
            od = price_compare(p, p["pick"])
            flag = ("" if p["rated"] else " ⚠") + (" 🚩" if p.get("flag") else "")
            lines.append(f"| {p['pick']}{flag} | {p['opponent']} | {p['prob']:.1%} | {p['model_prob']:.1%} | {mk} | {od} |")
        lines.append("")
        tots = [p for p in picks if p["market"] == "total"]
        if tots:
            lines.append("**Over/unders**")
            lines.append("")
            lines.append(f"| Game | Line | Bot predicts | By how much | Lean | Chance | Odds |")
            lines.append("|---|---|---|---|---|---|---|")
            u = unit(sport)
            for p in tots:
                od = price_compare(p, p["pick"])
                flag = ("" if p["rated"] else " ⚠") + (" 🚩" if p.get("flag") else "")
                gap = float(p["model_total"]) - float(p["line"])
                by = f"{abs(gap):.1f} {u} {'over' if gap > 0 else 'under'}" if round(gap, 1) else "right on the line"
                lines.append(f"| {p['away']} @ {p['home']}{flag} | {float(p['line']):g} | {float(p['model_total']):.1f} | "
                             f"{by} | {p['pick']} {float(p['line']):g} | {p['prob']:.1%} | {od} |")
            lines.append("")
            lines.append("_Lean mixes the bot's predicted total with the betting market, so when the prediction is "
                         "close to the line the lean can point the other way._")
            lines.append("")
    lines.append(f"🚩 = the bot and the betting market disagree by more than {MAX_DISAGREE:.0%}. That usually means "
                 "news the bot can't see (injuries, rest, a goalie or pitcher change), so it is left out of value bets "
                 "and the parlay.")
    lines.append("")
    lines.append("⚠ = a team has no rating yet, so the model is guessing. "
                 "Odds move; check the price before betting. Bet only what you can afford to lose.")
    return "\n".join(lines) + "\n"
