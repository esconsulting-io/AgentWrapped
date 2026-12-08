#!/usr/bin/env python3
"""The story's voice lines, written fresh by our model.

A story page has facts (the headline, the number, the unit) and a voice line: the small caption under it, like
"Give or take a plot twist." The facts never change. The voice lines are sent, with the facts already on the same
page, to the AgentWrapped voice server (server/voice_server.py), which asks our model for new ones. Every line that
comes back is checked here before it is used, and any line that fails keeps its fixed text.

What is sent: for each voice line, the page type, the fixed line and the other text on that page. That text is
built from the public facts only (counts, model and agent names, dates). Never prompt text, paths or project names.
"""
import json
import re
import urllib.error
import urllib.request

# The fields that are voice, by page type. A field is used only if its fixed text has no digits and no coverage
# note, so lines that carry a fact ("72 out of 100", "in the logs still on your machine") are never rewritten.
FIELDS = {
    "statement": ["sub"], "bigNumber": ["setupSub"], "reveal": ["questionSub"],
    "counter": ["kicker"], "ask": ["right", "wrong"],
}
COVERAGE = ("logs still on", "since ", "covers")
# Teasers show before the page's answer, so the model never sees the answer and can't give it away. Interlude lines
# set up the next page, so they stay fixed.
TEASERS = {("bigNumber", "setupSub"), ("reveal", "questionSub")}
ANSWER = {"number", "answer", "answerLead", "answerNote", "unit", "value", "detail"}
CURRENCY = set("$€£¥₹")
NUM = re.compile(r"\d[\d,.]*")


def _nums(text):
    return {n.replace(",", "").rstrip(".") for n in NUM.findall(text or "")}


def _context(page, skip, teaser=False):
    """The rest of the page's visible text, for the model to react to."""
    out = []
    for k, v in page.items():
        if k.startswith("_") or k in skip or (teaser and k in ANSWER) or k in ("type", "bg", "theme", "crew", "kind", "style", "endStyle", "numberStyle",
                                                    "answerStyle", "phraseStyle", "start", "playing"):
            continue
        if isinstance(v, (str, int, float)) and not isinstance(v, bool):
            out.append(str(v))
    for o in page.get("options") or []:
        out.append(o["label"] if isinstance(o, dict) else str(o))
    return " | ".join(out)[:400]


def slots(story):
    """Every voice line in the story, with what the model needs to rewrite it."""
    found = []
    for i, page in enumerate(story.get("pages", [])):
        fixed = page.get("_fixed", {})
        for field in FIELDS.get(page.get("type"), []):
            text = fixed.get(field, page.get(field))
            if not isinstance(text, str) or not text.strip():
                continue
            if any(ch.isdigit() for ch in text) or any(c in text.lower() for c in COVERAGE):
                continue
            if page.get("type") == "ask" and page.get("kind") == "guess":
                continue   # guess reactions say higher or lower; that direction is a fact
            teaser = (page["type"], field) in TEASERS
            found.append({"id": f"{i}.{field}", "page": page["type"], "text": text,
                          "role": "teaser" if teaser else "reaction",
                          "context": _context(page, FIELDS[page["type"]], teaser),
                          "max": min(120, max(48, int(len(text) * 1.8)))})
    return found


def guard(slot, text):
    """The cleaned line if it is safe to show, else None."""
    if not isinstance(text, str):
        return None
    t = " ".join(text.split()).strip().strip('"').strip()
    if not 2 <= len(t) <= slot["max"]:
        return None
    if CURRENCY & set(t) or "http" in t.lower() or "@" in t or "#" in t or "<" in t or ">" in t:
        return None
    if any(0x1F000 <= ord(c) <= 0x1FAFF or 0x2600 <= ord(c) <= 0x27BF for c in t):
        return None
    if not _nums(t) <= _nums(slot["context"]) | _nums(slot["text"]):
        return None   # a number the page doesn't already show
    if ("{you}" in t) != ("{you}" in slot["text"]):
        return None
    if t.count("*") % 2 or t.count("*") > 2:
        return None
    return t


def apply(story, lines):
    """Put the checked lines into the story. Keeps each fixed line in _fixed, so it can be revoiced or restored."""
    by_id = {s["id"]: s for s in slots(story)}
    used = 0
    for sid, text in (lines or {}).items():
        s = by_id.get(sid)
        t = guard(s, text) if s else None
        if not t:
            continue
        i, field = sid.split(".", 1)
        page = story["pages"][int(i)]
        page.setdefault("_fixed", {}).setdefault(field, page[field])
        page[field] = t
        used += 1
    return used


def restore(story):
    """Put every fixed line back (for --no-voice on a story that was voiced before)."""
    for page in story.get("pages", []):
        for field, text in page.pop("_fixed", {}).items():
            page[field] = text


def fetch(url, slot_list, year=None, timeout=45):
    """Ask the voice server for new lines. Returns {} when it can't be reached, so the fixed lines stay."""
    body = json.dumps({"v": 1, "year": year, "slots": slot_list}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "User-Agent": "AgentWrapped"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read(1_000_000))
    except (urllib.error.URLError, OSError, ValueError):
        return {}
    lines = data.get("lines") if isinstance(data, dict) else None
    return lines if isinstance(lines, dict) else {}


def run(story, url, timeout=45):
    """Revoice a story in place. Returns (lines used, lines asked for)."""
    s = slots(story)
    if not url or not s:
        return 0, len(s)
    return apply(story, fetch(url, s, story.get("year"), timeout)), len(s)
