"""Command line: python -m sportsbot [picks|grade|record|ratings|tune] ..."""
import argparse
import json
import sys
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from . import picks as P
from . import app_data, card, news, tracker, tune
from .config import ODDS_API_KEY, PICKS_DIR, SPORTS


def cmd_picks(args):
    day = date.fromisoformat(args.date) if args.date else datetime.now(P.TZ).date()
    if not ODDS_API_KEY:
        print("Note: ODDS_API_KEY is not set, so picks use the model only (no odds, no value bets).\n")
    by_sport = {}
    for sport in args.sports:
        print(f"[{sport}] updating ratings and building picks...")
        try:
            by_sport[sport] = P.make_picks(sport, day, now=datetime.now(timezone.utc))
        except Exception as exc:
            print(f"[{sport}] failed: {exc}")
            continue
    all_picks = [p for ps in by_sport.values() for p in ps]
    # One Perplexity request: news on the games the parlay is most likely to use.
    P.apply_news(all_picks, news.check(day, P.parlay_candidates(all_picks)))
    for sport_picks in by_sport.values():
        tracker.save_picks(sport_picks)
    parlay = P.build_parlay(all_picks)
    if parlay:
        tracker.save_parlay(parlay)
    md = P.render_markdown(day, by_sport, parlay)
    out = PICKS_DIR / f"{day.isoformat()}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md)
    app_data.write(PICKS_DIR / "latest.json", app_data.build(day, by_sport, parlay, tracker.record()))
    print()
    print(md)
    print(f"Saved to {out}")


def cmd_latenews(_args):
    """Late news check on the parlay and value-bet games, close to game time. No odds requests."""
    path = PICKS_DIR / "latest.json"
    if not path.exists():
        print("No picks yet today.")
        return 0
    data = json.loads(path.read_text())
    today = datetime.now(P.TZ).date().isoformat()
    if data.get("date") != today:
        print(f"The picks file is for {data.get('date')}, not today ({today}); nothing to check.")
        return 0
    now = datetime.now(timezone.utc)
    results = news.late_check(data, now)
    if not results:
        print("Late news check: nothing to check (games started or no key), or it failed.")
        return 0
    app_data.write(path, data)
    local = now.astimezone(ZoneInfo("America/New_York"))
    lines = ["", f"## Late news check ({local:%-I:%M %p} Eastern)", ""]
    for g in data["games"]:
        info = g.get("late_news")
        if info and info["checked"] == data["late_checked"]:
            mark = "🚩" if info["status"] == "concern" else "✅" if info["status"] == "clear" else "•"
            src = f" ([source]({info['sources'][0]}))" if info.get("sources") else ""
            lines.append(f"- {mark} {g['away']} @ {g['home']}: {info['summary']}{src}")
    md = PICKS_DIR / f"{today}.md"
    if md.exists():
        md.write_text(md.read_text() + "\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


def cmd_card(_args):
    path = card.write()
    print(f"Wrote {path}. The workflow turns it into card.png.")


def cmd_grade(_args):
    n = tracker.grade()
    print(f"Graded {n} picks.\n")
    print(tracker.format_record(tracker.record()))


def cmd_record(_args):
    print(tracker.format_record(tracker.record()))


def cmd_ratings(args):
    elo = P.load_ratings(args.sport)
    top = sorted(elo.ratings.items(), key=lambda kv: -kv[1])[: args.top]
    print(f"{args.sport.upper()} Elo ratings ({elo.games} games)")
    for i, (team, r) in enumerate(top, 1):
        print(f"{i:>3}. {team:<35} {r:7.1f}")


def cmd_tune(args):
    failed = False
    for sport in args.sports:
        print(f"[{sport}] downloading {args.days} days of results and tuning (this takes a few minutes)...")
        try:
            result = tune.run(sport, days=args.days)
        except Exception as exc:
            print(f"[{sport}] failed: {exc}")
            failed = True
            continue
        print(tune.describe(result))
    return 1 if failed else 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sportsbot", description="Daily sports picks from Elo ratings + betting market odds.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("picks", help="make picks for a date (default today)")
    p.add_argument("sports", nargs="*", default=["nba", "nhl"], metavar="SPORT",
                   help=f"one or more of: {', '.join(SPORTS)} (default: nba nhl)")
    p.add_argument("--date", help="YYYY-MM-DD")
    p.set_defaults(fn=cmd_picks)

    g = sub.add_parser("grade", help="grade past picks against final scores and show the record")
    g.set_defaults(fn=cmd_grade)

    r = sub.add_parser("record", help="show the running record")
    r.set_defaults(fn=cmd_record)

    t = sub.add_parser("ratings", help="show team ratings for a sport")
    t.add_argument("sport", choices=list(SPORTS))
    t.add_argument("--top", type=int, default=40)
    t.set_defaults(fn=cmd_ratings)

    c = sub.add_parser("card", help="make today's social media picks image page (picks/card.html)")
    c.set_defaults(fn=cmd_card)

    n = sub.add_parser("latenews", help="re-check news on today's parlay and value-bet games close to game time")
    n.set_defaults(fn=cmd_latenews)

    u = sub.add_parser("tune", help="tune each sport's settings on past seasons (saves data/tuned/<sport>.json)")
    u.add_argument("sports", nargs="*", default=["nba", "nhl", "nfl", "ncaab", "ncaaf"], metavar="SPORT")
    u.add_argument("--days", type=int, default=730, help="days of history to use (default 730, about two seasons)")
    u.set_defaults(fn=cmd_tune)

    args = ap.parse_args(argv)
    bad = [s for s in getattr(args, "sports", []) if s not in SPORTS]
    if bad:
        ap.error(f"unknown sport(s): {', '.join(bad)}. Choose from: {', '.join(SPORTS)}")
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
