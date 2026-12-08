"""Interactive "ask" pages: the story asks you something, you tap an answer, it reacts, then the next page shows the truth.

Three kinds, all built from facts already on the fact sheet:

- guess:  pick the right ballpark for a number (tokens, "you're absolutely right")
- honest: say how you think you work (hitting stop, saying please); your logs answer
- pick:   this or that (which model you leaned on most)

Each ask page goes right before the page that reveals the answer, so the reveal is the existing page and no
number is shown twice. Wrong options in a guess are ballparks around the real value, offered as choices and never
stated as facts. The video highlights cut leaves ask pages out; the tap-through story and cards keep them.
"""
import math
import re

TRILLION, BILLION, MILLION, THOUSAND = 1e12, 1e9, 1e6, 1e3


def ballpark(v):
    """A rounded, readable size: 21,505,460,305 -> 'About 20 billion'; 110 -> 'About 100'."""
    if v <= 0:
        return "None at all"
    lead = round(v / 10 ** math.floor(math.log10(v)))
    n = lead * 10 ** math.floor(math.log10(v))
    for size, word in ((TRILLION, "trillion"), (BILLION, "billion"), (MILLION, "million")):
        if n >= size:
            return f"About {n / size:,.0f} {word}" if n / size >= 1 else f"About {n:,.0f}"
    return f"About {n:,.0f}"


def guess_options(v):
    """Four ballparks a factor of ten apart, one of them right. Where the right one sits varies with the value
    (not with a random draw), so a rebuild gives the same page."""
    if v < 1:
        return None
    slot = int(v) % 4                      # 0..3: position of the true answer
    lo = max(-slot, -math.floor(math.log10(v)))  # never offer a ballpark below 1
    exps = [lo + i for i in range(4)]
    labels = [ballpark(v * 10 ** e) for e in exps]
    if len(set(labels)) < 4:
        return None
    return labels, exps.index(0)


def guess_reactions(exps_answer, labels):
    """Per option: below the truth gets one line, above gets another, the right one a third."""
    out = []
    for i, label in enumerate(labels):
        if i < exps_answer:
            reaction = "Higher. Much higher." if exps_answer - i > 1 else "Higher. Keep going."
        elif i > exps_answer:
            reaction = "Not quite that unhinged. Yet." if i - exps_answer > 1 else "Close, but lower."
        else:
            reaction = "You know yourself. Let's see it."
        out.append({"label": label, "reaction": reaction})
    return out


def every_n(display):
    m = re.search(r"one every ([\d,]+) prompts", display or "")
    return int(m.group(1).replace(",", "")) if m else None


def honest(question, labels, answer, right, wrong, fact):
    return {"type": "ask", "kind": "honest", "question": question, "answer": answer,
            "options": [{"label": l} for l in labels], "right": right, "wrong": wrong,
            "bg": "calm", "_fact": fact, "_ask": True}


def build(ai_facts, local_facts):
    """Ask pages keyed by the _fact of the page they go before."""
    A, L = ai_facts.get("facts", {}), local_facts.get("facts", {})
    asks = {}

    tokens = (A.get("total_tokens") or {}).get("value")
    g = guess_options(tokens) if tokens else None
    if g:
        labels, ans = g
        asks["total_tokens"] = {"type": "ask", "kind": "guess", "_fact": "total_tokens", "_ask": True, "bg": "calm",
                                "question": "Quick game before the big one. How many tokens do you think you went through?",
                                "answer": ans, "options": guess_reactions(ans, labels)}

    n = every_n((L.get("interrupts") or {}).get("display"))
    if n:
        ans = 0 if n >= 30 else 1 if n >= 8 else 2
        asks["interrupts"] = honest("Be honest. How often do you hit stop on your agent?",
                                    ["Almost never. I trust it.", "Now and then", "All the time"], ans,
                                    "Self-aware. Your logs agree.", "Interesting. Your logs remember it differently.",
                                    "interrupts")

    manners, prompts = A.get("manners") or {}, (L.get("prompts") or {}).get("value")
    if manners.get("value") is not None and prompts:
        rate = manners["value"] / prompts
        ans = 0 if rate >= .3 else 1 if rate >= .05 else 2
        asks["manners"] = honest("Are you polite to your agents?",
                                 ["Always. Please and thank you.", "When I remember", "No. They're tools."], ans,
                                 "Called it. The receipts are next.", "Bold claim. The robots kept receipts.",
                                 "manners")

    top = [name for name, _ in (A.get("top_models") or {}).get("value", [])[:3]]
    if len(top) == 3:
        order = [top[1], top[0], top[2]] if len(top[0]) % 2 else [top[2], top[1], top[0]]
        asks["top_models"] = {"type": "ask", "kind": "pick", "_fact": "top_models", "_ask": True, "bg": "calm",
                              "question": "Which model did you lean on the most?", "answer": order.index(top[0]),
                              "options": [{"label": m} for m in order],
                              "right": "Loyal, and you know it.", "wrong": "{you}? Close. Let's count down."}

    right = (L.get("right") or {}).get("value")
    g = guess_options(right) if right else None
    if g:
        labels, ans = g
        asks["right"] = {"type": "ask", "kind": "guess", "_fact": "right", "_ask": True, "bg": "calm",
                         "question": "How many times did your agents tell you \"You're absolutely right\"?",
                         "answer": ans, "options": guess_reactions(ans, labels)}
    return asks


def insert(story, asks):
    """Put each ask page right before the first page with the same _fact. Ask pages already there are replaced."""
    pages = [p for p in story["pages"] if not p.get("_ask")]
    out, used = [], set()
    for p in pages:
        f = p.get("_fact")
        if f in asks and f not in used and p.get("type") != "ask":
            out.append(asks[f])
            used.add(f)
        out.append(p)
    story["pages"] = out
    return story
