"""CA Desk Daily, GitHub edition.

GitHub Actions runs this every morning. Editions are saved as JSON files in data/editions,
one file per day, and the website is built into _site for GitHub Pages.

  python site_build.py fetch --date today              build today and fill gaps in the last 3 days
  python site_build.py fetch --date 2026-11-25         build one past day
  python site_build.py fetch --date 2026-11-01 --to 2026-11-30   build a range
  python site_build.py fetch --date today --force      rebuild a day that already exists
  python site_build.py build --repo owner/name         write the website into _site
  python site_build.py import-laptop                   copy editions from the laptop app into data/editions
"""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
SITE = ROOT / "_site"
RECENT_DAYS = 30
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class JsonStore:
    """Same methods as the laptop SQLite store, kept as one JSON file per edition so git can track it."""

    def __init__(self, folder: Path = DATA):
        self.dir = Path(folder) / "editions"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.logf = Path(folder) / "fetch_log.json"

    def editions(self) -> list:
        return sorted((p.stem for p in self.dir.glob("*.json") if DAY.match(p.stem)), reverse=True)

    def has(self, ed: str) -> bool:
        return (self.dir / f"{ed}.json").exists()

    def get(self, ed: str) -> list:
        p = self.dir / f"{ed}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []

    def all(self) -> dict:
        return {e: self.get(e) for e in self.editions()}

    def put(self, ed: str, items: list):
        keep = ("c", "t", "d", "i", "v", "h", "s", "w", "src", "u", "rows")
        clean = [{k: x[k] for k in keep if k in x and x[k] not in (None, "")} for x in items]
        (self.dir / f"{ed}.json").write_text(json.dumps(clean, ensure_ascii=False, indent=1), encoding="utf-8")

    def delete(self, ed: str):
        (self.dir / f"{ed}.json").unlink(missing_ok=True)

    def recent_titles(self, before: str, n_editions: int = 7) -> list:
        return [x.get("h", "") for e in [e for e in self.editions() if e < before][:n_editions] for x in self.get(e)]

    def logs(self, ed=None, limit=200):
        L = json.loads(self.logf.read_text(encoding="utf-8")) if self.logf.exists() else []
        L = [x for x in L if not ed or x["ed"] == ed]
        return list(reversed(L))[:limit]

    def log(self, ed, source, status, count, note=""):
        L = json.loads(self.logf.read_text(encoding="utf-8")) if self.logf.exists() else []
        L.append({"ed": ed, "at": datetime.now().isoformat(timespec="seconds"), "source": source, "status": status,
                  "count": count, "note": (note or "")[:300]})
        self.logf.write_text(json.dumps(L[-3000:], ensure_ascii=False, indent=0), encoding="utf-8")


def _work_dir():
    """The fetch code reads config and due-date overrides from a data folder. Use a clean temp folder each run,
    so config.json at the top of the repository is always the one used."""
    d = Path(tempfile.mkdtemp(prefix="cadesk_"))
    for f in ("due_overrides.json",):
        if (ROOT / f).exists():
            shutil.copy(ROOT / f, d / f)
    os.environ["CADESK_DATA"] = str(d)
    return d


def _day(s: str) -> date:
    s = (s or "").strip().lower()
    if s in ("", "today"):
        return date.today()
    return datetime.strptime(s, "%Y-%m-%d").date()


def cmd_fetch(a):
    _work_dir()
    sys.path.insert(0, str(ROOT))
    from cadesk.edition import build, catchup
    from cadesk.store import load_config
    cfg = load_config()
    if os.environ.get("ANTHROPIC_API_KEY"):
        cfg.setdefault("ai", {}).update(enabled=True, api_key=os.environ["ANTHROPIC_API_KEY"])
    store = JsonStore()
    say = lambda s, t, m: print(f"  [{s}/{t}] {m}" if t else f"  {m}", flush=True)  # noqa: E731
    start = _day(a.date)
    end = _day(a.to) if a.to else start
    if end < start:
        start, end = end, start
    if end > date.today():
        end = date.today()
    d, n = start, 0
    while d <= end:
        print("Edition", d.isoformat(), flush=True)
        print(" ", build(d, cfg, store, progress=say, force=a.force), flush=True)
        d += timedelta(days=1)
        n += 1
    if a.catchup and not a.to and start == date.today():
        for r in catchup(cfg, store, a.catchup, progress=say):
            print("  catch up", r, flush=True)
    print(f"Done. {n} day{'s' if n != 1 else ''} processed. Editions on file: {len(store.editions())}")


def cmd_build(a):
    sys.path.insert(0, str(ROOT))
    from cadesk import exporters
    store = JsonStore()
    eds = store.editions()
    if SITE.exists():
        shutil.rmtree(SITE)
    (SITE / "editions").mkdir(parents=True)
    (SITE / "exports").mkdir()
    recent_cut = (date.today() - timedelta(days=RECENT_DAYS)).isoformat()
    recent = {}
    for e in eds:
        items = store.get(e)
        raw = json.dumps(items, ensure_ascii=False)
        (SITE / "editions" / f"{e}.json").write_text(raw, encoding="utf-8")
        (SITE / "exports" / f"CA_Desk_{e}.json").write_text(json.dumps({e: items}, ensure_ascii=False, indent=1), encoding="utf-8")
        (SITE / "exports" / f"CA_Desk_{e}.csv").write_text(exporters.to_csv(e, items), encoding="utf-8-sig")
        (SITE / "exports" / f"CA_Desk_{e}.xlsx").write_bytes(exporters.to_xlsx(e, items))
        if e >= recent_cut or len(recent) < 7:
            recent[e] = items
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    hosted = {"repo": a.repo or "", "updated": stamp, "count": len(eds), "first": eds[-1] if eds else "", "last": eds[0] if eds else ""}
    js = exporters.data_js(recent) + "window.EDLIST=" + json.dumps(eds) + ";\nwindow.HOSTED=" + json.dumps(hosted) + ";\n"
    (SITE / "data.js").write_text(js, encoding="utf-8")
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    page = page.replace('<script src="data.js"></script>', f'<script src="data.js?v={datetime.now():%Y%m%d%H%M}"></script>', 1)
    page = page.replace("<body>", '<body class="offline hosted">', 1)
    (SITE / "index.html").write_text(page, encoding="utf-8")
    (SITE / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Site built in {SITE}. {len(eds)} editions, {len(recent)} loaded with the page, the rest on demand.")


def cmd_import_laptop(a):
    """Copies editions from the laptop app, Documents, CA Desk, cadesk.db, into data/editions."""
    src = Path(a.db) if a.db else Path.home() / "Documents" / "CA Desk" / "cadesk.db"
    if not src.exists():
        sys.exit(f"Laptop database not found at {src}. Pass --db with the full path.")
    sys.path.insert(0, str(ROOT))
    from cadesk.store import Store
    lap, store, n = Store(src), JsonStore(), 0
    for e in lap.editions():
        if a.force or not store.has(e):
            store.put(e, lap.get(e))
            n += 1
    print(f"{n} editions copied into {store.dir}. Upload the new files in data/editions to GitHub.")


def main(argv=None):
    p = argparse.ArgumentParser(description="CA Desk Daily, GitHub edition")
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--date", default="today")
    f.add_argument("--to", default="")
    f.add_argument("--force", action="store_true")
    f.add_argument("--catchup", type=int, default=3)
    b = sub.add_parser("build")
    b.add_argument("--repo", default="")
    i = sub.add_parser("import-laptop")
    i.add_argument("--db", default="")
    i.add_argument("--force", action="store_true")
    a = p.parse_args(argv)
    {"fetch": cmd_fetch, "build": cmd_build, "import-laptop": cmd_import_laptop}[a.cmd](a)


if __name__ == "__main__":
    main()
