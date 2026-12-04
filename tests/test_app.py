import json
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(ROOT))
os.environ["CADESK_DATA"] = tempfile.mkdtemp(prefix="cadesk_test_")

from cadesk import exporters  # noqa: E402
from cadesk.classify import categorise  # noqa: E402
from cadesk.duedates import due_item, due_rows  # noqa: E402
from cadesk.edition import build, dedupe  # noqa: E402
from cadesk.sources import Fetcher, parse_listing, parse_rss  # noqa: E402
from cadesk.store import Store, load_config  # noqa: E402
from cadesk.textutil import find_dates, house_style, style_violations  # noqa: E402

DAY = date(2026, 11, 25)
KEYS = {"c", "t", "d", "i", "v", "h", "s", "w", "src", "u"}


class FakeResp:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass


class FakeFetcher(Fetcher):
    def get(self, url):
        if "news.google.com" in url:
            return FakeResp((FIX / "gnews.xml").read_text())
        if "taxguru" in url:
            return FakeResp((FIX / "wp.xml").read_text())
        if "icai.org" in url:
            return FakeResp((FIX / "icai.html").read_text())
        if "rbi.org.in" in url:
            return FakeResp((FIX / "rbi.html").read_text())
        raise ConnectionError("blocked in test: " + url)


def cfg_small():
    cfg = load_config()
    cfg["request_delay_seconds"] = 0
    cfg["google_news"]["queries"] = cfg["google_news"]["queries"][:2]
    cfg["ai"]["enabled"] = False
    return cfg


def test_house_style_removes_banned():
    s = house_style("Rule 96(10) omitted — CBIC | Rs. 500 crore ~ pool [draft] Furthermore, it applies")
    assert style_violations(s) == []
    assert "500 crore" in s


def test_find_dates_formats():
    t = "Issued 25.11.2026, also 2026-11-25, 25-Nov-2026 and November 25, 2026"
    assert set(find_dates(t)) == {DAY}


def test_due_rows_window_and_weekend():
    rows = due_rows(date(2026, 12, 3), 60)
    ds = [r["d"] for r in rows]
    assert ds == sorted(ds)
    assert "2026-12-15" in ds and "2026-12-31" in ds and "2027-01-31" in ds
    sunday = [r for r in rows if r["d"] == "2026-12-20"]
    assert sunday and "Sunday" in sunday[0]["n"]
    item = due_item(date(2026, 12, 3))
    assert item["c"] == "dd" and item["rows"] and KEYS <= set(item)


def test_april_tds_is_30th():
    rows = due_rows(date(2027, 4, 1), 30)
    assert any(r["d"] == "2027-04-30" and "TDS" in r["h"] for r in rows)


def test_parse_rss_and_dedupe():
    items = parse_rss((FIX / "gnews.xml").read_text(), "Google News", "dt")
    assert items[0]["source"] == "Taxscan" and not items[0]["title"].endswith("Taxscan")
    late = [x for x in items if "co-lending" in x["title"]][0]
    assert late["date"] == DAY  # 20:00 GMT on 24 Nov is 25 Nov in IST
    same_day = [x for x in items if x["date"] == DAY]
    merged = dedupe(same_day)
    cb = [x for x in merged if "10AB" in x["title"]]
    assert len(cb) == 1 and cb[0]["n_sources"] == 2


def test_listing_parser_picks_only_target_date():
    out = parse_listing((FIX / "icai.html").read_text(), "https://www.icai.org/category/announcements", DAY, "ICAI", "au")
    titles = [x["title"] for x in out]
    assert len(out) == 2 and all("Navigation" not in t for t in titles)
    assert all(x["url"].startswith("https://") for x in out)
    rbi = parse_listing((FIX / "rbi.html").read_text(), "https://www.rbi.org.in/Scripts/BS_CircularIndexDisplay.aspx", DAY, "RBI", "mk")
    assert len(rbi) == 1 and "Co-Lending" in rbi[0]["title"]


def test_categorise():
    assert categorise("GSTR-9 annual return checklist") == "gst"
    assert categorise("SEBI circular on mutual fund settlement") == "mk"
    assert categorise("EPFO wage ceiling raised") == "lb"


def test_build_edition_end_to_end(tmp_path):
    store = Store(tmp_path / "t.db")
    cfg = cfg_small()
    res = build(DAY, cfg, store, fetcher=FakeFetcher(cfg))
    assert res["count"] > 4 and res["style_issues"] == 0
    items = store.get(DAY.isoformat())
    assert items[0]["c"] == "dd" and items[0]["rows"]
    for x in items:
        assert KEYS <= set(x)
        assert x["u"] == "" or x["u"].startswith("https://")
        for k in ("h", "s", "w", "src"):
            assert style_violations(x[k]) == [], (k, x[k])
    hs = " ".join(x["h"] for x in items)
    assert "Old story" not in hs and "Another day" not in hs
    assert "Peer Review" in hs and "Co-Lending" in hs and "GSTR-9" in hs
    again = build(DAY, cfg, store, fetcher=FakeFetcher(cfg))
    assert again.get("skipped")
    logs = store.logs(DAY.isoformat())
    assert any(l["status"] == "error" for l in logs) and any(l["status"] == "ok" for l in logs)


def test_exports(tmp_path):
    store = Store(tmp_path / "e.db")
    cfg = cfg_small()
    build(DAY, cfg, store, fetcher=FakeFetcher(cfg))
    items = store.get(DAY.isoformat())
    assert exporters.to_csv(DAY.isoformat(), items).count("\n") > len(items)
    assert exporters.to_xlsx(DAY.isoformat(), items)[:2] == b"PK"
    js = exporters.data_js(store.all())
    assert js.startswith("window.EDS=") and "<" not in js
    page = exporters.offline_html((ROOT / "web" / "index.html").read_text(), store.all())
    assert '<script src="data.js">' not in page and 'class="offline"' in page
