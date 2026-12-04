"""Exports: data.js, edition JSON, CSV, Excel and the single-file offline HTML."""
import csv
import io
import json

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from .classify import CATS

TYP = {"n": "News", "d": "Due date", "t": "Tool", "p": "Practice tip"}
CONF = {"v": "Verified source", "s": "Single source, verify", "p": "Practice tip"}
HEAD = ["Title", "Category", "ItemType", "EventDate", "Summary", "ForYourWork", "SourceName", "SourceURL", "Confidence", "Priority", "Edition"]


def data_js(eds: dict) -> str:
    return "window.EDS=" + json.dumps(eds, ensure_ascii=False).replace("<", "\\u003c") + ";\n"


def flat_rows(ed: str, items: list):
    for x in items:
        if x.get("rows"):
            for r in x["rows"]:
                yield [r["h"], CATS["dd"], TYP["d"], r["d"], "", r.get("n", ""), r.get("src", ""), r.get("u", ""), CONF.get(r.get("v"), ""), r.get("i", ""), ed]
        else:
            yield [x["h"], CATS.get(x["c"], x["c"]), TYP.get(x["t"], x["t"]), x["d"], x["s"], x["w"], x["src"], x["u"], CONF.get(x["v"], ""), x["i"], ed]


def to_csv(ed, items) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(HEAD)
    w.writerows(flat_rows(ed, items))
    return "﻿" + buf.getvalue()


def to_xlsx(ed, items) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "All items"
    groups = {}
    for row in flat_rows(ed, items):
        groups.setdefault(row[1], []).append(row)
    sheets = [("All items", [r for g in groups.values() for r in g])] + [(k[:31].replace(",", ""), v) for k, v in groups.items()]
    first = True
    for name, rows in sheets:
        s = ws if first else wb.create_sheet(name)
        first = False
        s.title = name
        s.append(["CA Desk Daily, edition " + ed])
        s["A1"].font = Font(bold=True, size=13, color="FFFFFF")
        s["A1"].fill = PatternFill("solid", fgColor="1F3864")
        s.append(HEAD)
        for c in s[2]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="2F5496")
        for r in rows:
            s.append(r)
        for col, wd in zip("ABCDEFGHIJK", [53, 21.5, 12.5, 12, 61, 57, 24.5, 37, 19.5, 8.5, 11.5]):
            s.column_dimensions[col].width = wd
        for row in s.iter_rows(min_row=3):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
                c.font = Font(name="Calibri", size=9.5)
        s.freeze_panes = "A3"
        s.sheet_view.showGridLines = False
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def offline_html(index_html: str, eds: dict) -> str:
    tag = '<script src="data.js"></script>'
    js = data_js(eds)
    page = index_html.replace(tag, "<script>\n" + js + "</script>")
    return page.replace('<body>', '<body class="offline">', 1)
