"""The daily picks image for social media (1080 x 1350, the portrait size Instagram, X and TikTok all show well).

`python -m sportsbot card` turns picks/latest.json into picks/card.html; the workflow screenshots that page
into card.png with headless Chrome and publishes it next to the app. The record shown is the bot's real,
graded record, losses included.
"""
import html
import json
import os
from datetime import date

from .config import PICKS_DIR

HANDLE = os.environ.get("SPORTSBOT_HANDLE", "").strip()  # e.g. "@dailypicks", shown at the bottom if set
SPORT = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "mlb": "MLB", "ncaab": "College Hoops", "ncaaf": "College Football"}
WIDTH, HEIGHT = 1080, 1350


def _e(text):
    return html.escape(str(text))


def _pct(p):
    return f"{round(p * 100)}%" if p is not None else "–"


def _wl(rec):
    if not rec or not rec.get("n"):
        return "–"
    return f"{rec['wins']}–{rec['n'] - rec['wins']}"


def value_plays(data, limit=3):
    """The best value bets of the day, not already in the parlay, highest expected value first."""
    in_parlay = {(leg.get("home"), leg.get("desc")) for leg in ((data.get("parlay") or {}).get("legs") or [])}
    plays = []
    for g in data.get("games") or []:
        for market in ("moneyline", "total"):
            v = (g.get(market) or {}).get("value")
            if v and (g["home"], v["desc"]) not in in_parlay:
                plays.append({**v, "sport": g["sport"], "game": f"{g['away']} at {g['home']}"})
    plays.sort(key=lambda v: -(v.get("ev") or 0))
    return plays[:limit]


def build_html(data):
    day = date.fromisoformat(data["date"])
    parlay = data.get("parlay")
    rec = data.get("record") or {}

    if parlay:
        legs = "".join(f"""
        <div class="leg">
          <div class="n">{i}</div>
          <div class="what">
            <div class="desc">{_e(leg['desc'].split(' (')[0])}</div>
            <div class="meta">{_e(SPORT.get(leg['sport'], leg['sport'].upper()))} · {_e(leg['game'])}</div>
          </div>
          <div class="price"><b>{_e(leg['odds'])}</b><span>{_pct(leg['prob'])} chance</span></div>
        </div>""" for i, leg in enumerate(parlay["legs"], 1))
        book = f" at {_e(parlay['book'])}" if parlay.get("book") else ""
        parlay_html = f"""
      <section class="parlay">
        <div class="eyebrow">Today's 2-pick parlay</div>
        {legs}
        <div class="pay">
          <div><div class="label">Parlay odds{book}</div><div class="big">{_e(parlay['odds'])}</div></div>
          <div class="right"><div class="label">$10 pays</div><div class="big gold">${parlay['pays_on_10']:.2f}</div></div>
        </div>
      </section>"""
    else:
        parlay_html = '<section class="parlay"><div class="eyebrow">No parlay today</div></section>'

    plays = value_plays(data)
    if plays:
        rows = "".join(f"""
        <div class="play">
          <div class="what"><div class="desc">{_e(v['desc'].split(' (')[0])}</div>
            <div class="meta">{_e(SPORT.get(v['sport'], v['sport'].upper()))} · {_e(v['game'])}</div></div>
          <div class="price"><b>{_e(v['odds'])}</b><span>{_pct(v['prob'])} chance</span></div>
        </div>""" for v in plays)
        plays_html = f'<section class="plays"><div class="eyebrow green">Value plays</div>{rows}</section>'
    else:
        plays_html = ""

    record_html = f"""
      <section class="record">
        <div><b>{_wl(rec.get('winners'))}</b><span>Winners</span></div>
        <div><b>{_wl(rec.get('totals'))}</b><span>Over/unders</span></div>
        <div><b>{_wl(rec.get('parlays'))}</b><span>Parlays</span></div>
      </section>"""

    handle = f'<span class="handle">{_e(HANDLE)}</span>' if HANDLE else ""
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap" rel="stylesheet">
<style>
* {{ box-sizing: border-box; margin: 0; }}
html, body {{ width: {WIDTH}px; height: {HEIGHT}px; overflow: hidden; }}
body {{
  font-family: Inter, system-ui, sans-serif; color: #eef1f8; padding: 56px 60px 44px;
  background: radial-gradient(900px 600px at 0% 0%, rgba(108,123,255,.35), transparent 60%),
              radial-gradient(800px 600px at 100% 100%, rgba(255,122,168,.28), transparent 60%),
              radial-gradient(700px 500px at 100% 0%, rgba(67,227,164,.18), transparent 60%), #090d1a;
  display: flex; flex-direction: column; gap: 24px;
}}
header {{ display: flex; align-items: center; gap: 22px; }}
.logo {{ width: 84px; height: 84px; border-radius: 24px; display: grid; place-items: center;
  background: linear-gradient(135deg, #43e3a4, #6c7bff); }}
h1 {{ font-family: "Space Grotesk", sans-serif; font-size: 64px; letter-spacing: -0.02em; line-height: 1; }}
.date {{ color: #8f98b3; font-size: 28px; margin-top: 8px; }}
.eyebrow {{ font-size: 24px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: #ffc25c;
  margin-bottom: 10px; }}
.eyebrow.green {{ color: #43e3a4; }}
.parlay {{ border-radius: 36px; padding: 30px 36px; background: rgba(13,18,36,.85);
  border: 3px solid transparent;
  background-image: linear-gradient(rgba(13,18,36,.92), rgba(13,18,36,.92)), linear-gradient(135deg, #ffc25c, #ff7aa8, #a77bff);
  background-origin: border-box; background-clip: padding-box, border-box; }}
.leg, .play {{ display: flex; align-items: center; gap: 22px; padding: 14px 0; }}
.leg + .leg, .play + .play {{ border-top: 1px solid rgba(255,255,255,.08); }}
.n {{ width: 54px; height: 54px; border-radius: 50%; flex: none; display: grid; place-items: center; font-weight: 700;
  font-size: 26px; color: #090d1a; background: linear-gradient(135deg, #ffc25c, #ff7aa8); }}
.what {{ flex: 1; min-width: 0; }}
.desc {{ font-family: "Space Grotesk", sans-serif; font-size: 38px; font-weight: 600; line-height: 1.15; }}
.meta {{ color: #8f98b3; font-size: 23px; margin-top: 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.price {{ text-align: right; flex: none; }}
.price b {{ display: block; font-family: "Space Grotesk", sans-serif; font-size: 40px; }}
.price span {{ color: #8f98b3; font-size: 21px; }}
.pay {{ display: flex; justify-content: space-between; align-items: flex-end; margin-top: 12px; padding-top: 18px;
  border-top: 1px solid rgba(255,255,255,.1); }}
.pay .right {{ text-align: right; }}
.label {{ color: #8f98b3; font-size: 21px; font-weight: 600; text-transform: uppercase; letter-spacing: .1em; }}
.big {{ font-family: "Space Grotesk", sans-serif; font-size: 72px; font-weight: 700; line-height: 1.05; }}
.gold {{ color: #ffc25c; }}
.plays {{ border-radius: 32px; padding: 24px 36px 14px; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.09); }}
.plays .desc {{ font-size: 32px; }} .plays .price b {{ font-size: 34px; color: #43e3a4; }}
.record {{ display: flex; gap: 18px; margin-top: auto; }}
.record div {{ flex: 1; text-align: center; padding: 20px 10px; border-radius: 24px; background: rgba(255,255,255,.05);
  border: 1px solid rgba(255,255,255,.09); }}
.record b {{ display: block; font-family: "Space Grotesk", sans-serif; font-size: 44px; }}
.record span {{ color: #8f98b3; font-size: 21px; text-transform: uppercase; letter-spacing: .08em; font-weight: 600; }}
footer {{ display: flex; justify-content: space-between; color: #5d6684; font-size: 21px; }}
.handle {{ color: #eef1f8; font-weight: 600; }}
</style></head>
<body>
  <header>
    <div class="logo"><svg viewBox="0 0 24 24" width="44" height="44"><path d="M13.5 2 5 13.5h6L9.5 22 19 9.5h-6.2z" fill="#090d1a"/></svg></div>
    <div><h1>Daily Picks</h1><div class="date">{day:%A, %B} {day.day}</div></div>
  </header>
  {parlay_html}
  {plays_html}
  {record_html}
  <footer><span>Every pick graded, losses included · 21+ · Bet responsibly · 1-800-GAMBLER</span>{handle}</footer>
</body></html>
"""


def write(data=None):
    """Write picks/card.html from today's picks file. Returns the path."""
    if data is None:
        data = json.loads((PICKS_DIR / "latest.json").read_text())
    path = PICKS_DIR / "card.html"
    path.write_text(build_html(data))
    return path
