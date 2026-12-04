"""Optional AI rewrite through the Anthropic API. The app works fully without it."""
import json
import re

import requests

from .classify import CATS

API = "https://api.anthropic.com/v1/messages"

PROMPT = """You edit a daily news digest for an Indian chartered accountant in internal audit, forensic audit and tax practice.
For each item below, return a JSON array with one object per item, same order, keys:
idx, h, s, w, c, i
h: a clear headline, under 14 words.
s: one or two sentences saying what happened, using only facts in the title and snippet. Never invent numbers, dates or section numbers.
w: one or two sentences on what changes for an internal auditor or tax practitioner.
c: one of {cats}
i: impact 3 high, 2 medium, 1 low.
Style: plain business English, short sentences, no dashes, no brackets, no pipes, no tilde, no Rs symbol, no filler words.
If an item is not relevant to a CA in India, set c to "skip".
Return only the JSON array.

Items:
{items}"""


def enabled(cfg) -> bool:
    a = cfg.get("ai", {})
    return bool(a.get("enabled") and a.get("api_key"))


def rewrite(cfg, items: list, log=lambda *a: None) -> list:
    """items: list of dicts with h, s, src, c. Returns same list updated in place where AI answered."""
    a = cfg["ai"]
    todo = items[: int(a.get("max_items_to_rewrite", 100))]
    for start in range(0, len(todo), 20):
        batch = todo[start:start + 20]
        payload = "\n".join(json.dumps({"idx": k, "title": x["h"], "snippet": x.get("s", ""), "source": x.get("src", ""), "category_guess": x["c"]})
                            for k, x in enumerate(batch))
        try:
            r = requests.post(API, timeout=90, headers={
                "x-api-key": a["api_key"], "anthropic-version": "2023-06-01", "content-type": "application/json"},
                json={"model": a.get("model", "claude-sonnet-5-5"), "max_tokens": 6000,
                      "messages": [{"role": "user", "content": PROMPT.format(cats=", ".join(CATS), items=payload)}]})
            r.raise_for_status()
            text = "".join(b.get("text", "") for b in r.json().get("content", []))
            m = re.search(r"\[.*\]", text, re.S)
            res = json.loads(m.group(0)) if m else []
            for o in res:
                k = int(o.get("idx", -1))
                if 0 <= k < len(batch):
                    x = batch[k]
                    for key in ("h", "s", "w"):
                        if o.get(key):
                            x[key] = o[key]
                    if o.get("c") in CATS or o.get("c") == "skip":
                        x["c"] = o["c"]
                    if o.get("i") in (1, 2, 3):
                        x["i"] = o["i"]
            log("AI rewrite", "ok", len(res))
        except Exception as e:
            log("AI rewrite", "error", 0, str(e))
    return items
