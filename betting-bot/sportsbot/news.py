"""Daily news check with Perplexity: injuries, rest and lineup news for the games the parlay could use.

One request a day covers the best few candidate games. A game with worrying news is kept out of the parlay,
and the app shows what was found, with source links. Needs the PERPLEXITY_API_KEY secret; without it, or if
Perplexity fails, the picks go out as usual without a news check.

Perplexity retired its old Sonar Chat Completions API in September 2026 in favour of the Agent API, which
follows the OpenAI "Responses" format. The exact request format isn't confirmed here, so a few known forms are
tried in order. Rejected requests are not answered, so they shouldn't cost anything.
"""
import json
import os
import re
from datetime import datetime, timezone

import requests

from .config import PICKS_DIR

API_KEY = os.environ.get("PERPLEXITY_API_KEY", "")
BASE = "https://api.perplexity.ai"
MAX_GAMES = int(os.environ.get("SPORTSBOT_NEWS_GAMES", "6"))
MAX_OUTPUT_TOKENS = 900

# Tried in order until one is accepted: (path, extra request fields).
ATTEMPTS = [
    ("/v1/responses", {"preset": "fast"}),
    ("/v1/agent", {"preset": "fast"}),
    ("/v1/responses", {"model": "perplexity/sonar"}),
]


def news_path(day, late_at=None):
    """Morning check: picks/news/<date>.json. Late checks: picks/news/<date>-late-<HHMM UTC>.json."""
    suffix = f"-late-{late_at:%H%M}" if late_at else ""
    return PICKS_DIR / "news" / f"{day.isoformat()}{suffix}.json"


def game_key(row):
    return f"{row['sport']}|{row['away']}|{row['home']}"


def _question(day, games, late=False):
    lines = [f"{i}. {g['away']} at {g['home']} ({g['sport'].upper()}, {day:%B %d, %Y})" for i, g in enumerate(games, 1)]
    if late:
        intro = ("These games start within the next few hours. For each one, search for the LATEST news from the "
                 "last 12 hours: the most recent official injury report, players ruled out or downgraded, "
                 "confirmed starting goalies (hockey), inactive lists (football), and late scratches.\n\n")
    else:
        intro = ("You are checking sports news for a betting model that only knows past scores. For each game "
                 "below, search for news from the last 48 hours that the betting odds might not fully reflect or "
                 "that a scores-only model would miss: injuries or illness to important players, star players "
                 "resting or questionable, suspensions, a confirmed starting goalie (hockey) or quarterback "
                 "(football) change, or a major trade.\n\n")
    return (
        intro + "\n".join(lines) + "\n\n"
        "Reply with ONLY this JSON and nothing else:\n"
        '{"games": [{"n": 1, "concern": true, "summary": "one short sentence", "source": "https://..."}]}\n'
        '"source" is the web address of the article the summary comes from (leave it "" if there is none).\n'
        'Use "concern": true only for significant news about an important player or the starting goalie or '
        'quarterback. If nothing significant was found, use "concern": false and "summary": "No major news found."'
    )


def _post(path, body, timeout=90):
    return requests.post(BASE + path, json=body, timeout=timeout,
                         headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"})


def ask(question, post=None):
    """Send one web-search question. Returns (answer text, source URLs, which request form worked)."""
    post = post or _post
    errors = []
    for path, extra in ATTEMPTS:
        for recency in ("week", None):  # with a recency filter first; without it if the filter is rejected
            tool = {"type": "web_search"}
            if recency:
                tool["filters"] = {"search_recency_filter": recency}
            body = {**extra, "input": question, "max_output_tokens": MAX_OUTPUT_TOKENS, "tools": [tool]}
            resp = post(path, body)
            if resp.status_code in (401, 403):
                raise RuntimeError(f"Perplexity refused the key ({resp.status_code}): {resp.text[:200]}")
            if resp.status_code == 429:
                raise RuntimeError("Perplexity rate limit or out of credit (429)")
            if resp.ok:
                data = resp.json()
                return answer_text(data), source_urls(data), f"{path} {extra} recency={recency}"
            errors.append(f"{path} {extra} recency={recency}: {resp.status_code} {resp.text[:200]}")
    raise RuntimeError("Perplexity rejected every request form:\n" + "\n".join(errors))


def answer_text(data):
    """The answer from a Responses-style (or older chat-style) reply."""
    if isinstance(data.get("output_text"), str) and data["output_text"].strip():
        return data["output_text"]
    parts = []
    for item in data.get("output") or []:
        for c in item.get("content") or [] if isinstance(item, dict) else []:
            if isinstance(c, dict) and isinstance(c.get("text"), str):
                parts.append(c["text"])
    if parts:
        return "\n".join(parts)
    choices = data.get("choices") or []
    if choices:
        return choices[0].get("message", {}).get("content", "")
    return ""


def source_urls(data):
    """Source links from wherever the reply puts them, in order, without repeats."""
    urls = []

    def add(u):
        if isinstance(u, str) and u.startswith("http") and u not in urls:
            urls.append(u)

    for u in data.get("citations") or []:
        add(u if isinstance(u, str) else (u or {}).get("url"))
    for r in data.get("search_results") or []:
        add((r or {}).get("url"))
    for item in data.get("output") or []:
        if not isinstance(item, dict):
            continue
        for r in item.get("results") or item.get("search_results") or []:
            add((r or {}).get("url") if isinstance(r, dict) else None)
        for c in item.get("content") or []:
            for a in (c or {}).get("annotations") or [] if isinstance(c, dict) else []:
                add((a or {}).get("url"))
    return urls[:8]


def parse_answer(text, n_games):
    """{game number: (concern, summary)} from the JSON the model was asked for. Missing games are left out."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return {}
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError:
        return {}
    out = {}
    for g in data.get("games") or []:
        try:
            n = int(g.get("n"))
        except (TypeError, ValueError):
            continue
        if 1 <= n <= n_games:
            summary = re.sub(r"\s*\[(web:)?\d+\]", "", str(g.get("summary") or "")).strip()
            source = g.get("source") if isinstance(g.get("source"), str) and g["source"].startswith("http") else ""
            out[n] = (g.get("concern") is True, summary or "No details given.", source)
    return out


def check(day, games, post=None, late_at=None):
    """Check news for `games` (dicts with sport, home, away). One request; the morning check is cached for the day.

    late_at: the time of a late (close to game time) check. Late checks always ask again.

    Returns {game_key: {"status": "concern" | "clear" | "unknown", "summary": ..., "sources": [...]}},
    or {} when there's no key, no games, or Perplexity fails (the reason is printed).
    """
    games = games[:MAX_GAMES]
    if not games:
        return {}
    path = news_path(day, late_at)
    keys = [game_key(g) for g in games]
    if path.exists() and not late_at:
        saved = json.loads(path.read_text())
        if all(k in saved.get("games", {}) for k in keys):  # already checked today: no second request
            return saved["games"]
    if not API_KEY and post is None:
        return {}
    try:
        text, urls, form = ask(_question(day, games, late=bool(late_at)), post)
    except Exception as exc:  # the news check must never stop the picks
        print(f"News check skipped: {exc}")
        return {}
    found = parse_answer(text, len(games))
    print(f"News check done ({form}): {len(found)} of {len(games)} games answered, {len(urls)} sources.")
    result = {}
    for i, k in enumerate(keys, 1):
        if i in found:
            concern, summary, source = found[i]
            # Each game's own source if given; otherwise the answer's sources, but only when one game had news
            # (with several, there's no telling which link is which game's).
            n_concerns = sum(1 for f in found.values() if f[0])
            sources = [source] if source else (urls if concern and n_concerns == 1 else [])
            result[k] = {"status": "concern" if concern else "clear", "summary": summary, "sources": sources}
        else:
            result[k] = {"status": "unknown", "summary": "The news check didn't cover this game.", "sources": []}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"date": day.isoformat(), "checked": datetime.now(timezone.utc).isoformat(
        timespec="seconds"), "request_form": form, "answer": text, "games": result}, indent=1) + "\n")
    return result


def late_check(data, now, post=None):
    """Re-check news close to game time for the games you're most likely to bet: the parlay and value bets.

    `data` is the app's latest.json. Uses no odds requests. Adds "late_news" to those games and parlay legs and
    returns the late results ({} when nothing was checked).
    """
    targets = []
    legs = (data.get("parlay") or {}).get("legs") or []
    for leg in legs:
        targets.append(leg)
    for g in data.get("games") or []:
        if (g.get("moneyline") or {}).get("value") or (g.get("total") or {}).get("value"):
            targets.append(g)

    def upcoming(g):
        start = g.get("start")
        if not start:
            return False
        when = datetime.fromisoformat(start.replace("Z", "+00:00"))
        return (when - now).total_seconds() > 10 * 60  # skip games that have started or are about to

    games, seen = [], set()
    for g in targets:
        k = game_key(g)
        if k not in seen and upcoming(g):
            seen.add(k)
            games.append({"sport": g["sport"], "home": g["home"], "away": g["away"]})
    if not games:
        return {}
    from datetime import date as _date
    results = check(_date.fromisoformat(data["date"]), games, post=post, late_at=now)
    stamp = now.isoformat(timespec="seconds")
    for item in list(data.get("games") or []) + legs:
        info = results.get(game_key(item))
        if info:
            item["late_news"] = {**info, "checked": stamp}
    if results:
        data["late_checked"] = stamp
    return results
