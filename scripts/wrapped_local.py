#!/usr/bin/env python3
"""Wrapped from the logs your coding agents already keep on this computer.

Nothing is uploaded and no API key is needed. Prompt text is read locally to count
habits (interruptions, "please", prompt length); only counts are ever written out.
Project, repository and file names are never written out.

  python3 wrapped_local.py collect --name Sam [--year 2026] [--out out/local]
        [--cursor-csv usage.csv] [--grok-experimental] [--tz America/New_York]
  python3 wrapped_local.py versus <their code>      # head-to-head pages against a friend
  python3 wrapped_local.py team <code> <code> ...   # roll a team's codes into one story
  python3 wrapped_local.py decode <code>            # see exactly what a code contains
  python3 wrapped_local.py doctor                   # what was found, field names only

Sources
  Claude Code  ~/.claude/projects/**/*.jsonl (exact, but deleted after 30 days by default)
               ~/.claude/stats-cache.json    (kept all year: activity, lifetime token ledger)
  Codex        ~/.codex/sessions/**/rollout-*.jsonl and ~/.codex/archived_sessions
  Cursor       no token counts on disk. --cursor opens cursor.com's usage export in your own browser and picks
               the CSV up from Downloads. Or pass a CSV you exported yourself with --cursor-csv
  Grok Build   `grok usage <session>` for each session under ~/.grok/sessions (opt-in, unverified)

collect writes
  usage-<agent>.jsonl     hourly token rows, ready for ai_usage.py --usage
  coverage.json          covered date intervals per usage file
  facts.json, fact-sheet.md   every number with how it was counted and which days it covers
  pages-draft.json        draft habit pages in the wrapped.json page format
  code.txt                the share code: about 20 numbers and a first name, nothing else
"""
import argparse, base64, csv, hashlib, json, os, re, shutil, statistics, subprocess, sys, zlib
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

VERSION = "1.1"
HOME = Path.home()
FIELDS = ("input", "cache_read", "cache_write", "output", "reasoning")
AGENTS = {"claude": "Claude Code", "codex": "Codex", "codexdb": "Codex", "cursor": "Cursor", "grok": "Grok Build"}
# provider names ai_usage.py accepts
PROVIDER = {"claude": "claude", "codex": "openai", "codexdb": "openai", "cursor": "cursor", "grok": "grok"}
SKIP_PROMPT = ("<command-", "<local-command", "Caveat:", "<system-reminder", "<task-notification",
               "This session is being continued", "<user-prompt-submit-hook", "<bash-")
PLEASE = re.compile(r"\b(please|pls|plz)\b", re.I)
THANKS = re.compile(r"\b(thanks|thank you|thank u|thankyou|thx|tysm|ty|cheers|appreciate it|much appreciated)\b", re.I)
# same word folding as ai_usage.py's similar(), so near-repeat prompts are judged the same way
STOPW = set("a an the is are was be to of for me my our we you your can could would please i it this that in on with do does how what where whats wheres hows".split())
POLITE = re.compile(r"\b(please|pls|plz|thanks|thank you|thank u|thankyou|thx|tysm|ty|cheers|appreciate it|much appreciated)\b", re.I)
RIGHT = re.compile(r"you(?:'|’)re (?:absolutely |completely |totally )?right", re.I)
STRONG = re.compile(r"\b(wtf|damn|dammit|crap|ffs|hell no|fuck\w*|shit\w*)\b", re.I)
# short prompts that are safe to print because they say nothing about the work
SAFE_SHORT = {"continue", "yes", "y", "ok", "okay", "go", "go ahead", "proceed", "do it", "fix it", "try again", "next",
              "keep going", "run it", "commit", "push", "ship it", "lgtm", "why", "no", "stop", "thanks", "again",
              "yes please", "looks good", "sounds good", "approved", "retry", "undo", "test it", "run the tests"}
PILLED = ["Microdosing", "Regular dose", "Double dose", "Max strength", "Fully pilled"]



def get_tz(name):
    """An IANA zone if this Python can load it (Windows needs the tzdata package), otherwise this computer's zone."""
    if name == 'UTC':
        return timezone.utc
    if name and ZoneInfo:
        try:
            return ZoneInfo(name)
        except Exception:
            pass
    return datetime.now().astimezone().tzinfo

def pilled_score(tokens_per_day, active_share, subagents_per_month, leash, n_agents, n_models):
    """Score token pace, habit, delegation and range. Each part is worth 25 points."""
    import math
    cl = lambda x: max(0.0, min(1.0, x))
    parts = {"volume": 25 * cl((math.log10(max(tokens_per_day * 365, 1)) - 8) / 4),
             "habit": 25 * cl(active_share / 0.7),
             "delegation": 15 * cl(math.log10(1 + subagents_per_month) / 2.5) + 10 * cl(leash / 200),
             "range": 10 * cl((n_agents - 1) / 2) + 15 * cl((n_models - 1) / 9)}
    score = round(sum(parts.values()))
    return score, min(4, score // 20), {k: round(v) for k, v in parts.items()}


STYLES = {  # management style -> (title, crew character)
    "supervisor": ("The Supervisor", "protect"), "delegator": ("The Delegator", "lead"),
    "nightshift": ("The Night Shift", "under-the-hood"), "diplomat": ("The Diplomat", "know"),
    "minimalist": ("The Minimalist", "measure"), "novelist": ("The Novelist", "think"),
}


def dirs(env, *defaults):
    v = os.environ.get(env)
    out = [Path(p).expanduser() for p in v.split(",")] if v else [HOME / d for d in defaults]
    return [d for d in out if d.exists()]


def ts(v):
    if not v:
        return None
    try:
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(v / 1000 if v > 1e12 else v, tz=timezone.utc)
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (ValueError, OSError):
        return None


def family(m):
    low = str(m or "").lower()
    for pat, name in (("opus", "Claude Opus"), ("sonnet", "Claude Sonnet"), ("haiku", "Claude Haiku"), ("fable", "Claude Fable"),
                      ("mythos", "Claude Mythos"), ("grok", "Grok"), ("gemini", "Gemini")):
        if pat in low:
            return name
    g = re.search(r"gpt-?(\d+(?:\.\d+)?)((?:-[a-z]+)*)", low)
    if g:
        return "GPT-" + g.group(1) + "".join(" " + w.capitalize() for w in g.group(2).split("-") if w and w not in ("latest", "preview"))
    if low.startswith("codex-"):
        return low.replace("-", " ").title()
    return str(m) or "unknown"


def human(n):
    n = float(n)
    for div, word in ((1e12, "trillion"), (1e9, "billion"), (1e6, "million")):
        if n >= div:
            return f"{n / div:.1f}".rstrip("0").rstrip(".") + " " + word
    return f"{n:,.0f}"


def clean(s):  # the story build refuses dashes
    return re.sub(r"\s*(—|–|--)\s*", ", ", str(s)).strip()[:24]


class Store:
    """Everything collected, in memory. Only numbers and model names."""
    def __init__(self, year, tz):
        self.year, self.tz = year, tz
        self.buckets = defaultdict(lambda: dict.fromkeys(FIELDS + ("requests",), 0) | {"first": None})
        self.daily = []                                # approximate daily rows from the Claude ledger
        self.sessions = defaultdict(list)              # (agent, session) -> [(time, kind)]
        self.prompts = []                              # (agent, local time, word count)
        self.days = defaultdict(set)                   # agent -> active local dates
        self.c = Counter()                             # habit counters
        self.tools, self.short = Counter(), Counter()
        self.projects = set()                          # hashed, counted, never written
        self.notes, self.found = [], {}
        self.audit, self.words = Counter(), Counter()
        self.codex_tot, self.codex_blend, self.dbrows = Counter(), Counter(), []   # per Codex thread, from session files
        self.codex_files, self.codex_cumulative = set(), {}
        self.db_leash = 0
        self.right = Counter()                         # "you're right" said to the person, per agent
        self.logrecs, self.act = [], {}                # for ai_usage.py --logs: prompt records and minutes with model activity
        self.salt = os.urandom(8)                      # never written out, so the word hashes cannot be reversed
        self.coverage = {}                             # known token coverage intervals by agent

    def local(self, t):
        return t.astimezone(self.tz)

    def in_year(self, t):
        return t is not None and self.local(t).year == self.year

    def usage(self, agent, t, model, **f):
        if not self.in_year(t) or not any(f.get(k) for k in FIELDS):
            return
        b = self.buckets[(agent, t.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0), model or "unknown")]
        for k in FIELDS:
            b[k] += max(0, int(f.get(k) or 0))
        b["requests"] += 1
        b["first"] = t if b["first"] is None or t < b["first"] else b["first"]
        self.days[agent].add(self.local(t).date())

    def prompt(self, agent, sid, t, text, hist=False, session=True, timed=True):
        if not self.in_year(t):
            return
        text = text.strip()
        words = len(text.split())
        pl, ty = bool(PLEASE.search(text)), bool(THANKS.search(text))
        self.c["please"] += pl
        self.c["thanks"] += ty
        folded = {re.sub(r"(\w+)s$", r"\1", w) for w in re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split()} - STOPW
        self.logrecs.append({"timestamp": t.astimezone(timezone.utc).isoformat() if timed else None, "kind": "prompt", "agent": agent,
                             "please": int(pl), "thanks": int(ty), "words": words,
                             "sig": sorted(hashlib.sha1(self.salt + w.encode()).hexdigest()[:10] for w in folded)})
        self.prompts.append((agent, self.local(t), words, hist))
        if not hist and session:
            self.sessions[(agent, sid)].append((t, "prompt"))
        self.days[agent].add(self.local(t).date())
        self.c["polite"] += pl + ty
        for w in POLITE.findall(text):
            self.words[w.lower()] += 1
        self.c["strong"] += len(STRONG.findall(text))
        low = re.sub(r"[^a-z ]", "", text.lower()).strip()
        if words <= 3 and low in SAFE_SHORT:
            self.short[low] += 1

    def activity(self, t, inp=0):
        """A model was working, at time t, in a session the person started. Kept per minute."""
        if not self.in_year(t):
            return
        k = t.astimezone(timezone.utc).replace(second=0, microsecond=0).isoformat()
        m = self.act.setdefault(k, [0, 0])
        m[0] += 1
        m[1] = max(m[1], int(inp or 0))

    def said_right(self, agent, t, text):
        n = len(RIGHT.findall(text)) if text and self.in_year(t) else 0
        if n:
            self.right[agent] += n
            self.c["right"] += n

    def event(self, agent, sid, t, kind, tool=None, side=False):
        if not self.in_year(t):
            return
        if not side:   # subagent calls have no prompts between them, so they would read as one endless run
            self.sessions[(agent, sid)].append((t, kind))
        if kind == "tool":
            self.tools["MCP tools" if str(tool).startswith("mcp__") else str(tool)] += 1
            if tool in ("Task", "Agent", "spawn_agent"):
                self.c["subagents"] += 1
        elif kind == "interrupt":
            self.c["interrupts"] += 1


# ---------- Claude Code ----------
def claude_text(msg):
    c = msg.get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
            return None
        return "\n".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
    return None


def scan_claude(S):
    roots = dirs("CLAUDE_CONFIG_DIR", ".claude", ".config/claude")
    files = sorted({f for r in roots for f in r.glob("projects/**/*.jsonl")})
    seen_line, seen_tool, best, queued = set(), set(), {}, Counter()
    A = S.audit
    for f in files:
        with open(f, errors="replace") as fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(e, dict) or e.get("uuid") in seen_line:
                    continue          # resumed sessions copy earlier lines into a new file
                if e.get("uuid"):
                    seen_line.add(e["uuid"])
                t, msg = ts(e.get("timestamp")), e.get("message") if isinstance(e.get("message"), dict) else {}
                if t is None:
                    continue
                sid, side = e.get("sessionId") or f.stem, bool(e.get("isSidechain"))
                if e.get("cwd"):
                    S.projects.add(hash(e["cwd"]))
                A["claude record: " + str(e.get("type"))] += 1
                if e.get("type") == "attachment" and isinstance(e.get("attachment"), dict):
                    A["claude attachment: " + str(e["attachment"].get("type"))] += 1
                if e.get("type") == "queue-operation":
                    # typed while the agent was busy: logged here, and not always again as a user record
                    A["claude queue: " + str(e.get("operation"))] += 1
                    q = e.get("content")
                    if e.get("operation") == "enqueue" and isinstance(q, str) and q.strip() and not q.lstrip().startswith(SKIP_PROMPT) \
                            and not q.lstrip().startswith("["):
                        queued[(sid, hash(q.strip()))] += 1
                        A["claude prompt: typed while busy (queue)"] += 1
                        S.prompt("claude", sid, t, q)
                    continue
                if e.get("type") == "assistant":
                    u, model = msg.get("usage"), msg.get("model")
                    if isinstance(u, dict) and model and model != "<synthetic>":
                        # one API response is written as several lines; keep the fullest copy
                        key = (msg.get("id"), e.get("requestId")) if msg.get("id") else (e.get("uuid"),)
                        rec = (t, model, u.get("input_tokens", 0), u.get("cache_read_input_tokens", 0),
                               u.get("cache_creation_input_tokens", 0), u.get("output_tokens", 0), side)
                        if key not in best or rec[5] > best[key][5]:
                            best[key] = rec
                    for b in msg.get("content") or []:
                        if not isinstance(b, dict):
                            continue
                        if b.get("type") == "tool_use" and b.get("id") not in seen_tool:
                            seen_tool.add(b.get("id"))
                            S.event("claude", sid, t, "tool", b.get("name"), side=side)
                        elif b.get("type") == "text" and not side:
                            S.said_right("claude", t, b.get("text", ""))
                elif e.get("type") == "user":
                    for k in ("promptSource", "turnOrigin", "userType", "entrypoint"):
                        if e.get(k) is not None and not isinstance(msg.get("content"), list):
                            A[f"claude user {k}: {str(e[k])[:40]}"] += 1
                    text = claude_text(msg)
                    if side:
                        A["claude user: subagent thread (not you)"] += 1
                    elif e.get("isMeta") or e.get("isCompactSummary"):
                        A["claude user: system note or summary"] += 1
                    elif not text or not text.strip():
                        A["claude user: tool result"] += 1
                    elif text.lstrip().startswith("[Request interrupted by user"):
                        A["claude user: interruption"] += 1
                        S.event("claude", sid, t, "interrupt")
                    elif "<command-name>" in text[:200]:
                        A["claude user: slash command"] += 1
                        S.c["slash"] += 1 if S.in_year(t) else 0
                        m = re.search(r"<command-args>(.*?)</command-args>", text, re.S)
                        if m and m.group(1).strip():
                            S.prompt("claude", sid, t, m.group(1))
                    elif text.lstrip().startswith(SKIP_PROMPT):
                        A["claude user: skipped, starts with " + text.lstrip()[:14].split(">")[0].split(":")[0]] += 1
                    elif queued[(sid, hash(text.strip()))] > 0:
                        queued[(sid, hash(text.strip()))] -= 1
                        A["claude user: already counted from the queue"] += 1
                    else:
                        A["claude prompt: typed normally"] += 1
                        S.prompt("claude", sid, t, text)
    for t, model, i, cr, cw, o, side in best.values():
        S.usage("claude", t, model, input=i, cache_read=cr, cache_write=cw, output=o)
        if not side:
            S.activity(t, (i or 0) + (cr or 0) + (cw or 0))
    S.found["claude"] = f"{len(files)} transcript files"
    window = min((S.local(b["first"]).date() for (a, _, _), b in S.buckets.items() if a == "claude"), default=None)
    today = min(datetime.now(S.tz).date(), datetime(S.year, 12, 31).date())
    S.coverage["claude"] = [(window, today)] if window else []

    # stats-cache.json survives the 30-day cleanup: full-year activity plus a lifetime token ledger
    cache = next((r / "stats-cache.json" for r in roots if (r / "stats-cache.json").exists()), None)
    if not cache:
        if window and window > datetime(S.year, 1, 31).date():
            S.notes.append(f"Claude Code: transcripts start {window} and there is no stats-cache.json, so earlier days are missing.")
        return window
    try:
        sc = json.loads(cache.read_text())
    except ValueError:
        return window
    yr = lambda d: str(d.get("date", "")).startswith(str(S.year))
    act = [d for d in sc.get("dailyActivity", []) if yr(d)]
    for d in act:
        S.days["claude"].add(datetime.strptime(d["date"], "%Y-%m-%d").date())
    S.ledger_activity = {"messages": sum(d.get("messageCount", 0) for d in act), "sessions": sum(d.get("sessionCount", 0) for d in act),
                         "tool_calls": sum(d.get("toolCallCount", 0) for d in act), "days": len(act)}
    last = str(sc.get("lastComputedDate", ""))
    S.ledger_stale = last < (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
    if S.ledger_stale:
        S.notes.append(f"Claude Code's stats-cache.json was last updated {last or 'at an unknown date'}, so its message, session and tool call counts are low. Don't publish them; use the transcript counts.")
    if act:
        top = max(act, key=lambda d: d.get("messageCount", 0))
        S.ledger_activity["busiest"] = (top["date"], top.get("messageCount", 0))
    # days whose transcripts are gone: give each its share of the lifetime ledger, per model
    dmt = sc.get("dailyModelTokens", [])
    all_m = Counter()
    for d in dmt:
        for m, v in (d.get("tokensByModel") or {}).items():
            all_m[m] += v
    ledger, n = sc.get("modelUsage", {}), 0
    for d in dmt:
        day = datetime.strptime(d["date"], "%Y-%m-%d").date() if yr(d) else None
        if day is None or (window and day >= window):
            continue
        for m, v in (d.get("tokensByModel") or {}).items():
            L = ledger.get(m)
            if not L or not all_m[m] or not v:
                continue
            share = v / all_m[m]
            S.daily.append({"timestamp": d["date"], "model": m, "input_tokens": round(L.get("inputTokens", 0) * share),
                            "cache_read_input_tokens": round(L.get("cacheReadInputTokens", 0) * share),
                            "cache_creation_input_tokens": round(L.get("cacheCreationInputTokens", 0) * share),
                            "output_tokens": round(L.get("outputTokens", 0) * share)})
            n += 1
    if n:
        # The ledger speaks for the days from its first record (January 1 if it reaches back into last year) to the day
        # it was last updated. Days between that and the first transcript have no data at all.
        ledger_days = [date.fromisoformat(r["timestamp"]) for r in S.daily]
        year_start = date(S.year, 1, 1)
        ledger_start = year_start if any((d.get("date") or str(year_start)) < str(year_start) for d in dmt) else min(ledger_days)
        try:
            ledger_end = date.fromisoformat(last)
        except ValueError:
            ledger_end = max(ledger_days)
        ledger_end = min(ledger_end, today, window - timedelta(days=1) if window else today)
        if ledger_start <= ledger_end:
            S.coverage["claude"].append((ledger_start, ledger_end))
        S.notes.append(f"Claude Code: transcripts before {window or 'today'} are no longer on disk (Claude Code deletes old ones). Token counts for those days "
                       "come from Claude Code's own stats-cache.json: its lifetime total per model, shared across days in proportion to its daily "
                       "counts. Year totals are close; single-day figures before that date are approximate.")
    S.found["claude"] += ", stats-cache.json"
    return window


# ---------- Codex ----------
def open_text(f):
    if f.suffix == ".zst":
        if not shutil.which("zstd"):
            return
        result = subprocess.run(["zstd", "-dc", str(f)], capture_output=True, text=True, errors="replace", check=True)
        yield from result.stdout.splitlines()
    else:
        with open(f, errors="replace") as stream:
            yield from stream


def scan_codex(S):
    files = sorted({f for r in dirs("CODEX_HOME", ".codex") for pat in ("sessions/**/rollout-*.jsonl*", "archived_sessions/rollout-*.jsonl*")
                    for f in r.glob(pat)})
    seen, calls, stats, prompts = set(), set(), Counter(), set()
    def add_prompt(sid, t, text):
        key = (sid, t, hash(text))
        if key not in prompts:
            prompts.add(key)
            S.prompt("codex", sid, t, text)
    for f in files:
        model, prev, sid, has_um, pending, sub, header = None, None, f.stem, False, [], False, False
        for line in open_text(f):
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if not isinstance(e, dict):
                continue
            t, typ, p = ts(e.get("timestamp")), e.get("type"), e.get("payload") if isinstance(e.get("payload"), dict) else {}
            if typ == "session_meta":
                if header:
                    stats["inherited_headers"] += 1
                    continue  # copied parent metadata cannot change the owning thread or its role
                header = True
                sid = p.get("id") or sid
                S.codex_files.add(sid)
                # a subagent thread: its "user" turns were written by the parent agent, not by a person
                sub = bool(p.get("parent_thread_id")) or (isinstance(p.get("source"), dict) and bool(p["source"].get("subagent")))
                stats["subagent_files"] += sub
                if p.get("cwd"):
                    S.projects.add(hash(p["cwd"]))
            elif typ == "turn_context":
                model = p.get("model") or model
            elif typ == "event_msg" and p.get("type") == "token_count":
                info = p.get("info") if isinstance(p.get("info"), dict) else {}
                tot, last = info.get("total_token_usage"), info.get("last_token_usage")
                if not tot and not last:
                    continue
                if tot:
                    # The database stores this cumulative snapshot, including fork history.
                    # Compare it before replay removal; never add it to unique usage again.
                    snapshot = (t, tot.get("input_tokens", 0) + tot.get("output_tokens", 0),
                                tot.get("input_tokens", 0) - tot.get("cached_input_tokens", 0) + tot.get("output_tokens", 0))
                    old = S.codex_cumulative.get(sid)
                    if old is None or t is not None and (old[0] is None or t >= old[0]):
                        S.codex_cumulative[sid] = snapshot
                if tot and prev is not None:      # totals are cumulative; the same event is often repeated
                    d = {k: tot.get(k, 0) - prev.get(k, 0) for k in tot}
                    if any(v < 0 for v in d.values()):
                        d = last or tot
                else:                             # first event of a file: a forked session carries its parent's total
                    d = last or tot
                prev = tot or prev
                if not any(d.get(k) for k in ("input_tokens", "output_tokens")):
                    continue             # the same event written twice in one file
                stats["events"] += 1
                if tot:
                    key = tuple(tot.get(k, 0) for k in ("total_tokens", "input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens"))
                    if key in seen:      # same running total already counted in another file: a replay
                        stats["replays"] += 1
                        stats["replay_tokens"] += max(0, d.get("input_tokens", 0) + d.get("output_tokens", 0))
                        continue
                    if any(key):
                        seen.add(key)
                cached = d.get("cached_input_tokens", 0)
                S.codex_tot[sid] += max(0, d.get("input_tokens", 0) + d.get("output_tokens", 0))
                S.codex_blend[sid] += max(0, d.get("input_tokens", 0) - cached + d.get("output_tokens", 0))
                if not sub and t:
                    S.activity(t, d.get("input_tokens", 0))
                S.usage("codex", t, model or info.get("model") or "codex (model not recorded)",
                        input=d.get("input_tokens", 0) - cached, cache_read=cached,
                        output=d.get("output_tokens", 0), reasoning=d.get("reasoning_output_tokens", 0))
            elif typ == "event_msg" and p.get("type") == "user_message" and p.get("message"):
                has_um = True
                if not sub:
                    add_prompt(sid, t, str(p["message"]))
            elif typ == "response_item" and p.get("type") == "message" and p.get("role") == "assistant" and not sub:
                S.said_right("codex", t, " ".join(str(c.get("text", "")) for c in p.get("content") or [] if isinstance(c, dict)))
            elif typ == "response_item" and p.get("type") == "message" and p.get("role") == "user":
                txt = " ".join(str(c.get("text", "")) for c in p.get("content") or [] if isinstance(c, dict)).strip()
                inherited = isinstance(e.get("metadata"), dict) and e["metadata"].get("inherited_user_message")
                if txt and not sub and not inherited and not txt.startswith("<") and "AGENTS.md" not in txt[:300] and "<environment_context>" not in txt:
                    pending.append((t, txt))   # skips the setup turns Codex writes for itself
            elif typ == "event_msg" and p.get("type") == "turn_aborted":
                S.event("codex", sid, t, "interrupt")
            elif typ == "response_item" and p.get("type") in ("function_call", "local_shell_call", "custom_tool_call", "web_search_call"):
                cid = p.get("call_id") or p.get("id")
                if cid and cid in calls:
                    continue             # replayed from the parent session
                calls.add(cid)
                S.event("codex", sid, t, "tool", p.get("name") or p.get("type"), side=sub)
        if not has_um:
            for t, txt in pending:
                add_prompt(sid, t, txt)
    if files:
        S.found["codex"] = f"{len(files)} rollout files"
        np = sum(1 for p in S.prompts if p[0] == "codex")
        S.audit["codex metadata: inherited headers ignored"] = stats["inherited_headers"]
        S.audit["codex token: copied events counted once"] = stats["replays"]
        S.audit["codex prompt: from session files"] = np
        S.notes.append(f"Codex check: {len(files)} files, {stats['subagent_files']} of them subagent threads. {stats['events']:,} token events, "
                       f"{stats['replays']:,} of them copies of a parent session's history and counted once (removed {human(stats['replay_tokens'])} tokens "
                       f"of double counting). {np:,} of your prompts recognised.")


# ---------- Codex database: validate cumulative snapshots, never re-add fork history ----------
def scan_codex_db(S):
    import sqlite3
    dbs = sorted(f for r in dirs("CODEX_HOME", ".codex") for f in r.glob("state_*.sqlite"))
    if not dbs:
        return
    try:
        con = sqlite3.connect(f"file:{dbs[-1]}?mode=ro", uri=True)
        cols = {r[1] for r in con.execute("pragma table_info(threads)")}
        if not {"id", "tokens_used"} <= cols:
            con.close()
            return
        rows = con.execute("select id, tokens_used from threads where tokens_used > 0").fetchall()
        con.close()
    except Exception as e:
        S.notes.append(f"Codex: its database could not be read ({type(e).__name__}), so only session files were counted.")
        return
    both = [(tu, S.codex_cumulative[i][1]) for i, tu in rows if i in S.codex_cumulative]
    rt = sum(b[0] for b in both) / max(1, sum(b[1] for b in both)) if both else None
    if both:
        matches = sum(abs(a - b) <= max(1, b * .001) for a, b in both)
        S.notes.append(f"Codex database check: {len(both):,} threads compared against their latest cumulative session-file totals "
                       f"BEFORE removing inherited history: {rt:.2f}x ({matches:,} within 0.1%). "
                       "Cumulative totals include fork history; the report counts deduplicated token events only.")
        if abs(rt - 1) > .01 or matches < len(both) * .95:
            S.notes.append("Codex: cumulative database and session-file totals still disagree; their cross-check is unverified.")
    covered = sum(i in S.codex_files for i, _ in rows)
    S.audit["codex database: threads already covered by session files"] = covered
    omitted = len(rows) - covered
    S.audit["codex database: threads without session files, not added"] = omitted
    if omitted:
        S.notes.append(f"Codex: {omitted:,} database-only threads were not counted because their cumulative totals can include inherited "
                       "history. Without session files that baseline cannot be verified.")


CODEX_TOOLS = {"commandExecution": "Shell", "mcpToolCall": "MCP tools", "fileChange": "File edits", "webSearch": "Web search",
               "collabAgentToolCall": "Agent", "imageView": "Image view", "imageGeneration": "Image generation"}


def scan_codex_history(S):
    """Newer Codex keeps each thread's turns in a database instead of a session file. Read your prompts, tool calls,
    stops and longest run from it, for threads whose session file was not already read."""
    import sqlite3
    roots = dirs("CODEX_HOME", ".codex")
    st = sorted(f for r in roots for f in r.glob("state_*.sqlite"))
    th = sorted(f for r in roots for f in r.glob("thread_history_*.sqlite"))
    if not st or not th:
        return
    y0 = int(datetime(S.year, 1, 1, tzinfo=S.tz).timestamp() * 1000)
    y1 = int(datetime(S.year + 1, 1, 1, tzinfo=S.tz).timestamp() * 1000)
    skip = S.codex_files
    try:
        con = sqlite3.connect(f"file:{st[-1]}?mode=ro", uri=True)
        cols = {r[1] for r in con.execute("pragma table_info(threads)")}
        if "thread_source" in cols:       # threads a person started; subagent threads are prompted by other agents
            users = {r[0] for r in con.execute("select id from threads where thread_source = 'user'")}
        elif "source" in cols:
            users = {r[0] for r in con.execute("select id from threads where source not like '%subagent%'")}
        else:
            users = set()
        try:
            S.c["subagents"] += con.execute("select count(*) from thread_spawn_edges e join threads t on t.id = e.child_thread_id "
                                            "where t.created_at >= ? and t.created_at < ?", (y0 // 1000, y1 // 1000)).fetchone()[0]
        except sqlite3.Error:
            pass
        con.close()
        con = sqlite3.connect(f"file:{th[-1]}?mode=ro", uri=True)
        n = 0
        for tid, ms, js in con.execute("select thread_id, created_at_ms, item_json from thread_items where item_type = 'userMessage' "
                                       "and created_at_ms >= ? and created_at_ms < ?", (y0, y1)):
            if tid not in users or tid in skip:
                continue
            try:
                it = json.loads(js)
            except ValueError:
                continue
            txt = " ".join(str(c.get("text", "")) for c in it.get("content") or [] if isinstance(c, dict)).strip()
            if txt and not txt.startswith("<"):
                S.prompt("codex", tid, ts(ms), txt, session=False)
                n += 1
        for tid, ms, js in con.execute("select thread_id, created_at_ms, item_json from thread_items where item_type = 'agentMessage' "
                                       "and created_at_ms >= ? and created_at_ms < ? and item_json like '%right%'", (y0, y1)):
            if tid in users and tid not in skip:
                try:
                    S.said_right("codex", ts(ms), str(json.loads(js).get("text", "")))
                except ValueError:
                    continue
        run, last = 0, None
        for tid, it, ms in con.execute("select thread_id, item_type, created_at_ms from thread_items where created_at_ms >= ? and created_at_ms < ? "
                                   "order by thread_id, rollout_ordinal", (y0, y1)):
            if tid in skip:
                continue
            if it in CODEX_TOOLS:
                S.tools[CODEX_TOOLS[it]] += 1
            if tid not in users:
                continue
            if it != "userMessage":
                S.activity(ts(ms))
            if tid != last:
                run, last = 0, tid
            if it in CODEX_TOOLS:
                run += 1
                S.db_leash = max(S.db_leash, run)
            elif it == "userMessage":
                run = 0
        if "status" in {r[1] for r in con.execute("pragma table_info(thread_turns)")}:
            for tid, when in con.execute("select thread_id, started_at from thread_turns where lower(status) like '%interrupt%' "
                                         "or lower(status) like '%abort%' or lower(status) like '%cancel%'"):
                if tid in users and tid not in skip and S.in_year(ts(when)):
                    S.c["interrupts"] += 1
        con.close()
    except Exception as e:
        S.notes.append(f"Codex: its history database could not be read ({type(e).__name__}), so Codex habit stats cover session files only.")
        return
    if n:
        S.audit["codex prompt: from the history database"] += n
        S.found["codex"] = S.found.get("codex", "") + (", " if S.found.get("codex") else "") + f"history database ({n:,} prompts)"


def scan_cursor_transcripts(S):
    """Cursor keeps agent transcripts without token counts or times. Your prompts in them count toward the prompt
    stats, dated by when each file was last written."""
    root = HOME / ".cursor" / "projects"
    if not root.is_dir():
        return
    n = 0
    for f in root.rglob("*.jsonl"):
        if "subagents" in f.parts:
            continue
        try:
            t = datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc)
            if not S.in_year(t):
                continue
            for line in open(f, errors="replace"):
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(e, dict) or e.get("role") not in ("user", "assistant"):
                    continue
                c = (e.get("message") or {}).get("content") if isinstance(e.get("message"), dict) else None
                txt = c if isinstance(c, str) else " ".join(str(b.get("text", "")) for b in c or [] if isinstance(b, dict))
                if e["role"] == "assistant":
                    S.said_right("cursor", t, txt)
                    continue
                m = re.search(r"<user_query>(.*?)</user_query>", txt, re.S)
                txt = (m.group(1) if m else txt).strip()
                if txt and not txt.startswith("<"):
                    S.prompt("cursor", f.stem, t, txt, hist=True, timed=False)
                    n += 1
        except OSError:
            continue
    if n:
        S.audit["cursor prompt: from agent transcripts"] += n
        S.found["cursor"] = S.found.get("cursor", "") + (", " if S.found.get("cursor") else "") + f"agent transcripts ({n:,} prompts, no token counts)"


# ---------- prompt history: kept after transcripts are deleted ----------
def scan_history(S):
    """~/.claude/history.jsonl and ~/.codex/history.jsonl list every prompt typed, with a time. Used only for
    the days before the surviving transcripts start, so nothing is counted twice."""
    for agent, env, defaults in (("claude", "CLAUDE_CONFIG_DIR", (".claude", ".config/claude")), ("codex", "CODEX_HOME", (".codex",))):
        f = next((r / "history.jsonl" for r in dirs(env, *defaults) if (r / "history.jsonl").exists()), None)
        if not f:
            continue
        cut = min((p[1] for p in S.prompts if p[0] == agent), default=None)
        n = 0
        with open(f, errors="replace") as fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(e, dict):
                    continue
                text, t = e.get("display") or e.get("text") or "", ts(e.get("timestamp") or e.get("ts"))
                if not isinstance(text, str) or not text.strip() or not S.in_year(t):
                    continue
                if cut and S.local(t) >= cut:
                    S.audit[f"{agent} history: inside the transcript window (not used)"] += 1
                elif text.lstrip()[:1] in "/!#":
                    S.audit[f"{agent} history: slash, shell or memory command (skipped)"] += 1
                else:
                    S.audit[f"{agent} prompt: from prompt history (before the transcripts start)"] += 1
                    S.prompt(agent, "history", t, text, hist=True)
                    n += 1
        if n:
            S.found[agent] = S.found.get(agent, "") + (", " if S.found.get(agent) else "") + f"prompt history ({n:,} earlier prompts)"


LEDGER = HOME / ".es-wrapped"


def remember(agent, rows, year, use):
    """Keep a copy of the exact hourly token rows, so a later run still has them after the agent deletes its logs.
    Returns rows from earlier runs that today's logs no longer contain."""
    if not use:
        return []
    f = LEDGER / f"tokens-{year}-{agent}.jsonl"
    key = lambda r: (r["timestamp"][:13], r["model"])
    now = {key(r): r for r in rows if "T" in r["timestamp"]}
    old = {}
    if f.exists():
        for line in f.read_text().splitlines():
            try:
                r = json.loads(line)
                old[key(r)] = r
            except (ValueError, KeyError):
                continue
    days_now = {k[0][:10] for k in now}
    kept = [r for k, r in old.items() if k not in now and k[0][:10] not in days_now]
    try:
        LEDGER.mkdir(exist_ok=True)
        if not f.exists():
            print(f"note: saved hourly token counts (no prompts) to {LEDGER}, so next year's run still has them after the agents "
                  "delete their logs. Delete that folder any time, or pass --no-remember.", flush=True)
        f.write_text("\n".join(json.dumps(r) for r in sorted(kept + list(now.values()), key=lambda r: r["timestamp"])) + "\n")
    except OSError:
        pass
    return kept


def keep_logs(S, do):
    """Claude Code deletes transcripts after 30 days unless cleanupPeriodDays says otherwise."""
    f = HOME / ".claude" / "settings.json"
    if not (HOME / ".claude").exists():
        return
    try:
        cfg = json.loads(f.read_text()) if f.exists() else {}
    except ValueError:
        return
    cur = cfg.get("cleanupPeriodDays")
    if isinstance(cur, (int, float)) and cur >= 365:
        return
    if not do:
        S.notes.append("Claude Code is set to delete transcripts after " + (f"{cur:.0f}" if isinstance(cur, (int, float)) else "30") +
                       " days. Add --keep-logs to keep 400 days, so next year's Wrapped has the full detail.")
        return
    if f.exists():
        shutil.copy(f, f.with_suffix(".json.bak"))
    cfg["cleanupPeriodDays"] = 400
    f.write_text(json.dumps(cfg, indent=2) + "\n")
    S.notes.append("Claude Code will now keep transcripts for 400 days (cleanupPeriodDays in ~/.claude/settings.json; the old file is saved as settings.json.bak).")


# ---------- Cursor (dashboard CSV) ----------
def scan_cursor(S, path):
    n = 0
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            col = lambda *need: next((v for k, v in r.items() if k and all(w in k.lower() for w in need)), 0)
            num = lambda v: int(float(str(v or 0).replace(",", "") or 0))
            t = ts(col("date")) or ts(col("time"))
            if t is None:
                continue
            S.usage("cursor", t, col("model") or "unknown", input=num(col("w/o cache write")) or num(col("input", "without")),
                    cache_write=num(col("w/ cache write")), cache_read=num(col("cache read")), output=num(col("output")))
            n += 1
    S.found["cursor"] = f"{n} rows from {Path(path).name}"
    first = min((S.local(b["first"]).date() for (a, _, _), b in S.buckets.items() if a == "cursor"), default=None)
    S.notes.append(f"Cursor: tokens come from the dashboard CSV ({n:,} rows" + (f", first on {first}" if first else ", none in this year") +
                   "). Cursor keeps no token counts on disk, so there are no habit stats for it.")


def cursor_db():
    for d in (HOME / "Library/Application Support/Cursor", HOME / ".config/Cursor", Path(os.environ.get("APPDATA", HOME / "AppData/Roaming")) / "Cursor"):
        f = d / "User/globalStorage/state.vscdb"
        if f.exists():
            return f
    return None


def is_cursor_csv(f):
    try:
        with open(f, encoding="utf-8-sig", errors="replace") as stream:
            head = stream.readline().lower()
    except OSError:
        return False
    return "model" in head and "token" in head and "," in head


def fetch_cursor(S, out):
    """Get the year's Cursor usage CSV. Cursor encrypts its stored login now, so the reliable route is the person's
    own browser: open the export link (they are already signed in to cursor.com there) and pick the file up from
    Downloads. This script never reads or sends a login."""
    base = os.environ.get("CURSOR_EXPORT_URL", "https://cursor.com/api/dashboard/export-usage-events-csv")
    start = int(datetime(S.year, 1, 1, tzinfo=S.tz).timestamp() * 1000)
    end = int(datetime.now(timezone.utc).timestamp() * 1000)
    url = f"{base}?startDate={start}&endDate={end}&strategy=tokens"
    dest = Path(out) / "cursor-usage.csv"
    down = Path(os.environ.get("ES_WRAPPED_DOWNLOADS", HOME / "Downloads"))
    opener = os.environ.get("ES_WRAPPED_OPENER") or ("open" if sys.platform == "darwin" else "start" if os.name == "nt" else "xdg-open")
    if not down.is_dir() or not (shutil.which(opener.split()[0]) or os.name == "nt"):
        S.notes.append("Cursor: no browser could be opened from here. Export the CSV at cursor.com/dashboard (Usage, Export) and pass --cursor-csv.")
        return None
    before = {f: f.stat().st_mtime for f in down.glob("*.csv")}
    print("Asking your browser to download your Cursor usage from cursor.com. No page will open; the file lands in Downloads "
          "(waiting up to 90 seconds)...", file=sys.stderr, flush=True)
    try:
        subprocess.run(opener.split() + [url] if os.name != "nt" else ["cmd", "/c", "start", "", url], capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        pass
    import time
    for _ in range(45):
        time.sleep(2)
        fresh = [f for f in down.glob("*.csv") if before.get(f) != f.stat().st_mtime and is_cursor_csv(f)]
        if fresh:
            f = max(fresh, key=lambda x: x.stat().st_mtime)
            shutil.copy(f, dest)
            return dest
    S.notes.append("Cursor: no usage file arrived in Downloads. If the browser asked you to sign in to cursor.com, sign in and run this again, "
                   "or export the CSV at cursor.com/dashboard (Usage, Export) and pass --cursor-csv.")
    return None


# ---------- Grok Build (opt-in: adapter not yet checked against a real log) ----------
def scan_grok(S, include):
    sess = [d for r in dirs("GROK_HOME", ".grok") for d in r.glob("sessions/*/*") if d.is_dir()]
    if not sess:
        return
    if not include or not shutil.which("grok"):
        S.notes.append(f"Grok Build: {len(sess)} sessions found but not counted. The adapter reads `grok usage <session>` and has not been "
                       "checked against a real log. Add --grok-experimental to include it, then compare one session against `grok usage`.")
        return
    first = lambda d, *ks: next((d[k] for k in ks if isinstance(d, dict) and d.get(k) is not None), 0)
    n = 0
    for d in sess:
        try:
            summ = json.loads((d / "summary.json").read_text()) if (d / "summary.json").exists() else {}
            out = json.loads(subprocess.run(["grok", "usage", d.name], capture_output=True, text=True, timeout=30).stdout)
        except (ValueError, OSError, subprocess.SubprocessError):
            continue
        when = ts(summ.get("created_at")) or ts(out.get("updatedAt")) or datetime.fromtimestamp(d.stat().st_mtime, tz=timezone.utc)
        model = summ.get("current_model_id") or summ.get("model_id") or "grok"
        turns = out.get("turns") if isinstance(out.get("turns"), list) else []
        for u in (turns or [out.get("session") or {}]):
            u = u.get("usage", u) if isinstance(u, dict) else {}
            cached = first(u, "cachedReadTokens", "cacheReadTokens")
            S.usage("grok", ts(first(u, "completedAt", "timestamp", "ts")) or when, first(u, "modelId", "model") or model,
                    input=first(u, "inputTokens", "promptTokens") - cached, cache_read=cached,
                    output=first(u, "outputTokens", "completionTokens"), reasoning=first(u, "reasoningTokens"))
        n += 1
    S.found["grok"] = f"{n} sessions via grok usage (EXPERIMENTAL)"
    S.notes.append("Grok Build numbers are experimental. Check one session against `grok usage <session>` before publishing them.")


# ---------- facts, pages, code ----------
def streak(days):
    best = run = 0
    prev = None
    for d in sorted(days):
        run = run + 1 if prev and d - prev == timedelta(days=1) else 1
        best, prev = max(best, run), d
    return best


def encode(d):
    return "W26." + base64.urlsafe_b64encode(zlib.compress(json.dumps(d, separators=(",", ":")).encode(), 9)).decode().rstrip("=")


def decode(code):
    raw = code.strip().split(".", 1)[-1]
    return json.loads(zlib.decompress(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))))


def first_name():
    """The first name of whoever runs this, from git or the account. Never a name from an example."""
    for cmd in (["git", "config", "--global", "user.name"], ["id", "-F"]):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout.strip()
            if out and "@" not in out:
                return out.split()[0].capitalize()
        except (OSError, subprocess.SubprocessError):
            continue
    n = re.split(r"[._-]", os.environ.get("USER") or os.environ.get("USERNAME") or "")[0].capitalize()
    return "" if n.lower() in ("", "root", "user", "admin", "ubuntu", "owner") else n


def date_intervals(days):
    intervals = []
    for day in sorted(days):
        if intervals and day == intervals[-1][1] + timedelta(days=1):
            intervals[-1][1] = day
        else:
            intervals.append([day, day])
    return [[start.isoformat(), end.isoformat()] for start, end in intervals]


def usage_day(row, tz):
    stamp = row["timestamp"]
    if "T" in stamp:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(tz).date()
    return date.fromisoformat(stamp[:10])


def collect(a):
    a.name = a.name if a.name is not None else first_name()
    tz = get_tz(a.tz)
    S = Store(a.year, tz)
    S.ledger_activity = {}
    window = scan_claude(S)
    scan_codex(S)
    scan_codex_db(S)
    scan_codex_history(S)
    scan_history(S)
    scan_cursor_transcripts(S)
    keep_logs(S, a.keep_logs)
    out0 = Path(a.out)
    out0.mkdir(parents=True, exist_ok=True)
    has_cursor = bool(cursor_db()) or (HOME / ".cursor").exists()
    csv_path = a.cursor_csv or (fetch_cursor(S, out0) if a.cursor and has_cursor else None)
    cursor_full_year = bool(csv_path) and not a.cursor_csv      # we asked cursor.com for January 1 onward
    if csv_path:
        scan_cursor(S, csv_path)
    elif not a.cursor and cursor_db():
        S.notes.append("Cursor is installed but its token usage was not counted. Add --cursor to include it (opens cursor.com's usage export in your browser).")
    scan_grok(S, a.grok_experimental)
    if not S.buckets and not S.daily:
        sys.exit("\n".join(["note: " + n for n in S.notes] + ["No agent logs found for this year in " + str(Path.home()) + ". Run `doctor` to see what was looked for.",
            "This needs the computer where you use Claude Code, Codex or Cursor. If this is a sandbox or cloud container, it has its own empty home folder: "
            "run it on your own machine instead. Do not substitute sample or made-up numbers."]))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    # usage rows for ai_usage.py: one per agent, hour and model
    by_agent, tot, by_fam = defaultdict(list), Counter(), Counter()
    for (agent, hour, model), b in sorted(S.buckets.items(), key=lambda x: x[0][1]):
        t = b["first"].astimezone(timezone.utc).replace(microsecond=0)
        if t.hour == 0 and t.minute == 0:
            t += timedelta(minutes=1)          # ai_usage.py reads exact midnight UTC as a daily row
        by_agent[agent].append({"timestamp": t.isoformat(), "model": model, "input_tokens": b["input"], "cache_read_input_tokens": b["cache_read"],
                                "cache_creation_input_tokens": b["cache_write"], "output_tokens": b["output"],
                                "reasoning_tokens": b["reasoning"], "requests": b["requests"]})
    if S.daily:  # ledger days carry no call counts, so drop them all: a partial count would mislead
        by_agent["claude"] = S.daily + [{k: v for k, v in r.items() if k != "requests"} for r in by_agent.get("claude", [])]
    cmd = []
    for agent in [x for x in by_agent if x != "codexdb"]:
        back = remember(agent, by_agent[agent], a.year, not a.no_remember)
        if back:
            days = {r["timestamp"][:10] for r in back}
            by_agent[agent] = [r for r in by_agent[agent] if r["timestamp"][:10] not in days] + back   # exact rows replace estimates
            by_agent[agent].sort(key=lambda r: r["timestamp"])
            S.notes.append(f"{AGENTS[agent]}: {len(days)} days came from this script's own record of earlier runs (~/.es-wrapped), because the agent has since deleted those logs.")
    if S.dbrows:
        by_agent["codexdb"] = S.dbrows       # its own file: these rows carry a total only
    for stale in out.glob("usage-*.jsonl"):
        stale.unlink()
    for agent, rows in by_agent.items():
        if not rows:
            continue
        f = out / f"usage-{agent}.jsonl"
        f.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
        cmd.append(f"--usage {PROVIDER[agent]}:{f}")
        for r in rows:
            n = sum(r.get(k, 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens", "total_tokens"))
            tot["codex" if agent == "codexdb" else agent] += n
            tot["_out"] += r.get("output_tokens", 0)
            by_fam[family(r["model"])] += n
    total = sum(v for k, v in tot.items() if not k.startswith("_"))
    # ---------- coverage: the days each agent's token data speaks for ----------
    y0 = date(a.year, 1, 1)
    today = min(datetime.now(tz).date(), date(a.year, 12, 31))
    merged = defaultdict(list)
    for agent, rows in by_agent.items():
        if rows:
            merged["codex" if agent == "codexdb" else agent].extend(rows)
    covered, ivs_of = {}, {}
    for agent, rows in merged.items():
        data_days = {usage_day(r, tz) for r in rows}
        if agent == "claude" and S.coverage.get("claude"):
            ivs = S.coverage["claude"]
        elif agent == "cursor" and cursor_full_year:
            ivs = [(y0, today)]
        else:
            # An imported CSV only establishes a window between its first and last records.
            ivs = [(min(data_days), max(data_days) if agent == "cursor" else today)]
        days = set(data_days)
        for d0, d1 in ivs:
            d = max(d0, y0)
            while d <= min(d1, today):
                days.add(d)
                d += timedelta(days=1)
        covered[agent], ivs_of[agent] = days, date_intervals(days)
    complete = set.intersection(*covered.values()) if covered else set()
    mixed = len({frozenset(c) for c in covered.values()}) > 1
    full_year = today >= y0 and all(y0 + timedelta(days=k) in complete for k in range((today - y0).days + 1))
    fd = lambda d: f"{d:%b} {d.day}"
    cover = {}
    for agent, c in covered.items():
        gaps = (max(c) - min(c)).days + 1 - len(c)
        cover[agent] = f"{AGENTS[agent]} {fd(min(c))} to {fd(max(c))}" + (f" ({gaps} days missing)" if gaps else "")
        if min(c) > y0 + timedelta(days=30):
            S.notes.append(f"{AGENTS[agent]}: the logs on this computer start {min(c):%B} {min(c).day}. Anything you did with it before then, on another computer, "
                           "in the cloud or through an API key is not in these numbers.")
    if complete:
        cmin, cmax = min(complete), max(complete)
        contiguous = (cmax - cmin).days + 1 == len(complete)
        common_window = (f"{fd(cmin)} to {fd(cmax)}" if contiguous else
                         f"{len(complete)} days between {fd(cmin)} and {fd(cmax)}")
    else:
        cmin = None
        common_window = "No overlapping dates"
    cw_tot = Counter()
    cw_models = set()
    for agent, rows in merged.items():
        for r in rows:
            if usage_day(r, tz) in complete:
                cw_tot[agent] += sum(r.get(k, 0) for k in ("input_tokens", "cache_read_input_tokens",
                                                         "cache_creation_input_tokens", "output_tokens", "total_tokens"))
                cw_models.add(family(r["model"]))
    cw_total = sum(cw_tot.values()) or 1
    (out / "coverage.json").write_text(json.dumps({"year": a.year, "files": {
        f"usage-{agent}.jsonl": {"label": AGENTS[agent], "intervals": ivs_of["codex" if agent == "codexdb" else agent]}
        for agent in by_agent if by_agent[agent]}}, indent=1))

    # habits: only from transcripts that still exist
    P = S.prompts
    def window_of(ps):      # (first date per agent, earliest, fact-sheet text, page lead-in, page tail)
        fs = {x: min(p[1].date() for p in ps if p[0] == x) for x in sorted({p[0] for p in ps})}
        first = min(fs.values(), default=None)
        txt = "; ".join(f"{AGENTS[x]} since {d:%B} {d.day}" for x, d in fs.items())
        part = any(d > datetime(a.year, 1, 15).date() for d in fs.values())
        ld = (f"Since {first:%B} {first.day}, " if part else "This year, ") if first else ""
        if part and len(fs) > 1:
            ld = "In the logs still on your machine, "
        return fs, first, txt, ld, ("" if not part else (" " + ld[0].lower() + ld[1:-2] + "."))
    Pt = [p for p in P if not p[3]]                      # prompts seen in transcripts (stops, leash and tools exist only there)
    firsts, since, span, lead, tail = window_of(Pt)
    _, _, span_p, lead_p, tail_p = window_of(P)          # prompts including the kept prompt history
    leash = 0
    for evs in S.sessions.values():
        run = 0
        for _, kind in sorted(evs, key=lambda x: x[0]):
            run = run + 1 if kind == "tool" else 0
            leash = max(leash, run)
    leash = max(leash, S.db_leash)
    np_, np_t = len(P), max(1, len(Pt))
    timed = [p for p in P if p[0] != "cursor"] or P      # Cursor prompts carry no time of day
    night = sum(1 for p in timed if p[1].hour >= 22 or p[1].hour < 5) * len(P) / len(timed) if P else 0
    words = [p[2] for p in P]
    med = statistics.median(words) if words else 0
    shortshare = sum(1 for w in words if w <= 3) / np_ if np_ else 0
    ix, polite = S.c["interrupts"], S.c["polite"]
    all_days = set().union(*S.days.values()) if S.days else set()
    scores = {"supervisor": min(1, (ix / np_t) / .15) if np_ else 0,
              "delegator": min(1, leash / 150) * .6 + (min(1, (S.c["subagents"] / np_t) / .2) * .4 if np_ else 0),
              "nightshift": min(1, (night / np_) / .35) if np_ else 0, "diplomat": min(1, (polite / np_) / .3) if np_ else 0,
              "minimalist": min(1, shortshare / .5), "novelist": min(1, med / 120)}
    style = max(scores, key=scores.get) if np_ else None

    facts = {}
    def fact(fid, label, value, display, how, covers, approx=False):
        facts[fid] = dict(label=label, value=value, display=display, how=how, covers=covers, public=True, approximate=approx)
    yr = (f"January 1 to today ({a.year})" if full_year else "Everything on record: " + "; ".join(cover.values()))
    in_win = [d for d in all_days if d in complete]
    fact("total_tokens", "Tokens across local agents", total, human(total) + " tokens",
         "Input, cached input, cache writes and output from every agent log found. ai_usage.py recomputes this from the usage files.", yr, bool(S.daily or S.dbrows))
    shares = ", ".join(f"{AGENTS[k]} {v / cw_total:.0%}" for k, v in cw_tot.most_common())
    share_method = (f"Token shares for dates covered by every agent ({common_window})" if complete
                    else "Agent token shares require overlapping dates")
    fact("by_agent", "Tokens by agent", {AGENTS[k]: v for k, v in cw_tot.items()},
         shares or ("No recorded tokens on overlapping dates" if complete else common_window),
         share_method, common_window, bool(S.daily or S.dbrows))
    fact("coverage", "Days the token data covers", cover, "; ".join(cover.values()),
         "Coverage on this computer. Totals include all records. Agent token shares use dates covered by every agent", "this computer")
    fact("active_days", "Days you worked with an agent", len(all_days), f"{len(all_days)} days",
         "Distinct local dates with any agent activity (Claude Code days include its stats ledger)", yr)
    fact("streak", "Longest streak", streak(all_days), f"{streak(all_days)} days in a row", "Longest run of consecutive active dates", yr)
    if S.ledger_activity.get("days") and not getattr(S, "ledger_stale", False):
        L = S.ledger_activity
        fact("cc_messages", "Claude Code messages", L["messages"], f"{L['messages']:,} messages in {L['sessions']:,} sessions",
             "Sum of daily message and session counts in Claude Code's stats-cache.json", yr)
        if L.get("busiest"):
            bd = datetime.strptime(L["busiest"][0], "%Y-%m-%d")
            fact("cc_busiest_day", "Busiest Claude Code day (by messages)", L["busiest"][0], f"{bd:%B} {bd.day}, {L['busiest'][1]:,} messages",
                 "Day with the most messages in stats-cache.json. Use this for the busiest-day page when the token busiest day falls before the transcripts start", yr)
        fact("cc_tool_calls", "Claude Code tool calls", L["tool_calls"], f"{L['tool_calls']:,} tool calls", "Sum of daily tool call counts in stats-cache.json", yr)
    if np_:
        cov = (span or "no transcripts on disk") + " (transcripts still on disk)"
        cov_p = span_p + " (transcripts plus the prompt history each agent keeps)"
        fact("prompts", "Prompts you typed", np_, f"{np_:,} prompts", "User messages, not counting tool results, slash commands or system notes", cov_p)
        fact("interrupts", "Times you hit stop", ix, f"{ix:,} interruptions" + (f", one every {np_t / ix:.0f} prompts" if ix else ""),
             "Claude Code interruption markers and Codex aborted turns", cov)
        fact("leash", "Longest leash", leash, f"{leash:,} tool calls in a row", "Most main-agent tool calls in one session between two of your messages. Subagent calls are not counted. Sessions run without a person (scripts, harnesses) can make this very large", cov)
        fact("tool_calls", "Tool calls", sum(S.tools.values()), f"{sum(S.tools.values()):,} tool calls", "Every tool call in the agent logs (Claude Code transcripts, Codex session files and Codex's history database), subagents included", cov)
        if S.c["right"]:
            fact("right", "Times an agent said you were right", S.c["right"], f"{S.c['right']:,} times (" + ", ".join(f"{AGENTS[k]} {v:,}" for k, v in S.right.most_common()) + ")",
                 "Matches of \"you're right\" and \"you're absolutely right\" in agent replies to you, in every agent whose replies are on disk. Replies inside subagent threads are not counted", cov)
        if S.c["strong"]:
            fact("strong", "Strong words", S.c["strong"], f"{S.c['strong']:,}", "Count of a short list of swear words in your prompts", cov_p)
        if S.short:
            w, n = S.short.most_common(1)[0]
            fact("short", "Most sent short prompt", [w, n], f"\"{w}\", {n:,} times", "Most common prompt of three words or fewer, only from a fixed list of generic phrases", cov_p)
        if S.tools:
            w, n = S.tools.most_common(1)[0]
            fact("top_tool", "Most used tool", [w, n], f"{w}, {n:,} calls", "Tool calls by tool name; MCP tools are grouped so server names stay private", cov)
        fact("subagents", "Subagents launched", S.c["subagents"], f"{S.c['subagents']:,}", "Claude Code Task and Agent tool calls, plus Codex subagent threads started this year", cov)
        fact("night", "Prompts between 10 PM and 5 AM", round(night / np_, 3), f"{night / np_:.0%}", "Share of prompts sent in that window, local time", cov_p)
        fact("prompt_words", "Typical prompt length", med, f"{med:.0f} words (median)", "Median word count of your prompts", cov_p)
        fact("projects", "Projects", len(S.projects), f"{len(S.projects)} folders", "Distinct working folders. Names are never written out", cov)
        fact("style", "Management style", style, STYLES[style][0], "Highest of six scores. Scores: " + ", ".join(f"{k} {v:.2f}" for k, v in sorted(scores.items(), key=lambda x: -x[1]))
             + ". Thresholds are first guesses; tune them in the script", cov)
    else:
        S.notes.append("No transcripts with prompts were found, so there are no habit stats.")

    # how AI-pilled: one score from volume, habit, delegation and range
    pscore = None
    if complete:
        n_days = len(complete)
        n_agents = len(covered)
        n_models = len(cw_models)
        active_share = len(in_win) / n_days
        pace = sum(cw_tot.values()) / n_days
        monthly_subagents = S.c["subagents"] * 30 / max(n_days, 30)
        pscore, plevel, pparts = pilled_score(pace, active_share, monthly_subagents, leash, n_agents, n_models)
        fact("pilled", "How AI-pilled", pscore, f"{pscore} out of 100: {PILLED[plevel]}",
             f"Four parts of 25 points. Volume and habit use {common_window}. "
             f"Volume {pparts['volume']} ({human(pace * 365)} tokens per year at the observed pace), "
             f"habit {pparts['habit']} ({len(in_win)} active days of {n_days}, {active_share:.0%}), "
             f"delegation {pparts['delegation']} (about {monthly_subagents:,.0f} subagents per 30 days and a leash of {leash:,}, "
             f"estimated using recorded agent activity), range {pparts['range']} ({n_agents} agents and {n_models} model families)",
             common_window, True)
        facts["pilled"]["level"] = plevel

    # draft pages (wrapped.json format). Copy is a first draft.
    pages = []
    if np_:
        pages.append({"type": "interlude", "line": "Enough about the models", "sub": "Let's talk about *you*.", "bg": "glow"})
        ntools = sum(S.tools.values())
        if ntools:
            pages.append({"type": "counter", "number": ntools, "line": "tool calls your agents made.", "kicker": "Shell, edits, searches. All of it.", "bg": "bands", "_fact": "tool_calls"})
        pages.append({"type": "reveal", "question": "How long is your agent's leash?", "questionSub": "Let's find out.", "answerLead": "Your agents once made",
                      "answer": f"{leash:,}", "answerNote": "tool calls in a row before you said a word.", "bg": "low", "_fact": "leash"})
        if ix:
            pages.append({"type": "statement", "theme": "mint", "line": f"{lead}you hit stop *{ix:,}* times",
                          "sub": f"That's once every {np_t / ix:.0f} prompts. " + ("Trust issues?" if np_t / ix < 15 else "You mostly let them cook."), "bg": "corner", "_fact": "interrupts"})
        if S.c["subagents"]:
            pages.append({"type": "reveal", "question": "How many helpers did you hire?", "questionSub": "Your agents had agents.", "answerLead": "Your agents called in",
                          "answer": f"{S.c['subagents']:,}", "answerNote": "subagents to share the load.", "bg": "low", "_fact": "subagents"})
        if S.c["right"]:
            who = AGENTS[next(iter(S.right))].replace("Claude Code", "Claude") if len(S.right) == 1 else None
            pages.append({"type": "bigNumber", "numberStyle": "block", "setup": f"{who} has a catchphrase" if who else "Your agents have a catchphrase", "setupSub": "\"You're absolutely right.\" We counted" + (tail or "."),
                          "number": S.c["right"], "unit": f"times {who or 'your agents'} told you that you were right",
                          "steps": ["Fair point", "Good catch", "Right again", "Absolutely right"], "bg": "swoosh", "highlight": 1.2, "_fact": "right"})

        if S.short:
            w, n = S.short.most_common(1)[0]
            pages.append({"type": "reveal", "question": "What did you type most?", "questionSub": "Brace yourself.", "answerLead": "Your most sent prompt",
                          "answer": w, "answerStyle": "quote", "answerNote": f"Sent {n:,} times" + (tail_p[:-1] if tail_p else "") + ". Say less.", "bg": "glow", "_fact": "short"})
        title, crew = STYLES[style]
        lines = {"supervisor": [f"You stepped in every {np_t / max(ix, 1):.0f} prompts", "Nothing ships without your say", "Eyes on every diff"],
                 "delegator": [f"{leash:,} tool calls on one instruction", f"{S.c['subagents']:,} subagents sent out", "You hand it off and walk away"],
                 "nightshift": [f"{night / np_:.0%} of your prompts came after 10 PM", "The agents kept your hours", "Sleep is for the cache"],
                 "diplomat": [f"{S.c['please']:,} pleases, {S.c['thanks']:,} thank yous", "Manners cost nothing", "The agents like working for you"],
                 "minimalist": [f"{shortshare:.0%} of your prompts were three words or fewer", "Why say more?", "Continue. Yes. Ship it."],
                 "novelist": [f"Your typical prompt ran {med:.0f} words", "Context first, questions later", "You never left them guessing"]}[style]
        pages.append({"type": "marquee", "phraseStyle": "clean", "phrases": lines, "line": "Your management style is...", "bg": "calm"})
        pages.append({"type": "crewReveal", "crew": crew, "label": "Your management style", "title": title, "why": lines[0] + ". " + lines[2] + ".", "bg": "glow", "_fact": "style"})

    if pscore is not None:
        detail = f"A pace of {human(pace * 365)} tokens a year, active {active_share:.0%} of covered days"
        if monthly_subagents:
            detail += f", about {monthly_subagents:,.0f} subagents a month"
        pages.append({"type": "pilled", "score": pscore, "level": plevel, "detail": detail + ".",
                      "bg": "rich", "_fact": "pilled"})
    top = by_fam.most_common(1)[0][0] if by_fam else ""
    code = encode({"v": 1, "n": clean(a.name or "A friend"), "y": a.year, "t": total, "o": tot["_out"], "d": len(all_days), "s": streak(all_days),
                   "p": np_, "ix": ix, "ll": leash, "pl": polite, "ar": S.c["right"], "sa": S.c["subagents"], "ng": round(night / np_, 3) if np_ else 0,
                   "ap": pscore, "m": top, "ag": sorted(AGENTS[k] for k in tot if not k.startswith("_")), "st": style, "w": since.isoformat() if since else None})
    (out / "code.txt").write_text(code + "\n")
    # request log for ai_usage.py --logs: counts, salted word hashes and per-minute activity. No prompt text.
    acts = [{"timestamp": k, "kind": "activity", "requests": v[0], "input_tokens": v[1]} for k, v in sorted(S.act.items())]
    (out / "requests.jsonl").write_text("".join(json.dumps(r) + "\n" for r in S.logrecs + acts))
    starts = sorted(r["timestamp"][:10] for rows in by_agent.values() for r in rows[:1])
    (out / "facts.json").write_text(json.dumps(dict(year=a.year, name=a.name, found=S.found, covered_from=starts[0] if starts else None, no_single_day=bool(S.dbrows),
                                                   complete_from=cmin.isoformat() if cmin else None, full_year=full_year, mixed=mixed, exact_since=window.isoformat() if window and S.daily else None, facts=facts, notes=S.notes, code=code), indent=1, default=str))
    (out / "pages-draft.json").write_text(json.dumps(dict(year=a.year, pages=pages), indent=1, ensure_ascii=False), encoding="utf-8")
    md = [f"# Local agent fact sheet, {a.year}", "", "Found: " + "; ".join(f"{AGENTS[k]} ({v})" for k, v in S.found.items()) + ".", "",
          "| Fact | Value | How it was counted | Days covered |", "|---|---|---|---|"]
    md += [f"| {f['label']} | {f['display']}{' (approximate)' if f['approximate'] else ''} | {f['how']} | {f['covers']} |" for f in facts.values()]
    md += ["", "## Notes", ""] + [f"- {n}" for n in S.notes] + ["", "## Share code", "", "`" + code + "`", "",
           "It holds only what `decode` prints: a first name, about 20 numbers, your top model and the agents you used."]
    (out / "fact-sheet.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"wrapped_local {VERSION}. Wrote {out}/fact-sheet.md, facts.json, pages-draft.json, code.txt")
    print("tokens by agent:", facts["by_agent"]["display"], "| total", facts["total_tokens"]["display"])
    print("days covered:", "; ".join(cover.values()))
    for n in S.notes:
        print("note:", n)
    print("\nNext, for the token pages:\n  python3 <skill>/scripts/ai_usage.py --year", a.year, "--out out/ai", (f"--tz {a.tz} " if a.tz else "") + " ".join(cmd), f"--logs {out}/requests.jsonl")
    print("\nYour share code:\n ", code)


def mine(a):
    f = Path(a.out) / "code.txt"
    if not f.exists():
        sys.exit(f"Run collect first ({f} not found).")
    return decode(f.read_text())


def versus(a):
    me, them = mine(a), decode(a.code)
    you, name = "You", clean(them["n"])
    ipp = lambda d: d["ix"] / d["p"] if d.get("p") else None
    rounds = []  # (label, my display, their display, did I win, line if I win, line if they win, scoreboard unit)
    def rnd(label, mv, tv, fmt, win_line, lose_line, unit, lower=False):
        if mv is None or tv is None:
            return
        won = (mv < tv) if lower else (mv > tv)
        rounds.append((label, fmt(mv), fmt(tv), won, win_line, lose_line, unit))
    short = lambda v: human(v).replace(" trillion", "T").replace(" billion", "B").replace(" million", "M")
    ratio = max(me["t"], them["t"]) / max(1, min(me["t"], them["t"]))
    rnd("Tokens", me["t"], them["t"], short, f"You out-tokened *{name}* {ratio:.1f} to 1", f"*{name}* out-tokened you {ratio:.1f} to 1", "tokens")
    rnd("Longest leash", me["ll"], them["ll"], lambda v: f"{v:,}", f"Your agents run *longer* than {name}'s", f"{name}'s agents run *longer* than yours", "tool calls")
    rnd("Streak", me["s"], them["s"], lambda v: f"{v} days", f"Your streak beat {name}'s by {abs(me['s'] - them['s'])} days", f"{name}'s streak beat yours by {abs(me['s'] - them['s'])} days", "in a row")
    rnd("Stops per 100", ipp(me), ipp(them), lambda v: f"{v * 100:.0f}", f"{name} hits stop *more* than you do", f"You hit stop *more* than {name} does", "stops per 100", lower=True)
    if me.get("ap") is not None and them.get("ap") is not None:
        rnd("AI-pilled", me["ap"], them["ap"], lambda v: f"{v}", f"You're more *AI-pilled* than {name}", f"{name} is more *AI-pilled* than you", "of 100")
    rnd("Manners", me["pl"], them["pl"], lambda v: f"{v:,}", f"You said please more than {name}", f"{name} said please more than you", "pleases")
    wins = sum(r[3] for r in rounds)
    title = lambda d: STYLES[d["st"]][0] if d.get("st") in STYLES else "Unknown"
    pages = [{"type": "intro", "headline": f"You vs {name}", "sub": f"{len(rounds)} rounds. One year. No mercy.", "bg": "bands"}]
    for i, r in enumerate(rounds):
        pages.append({"type": "statement", **({"theme": "mint"} if i % 2 else {}), "line": r[4] if r[3] else r[5],
                      "sub": f"{r[0]}: you {r[1]}, {name} {r[2]}.", "bg": ("swoosh", "corner")[i % 2]})
    pages.append({"type": "statement", "line": f"{title(me)} meets {title(them)}", "sub": "Somebody should put you two on a project.", "bg": "bands"})
    pages.append({"type": "summary", "crew": STYLES.get(me.get("st"), ("", "lead"))[1], "lists": [{"title": you, "items": [f"{r[1]} {r[6]}" for r in rounds][:5]},
                  {"title": name, "items": [f"{r[2]} {r[6]}" for r in rounds][:5]}],
                  "stats": [{"label": "Rounds won", "value": f"{wins} of {len(rounds)}"}, {"label": "Winner", "value": you if wins * 2 > len(rounds) else name}], "bg": "low"})
    pages.append({"type": "finale", "line": "Your move", "sub": "Post your code. Tag who's next.", "numbers": [f"{wins} rounds won", human(me["t"]) + " tokens", f"{me['s']} day streak"], "bg": "bands"})
    f = Path(a.out) / f"versus-{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-') or 'friend'}.json"
    f.write_text(json.dumps(dict(year=me["y"], company="ES Consulting", crew=STYLES.get(me.get("st"), ("", "lead"))[1], pages=pages), indent=1, ensure_ascii=False))
    print(f"Wrote {f} ({wins} of {len(rounds)} rounds to you). Row order on the scoreboard: " + ", ".join(r[0] for r in rounds))


def team(a):
    ds = [decode(c) for c in a.codes]
    if (Path(a.out) / "code.txt").exists() and not a.no_me:
        ds.append(mine(a))
    ds = list({d["n"]: d for d in ds}.values())
    T = lambda k: sum(d.get(k) or 0 for d in ds)
    styles = Counter(STYLES[d["st"]][0] for d in ds if d.get("st") in STYLES)
    longest = max(ds, key=lambda d: d.get("ll") or 0)
    pages = [{"type": "intro", "headline": "Buckle up", "sub": f"Here's the team's {ds[0]['y']} in AI. All {len(ds)} of you.", "bg": "bands"},
             {"type": "bigNumber", "setup": "Together, you kept the models busy", "setupSub": "We added it up.", "number": T("t"), "unit": "tokens processed",
              "steps": ["Nice", "Bravo", "That's a team effort", "That's a lot of thinking"], "bg": "swoosh"},
             {"type": "counter", "number": T("p"), "line": "prompts typed by the team.", "kicker": "And counting.", "bg": "bands"},
             {"type": "list", "title": "Your heaviest hitters", "items": [{"name": d["n"]} for d in sorted(ds, key=lambda d: -d["t"])[:5]], "bg": "top"},
             {"type": "statement", "theme": "mint", "line": f"*{longest['n']}* has the longest leash", "sub": f"{longest.get('ll', 0):,} tool calls on one instruction.", "bg": "corner"},
             {"type": "statement", "line": f"You hit stop {T('ix'):,} times between you", "sub": f"And said please {T('pl'):,} times. Balance.", "bg": "swoosh"}]
    if styles:
        pages.append({"type": "mix", "title": "How this team manages agents", "note": "Share of the team",
                      "items": [{"name": k, "value": round(v / sum(styles.values()) * 100)} for k, v in styles.most_common(6)], "bg": "top"})
    pages.append({"type": "finale", "line": "Now do yours", "sub": "esconsulting.io", "numbers": [human(T("t")) + " tokens", f"{len(ds)} people", f"{T('p'):,} prompts"], "bg": "bands"})
    f = Path(a.out) / "team-pages-draft.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(dict(year=ds[0]["y"], company="ES Consulting", crew="lead", pages=pages), indent=1, ensure_ascii=False))
    print(f"Wrote {f} from {len(ds)} codes: {', '.join(d['n'] for d in ds)}")


def audit(a):
    """Counts only, no text: where prompts were found, what was skipped and which polite words matched."""
    tz = get_tz(a.tz)
    S = Store(a.year, tz)
    S.ledger_activity = {}
    scan_claude(S)
    scan_codex(S)
    scan_codex_db(S)
    scan_codex_history(S)
    scan_history(S)
    scan_cursor_transcripts(S)
    print("wrapped_local", VERSION, "audit. Counts only; safe to share.\n")
    for k, v in sorted(S.audit.items()):
        print(f"{v:>9,}  {k}")
    per = Counter(p[0] for p in S.prompts)
    print("\nprompts counted:", ", ".join(f"{AGENTS[k]} {v:,}" for k, v in per.items()) or "none")
    print("polite words:", ", ".join(f"{w} {n:,}" for w, n in S.words.most_common()) or "none", "| total", S.c["polite"])


def shape(o, depth=0):
    if isinstance(o, dict):
        return {k: shape(v, depth + 1) for k, v in list(o.items())[:40]} if depth < 4 else "{...}"
    if isinstance(o, list):
        return [shape(o[0], depth + 1)] if o else []
    return type(o).__name__


def doctor(a):
    """Paths, file counts and field names only. Safe to paste into an issue: no values are printed."""
    looks = {"Claude Code": ("CLAUDE_CONFIG_DIR", (".claude", ".config/claude"), "projects/**/*.jsonl"),
             "Codex": ("CODEX_HOME", (".codex",), "sessions/**/rollout-*.jsonl*"),
             "Grok Build": ("GROK_HOME", (".grok",), "sessions/*/*/*.json*")}
    print("wrapped_local", VERSION)
    for name, (env, defaults, pat) in looks.items():
        roots = dirs(env, *defaults)
        files = sorted(f for r in roots for f in r.glob(pat))
        print(f"\n== {name}: {len(files)} files" + (f", oldest file last written {datetime.fromtimestamp(min(f.stat().st_mtime for f in files)):%Y-%m-%d}" if files else " (not found)"))
        seen, kinds = {}, Counter()
        for f in files[-6:]:
            for line in open_text(f):
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict):
                    p = e.get("payload") if isinstance(e.get("payload"), dict) else {}
                    k = f"{f.name.split('-')[0] if name == 'Grok Build' else ''}{e.get('type', e.get('method', '?'))}/{p.get('type', '')}"
                    kinds[k] += 1
                    seen.setdefault(k, shape(e))
        for k, v in list(seen.items())[:40]:
            print(f"  {k} x{kinds[k]}", json.dumps(v)[:500])
    sc = next((r / "stats-cache.json" for r in dirs("CLAUDE_CONFIG_DIR", ".claude", ".config/claude") if (r / "stats-cache.json").exists()), None)
    print("\n== stats-cache.json:", "found" if sc else "not found")
    # Cursor login: key names and the form of each value only. No part of any value is printed
    print("\n== Cursor:", "installed" if cursor_db() else "not found", "(token usage comes from the usage export; no login is read)")
    print("\n== Other places checked (names, counts and dates only)")
    for label, path in (("Claude Code prompt history", ".claude/history.jsonl"), ("Codex prompt history", ".codex/history.jsonl")):
        f = HOME / path
        if not f.exists():
            print(f"  {label}: not found")
            continue
        times, keys, n = [], Counter(), 0
        for line in open(f, errors="replace"):
            try:
                e = json.loads(line)
            except ValueError:
                continue
            n += 1
            keys.update(e.keys() if isinstance(e, dict) else [])
            t = ts(e.get("timestamp") or e.get("ts")) if isinstance(e, dict) else None
            if t:
                times.append(t)
        print(f"  {label}: {n:,} entries" + (f", {min(times):%Y-%m-%d} to {max(times):%Y-%m-%d}" if times else "") + f", fields {sorted(keys)}")
    import sqlite3
    for db in sorted((HOME / ".codex").glob("*.sqlite")) if (HOME / ".codex").exists() else []:
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            for (tb,) in con.execute("select name from sqlite_master where type='table'").fetchall():
                cols = [r[1] for r in con.execute(f'pragma table_info("{tb}")').fetchall()]
                cnt = con.execute(f'select count(*) from "{tb}"').fetchone()[0]
                extra = ""
                if tb == "threads":
                    for c in cols:
                        if any(w in c.lower() for w in ("token", "created_at", "updated_at")):
                            lo, hi, sm = con.execute(f'select min("{c}"), max("{c}"), sum("{c}") from "{tb}"').fetchone()
                            extra += f" | {c}: min {lo}, max {hi}" + (f", sum {sm}" if "token" in c.lower() else "")
                print(f"  Codex {db.name} table {tb}: {cnt:,} rows, columns {cols}{extra}"[:900])
            con.close()
        except Exception as e:
            print(f"  Codex {db.name}: could not open ({type(e).__name__})")
    try:      # what the Codex database says, by model and by kind of thread (names, counts and token sums only)
        st = sorted((HOME / ".codex").glob("state_*.sqlite"))
        if st:
            con = sqlite3.connect(f"file:{st[-1]}?mode=ro", uri=True)
            cols = {r[1] for r in con.execute("pragma table_info(threads)")}
            for c in ("model", "source", "thread_source", "agent_role", "originator", "archived", "history_mode", "model_provider"):
                if c in cols:
                    rows = con.execute(f'select "{c}", count(*), sum(tokens_used) from threads group by 1 order by 3 desc limit 12').fetchall()
                    print(f"  Codex threads by {c}: " + "; ".join(f"{str(v)[:40]}: {n:,} threads, {human(t or 0)} tokens" for v, n, t in rows))
            rows = con.execute("select strftime('%Y-%m', created_at, 'unixepoch'), count(*), sum(tokens_used) from threads group by 1 order by 1").fetchall()
            print("  Codex threads by month: " + "; ".join(f"{m}: {n:,} threads, {human(t or 0)}" for m, n, t in rows))
            if "rollout_path" in cols:
                paths = [r[0] for r in con.execute("select rollout_path from threads where rollout_path is not null and rollout_path != ''").fetchall()]
                print(f"  Codex threads with a rollout path: {len(paths):,}, of which the file still exists: {sum(1 for x in paths if Path(x).exists()):,}")
            con.close()
        th = sorted((HOME / ".codex").glob("thread_history_*.sqlite"))
        if th:
            con = sqlite3.connect(f"file:{th[-1]}?mode=ro", uri=True)
            for it, n in con.execute("select item_type, count(*) from thread_items group by 1 order by 2 desc limit 20").fetchall():
                row = con.execute("select item_json from thread_items where item_type = ? limit 1", (it,)).fetchone()
                try:
                    sh = json.dumps(shape(json.loads(row[0])))[:420]
                except Exception:
                    sh = "(not JSON)"
                print(f"  Codex history item {it} x{n:,}: {sh}")
            con.close()
    except Exception as e:
        print("  Codex database detail failed:", type(e).__name__, str(e)[:120])
    cur = HOME / ".cursor/projects"
    if cur.is_dir():
        fs = [x for _, x in zip(range(20000), cur.rglob("*")) if x.is_file()]
        print("  Cursor transcript file types:", dict(Counter(x.suffix or "(none)" for x in fs).most_common(8)), "| folders:", dict(Counter(x.parent.name for x in fs).most_common(6)))
        for f in sorted((x for x in fs if x.suffix == ".jsonl"), key=lambda x: x.stat().st_mtime)[-2:]:
            kinds = {}
            for line in list(open(f, errors="replace"))[:200]:
                try:
                    e = json.loads(line)
                    kinds.setdefault(str(e.get("type") or e.get("role") or "?"), shape(e))
                except ValueError:
                    continue
            for k, v in list(kinds.items())[:6]:
                print(f"  Cursor transcript record {k}: {json.dumps(v)[:420]}")
    for label, path in (("Codex archived sessions", ".codex/archived_sessions"), ("OpenCode", ".local/share/opencode"), ("Gemini CLI", ".gemini/tmp"),
                        ("Amp", ".local/share/amp/threads"), ("Copilot CLI", ".copilot"), ("Cursor agent transcripts", ".cursor/projects"),
                        ("Cursor CLI", ".cursor/cli-config.json"), ("Claude desktop sessions", "Library/Application Support/Claude/claude-code-sessions"),
                        ("Antigravity", ".antigravity"), ("Factory Droid", ".factory"), ("Pi", ".pi"), ("this script's record", ".es-wrapped")):
        d = HOME / path
        if d.is_dir():
            fs = [x for _, x in zip(range(20000), d.rglob("*")) if x.is_file()]
            print(f"  {label}: {len(fs):,} files" + (f", written {datetime.fromtimestamp(min(x.stat().st_mtime for x in fs)):%Y-%m-%d} to {datetime.fromtimestamp(max(x.stat().st_mtime for x in fs)):%Y-%m-%d}" if fs else ""))
        else:
            print(f"  {label}: {'found' if d.exists() else 'not found'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("collect")
    c.add_argument("--name", help="first name to put in the share code")
    c.add_argument("--year", type=int, default=datetime.now().year)
    c.add_argument("--tz", help="IANA time zone (default: this computer's)")
    c.add_argument("--cursor-csv")
    c.add_argument("--cursor", action="store_true", help="open cursor.com's usage export in your browser and use the CSV it downloads")
    c.add_argument("--grok-experimental", action="store_true")
    c.add_argument("--keep-logs", action="store_true", help="tell Claude Code to keep transcripts for 400 days")
    c.add_argument("--no-remember", action="store_true", help="don't save token rows to ~/.es-wrapped for future runs")
    v = sub.add_parser("versus"); v.add_argument("code")
    t = sub.add_parser("team"); t.add_argument("codes", nargs="+"); t.add_argument("--no-me", action="store_true")
    d = sub.add_parser("decode"); d.add_argument("code")
    sub.add_parser("doctor")
    au = sub.add_parser("audit"); au.add_argument("--year", type=int, default=datetime.now().year); au.add_argument("--tz")
    for p in (c, v, t):
        p.add_argument("--out", default="out/local")
    a = ap.parse_args()
    if a.cmd == "decode":
        print(json.dumps(decode(a.code), indent=1))
    elif a.cmd in ("collect", "versus", "team", "doctor", "audit"):
        {"collect": collect, "versus": versus, "team": team, "doctor": doctor, "audit": audit}[a.cmd](a)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
