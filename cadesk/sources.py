"""Fetchers. Each returns a list of raw dicts: title, url, date, snippet, source, hint, official."""
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import date, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests
from bs4 import BeautifulSoup

from .textutil import find_dates, strip_html

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36 CADeskDaily/1.0")
IST_OFFSET = timedelta(hours=5, minutes=30)


class Fetcher:
    def __init__(self, cfg, session=None):
        self.cfg = cfg
        self.s = session or requests.Session()
        self.s.headers.update({"User-Agent": UA, "Accept-Language": "en-IN,en;q=0.9"})
        self.delay = float(cfg.get("request_delay_seconds", 1.0))
        self.timeout = float(cfg.get("timeout_seconds", 20))
        self._last = 0.0

    def get(self, url):
        wait = self.delay - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        last_err = None
        for attempt in range(2):
            try:
                r = self.s.get(url, timeout=self.timeout)
                self._last = time.time()
                r.raise_for_status()
                return r
            except requests.RequestException as e:
                last_err = e
                time.sleep(1.0 * (attempt + 1))
        raise last_err

    def is_official(self, url):
        host = urllib.parse.urlparse(url or "").netloc.lower()
        return any(host == d or host.endswith("." + d) or host.endswith(d) for d in self.cfg.get("official_domains", []))


def _pub_day(text):
    if not text:
        return None
    try:
        dt = parsedate_to_datetime(text)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone(IST_OFFSET))
        return dt.date()
    except Exception:
        ds = find_dates(text)
        return ds[0] if ds else None


def parse_rss(xml_text, source_name="", hint=""):
    """Parse RSS 2.0 or Atom into raw items."""
    out = []
    try:
        root = ET.fromstring(xml_text.encode("utf-8") if isinstance(xml_text, str) else xml_text)
    except ET.ParseError:
        return out
    ns_atom = "{http://www.w3.org/2005/Atom}"
    items = root.findall(".//item") or root.findall(f".//{ns_atom}entry")
    for it in items:
        def tx(tag):
            el = it.find(tag)
            if el is None:
                el = it.find(ns_atom + tag)
            return (el.text or "").strip() if el is not None and el.text else ""
        title = strip_html(tx("title"))
        link = tx("link")
        if not link:
            le = it.find(ns_atom + "link")
            link = le.get("href", "") if le is not None else ""
        src_el = it.find("source")
        src = (src_el.text or "").strip() if src_el is not None and src_el.text else source_name
        if src_el is not None and " - " in title and title.endswith(src):
            title = title[: -len(src)].rstrip(" -")
        desc = tx("description") or tx("summary") or tx("content")
        snippet = strip_html(desc)
        if snippet.startswith(title):
            snippet = snippet[len(title):].strip(" -")
        if src and snippet.endswith(src):
            snippet = snippet[: -len(src)].strip(" -")
        out.append({"title": title, "url": link, "date": _pub_day(tx("pubDate") or tx("published") or tx("updated")),
                    "snippet": snippet, "source": src or source_name, "hint": hint})
    return out


def google_news(f: Fetcher, query, day: date, hint):
    g = f.cfg["google_news"]
    q = f'{query} after:{(day - timedelta(days=1)).isoformat()} before:{(day + timedelta(days=1)).isoformat()}'
    url = f'{g["base"]}?q={urllib.parse.quote(q)}&{g["params"]}'
    r = f.get(url)
    items = parse_rss(r.text, "Google News", hint)
    keep = []
    for x in items:
        if x["date"] is None or x["date"] == day:
            x["official"] = f.is_official(x["url"]) or any(k in x["source"].lower() for k in ["pib", "press information bureau", "cbdt", "cbic", "icai", "rbi", "sebi"])
            keep.append(x)
    return keep


def rss_feed(f: Fetcher, feed, day: date):
    urls = []
    if feed.get("day_url"):
        urls.append(feed["day_url"].replace("{yyyymmdd}", day.strftime("%Y%m%d"))
                    .replace("{yyyy}", day.strftime("%Y")).replace("{mm}", day.strftime("%m")).replace("{dd}", day.strftime("%d")))
    urls.append(feed["url"])
    out, seen = [], set()
    for u in urls:
        try:
            r = f.get(u)
        except Exception:
            continue
        for x in parse_rss(r.text, feed["name"], feed.get("c", "")):
            if x["date"] == day and x["url"] not in seen:
                seen.add(x["url"])
                x["official"] = f.is_official(x["url"])
                out.append(x)
        if out:
            break
    return out


def parse_listing(html_text, base_url, day: date, name, hint):
    """Generic listing page parser: finds links whose row contains the target date."""
    soup = BeautifulSoup(html_text, "html.parser")
    for t in soup(["script", "style", "noscript", "nav", "footer", "header"]):
        t.decompose()
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        text = a.get_text(" ", strip=True)
        if len(text) < 20 or len(text) > 400:
            continue
        row = a
        found = None
        for _ in range(4):
            row = row.parent
            if row is None:
                break
            ds = find_dates(row.get_text(" ", strip=True))
            if ds:
                found = ds
                break
        if not found or day not in found[:3]:
            continue
        url = urllib.parse.urljoin(base_url, a["href"])
        if not url.startswith("http") or url in seen:
            continue
        seen.add(url)
        if url.startswith("http://"):
            url = "https://" + url[len("http://"):]
        out.append({"title": text, "url": url, "date": day, "snippet": "", "source": name, "hint": hint, "official": True})
    return out


def official_page(f: Fetcher, page, day: date):
    r = f.get(page["url"])
    return parse_listing(r.text, page["url"], day, page["name"], page.get("c", ""))
