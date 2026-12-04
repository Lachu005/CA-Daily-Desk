"""Paths, settings and the SQLite store."""
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path


def app_dir() -> Path:
    """Folder holding web/ and the default config. Works for source and for the PyInstaller exe."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    env = os.environ.get("CADESK_DATA")
    if env:
        d = Path(env)
    else:
        docs = Path.home() / "Documents"
        d = (docs if docs.exists() else Path.home()) / "CA Desk"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_config() -> dict:
    """Config lives in the data folder so the user can edit it. First run copies the default."""
    user_cfg = data_dir() / "config.json"
    default = app_dir() / "config.json"
    if not user_cfg.exists() and default.exists():
        shutil.copy(default, user_cfg)
    cfg = json.loads((user_cfg if user_cfg.exists() else default).read_text(encoding="utf-8"))
    base = json.loads(default.read_text(encoding="utf-8")) if default.exists() else {}
    for k, v in base.items():
        cfg.setdefault(k, v)
    if os.environ.get("ANTHROPIC_API_KEY") and not cfg.get("ai", {}).get("api_key"):
        cfg.setdefault("ai", {})["api_key"] = os.environ["ANTHROPIC_API_KEY"]
    return cfg


def save_config(cfg: dict):
    (data_dir() / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")


SCHEMA = """
CREATE TABLE IF NOT EXISTS items(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ed TEXT NOT NULL, pos INTEGER NOT NULL,
  c TEXT, t TEXT, d TEXT, i INTEGER, v TEXT,
  h TEXT, s TEXT, w TEXT, src TEXT, u TEXT, rows TEXT
);
CREATE INDEX IF NOT EXISTS ix_items_ed ON items(ed);
CREATE TABLE IF NOT EXISTS fetch_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ed TEXT, at TEXT, source TEXT, status TEXT, count INTEGER, note TEXT
);
"""
KEYS = ["c", "t", "d", "i", "v", "h", "s", "w", "src", "u"]


class Store:
    def __init__(self, path: Path = None):
        self.path = Path(path) if path else data_dir() / "cadesk.db"
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.executescript(SCHEMA)

    def editions(self) -> list:
        return [r[0] for r in self.db.execute("SELECT DISTINCT ed FROM items ORDER BY ed DESC")]

    def has(self, ed: str) -> bool:
        return self.db.execute("SELECT 1 FROM items WHERE ed=? LIMIT 1", (ed,)).fetchone() is not None

    def get(self, ed: str) -> list:
        cur = self.db.execute(f"SELECT {','.join(KEYS)},rows FROM items WHERE ed=? ORDER BY pos", (ed,))
        out = []
        for r in cur:
            x = dict(zip(KEYS, r[:10]))
            if r[10]:
                x["rows"] = json.loads(r[10])
            out.append(x)
        return out

    def all(self) -> dict:
        return {e: self.get(e) for e in self.editions()}

    def put(self, ed: str, items: list):
        with self.db:
            self.db.execute("DELETE FROM items WHERE ed=?", (ed,))
            for p, x in enumerate(items):
                self.db.execute(
                    f"INSERT INTO items(ed,pos,{','.join(KEYS)},rows) VALUES(?,?,{','.join('?' * 10)},?)",
                    [ed, p] + [x.get(k, "") for k in KEYS] + [json.dumps(x["rows"]) if x.get("rows") else None])

    def delete(self, ed: str):
        with self.db:
            self.db.execute("DELETE FROM items WHERE ed=?", (ed,))

    def recent_titles(self, before: str, n_editions: int = 7) -> list:
        eds = [e for e in self.editions() if e < before][:n_editions]
        if not eds:
            return []
        q = ",".join("?" * len(eds))
        return [r[0] for r in self.db.execute(f"SELECT h FROM items WHERE ed IN ({q})", eds)]

    def log(self, ed, source, status, count, note=""):
        from datetime import datetime
        with self.db:
            self.db.execute("INSERT INTO fetch_log(ed,at,source,status,count,note) VALUES(?,?,?,?,?,?)",
                            (ed, datetime.now().isoformat(timespec="seconds"), source, status, count, note[:300]))

    def logs(self, ed=None, limit=200):
        if ed:
            cur = self.db.execute("SELECT ed,at,source,status,count,note FROM fetch_log WHERE ed=? ORDER BY id DESC LIMIT ?", (ed, limit))
        else:
            cur = self.db.execute("SELECT ed,at,source,status,count,note FROM fetch_log ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(zip(["ed", "at", "source", "status", "count", "note"], r)) for r in cur]
