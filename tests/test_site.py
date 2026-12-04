import functools
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(ROOT))
os.environ["CADESK_DATA"] = tempfile.mkdtemp(prefix="cadesk_site_")

import site_build as SB  # noqa: E402
from cadesk import edition  # noqa: E402
from cadesk.sources import Fetcher  # noqa: E402
from cadesk.store import Store  # noqa: E402
from cadesk.textutil import style_violations  # noqa: E402


class FakeResp:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass


class FakeFetcher(Fetcher):
    def get(self, url):
        for key, f in (("news.google.com", "gnews.xml"), ("taxguru", "wp.xml"), ("icai.org", "icai.html"), ("rbi.org.in", "rbi.html")):
            if key in url:
                return FakeResp((FIX / f).read_text())
        raise ConnectionError("blocked in test")


@pytest.fixture()
def repo(tmp_path, monkeypatch):
    data, site = tmp_path / "data", tmp_path / "_site"
    shutil.copytree(ROOT / "data", data)
    monkeypatch.setattr(SB, "DATA", data)
    monkeypatch.setattr(SB, "SITE", site)
    monkeypatch.setattr(SB.JsonStore.__init__, "__defaults__", (data,))
    monkeypatch.setattr(edition, "Fetcher", FakeFetcher)
    return data, site


def test_fetch_range_and_skip(repo):
    data, _ = repo
    SB.main(["fetch", "--date", "2026-11-24", "--to", "2026-11-25"])
    st = SB.JsonStore(data)
    assert {"2026-11-24", "2026-11-25", "2026-12-03"} <= set(st.editions())
    items = st.get("2026-11-25")
    assert items[0]["c"] == "dd" and items[0]["rows"] and len(items) > 4
    for x in items:
        for k in ("h", "s", "w", "src"):
            assert style_violations(x.get(k, "")) == []
    before = (data / "editions" / "2026-11-25.json").read_text()
    SB.main(["fetch", "--date", "2026-11-25"])
    assert (data / "editions" / "2026-11-25.json").read_text() == before
    assert st.logs("2026-11-25")


def test_import_laptop(repo, tmp_path):
    data, _ = repo
    lap = Store(tmp_path / "lap.db")
    lap.put("2026-10-01", [{"c": "gst", "t": "n", "d": "2026-10-01", "i": 2, "v": "v", "h": "Laptop item", "s": "S", "w": "W", "src": "CBIC", "u": ""}])
    SB.main(["import-laptop", "--db", str(tmp_path / "lap.db")])
    assert SB.JsonStore(data).get("2026-10-01")[0]["h"] == "Laptop item"


def test_site_build_and_page(repo):
    data, site = repo
    st = SB.JsonStore(data)
    old = (date.today() - timedelta(days=90)).isoformat()
    items = st.get("2026-12-03")
    st.put(old, [dict(x, d=old) if x["c"] != "dd" else x for x in items[:12]])
    SB.main(["build", "--repo", "someone/ca-desk"])
    for f in ("index.html", "data.js", f"editions/{old}.json", "exports/CA_Desk_2026-12-03.xlsx", "exports/CA_Desk_2026-12-03.csv"):
        assert (site / f).exists(), f
    js = (site / "data.js").read_text()
    assert old in js.split("window.EDLIST=")[1] and f'"{old}":[' not in js.split("window.EDLIST=")[0]
    html = (site / "index.html").read_text()
    assert 'class="offline hosted"' in html and "data.js?v=" in html

    pw = pytest.importorskip("playwright.sync_api")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(site))
    handler.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    with pw.sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(url)
        pg.wait_for_timeout(800)
        assert pg.is_visible('[data-v="get"]') and not pg.is_visible('[data-v="set"]')
        assert old in pg.eval_on_selector_all("#edsel option", "o=>o.map(x=>x.value)")
        pg.select_option("#edsel", old)
        pg.wait_for_timeout(800)
        assert "Edition of" in pg.inner_text("#sub")
        pg.click('[data-v="get"]')
        pg.wait_for_timeout(300)
        assert pg.get_attribute("#hxlsx", "href") == f"exports/CA_Desk_{old}.xlsx"
        assert "someone/ca-desk/actions/workflows/daily.yml" in pg.get_attribute("#hrun", "href")
        assert "editions on file" in pg.inner_text("#hinfo")
        pg.screenshot(path=str(site.parent / "hosted.png"))
        assert not errs, errs
        b.close()
    srv.shutdown()
