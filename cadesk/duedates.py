"""Recurring Indian compliance due dates.

These are the standard statutory dates. Government extensions are not known here:
put them in due_overrides.json in the data folder, see README step 9.
"""
import calendar
import json
from datetime import date, timedelta
from pathlib import Path

MON = ["January", "February", "March", "April", "May", "June", "July", "August",
       "September", "October", "November", "December"]


def _prev_month(y, m):
    return (y - 1, 12) if m == 1 else (y, m - 1)


def _rows_for_month(y, m):
    py, pm = _prev_month(y, m)
    pmn = MON[pm - 1]
    rows = []
    tds_day = 30 if m == 4 else 7
    rows.append((date(y, m, tds_day), f"Deposit TDS and TCS for {pmn}",
                 "Match challan dates to deduction dates. Interest runs for each month or part of delay.", 3))
    rows.append((date(y, m, 10), f"GSTR-7 and GSTR-8 for {pmn}",
                 "GST TDS deductors and e-commerce operators file so suppliers see credit.", 2))
    rows.append((date(y, m, 11), f"GSTR-1 for {pmn}, monthly filers",
                 "Late GSTR-1 delays buyer credit. Push large B2B clients to file early.", 2))
    rows.append((date(y, m, 13), f"IFF, GSTR-5 and GSTR-6 for {pmn}",
                 "Optional IFF for QRMP filers. Non-resident persons and ISDs file the same day.", 1))
    rows.append((date(y, m, 15), f"EPF and ESI for {pmn} wages",
                 "Test that the current EPF wage ceiling is applied to every eligible employee.", 2))
    rows.append((date(y, m, 20), f"GSTR-3B for {pmn}, monthly filers",
                 "Pay tax and file the summary return. Reconcile with GSTR-2B first.", 3))
    rows.append((date(y, m, 25), f"PMT-06 for {pmn}, QRMP filers",
                 "Small clients often miss this. Keep it on the tracker.", 1))
    if m in (1, 4, 7, 10):
        q = {1: "October to December", 4: "January to March", 7: "April to June", 10: "July to September"}[m]
        rows.append((date(y, m, 13), f"GSTR-1 for quarter {q}, QRMP filers", "Quarterly outward supply return.", 2))
        rows.append((date(y, m, 18), f"CMP-08 for quarter {q}, composition dealers", "Quarterly tax payment by composition dealers.", 1))
        rows.append((date(y, m, 22), f"GSTR-3B for quarter {q}, QRMP filers, category A states", "Category B states file by the 24th. Check the client's state.", 2))
        rows.append((date(y, m, 24), f"GSTR-3B for quarter {q}, QRMP filers, category B states", "Category A states file by the 22nd.", 2))
    fixed = {
        (3, 15): ("Fourth advance tax instalment, 100 percent", "Final instalment. Shortfall interest applies after this.", 3),
        (6, 15): ("First advance tax instalment, 15 percent", "Run a projection for business clients.", 3),
        (9, 15): ("Second advance tax instalment, 45 percent cumulative", "Deduct the June payment.", 3),
        (12, 15): ("Third advance tax instalment, 75 percent cumulative", "Deduct June and September payments.", 3),
        (1, 31): ("TDS statements for October to December", "Start PAN and challan matching early in January.", 2),
        (5, 31): ("TDS statements for January to March", "Issue salary TDS certificates after filing.", 2),
        (7, 31): ("TDS statements for April to June, and ITR for non-audit cases", "Two heavy deadlines on one day.", 3),
        (10, 31): ("TDS statements for July to September, and ITR for audit cases", "Check for any CBDT extension.", 3),
        (6, 15.5): ("Salary TDS certificates to employees", "Issue after the Q4 statement is processed.", 2),
        (9, 30): ("Tax audit report and DIR-3 KYC", "Check for any extension notified by CBDT or MCA.", 3),
        (11, 30): ("ITR for transfer pricing cases", "Accountant's TP report is due a month earlier.", 2),
        (12, 31): ("Belated and revised ITR, GSTR-9 and GSTR-9C", "Biggest year-end cluster. Plan reviews early.", 3),
        (10, 30): ("AOC-4 where AGM held on 30 September, LLP Form 8", "Due within 30 days of the AGM. Check the actual AGM date.", 2),
        (11, 29): ("MGT-7 or MGT-7A where AGM held on 30 September", "Due within 60 days of the AGM.", 2),
        (4, 30): ("MSME-1 half-yearly return, October to March", "Payables to micro and small enterprises over 45 days.", 1),
        (10, 31.5): ("MSME-1 half-yearly return, April to September", "Payables to micro and small enterprises over 45 days.", 1),
        (6, 30): ("DPT-3 return of deposits", "Include loans that are exempt deposits.", 1),
        (5, 30): ("LLP Form 11 annual return", "Every LLP files, even if dormant.", 1),
    }
    for (fm, fd), (h, n, i) in fixed.items():
        if fm == m:
            rows.append((date(y, m, int(fd)), h, n, i))
    return rows


def load_overrides(data_dir: Path) -> dict:
    p = Path(data_dir) / "due_overrides.json"
    if not p.exists():
        return {"add": [], "remove": []}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"add": [], "remove": []}


def due_rows(start: date, days: int = 60, data_dir: Path = None) -> list:
    end = start + timedelta(days=days)
    out = []
    y, m = start.year, start.month
    while date(y, m, 1) <= end:
        for d, h, n, i in _rows_for_month(y, m):
            if start <= d <= end:
                out.append({"d": d.isoformat(), "h": h, "n": n, "src": "Standard statutory calendar", "u": "", "v": "v", "i": i})
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    if data_dir:
        ov = load_overrides(data_dir)
        rm = {(r.get("d"), r.get("h")) for r in ov.get("remove", [])}
        rm_titles = {r.get("h") for r in ov.get("remove", []) if not r.get("d")}
        out = [r for r in out if (r["d"], r["h"]) not in rm and r["h"] not in rm_titles]
        for r in ov.get("add", []):
            try:
                dd = date.fromisoformat(r["d"])
            except Exception:
                continue
            if start <= dd <= end:
                out.append({"d": r["d"], "h": r["h"], "n": r.get("n", "Notified change. Check the source."),
                            "src": r.get("src", "Your override"), "u": r.get("u", ""), "v": "v", "i": int(r.get("i", 3))})
    for r in out:
        wd = date.fromisoformat(r["d"]).weekday()
        if wd >= 5:
            r["n"] += " Falls on a " + ("Saturday" if wd == 5 else "Sunday") + ", so file on the Friday before."
    out.sort(key=lambda r: (r["d"], -r["i"]))
    return out


def due_item(day: date, data_dir: Path = None) -> dict:
    rows = due_rows(day, 60, data_dir)
    end = day + timedelta(days=60)
    busiest = max({r["d"] for r in rows}, key=lambda d: sum(1 for r in rows if r["d"] == d)) if rows else ""
    cnt = sum(1 for r in rows if r["d"] == busiest)
    return {
        "c": "dd", "t": "d", "d": day.isoformat(), "i": 3, "v": "v",
        "h": f"Every due date from {day.day} {MON[day.month-1][:3]} to {end.day} {MON[end.month-1][:3]} {end.year}",
        "s": f"{len(rows)} statutory dates across TDS, GST, advance tax, PF and ESI, and ROC, sorted by date. Weekend dates are flagged.",
        "w": (f"Busiest day is {date.fromisoformat(busiest).day} {MON[date.fromisoformat(busiest).month-1]} with {cnt} items. " if busiest else "")
             + "These are standard dates. Add notified extensions in due_overrides.json.",
        "src": "Standard statutory calendar with your overrides", "u": "", "rows": rows,
    }
