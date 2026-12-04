"""Rule-based classification. Works without any AI key."""
import re

CATS = {
    "dd": "Due dates", "dt": "Direct tax", "gst": "GST", "co": "Company and insolvency law",
    "au": "Audit, ICAI, NFRA", "mk": "SEBI and RBI", "lb": "Labour and privacy",
    "fb": "Finance and business", "ai": "AI and tools",
}

KEYWORDS = {
    "gst": ["gst", "cgst", "igst", "sgst", "gstn", "gstr", "input tax credit", "itc", "e-invoice",
            "e-way bill", "cbic", "gst council", "gstat", "reverse charge"],
    "dt": ["cbdt", "income tax", "income-tax", "itr", "tds", "tcs", "advance tax", "tax audit",
           "form 26", "assessment", "reassessment", "itat", "section 80", "capital gains",
           "faceless", "ais", "26as", "fast-ds", "black money"],
    "co": ["mca", "companies act", "roc", "llp", "aoc-4", "mgt-7", "nclt", "nclat", "ibc", "ibbi",
           "insolvency", "liquidation", "csr", "director", "din", "corporate laws"],
    "au": ["icai", "nfra", "auditor", "audit firm", "standard on auditing", "peer review", "udin",
           "aqmm", "sqc", "sqm", "chartered accountant", "ca final", "ca exam", "internal audit"],
    "mk": ["sebi", "rbi", "repo", "nbfc", "mutual fund", "lodr", "listing", "fema", "ecb",
           "monetary policy", "bank", "aif", "demat", "debenture"],
    "lb": ["epfo", "epf", "esic", "esi", "labour code", "wage", "gratuity", "bonus", "payroll",
           "dpdp", "data protection", "pf ", "provident fund", "minimum wage"],
    "fb": ["gdp", "inflation", "cpi", "wpi", "iip", "rupee", "forex", "sensex", "nifty", "ipo",
           "exports", "imports", "fiscal deficit", "earnings", "results", "economy", "budget"],
    "ai": [" ai ", "artificial intelligence", "chatgpt", "claude", "gemini", "copilot", "openai",
           "anthropic", "llm", "automation", "agent", "tally", "zoho", "cleartax", "excel"],
}

HIGH = ["due date", "deadline", "extended", "extension", "last date", "penalty", "notified",
        "notification", "amendment", "amended", "mandatory", "rate change", "new form", "circular",
        "show cause", "debar", "ban", "comes into force", "effective from", "w.e.f", "rules, 2026",
        "rules 2026", "rate cut", "rate hike"]
MEDIUM = ["clarif", "faq", "advisory", "guidance", "consultation", "draft", "proposal", "order"]

TOOL_WORDS = ["launch", "feature", "tool", "app", "update", "release", "agent", "plugin", "add-on"]

WORK_LINES = {
    "dt": "Check whether this changes TDS, advance tax, return or audit work for your clients. Note the section, form and effective date in your tracker.",
    "gst": "Check the effect on returns, credit and invoicing for affected clients. Split periods at the effective date when testing.",
    "co": "Update secretarial and ROC checklists if this applies. Note the form, fee and effective date.",
    "au": "Review whether this changes engagement documentation, quality control or reporting. Share with the team.",
    "mk": "Relevant for listed, NBFC, bank and treasury clients. Check policies and disclosures against it.",
    "lb": "Check payroll, PF, ESI and HR policies against this. Test the effective date in payroll audits.",
    "fb": "Use as context for analytical review, projections and going concern assessments.",
    "ai": "Pilot on non-client data first. Never upload client data to public AI tools.",
}
SPECIFIC_LINES = [
    (r"due date|deadline|extended|extension|last date",
     "Update the client compliance tracker with the revised date and inform affected clients."),
    (r"penalt|show cause|debar|order against",
     "Note the facts and the lapse cited. Use it as a check on your own files and documentation."),
    (r"rate|exempt",
     "Recheck rate and exemption positions from the effective date. Supplies or payments that straddle the date need care."),
    (r"form\b|new form|revised form",
     "Update templates and checklists to the new form before the next filing."),
    (r"draft|consultation",
     "Draft stage only. Track the final version before changing any process."),
]


def _hay(*parts):
    return " " + " ".join(p or "" for p in parts).lower() + " "


def categorise(title: str, summary: str = "", hint: str = "") -> str:
    h = _hay(title, summary)
    scores = {c: sum(h.count(k) for k in kws) for c, kws in KEYWORDS.items()}
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        return hint or "fb"
    if hint and scores.get(hint, 0) >= scores[best] - 1:
        return hint
    return best


def impact(title: str, summary: str, official: bool) -> int:
    h = _hay(title, summary)
    if any(k in h for k in HIGH):
        return 3
    if official or any(k in h for k in MEDIUM):
        return 2
    return 1


def item_type(c: str, title: str) -> str:
    h = _hay(title)
    if c == "ai" and any(w in h for w in TOOL_WORDS):
        return "t"
    return "n"


def work_line(c: str, title: str, summary: str = "") -> str:
    h = _hay(title, summary)
    for rx, line in SPECIFIC_LINES:
        if re.search(rx, h):
            return line
    return WORK_LINES.get(c, WORK_LINES["fb"])
