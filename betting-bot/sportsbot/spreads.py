"""Point spread test: would the bot's spread picks have beaten real sportsbook lines?

Replays past seasons with the sport's tuned settings. Before each game the bot predicts the winning margin
from two things it already has: the Elo rating gap and the scoring model's predicted score. How much weight
each gets is learned on the older games only. Each game with a sportsbook spread (from ESPN's feed) is then
picked against that line, and the picks are graded.

To avoid fooling ourselves, the same split as tuning is used: the weights and the confidence needed to bet are
chosen on older games, and the verdict comes only from the most recent games, which played no part in choosing
them. Spreads usually pay -110, so picks must win 52.4% of the time (not counting pushes) to make money; the
test asks for a little more than that, because a few hundred picks can beat 52.4% by luck alone.
"""
import math

from .elo import Elo
from .scoring import Scoring, over_prob, under_prob

SPREAD_SPORTS = ("nba", "nfl", "ncaab", "ncaaf")  # hockey's puck line is always 1.5, so it isn't a spread bet
BREAK_EVEN = 110 / 210  # win share needed at -110
PASS_MARGIN = 0.01  # the recent-games win share must beat break-even by this much
THRESHOLDS = (0.50, 0.52, 0.54, 0.56, 0.58, 0.60)  # bot's cover chance needed before it picks a side
MIN_PICKS = 100  # fewest graded picks a threshold needs, on older games and on recent games


def features(games, params):
    """Per game, before it's played: Elo rating gap, predicted score margin, real margin and the home spread."""
    elo = Elo(params["k"], params["hfa"], b2b=params.get("b2b", 0.0))
    sc = Scoring(params["alpha"], b2b=params.get("b2b_pts", 0.0))
    rows = []
    for g in games:
        p = min(max(elo.predict(g), 1e-4), 1 - 1e-4)
        scores = sc.predict_scores(g)
        rows.append({"elo": 400 * math.log10(p / (1 - p)),
                     "score": (scores[0] - scores[1]) if scores else 0.0,
                     "margin": g["home_score"] - g["away_score"],
                     "line": g.get("home_line")})
        elo.update(g)
        sc.update(g)
    return rows


def _solve(a, b):
    """Solve the small linear system a x = b (Gaussian elimination). None if it has no single answer."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-9:
            return None
        m[col], m[piv] = m[piv], m[col]
        for r in range(n):
            if r != col:
                f = m[r][col] / m[col][col]
                m[r] = [x - f * y for x, y in zip(m[r], m[col])]
    return [m[i][n] / m[i][i] for i in range(n)]


def fit(rows):
    """Least-squares weights for margin = w_elo * elo_gap + w_score * score_margin + const."""
    xs = [(r["elo"], r["score"], 1.0) for r in rows]
    a = [[sum(x[i] * x[j] for x in xs) for j in range(3)] for i in range(3)]
    b = [sum(x[i] * r["margin"] for x, r in zip(xs, rows)) for i in range(3)]
    w = _solve(a, b)
    if w is None:  # no scoring predictions (all zero): Elo gap only
        a2 = [[a[0][0], a[0][2]], [a[2][0], a[2][2]]]
        w2 = _solve(a2, [b[0], b[2]]) or [0.0, 0.0]
        w = [w2[0], 0.0, w2[1]]
    return {"elo": w[0], "score": w[1], "const": w[2]}


def predicted_margin(weights, elo_gap, score_margin):
    return weights["elo"] * elo_gap + weights["score"] * score_margin + weights["const"]


def cover_probs(margin, home_line, sd):
    """(home covers, away covers) chances for a home spread like -6.5. A push on a whole-number line is neither."""
    return over_prob(margin, -home_line, sd), under_prob(margin, -home_line, sd)


def _grade(rows, idx, weights, sd, threshold):
    wins = losses = pushes = 0
    for i in idx:
        r = rows[i]
        if r["line"] is None:
            continue
        mu = predicted_margin(weights, r["elo"], r["score"])
        p_home, p_away = cover_probs(mu, r["line"], sd)
        if max(p_home, p_away) < threshold:
            continue
        diff = r["margin"] + r["line"]  # > 0: home covered
        if diff == 0:
            pushes += 1
        elif (diff > 0) == (p_home >= p_away):
            wins += 1
        else:
            losses += 1
    n = wins + losses
    return {"min_chance": threshold, "picks": n, "wins": wins, "losses": losses, "pushes": pushes,
            "win_share": round(wins / n, 4) if n else None,
            "roi": round((wins * 100 / 110 - losses) / n, 4) if n else None}


def backtest(games, params, split):
    """Run the test. `games`: finished games in date order; `split`: (tune indexes, check indexes).

    Returns the weights, spread of real margins around the prediction, and the report. "enabled" is True only
    if the picks would have made money on the recent games by a clear margin.
    """
    tune_idx, check_idx = split
    rows = features(games, params)
    weights = fit([rows[i] for i in tune_idx])
    resid = [rows[i]["margin"] - predicted_margin(weights, rows[i]["elo"], rows[i]["score"]) for i in tune_idx]
    sd = math.sqrt(sum(x * x for x in resid) / len(resid))

    with_line = [i for i in check_idx if rows[i]["line"] is not None]
    if with_line:
        bot_miss = sum(abs(rows[i]["margin"] - predicted_margin(weights, rows[i]["elo"], rows[i]["score"]))
                       for i in with_line) / len(with_line)
        book_miss = sum(abs(rows[i]["margin"] + rows[i]["line"]) for i in with_line) / len(with_line)
    else:
        bot_miss = book_miss = None

    older = [_grade(rows, tune_idx, weights, sd, t) for t in THRESHOLDS]
    usable = [g for g in older if g["picks"] >= MIN_PICKS]
    best = max(usable, key=lambda g: g["roi"]) if usable else None
    recent = _grade(rows, check_idx, weights, sd, best["min_chance"]) if best else None
    recent_all = [_grade(rows, check_idx, weights, sd, t) for t in THRESHOLDS]
    enabled = bool(recent and recent["picks"] >= MIN_PICKS and recent["win_share"] is not None
                   and recent["win_share"] >= BREAK_EVEN + PASS_MARGIN)
    return {
        "weights": {k: round(v, 5) for k, v in weights.items()},
        "sd": round(sd, 2),
        "min_chance": best["min_chance"] if best else None,
        "enabled": enabled,
        "report": {
            "games_with_line": {"older": sum(rows[i]["line"] is not None for i in tune_idx),
                                "recent": len(with_line)},
            "avg_miss_recent": {"bot": round(bot_miss, 2) if bot_miss is not None else None,
                                "sportsbook": round(book_miss, 2) if book_miss is not None else None},
            "older": older, "chosen": best, "recent": recent, "recent_all": recent_all,
        },
    }


def describe(sport, result):
    """Plain-English summary of one sport's spread test."""
    r = result["report"]
    lines = [f"- **Spreads ({sport.upper()}):** "]
    gl = r["games_with_line"]
    if not gl["recent"] or not r["chosen"]:
        lines[0] += (f"not enough games with a sportsbook spread to test ({gl['older']} older, {gl['recent']} "
                     f"recent). Not turned on.")
        return "\n".join(lines) + "\n"
    rec, miss = r["recent"], r["avg_miss_recent"]
    verdict = "**PASSED: spread picks can be turned on.**" if result["enabled"] else \
        "**Didn't pass: spread picks stay off.**"
    lines[0] += verdict
    lines.append(f"  On the {gl['recent']} most recent games with a line, the bot's predicted margin missed the real "
                 f"margin by {miss['bot']:g} points on average; the sportsbook line missed by {miss['sportsbook']:g}.")
    lines.append(f"  Picking only when the bot gave a side at least {rec['min_chance']:.0%} (chosen on older games): "
                 f"{rec['wins']}–{rec['losses']} ({rec['win_share']:.1%}" if rec["win_share"] is not None else
                 f"  No recent picks at {rec['min_chance']:.0%}")
    if rec["win_share"] is not None:
        lines[-1] += (f", {rec['pushes']} pushes) on recent games; break-even is {BREAK_EVEN:.1%}, and passing "
                      f"needs {BREAK_EVEN + PASS_MARGIN:.1%} over at least {MIN_PICKS} picks. "
                      f"Profit per $100 bet: ${rec['roi'] * 100:+.2f}.")
    return "\n".join(lines) + "\n"
