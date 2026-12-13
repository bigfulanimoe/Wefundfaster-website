"""Tune each sport's settings on past seasons of real results.

The bot replays about two seasons of games in date order, predicting each game before it sees the result,
for many combinations of settings. To avoid settings that only look good by luck, the games are split:

1. Warm-up (first 30%): ratings settle; not scored.
2. Tuning (next part): every combination is scored here and the best one is chosen.
3. Check (the most recent third after warm-up): the chosen settings are kept only if they also beat the
   current settings on these games, which played no part in choosing them.

Win settings are scored by log loss (how confident and right the win chances were; lower is better), and
scoring settings by the average squared miss of the predicted total. The results go in data/tuned/<sport>.json,
which the daily picks read through config.sport_config.
"""
import itertools
import json
import math
from datetime import date, timedelta

from . import espn, spreads
from .config import SPORTS, TUNABLE_DEFAULTS, tuned_path
from .elo import Elo
from .scoring import Scoring

WARMUP = 0.30
TUNE_SHARE = 2 / 3
MIN_SCORED_GAMES = 200
K_STEPS = (0.5, 0.75, 1.0, 1.5, 2.0)
HFA_STEPS = (0.5, 0.75, 1.0, 1.25, 1.5)
B2B_ELO = (0, 15, 30, 45)
ALPHA_STEPS = (0.5, 0.75, 1.0, 1.5, 2.0)
B2B_PTS = (0.0, 0.01, 0.02, 0.03, 0.04)


def _finished(games):
    games = [g for g in games if g.get("final") and g.get("home_score") is not None and g.get("away_score") is not None]
    return sorted(games, key=lambda g: g.get("start") or "")


def _split(n):
    """Index ranges (tune, check) of the scored games."""
    first = int(n * WARMUP)
    cut = first + int((n - first) * TUNE_SHARE)
    return range(first, cut), range(cut, n)


def _log_loss(p, home_score, away_score):
    y = 1.0 if home_score > away_score else 0.0 if home_score < away_score else 0.5
    p = min(max(p, 1e-6), 1 - 1e-6)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def _mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def replay_elo(games, k, hfa, b2b):
    """Per-game (log loss, picked the winner?) from predicting each game before applying it."""
    elo = Elo(k, hfa, b2b=b2b)
    out = []
    for g in games:
        p = elo.update(g)
        hs, as_ = g["home_score"], g["away_score"]
        out.append((_log_loss(p, hs, as_), (p >= 0.5) == (hs > as_) if hs != as_ else None))
    return out


def replay_scoring(games, alpha, b2b_pts):
    """Per-game miss (actual total minus predicted total)."""
    sc = Scoring(alpha, b2b=b2b_pts)
    return [g["home_score"] + g["away_score"] - sc.update(g) for g in games]


def _elo_summary(results, idx):
    picks = [results[i][1] for i in idx if results[i][1] is not None]
    return {"log_loss": round(_mean(results[i][0] for i in idx), 5),
            "winners_right": round(_mean(picks), 4) if picks else None}


def _scoring_summary(misses, idx):
    return {"avg_sq_miss": round(_mean(misses[i] ** 2 for i in idx), 3),
            "avg_miss": round(_mean(abs(misses[i]) for i in idx), 2),
            "bias": round(_mean(misses[i] for i in idx), 2)}


def tune_sport(sport, games):
    """Pick settings for one sport from finished games. Returns the report saved to data/tuned/<sport>.json."""
    base = {**TUNABLE_DEFAULTS, **SPORTS[sport]}
    games = _finished(games)
    if len(games) * (1 - WARMUP) < MIN_SCORED_GAMES:
        raise ValueError(f"only {len(games)} finished games; need more history to tune {sport}")
    tune_idx, check_idx = _split(len(games))

    # Win settings.
    current = (base["k"], base["hfa"], base["b2b"])
    grid = {(round(base["k"] * a, 2), round(base["hfa"] * b, 1), float(c))
            for a, b, c in itertools.product(K_STEPS, HFA_STEPS, B2B_ELO)} | {current}
    elo_runs = {combo: replay_elo(games, *combo) for combo in sorted(grid)}
    best = min(elo_runs, key=lambda c: (_elo_summary(elo_runs[c], tune_idx)["log_loss"], c != current))
    elo_now, elo_best = _elo_summary(elo_runs[current], check_idx), _elo_summary(elo_runs[best], check_idx)
    elo_keep = best != current and elo_best["log_loss"] < elo_now["log_loss"]
    chosen = best if elo_keep else current
    # The back-to-back penalty must earn its place on its own, not ride along with better k/home settings.
    without = (chosen[0], chosen[1], current[2])
    if chosen[2] != current[2] and without in elo_runs and \
            _elo_summary(elo_runs[without], check_idx)["log_loss"] <= _elo_summary(elo_runs[chosen], check_idx)["log_loss"]:
        chosen = without
    elo_keep = chosen != current
    elo_best = _elo_summary(elo_runs[chosen], check_idx)
    elo_params = dict(zip(("k", "hfa", "b2b"), chosen))

    # Scoring settings (over/unders).
    current_s = (base["alpha"], base["b2b_pts"])
    grid_s = {(round(base["alpha"] * a, 4), b) for a, b in itertools.product(ALPHA_STEPS, B2B_PTS)} | {current_s}
    sc_runs = {combo: replay_scoring(games, *combo) for combo in sorted(grid_s)}
    best_s = min(sc_runs, key=lambda c: (_scoring_summary(sc_runs[c], tune_idx)["avg_sq_miss"], c != current_s))
    sc_now, sc_best = _scoring_summary(sc_runs[current_s], check_idx), _scoring_summary(sc_runs[best_s], check_idx)
    sc_keep = best_s != current_s and sc_best["avg_sq_miss"] < sc_now["avg_sq_miss"]
    chosen_s = best_s if sc_keep else current_s
    without_s = (chosen_s[0], current_s[1])
    if chosen_s[1] != current_s[1] and without_s in sc_runs and \
            _scoring_summary(sc_runs[without_s], check_idx)["avg_sq_miss"] <= \
            _scoring_summary(sc_runs[chosen_s], check_idx)["avg_sq_miss"]:
        chosen_s = without_s
    sc_keep = chosen_s != current_s
    sc_best = _scoring_summary(sc_runs[chosen_s], check_idx)

    # How far real totals land from the prediction, measured on every scored game.
    misses = sc_runs[chosen_s]
    scored = list(tune_idx) + list(check_idx)
    mean_miss = _mean(misses[i] for i in scored)
    total_sd = round(math.sqrt(_mean((misses[i] - mean_miss) ** 2 for i in scored)), 2)

    params = {**elo_params, "alpha": chosen_s[0], "b2b_pts": chosen_s[1], "total_sd": total_sd}

    # Point spreads: tested against real sportsbook lines; only turned on if the test passes.
    spread_report = None
    if sport in spreads.SPREAD_SPORTS:
        sp = spreads.backtest(games, params, (tune_idx, check_idx))
        params["spread"] = {k: sp[k] for k in ("weights", "sd", "min_chance", "enabled")}
        spread_report = sp["report"]
    return {
        "sport": sport,
        "tuned_on": date.today().isoformat(),
        "games": len(games), "tuning_games": len(tune_idx), "check_games": len(check_idx),
        "from": games[0]["start"][:10], "to": games[-1]["start"][:10],
        "params": params,
        "report": {
            "wins": {"before": dict(zip(("k", "hfa", "b2b"), current)), "best": dict(zip(("k", "hfa", "b2b"), best)),
                     "chosen": elo_params,
                     "check_before": elo_now, "check_best": elo_best, "adopted": elo_keep},
            "totals": {"before": dict(zip(("alpha", "b2b_pts"), current_s)),
                       "best": dict(zip(("alpha", "b2b_pts"), best_s)),
                       "chosen": dict(zip(("alpha", "b2b_pts"), chosen_s)),
                       "check_before": sc_now, "check_best": sc_best, "adopted": sc_keep},
            "total_sd": {"before": base["total_sd"], "now": total_sd},
            **({"spreads": spread_report} if spread_report else {}),
        },
    }


def run(sport, days=730, today=None, fetch=None):
    """Download history, tune, save data/tuned/<sport>.json and return the result."""
    real = fetch is None
    fetch = fetch or espn.fetch_range
    today = today or date.today()
    games = fetch(sport, today - timedelta(days=days), today - timedelta(days=1))
    if real and sport in spreads.SPREAD_SPORTS:  # sportsbook spreads for the scored games (not the warm-up)
        done = _finished(games)
        espn.fill_lines(sport, done[int(len(done) * WARMUP):])
    result = tune_sport(sport, games)
    path = tuned_path(sport)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=1) + "\n")
    return result


def describe(result):
    """Plain-English summary of a tuning run."""
    r, s = result["report"], result["sport"].upper()
    w, t = r["wins"], r["totals"]
    lines = [f"## {s}: tuned on {result['games']} games ({result['from']} to {result['to']})", ""]
    cb, cn = w["check_before"], w["check_best"]
    pct = lambda v: "–" if v is None else f"{v:.1%}"  # noqa: E731
    if w["adopted"]:
        lines.append(f"- **Win ratings: new settings kept.** On the {result['check_games']} most recent games, winners "
                     f"picked right went from {pct(cb['winners_right'])} to {pct(cn['winners_right'])} "
                     f"(log loss {cb['log_loss']:.4f} → {cn['log_loss']:.4f}, lower is better).")
    else:
        lines.append(f"- **Win ratings: no change.** The best settings on older games didn't beat the current ones on "
                     f"the {result['check_games']} most recent games (current: {pct(cb['winners_right'])} of winners "
                     f"right).")
    p = result["params"]
    lines.append(f"  Settings: update speed {p['k']:g}, home advantage {p['hfa']:g}, back-to-back penalty "
                 f"{p['b2b']:g} rating points.")
    tb, tn = t["check_before"], t["check_best"]
    if t["adopted"]:
        lines.append(f"- **Over/unders: new settings kept.** Average miss on the predicted total went from "
                     f"{tb['avg_miss']:g} to {tn['avg_miss']:g}.")
    else:
        lines.append(f"- **Over/unders: no change.** Average miss on the predicted total stays {tb['avg_miss']:g}.")
    lines.append(f"  Settings: recent-game weight {p['alpha']:g}, back-to-back scoring drop {p['b2b_pts']:.0%}. "
                 f"Typical spread of real totals around the prediction: {p['total_sd']:g} "
                 f"(was {r['total_sd']['before']:g}).")
    text = "\n".join(lines) + "\n"
    if "spreads" in r:
        text += spreads.describe(result["sport"], {**p["spread"], "report": r["spreads"]})
    return text
