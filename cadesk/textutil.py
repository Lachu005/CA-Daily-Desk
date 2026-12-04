"""Text cleaning, style rules and date parsing."""
import re
import html
from datetime import date, datetime

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

BANNED_WORDS = ["Furthermore", "It is pertinent to note", "It is imperative", "Noteworthy",
                "Delve into", "Delve", "Robust", "Leverage", "Streamline", "It is worth noting",
                "Additionally"]
BANNED_CHARS = re.compile(r"[—–|~()\[\]{}₹]")


def strip_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def house_style(s: str) -> str:
    """Apply the user's style rules: no dashes, pipes, tilde, brackets, Rs symbol."""
    if not s:
        return ""
    s = strip_html(s)
    s = re.sub(r"\s*[—–]\s*", ", ", s)
    s = re.sub(r"\s+\|\s+", ". ", s).replace("|", " ")
    s = s.replace("~", " about ")
    s = re.sub(r"\(([^()]{0,80})\)", r" \1 ", s)
    s = re.sub(r"\[([^\[\]]{0,80})\]", r" \1 ", s)
    s = re.sub(r"[()\[\]{}]", " ", s)
    s = re.sub(r"(?:₹|\bRs\.?|\bINR)\s*", "", s)
    for w in BANNED_WORDS:
        s = re.sub(r"\b" + re.escape(w) + r"\b,?\s*", "", s, flags=re.I)
    s = re.sub(r"\s+([,.;:])", r"\1", s)
    s = re.sub(r",\s*,", ",", s)
    s = re.sub(r"\s+", " ", s).strip(" ,;")
    return s


def style_violations(s: str) -> list:
    out = []
    if BANNED_CHARS.search(s or ""):
        out.append("char:" + BANNED_CHARS.search(s).group(0))
    for w in BANNED_WORDS:
        if re.search(r"\b" + re.escape(w) + r"\b", s or "", re.I):
            out.append("word:" + w)
    return out


def first_sentences(s: str, n: int = 2, limit: int = 320) -> str:
    s = strip_html(s)
    parts = re.split(r"(?<=[.!?])\s+", s)
    out = " ".join(parts[:n]).strip()
    if len(out) > limit:
        out = out[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "."
    return out


_DATE_PATTERNS = [
    (re.compile(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b"), "ymd"),
    (re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d{2})\b"), "dmy"),
    (re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s-]+([A-Za-z]{3,9})[,\s-]+(20\d{2})\b"), "dMy"),
    (re.compile(r"\b([A-Za-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2})\b"), "Mdy"),
]


def find_dates(text: str) -> list:
    """Return every date found in text, in order."""
    found = []
    for rx, kind in _DATE_PATTERNS:
        for m in rx.finditer(text or ""):
            try:
                if kind == "ymd":
                    y, mo, d = int(m[1]), int(m[2]), int(m[3])
                elif kind == "dmy":
                    d, mo, y = int(m[1]), int(m[2]), int(m[3])
                elif kind == "dMy":
                    mo = MONTHS.get(m[2][:3].lower())
                    d, y = int(m[1]), int(m[3])
                else:
                    mo = MONTHS.get(m[1][:3].lower())
                    d, y = int(m[2]), int(m[3])
                if not mo:
                    continue
                found.append((m.start(), date(y, mo, d)))
            except ValueError:
                continue
    return [d for _, d in sorted(found)]


def parse_day(s: str) -> date:
    if isinstance(s, date):
        return s
    s = (s or "").strip().lower()
    if s in ("", "today"):
        return date.today()
    return datetime.strptime(s, "%Y-%m-%d").date()


def norm_title(t: str) -> str:
    t = re.sub(r"\s+-\s+[^-]{2,60}$", "", t or "")
    t = re.sub(r"[^a-z0-9 ]", " ", t.lower())
    return re.sub(r"\s+", " ", t).strip()
