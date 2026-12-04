"""Builds one edition for any date."""
import difflib
from datetime import date, timedelta

from . import ai
from .classify import categorise, impact, item_type, work_line
from .duedates import due_item
from .sources import Fetcher, google_news, official_page, rss_feed
from .store import data_dir
from .textutil import first_sentences, house_style, norm_title, style_violations

MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _similar(a, b, cut=0.82):
    return a == b or difflib.SequenceMatcher(None, a, b).ratio() >= cut


def collect(day: date, cfg, fetcher: Fetcher, store=None, progress=lambda *a: None):
    jobs = []
    g = cfg.get("google_news", {})
    if g.get("enabled", True):
        for q in g.get("queries", []):
            jobs.append(("Google News: " + q["q"], lambda q=q: google_news(fetcher, q["q"], day, q["c"])))
    for feed in cfg.get("rss_feeds", []):
        jobs.append((feed["name"], lambda feed=feed: rss_feed(fetcher, feed, day)))
    for page in cfg.get("official_pages", []):
        jobs.append((page["name"], lambda page=page: official_page(fetcher, page, day)))
    raw = []
    for k, (name, fn) in enumerate(jobs, 1):
        progress(k, len(jobs), name)
        try:
            got = fn()
            raw.extend(got)
            if store:
                store.log(day.isoformat(), name, "ok", len(got))
        except Exception as e:
            if store:
                store.log(day.isoformat(), name, "error", 0, f"{type(e).__name__}: {e}")
    return raw


def dedupe(raw: list) -> list:
    groups = []
    for x in raw:
        if not x.get("title") or not x.get("url"):
            continue
        n = norm_title(x["title"])
        if len(n) < 12:
            continue
        for g in groups:
            if _similar(n, g["n"]):
                g["all"].append(x)
                break
        else:
            groups.append({"n": n, "all": [x]})
    out = []
    for g in groups:
        best = sorted(g["all"], key=lambda x: (not x.get("official"), -len(x.get("snippet", ""))))[0]
        best = dict(best)
        best["n_sources"] = len({y.get("source") for y in g["all"]})
        best["official"] = any(y.get("official") for y in g["all"])
        if not best.get("snippet"):
            best["snippet"] = max((y.get("snippet", "") for y in g["all"]), key=len)
        out.append(best)
    return out


def to_item(x: dict, day: date) -> dict:
    title = house_style(x["title"])
    snip = house_style(first_sentences(x.get("snippet", ""), 2))
    d = x.get("date") or day
    if not snip or norm_title(snip) == norm_title(title):
        snip = f"Reported by {house_style(x.get('source') or 'source')} on {d.day} {MON[d.month-1]} {d.year}. Open the source for details."
    c = categorise(title, snip, x.get("hint", ""))
    return {
        "c": c, "t": item_type(c, title), "d": d.isoformat(),
        "i": impact(title, snip, x.get("official", False)),
        "v": "v" if x.get("official") or x.get("n_sources", 1) >= 2 else "s",
        "h": title, "s": snip, "w": work_line(c, title, snip),
        "src": house_style(x.get("source", "")) or "Source",
        "u": x["url"] if x["url"].startswith("https://") else "",
    }


def build(day: date, cfg, store, fetcher: Fetcher = None, progress=lambda *a: None, force=False) -> dict:
    ed = day.isoformat()
    if store.has(ed) and not force:
        return {"ed": ed, "skipped": True, "count": len(store.get(ed))}
    fetcher = fetcher or Fetcher(cfg)
    raw = collect(day, cfg, fetcher, store, progress)
    items = [to_item(x, day) for x in dedupe(raw)]
    recent = [norm_title(t) for t in store.recent_titles(ed)]
    items = [x for x in items if x["v"] == "v" and x["i"] == 3 or not any(_similar(norm_title(x["h"]), r, 0.9) for r in recent)]
    items.sort(key=lambda x: (-x["i"], x["v"] != "v", x["c"]))
    items = items[: int(cfg.get("max_items_per_edition", 120))]
    if ai.enabled(cfg) and items:
        progress(0, 0, "AI rewrite")
        ai.rewrite(cfg, items, log=lambda name, st, n, note="": store.log(ed, name, st, n, note))
        items = [x for x in items if x["c"] != "skip"]
        for x in items:
            for k in ("h", "s", "w"):
                x[k] = house_style(x[k])
    edition = [due_item(day, data_dir())] + items
    store.put(ed, edition)
    bad = [(x["h"], v) for x in edition for k in ("h", "s", "w", "src") for v in style_violations(x[k])]
    return {"ed": ed, "count": len(edition), "raw": len(raw), "style_issues": len(bad)}


def catchup(cfg, store, days: int, progress=lambda *a: None):
    done = []
    today = date.today()
    for k in range(days, -1, -1):
        d = today - timedelta(days=k)
        if not store.has(d.isoformat()):
            done.append(build(d, cfg, store, progress=progress))
    return done
