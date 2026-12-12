#!/usr/bin/env python3
"""already-been-built: Already been built? Don't reinvent the wheel: check before your agent builds it.

Zero dependencies. Python 3.8+. Reads public data only:
  - GitHub search API (supply: who already built this?)
  - GitHub Trending (momentum: what is hot right now?)
  - Hacker News via Algolia (demand: did people care when it was posted?)
  - npm registry (packages that already do it)

Usage:
  already_been_built.py check "local llm router" --also "ollama proxy" "model gateway"
  already_been_built.py trending --since weekly --lang python
  already_been_built.py check "..." --json      # machine-readable, for agents

Set GITHUB_TOKEN (or have `gh` logged in) to lift the search rate limit
from 10 to 30 requests a minute. Nothing is sent anywhere else.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

__version__ = "0.2.0"
UA = "already-been-built/" + __version__ + " (+https://github.com/manuelpaulo/already-been-built)"
TIMEOUT = 20

# ---------------------------------------------------------------- fetching


class FetchError(Exception):
    pass


def _token() -> str | None:
    for k in ("GITHUB_TOKEN", "GH_TOKEN"):
        if os.environ.get(k):
            return os.environ[k]
    try:
        out = subprocess.run(["gh", "auth", "token"], capture_output=True,
                             text=True, timeout=5)
        tok = out.stdout.strip()
        return tok or None
    except Exception:
        return None


def http_get(url: str, accept: str = "application/json", auth: bool = False) -> str:
    """GET a URL and return the body. Tests replace this function."""
    headers = {"User-Agent": UA, "Accept": accept}
    if auth:
        tok = _token()
        if tok:
            headers["Authorization"] = "Bearer " + tok
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (403, 429) and "api.github.com" in url:
            raise FetchError("GitHub rate limit hit. Set GITHUB_TOKEN or run "
                             "`gh auth login`, then try again.") from e
        raise FetchError("HTTP %s for %s" % (e.code, url)) from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise FetchError("Could not reach %s (%s)" % (url.split('/')[2], e)) from e


def get_json(url: str, auth: bool = False) -> dict:
    return json.loads(http_get(url, auth=auth))


# ---------------------------------------------------------------- sources


def github_search(query: str, per_page: int = 30) -> dict:
    q = urllib.parse.quote(query + " in:name,description,topics fork:false")
    url = ("https://api.github.com/search/repositories?q=%s&sort=stars&order=desc"
           "&per_page=%d" % (q, per_page))
    return get_json(url, auth=True)


def hn_search(query: str) -> dict:
    url = ("https://hn.algolia.com/api/v1/search?tags=story&hitsPerPage=20&query="
           + urllib.parse.quote(query))
    return get_json(url)


def npm_search(query: str) -> dict:
    url = ("https://registry.npmjs.org/-/v1/search?size=10&text="
           + urllib.parse.quote(query))
    return get_json(url)


ROW = re.compile(r'<article class="Box-row".*?</article>', re.S)


def _num(s: str) -> int:
    s = re.sub(r"[^\d]", "", s or "")
    return int(s) if s else 0


def parse_trending(page: str) -> list[dict]:
    """Parse github.com/trending HTML into a list of repos."""
    out = []
    for block in ROW.findall(page):
        m = re.search(r'<h2[^>]*>\s*<a[^>]*href="/([^"/]+/[^"/]+)"', block, re.S)
        if not m:
            continue
        desc = re.search(r'<p class="[^"]*col-9[^"]*"[^>]*>(.*?)</p>', block, re.S)
        lang = re.search(r'itemprop="programmingLanguage">([^<]+)<', block)
        stars = re.search(r'href="/[^"]+/stargazers"[^>]*>.*?</svg>\s*([\d,]+)', block, re.S)
        gained = re.search(r'([\d,]+)\s+stars?\s+(today|this week|this month)', block)
        out.append({
            "repo": m.group(1),
            "description": html.unescape(re.sub(r"<[^>]+>", "", desc.group(1))).strip() if desc else "",
            "language": lang.group(1).strip() if lang else "",
            "stars": _num(stars.group(1)) if stars else 0,
            "gained": _num(gained.group(1)) if gained else 0,
        })
    return out


def trending(since: str = "daily", lang: str = "") -> list[dict]:
    path = "/" + urllib.parse.quote(lang.lower()) if lang else ""
    url = "https://github.com/trending%s?since=%s" % (path, since)
    return parse_trending(http_get(url, accept="text/html"))


# ---------------------------------------------------------------- analysis

STOP = set("""a an and are as at be by for from has have in into is it its of on
or that the this to with your you our we can all any app apps tool tools using use
based open source opensource simple fast lightweight new best free library framework
project official awesome list curated collection more one like via not made built
make get just via written powered support supports""".split())


def _words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z][a-z0-9+\-]{1,}", text.lower()) if w not in STOP]


def themes(repos: list[dict], top: int = 12) -> list[tuple[str, int]]:
    """Most common terms and bigrams across trending descriptions."""
    c: Counter = Counter()
    for r in repos:
        ws = _words(r.get("description", "") + " " + r["repo"].split("/")[1].replace("-", " "))
        seen = set(ws) | {a + " " + b for a, b in zip(ws, ws[1:])}
        c.update(seen)
    # a bigram that appears as often as its parts is the better label
    items = [(k, v) for k, v in c.items() if v >= 2]
    items.sort(key=lambda kv: (-kv[1], -len(kv[0])))
    picked: list[tuple[str, int]] = []
    for k, v in items:
        if any(k in p or p in k for p, pv in picked if pv == v):
            continue
        picked.append((k, v))
        if len(picked) >= top:
            break
    return picked


def _parse_time(s: str) -> datetime | None:
    try:
        return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception:
        return None


def score_supply(total: int, repos: list[dict], now: datetime) -> dict:
    top = max((r["stars"] for r in repos), default=0)
    big = sum(1 for r in repos if r["stars"] >= 1000)
    fresh = [r for r in repos if r.get("created") and
             now - r["created"] <= timedelta(days=90) and r["stars"] >= 50]
    s = (min(40.0, 10 * math.log10(1 + total))
         + min(30.0, 10 * math.log10(1 + top / 10))
         + min(20.0, 5.0 * big)
         + min(10.0, 2.5 * len(fresh)))
    return {"score": round(s), "total": total, "top_stars": top,
            "over_1k": big, "fresh_90d": len(fresh)}


def score_demand(hn_points: int, hn_stories: int, npm_hits: int) -> dict:
    s = min(85.0, 25 * math.log10(1 + hn_points / 20)) + min(15.0, 1.5 * npm_hits)
    return {"score": round(s), "hn_points": hn_points, "hn_stories": hn_stories,
            "npm_packages": npm_hits}


def label_supply(s: int) -> str:
    return ("Blue ocean" if s < 25 else "Open water" if s < 50
            else "Crowded" if s < 75 else "Red ocean")


def verdict(supply: int, demand: int, fresh: int) -> tuple[str, str]:
    hi_s, hi_d = supply >= 50, demand >= 35
    if not hi_s and hi_d:
        return ("BUILD", "People have asked for this and nobody owns it yet.")
    if not hi_s and not hi_d:
        return ("VALIDATE FIRST", "Empty space can mean nobody wants it. "
                "Find 3 people with the problem before writing code.")
    if hi_s and hi_d:
        if fresh >= 3:
            return ("RIDE THE WAVE, DIFFERENTLY", "The space is hot right now "
                    "and new entrants still break through, but only with a sharp, "
                    "different angle.")
        return ("DIFFERENTIATE OR CONTRIBUTE", "Real demand, strong incumbents. "
                "Ship a clearly different angle or improve an existing project.")
    return ("SKIP OR USE EXISTING", "Crowded and quiet. An existing project "
            "probably already does what you need.")


def _repo_row(it: dict) -> dict:
    return {
        "repo": it["full_name"],
        "url": it["html_url"],
        "stars": it.get("stargazers_count", 0),
        "description": (it.get("description") or "").strip(),
        "created": _parse_time(it.get("created_at", "")),
        "pushed": _parse_time(it.get("pushed_at", "")),
        "topics": it.get("topics") or [],
        "archived": it.get("archived", False),
    }


def check(idea: str, also: list[str] | None = None, now: datetime | None = None,
          trending_since: str = "weekly") -> dict:
    now = now or datetime.now(timezone.utc)
    queries = [idea] + list(also or [])
    errors: list[str] = []

    repos: dict[str, dict] = {}
    total = 0
    gh_ok = False
    for q in queries:
        try:
            data = github_search(q)
        except FetchError as e:
            errors.append(str(e))
            continue
        gh_ok = True
        total = max(total, int(data.get("total_count", 0)))
        for it in data.get("items", []):
            row = _repo_row(it)
            repos.setdefault(row["repo"], row)
    ranked = sorted(repos.values(), key=lambda r: -r["stars"])

    hn_points = hn_stories = 0
    hn_top: list[dict] = []
    seen_hn = set()
    for q in queries:
        try:
            for h in hn_search(q).get("hits", []):
                if h.get("objectID") in seen_hn:
                    continue
                seen_hn.add(h.get("objectID"))
                pts = int(h.get("points") or 0)
                hn_points += pts
                hn_stories += 1
                hn_top.append({"title": h.get("title") or "", "points": pts,
                               "url": "https://news.ycombinator.com/item?id=%s" % h.get("objectID"),
                               "date": (h.get("created_at") or "")[:10]})
        except FetchError as e:
            errors.append(str(e))
    hn_top.sort(key=lambda h: -h["points"])

    npm: list[dict] = []
    try:
        for o in npm_search(idea).get("objects", []):
            p = o.get("package", {})
            npm.append({"name": p.get("name"), "description": p.get("description") or "",
                        "url": (p.get("links") or {}).get("npm", "")})
    except FetchError as e:
        errors.append(str(e))

    hot: list[dict] = []
    try:
        idea_words = set(_words(" ".join(queries)))
        for r in trending(trending_since):
            text = set(_words(r["description"] + " " + r["repo"].replace("-", " ").replace("/", " ")))
            overlap = idea_words & text
            if len(overlap) >= max(1, min(2, len(idea_words) // 2)):
                hot.append(dict(r, matched=sorted(overlap)))
    except FetchError as e:
        errors.append(str(e))

    sup = score_supply(total, ranked, now)
    dem = score_demand(hn_points, hn_stories, len(npm))
    v, why = verdict(sup["score"], dem["score"], sup["fresh_90d"])
    if not gh_ok:
        v, why = ("INCOMPLETE", "GitHub search failed, so there is no supply data. "
                  "Do not read the scores below as an empty market.")
    return {
        "idea": idea, "queries": queries, "checked_at": now.strftime("%Y-%m-%d %H:%M UTC"),
        "verdict": v, "why": why,
        "supply": dict(sup, label=label_supply(sup["score"])),
        "demand": dem,
        "competitors": ranked[:10],
        "trending_now": hot[:5],
        "hn": hn_top[:5],
        "npm": npm[:5],
        "errors": sorted(set(errors)),
    }


# ---------------------------------------------------------------- output


def _ago(d: datetime | None, now: datetime) -> str:
    if not d:
        return "?"
    days = (now - d).days
    if days < 1:
        return "today"
    if days < 60:
        return "%dd ago" % days
    if days < 730:
        return "%dmo ago" % (days // 30)
    return "%dy ago" % (days // 365)


def _k(n: int) -> str:
    return "%.1fk" % (n / 1000) if n >= 1000 else str(n)


def _bar(score: int, width: int = 20) -> str:
    full = round(score / 100 * width)
    return "█" * full + "░" * (width - full)


def render(r: dict, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    s, d = r["supply"], r["demand"]
    L = []
    L.append("# already-been-built: %s" % r["idea"])
    L.append("")
    L.append("**Verdict: %s.** %s" % (r["verdict"], r["why"]))
    L.append("")
    L.append("```")
    L.append("Supply  %s %3d  %s" % (_bar(s["score"]), s["score"], s["label"]))
    L.append("Demand  %s %3d" % (_bar(d["score"]), d["score"]))
    L.append("```")
    L.append("")
    L.append("- %s GitHub repos match. Biggest has %s stars. %d over 1k stars. "
             "%d new ones (90 days, 50+ stars)." % (
                 "{:,}".format(s["total"]), _k(s["top_stars"]), s["over_1k"], s["fresh_90d"]))
    L.append("- Hacker News: %d stories, %s points in total. npm: %d packages." % (
        d["hn_stories"], "{:,}".format(d["hn_points"]), d["npm_packages"]))
    if r["competitors"]:
        L.append("")
        L.append("## Already exists")
        L.append("")
        L.append("| Repo | Stars | Created | Last push | What it does |")
        L.append("|---|---:|---|---|---|")
        for c in r["competitors"]:
            desc = c["description"].replace("|", "/")
            desc = desc[:90] + ("…" if len(desc) > 90 else "")
            flag = " (archived)" if c["archived"] else ""
            L.append("| [%s](%s)%s | %s | %s | %s | %s |" % (
                c["repo"], c["url"], flag, _k(c["stars"]), _ago(c["created"], now),
                _ago(c["pushed"], now), desc))
    if r["trending_now"]:
        L.append("")
        L.append("## Trending this week in the same space")
        L.append("")
        for t in r["trending_now"]:
            L.append("- [%s](https://github.com/%s): +%s stars. %s" % (
                t["repo"], t["repo"], _k(t["gained"]), t["description"][:100]))
    if r["hn"]:
        L.append("")
        L.append("## Hacker News")
        L.append("")
        for h in r["hn"]:
            L.append("- [%s](%s): %d points, %s" % (h["title"], h["url"], h["points"], h["date"]))
    if r["npm"]:
        L.append("")
        L.append("## npm")
        L.append("")
        for p in r["npm"]:
            L.append("- [%s](%s): %s" % (p["name"], p["url"], p["description"][:100]))
    if r["errors"]:
        L.append("")
        L.append("> Partial result. " + " ".join(r["errors"]))
    L.append("")
    L.append("_Checked %s with already-been-built %s. Queries: %s._" % (
        r["checked_at"], __version__, ", ".join('"%s"' % q for q in r["queries"])))
    return "\n".join(L)


def render_trending(repos: list[dict], since: str) -> str:
    unit = {"daily": "today", "weekly": "this week", "monthly": "this month"}.get(since, "")
    L = ["# GitHub Trending (%s)" % since, ""]
    th = themes(repos)
    if th:
        L.append("**Themes:** " + ", ".join("%s (%d)" % (k, v) for k, v in th))
        L.append("")
    L.append("| # | Repo | +Stars %s | Stars | Lang | What it does |" % unit)
    L.append("|---:|---|---:|---:|---|---|")
    for i, r in enumerate(repos, 1):
        L.append("| %d | [%s](https://github.com/%s) | %s | %s | %s | %s |" % (
            i, r["repo"], r["repo"], _k(r["gained"]), _k(r["stars"]), r["language"],
            r["description"].replace("|", "/")[:100]))
    return "\n".join(L)


def _jsonable(o):
    if isinstance(o, datetime):
        return o.strftime("%Y-%m-%d")
    raise TypeError(type(o))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="already-been-built", description=__doc__.split("\n")[0])
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check", help="Does this already exist? Is anyone asking for it?")
    c.add_argument("idea", help='Short description, e.g. "markdown to slides cli"')
    c.add_argument("--also", nargs="*", default=[], help="Other phrasings to search")
    c.add_argument("--json", action="store_true", help="Print JSON instead of Markdown")

    t = sub.add_parser("trending", help="What is gaining stars right now, and which themes")
    t.add_argument("--since", choices=["daily", "weekly", "monthly"], default="daily")
    t.add_argument("--lang", default="", help="Language filter, e.g. python")
    t.add_argument("--json", action="store_true")

    a = p.parse_args(argv)
    try:
        if a.cmd == "check":
            r = check(a.idea, a.also)
            print(json.dumps(r, default=_jsonable, indent=2) if a.json else render(r))
            return 2 if r["verdict"] == "INCOMPLETE" else 0
        repos = trending(a.since, a.lang)
        if a.json:
            print(json.dumps({"since": a.since, "themes": themes(repos), "repos": repos}, indent=2))
        else:
            print(render_trending(repos, a.since))
        return 0
    except FetchError as e:
        print("already-been-built: " + str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
