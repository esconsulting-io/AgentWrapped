#!/usr/bin/env python3
"""Combine AI usage from several providers into ES Wrapped facts and draft pages.

Usage:
  python3 ai_usage.py --year 2026 --tz America/New_York --out out/ai \
      --usage claude:exports/anthropic_usage.json \
      --usage openai:exports/openai_usage.csv \
      --usage grok:exports/xai_usage.csv \
      [--logs exports/requests.jsonl]        # request-level logs: longest prompt, exact peak minute
      [--assistant exports/assistant.csv]    # internal assistant questions: most-asked question
      [--keep-versions]                      # keep model versions apart (default groups them)

Each --usage is provider:path. A path can be a CSV, a JSON or JSONL file, or a folder of them.
Providers: claude, openai, grok, gemini, bedrock, azure, openrouter, other.

Writes:
  out/facts.json        every number, how it was counted and where it came from
  out/fact-sheet.md     the same, readable, to show the person before anything is built
  out/pages-draft.json  draft ES Wrapped pages (numbers filled in, copy to be polished)
  out/table.csv         the combined usage table (one row per provider, day, hour, model)

For one person's Wrapped, pass --mine with their API key names, email or project so shared
org exports are filtered to their own usage. Dates run from January 1 to today (or --end).
Nothing here needs an API key. Exports downloaded from each provider's console are enough.
Numbers are never invented: anything a source cannot answer is listed under "missing".
"""
import argparse, csv, json, math, re, sys
from collections import defaultdict, Counter
from datetime import date, datetime, timezone, timedelta
from pathlib import Path

from report_timezone import report_timezone

PROVIDERS = {"claude": "Claude", "openai": "OpenAI", "cursor": "Cursor", "grok": "Grok", "gemini": "Gemini", "bedrock": "AWS Bedrock",
             "azure": "Azure OpenAI", "openrouter": "OpenRouter", "other": "Other"}

# column name aliases (lowercased, non-alphanumerics turned into _)
A = {
    "date": ["date", "day", "timestamp", "time", "start_time", "starting_at", "created_at", "usage_date", "period",
             "start", "datetime", "bucket_start", "hour"],
    "model": ["model", "model_name", "model_id", "modelid", "sku", "model_version", "engine"],
    "input": ["input_tokens", "uncached_input_tokens", "prompt_tokens", "n_context_tokens_total", "tokens_in",
              "input", "prompt", "inputtokencount", "input_token_count", "context_tokens"],
    "cache_read": ["cache_read_input_tokens", "input_cached_tokens", "cached_tokens", "cached_input_tokens",
                   "cache_read", "cached_prompt_tokens", "prompt_cached_tokens"],
    "cache_write": ["cache_creation_input_tokens", "cache_write_input_tokens", "cache_creation"],
    "output": ["output_tokens", "completion_tokens", "n_generated_tokens_total", "tokens_out", "output",
               "completion", "outputtokencount", "output_token_count", "generated_tokens"],
    "reasoning": ["reasoning_tokens", "reasoning_output_tokens", "output_reasoning_tokens", "thinking_tokens"],
    "total": ["total_tokens", "tokens", "token_count"],
    "requests": ["num_model_requests", "requests", "request_count", "n_requests", "calls", "invocations",
                 "api_calls", "num_requests"],
    "cost": ["cost", "cost_usd", "amount", "amount_usd", "usd", "spend", "total_cost", "price"],
    # long ("tidy") exports: one row per usage type, e.g. xAI billing items
    "usage_type": ["usage_type", "billing_item", "type", "token_type", "line_item", "item", "dimension"],
    "quantity": ["quantity", "value", "count", "units", "usage", "amount_tokens"],
}
LOG_TEXT = ["question", "prompt", "message", "text", "query", "input_text", "user_message", "content"]


def norm(s):
    return re.sub(r"[^a-z0-9]+", "_", str(s).strip().lower()).strip("_")


def num(v):
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "").replace("$", "")
    if s in ("", "-", "null", "None", "nan"):
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def parse_time(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)) or re.fullmatch(r"\d{9,13}", str(v)):
        x = float(v)
        if x > 1e12:
            x /= 1000
        return datetime.fromtimestamp(x, tz=timezone.utc)
    s = str(v).strip().replace("Z", "+00:00")
    for fmt in (None, "%Y-%m-%d", "%m/%d/%Y", "%m/%d/%Y %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y", "%b %d, %Y", "%Y-%m"):
        try:
            d = datetime.fromisoformat(s) if fmt is None else datetime.strptime(s, fmt)
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def pick(cols, key):
    for a in A[key]:
        if a in cols:
            return a
    return None


# ---------- model names ----------
def model_family(raw, keep_versions=False):
    m = str(raw or "unknown").strip()
    low = m.lower()
    low = re.sub(r"^(us|eu|apac|global)\.", "", low)              # bedrock region prefixes
    low = re.sub(r"^(anthropic|openai|xai|google|meta|mistral|models)[./]", "", low)
    low = re.sub(r"[-_@:](\d{8}|\d{4}-\d{2}-\d{2})(-?v\d+(:\d+)?)?$", "", low)  # date suffixes
    low = re.sub(r"-v\d+(:\d+)?$", "", low).replace("-latest", "").replace("-preview", "")
    if keep_versions:
        return low
    rules = [
        (r"claude.*opus", "Claude Opus"), (r"claude.*sonnet", "Claude Sonnet"), (r"claude.*haiku", "Claude Haiku"),
        (r"claude.*(fable|mythos)", "Claude Fable"), (r"^o\d", None), (r"gpt-?(\d+(\.\d+)?)", None),
        (r"grok.*(mini|fast)", "Grok Fast"), (r"grok", "Grok"), (r"gemini.*flash", "Gemini Flash"),
        (r"gemini.*pro", "Gemini Pro"), (r"gemini", "Gemini"), (r"llama", "Llama"), (r"mistral|mixtral", "Mistral"),
        (r"embed", "Embeddings"), (r"whisper|transcri", "Speech to text"), (r"dall-?e|image", "Image models"),
    ]
    for pat, name in rules:
        mm = re.search(pat, low)
        if not mm:
            continue
        if name:
            return name
        if pat.startswith("^o"):
            return "OpenAI " + re.match(r"^(o\d+)", low).group(1) + (" mini" if "mini" in low else "")
        v = mm.group(1)
        return "GPT-" + v + (" mini" if "mini" in low else "") + (" nano" if "nano" in low else "")
    return m


# ---------- readers ----------
def rows_from_json(obj, provider, src):
    """Anthropic usage_report, OpenAI organization usage pages, or a plain list of records."""
    out = []
    pages = obj if isinstance(obj, list) and obj and isinstance(obj[0], dict) and "data" in obj[0] else [obj]
    for page in pages:
        data = page.get("data") if isinstance(page, dict) else None
        if isinstance(data, list) and data and isinstance(data[0], dict) and "results" in data[0]:
            for b in data:
                t = parse_time(b.get("starting_at") or b.get("start_time"))
                t2 = parse_time(b.get("ending_at") or b.get("end_time"))
                for r in b.get("results", []):
                    cc = r.get("cache_creation") or {}
                    cw = sum(num(v) for v in cc.values()) if isinstance(cc, dict) else num(cc)
                    meta = " ".join(str(v) for k, v in r.items() if re.search(r"key|user|email|project|workspace|member", k) and v).lower()
                    out.append(dict(meta=meta,
                        provider=provider, time=t, span=(t2 - t).total_seconds() if t and t2 else 86400,
                        model=r.get("model") or "unknown",
                        input=num(r.get("uncached_input_tokens", r.get("input_tokens"))) - (num(r.get("input_cached_tokens")) if "input_tokens" in r else 0),
                        cache_read=num(r.get("cache_read_input_tokens", r.get("input_cached_tokens"))),
                        cache_write=cw, output=num(r.get("output_tokens")),
                        reasoning=num(r.get("output_reasoning_tokens", r.get("reasoning_tokens"))),
                        requests=num(r.get("num_model_requests")) if "num_model_requests" in r else None,
                        cost=None, src=src))
        else:
            recs = data if isinstance(data, list) else (obj if isinstance(obj, list) else [])
            out += rows_from_records([{norm(k): v for k, v in r.items()} for r in recs if isinstance(r, dict)], provider, src)
    return out


def rows_from_records(recs, provider, src):
    if not recs:
        return []
    cols = set().union(*[r.keys() for r in recs])
    c = {k: pick(cols, k) for k in A}
    out = []
    long = c["usage_type"] and c["quantity"] and not (c["input"] or c["output"])
    for r in recs:
        t = parse_time(r.get(c["date"])) if c["date"] else None
        meta = " ".join(str(v) for k, v in r.items() if re.search(r"key|user|email|project|workspace|member|owner", k) and v).lower()
        row = dict(meta=meta, provider=provider, time=t, span=86400, model=r.get(c["model"]) if c["model"] else "unknown",
                   input=0.0, cache_read=0.0, cache_write=0.0, output=0.0, reasoning=0.0,
                   requests=num(r.get(c["requests"])) if c["requests"] else None,
                   cost=num(r.get(c["cost"])) if c["cost"] else None, src=src)
        if long:
            ut, q = str(r.get(c["usage_type"], "")).lower(), num(r.get(c["quantity"]))
            if "cache" in ut or "cached" in ut:
                row["cache_read"] = q
            elif "reason" in ut:
                row["output"] = q; row["reasoning"] = q
            elif any(w in ut for w in ("output", "completion", "generated")):
                row["output"] = q
            elif any(w in ut for w in ("input", "prompt", "context")):
                row["input"] = q
            elif "request" in ut:
                row["requests"] = q
            else:
                continue
            if row["model"] == "unknown":  # billing item text often carries the model name
                mm = re.match(r"([a-z0-9.\-]+)", ut)
                row["model"] = mm.group(1) if mm else "unknown"
        else:
            for k in ("input", "cache_read", "cache_write", "output", "reasoning"):
                if c[k]:
                    row[k] = num(r.get(c[k]))
            if c["total"] and not (c["input"] or c["output"]):
                row["input"] = num(r.get(c["total"]))  # only a total is known; counted as tokens, split unknown
                row["split_unknown"] = True
        out.append(row)
    return out


def read_path(path, provider):
    p = Path(path).expanduser()
    files = sorted(x for x in p.rglob("*") if x.suffix.lower() in (".csv", ".json", ".jsonl")) if p.is_dir() else [p]
    rows = []
    for f in files:
        if f.suffix.lower() == ".csv":
            with open(f, newline="", encoding="utf-8-sig") as fh:
                rows += rows_from_records([{norm(k): v for k, v in r.items()} for r in csv.DictReader(fh)], provider, f.name)
        elif f.suffix.lower() == ".jsonl":
            recs = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
            rows += rows_from_records([{norm(k): v for k, v in r.items()} for r in recs], provider, f.name)
        else:
            rows += rows_from_json(json.loads(f.read_text()), provider, f.name)
    return rows, [f.name for f in files]


def read_records(path):
    p = Path(path).expanduser()
    if p.suffix.lower() == ".csv":
        with open(p, newline="", encoding="utf-8-sig") as fh:
            return [{norm(k): v for k, v in r.items()} for r in csv.DictReader(fh)]
    if p.suffix.lower() == ".jsonl":
        return [{norm(k): v for k, v in json.loads(l).items()} for l in p.read_text().splitlines() if l.strip()]
    d = json.loads(p.read_text())
    d = d.get("data", d) if isinstance(d, dict) else d
    return [{norm(k): v for k, v in r.items()} for r in d]


# ---------- helpers ----------
def personality_scores(big_share, read_write, output_share, small_share, n_providers, n_models):
    """Each personality scored 0 to 1 against a realistic range, so typical use lands in the middle and only standout
    use scores high. Agent tools read far more than they write (30:1 to 100:1 is normal) and most of that is cache, so
    the Reader starts at 10:1 and cache is not counted: caching comes from the tools, not from how the person works."""
    rng = lambda v, lo, hi: max(0.0, min(1.0, (v - lo) / (hi - lo)))
    return {"think": rng(big_share, .05, .60), "know": rng(read_write, 10, 200), "act": rng(output_share, .03, .25),
            "measure": rng(small_share, .05, .50), "lead": (rng(n_providers, 1, 4) + rng(n_models, 2, 12)) / 2}


def human(n):
    n = float(n)
    for div, word in ((1e12, "trillion"), (1e9, "billion"), (1e6, "million")):
        if n >= div:
            v = n / div
            return (f"{v:.1f}".rstrip("0").rstrip(".") if v < 100 else f"{v:,.0f}") + " " + word
    return f"{n:,.0f}"


def big(n):
    """A number short enough for a big-number page: 1,250,000,000 -> ('1.25', ' billion') style handled by caller."""
    return f"{round(n):,}"


def fmt_date(d):
    return d.strftime("%B ") + str(d.day)


def fmt_time(d):
    h = d.hour % 12 or 12
    return f"{h}:{d.minute:02d} {'AM' if d.hour < 12 else 'PM'}"


STOP = set("a an the is are was be to of for me my our we you your can could would please i it this that in on with do does how what where whats wheres hows".split())
def content(q):
    q = re.sub(r"\b(\w+)s\b", r"\1", q)  # crude plural and contraction folding: wheres -> where, decks -> deck
    return {w for w in q.split() if w not in STOP}
def similar(a, b):
    sa, sb = content(a), content(b)
    return len(sa & sb) / max(1, len(sa | sb))


# ---------- main ----------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--usage", action="append", default=[], help="provider:path (repeat for each provider)")
    ap.add_argument("--logs", help="request-level logs (CSV, JSON, JSONL)")
    ap.add_argument("--launches", default=str(Path(__file__).resolve().parent.parent / "assets" / "model-launches.json"), help="model launch dates for the early adopter page")
    ap.add_argument("--assistant", help="internal assistant questions (CSV, JSON, JSONL)")
    ap.add_argument("--year", type=int, default=datetime.now().year)
    ap.add_argument("--tz", default="America/New_York")
    ap.add_argument("--out", default="out/ai")
    ap.add_argument("--keep-versions", action="store_true")
    ap.add_argument("--mine", action="append", default=[], help="text that identifies the person's own usage: an API key name or id, user email, project or workspace (repeatable)")
    ap.add_argument("--end", help="last day to include, YYYY-MM-DD (default: today)")
    a = ap.parse_args()
    try:
        tz = report_timezone(a.tz)
    except ValueError as exc:
        ap.error(str(exc))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)

    rows, sources, notes = [], {}, []
    for spec in a.usage:
        if ":" not in spec:
            sys.exit(f"--usage needs provider:path, got {spec}")
        prov, path = spec.split(":", 1)
        prov = prov.lower()
        if prov not in PROVIDERS:
            sys.exit(f"unknown provider {prov}; use one of {', '.join(PROVIDERS)}")
        r, files = read_path(path, prov)
        if not r:
            notes.append(f"{PROVIDERS[prov]}: no usable rows found in {path}. Check the export has date, model and token columns.")
        sources[PROVIDERS[prov]] = files
        rows += r

    # keep the year, localize, group models
    keep = []
    for r in rows:
        if r["time"] is None:
            notes.append(f"{r['src']}: a row without a date was skipped")
            continue
        t = r["time"]
        r["hourly"] = r["span"] <= 3600 or t.hour != 0 or t.minute != 0
        # daily buckets keep their calendar date; timed rows move to the local time zone
        lt = t.astimezone(tz) if r["hourly"] else datetime(t.year, t.month, t.day, tzinfo=tz)
        if lt.year != a.year:
            continue
        r["local"] = lt
        r["family"] = model_family(r["model"], a.keep_versions)
        r["tokens"] = r["input"] + r["cache_read"] + r["cache_write"] + r["output"]
        keep.append(r)
    end = datetime.strptime(a.end, "%Y-%m-%d").date() if a.end else datetime.now(tz).date()
    rows = [r for r in keep if r["local"].date() <= end]
    if a.mine:
        mine = [m.lower() for m in a.mine]
        no_meta = {r["src"] for r in rows if not r.get("meta")}
        for src in sorted(no_meta):
            notes.append(f"{src} has no API key, user, project or workspace column, so all of it is counted as this person's usage. Check that is right.")
        rows = [r for r in rows if not r.get("meta") or any(m in r["meta"] for m in mine)]
    if not rows:
        sys.exit("No usage rows inside the year. Check --year and the export dates.")

    with open(out / "table.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["provider", "local_time", "model", "family", "input", "cache_read", "cache_write", "output", "reasoning", "requests", "cost", "source"])
        for r in rows:
            w.writerow([PROVIDERS[r["provider"]], r["local"].isoformat(), r["model"], r["family"], int(r["input"]), int(r["cache_read"]),
                        int(r["cache_write"]), int(r["output"]), int(r["reasoning"]), "" if r["requests"] is None else int(r["requests"]),
                        "" if r["cost"] is None else round(r["cost"], 4), r["src"]])

    facts, missing = {}, []
    def fact(fid, label, value, display, how, page, public=True, approx=False):
        facts[fid] = dict(label=label, value=value, display=display, how=how, page=page, public=public, approximate=approx)

    provs = sorted({PROVIDERS[r["provider"]] for r in rows})
    total = sum(r["tokens"] for r in rows)
    by_prov = Counter(); by_fam = Counter(); by_day = Counter(); by_month = Counter(); by_hour = Counter()
    req_known = all(r["requests"] is not None for r in rows)
    reqs = sum(r["requests"] or 0 for r in rows)
    fam_req = Counter()
    hourly = any(r["hourly"] for r in rows)
    for r in rows:
        by_prov[PROVIDERS[r["provider"]]] += r["tokens"]; by_fam[r["family"]] += r["tokens"]
        by_day[r["local"].date()] += r["tokens"]; by_month[(r["local"].year, r["local"].month)] += r["tokens"]
        by_hour[r["local"].replace(minute=0, second=0, microsecond=0)] += r["tokens"]
        fam_req[r["family"]] += r["requests"] or 0

    fact("total_tokens", "Tokens processed", total, human(total) + " tokens",
         "Sum of input, cached input, cache writes and output tokens across every provider export, for the year in " + a.tz, "bigNumber")
    fact("by_provider", "Tokens by provider", dict(by_prov), ", ".join(f"{k} {v/total:.0%}" for k, v in by_prov.most_common()),
         "Same sum, split by provider", "summary")
    if req_known and reqs:
        fact("requests", "API calls", reqs, f"{reqs:,.0f} calls", "Sum of request counts in the exports", "counter")
    else:
        part = [PROVIDERS[p] for p in {r["provider"] for r in rows if r["requests"] is not None}]
        missing.append("API call counts: " + ("only " + ", ".join(part) + " report request counts, so the counter page is left out (a partial count would mislead)." if part else "no export has request counts, so the counter page is left out."))

    top = by_fam.most_common()
    fact("top_models", "Most used models (by tokens)", [[m, v] for m, v in top[:5]],
         ", ".join(f"{m} ({v/total:.0%})" for m, v in top[:5]), "Tokens per model family, all providers combined", "countdown")
    fact("model_mix", "Model mix", [[m, round(v / total * 100, 1)] for m, v in top[:5]],
         ", ".join(f"{m} {v/total:.0%}" for m, v in top[:5]),
         "Share of all tokens per model family" + ("; request counts also available" if req_known else "; exports do not all have request counts, so shares are of tokens, not calls"), "mix")
    fact("models_used", "Different models used", len(by_fam), f"{len(by_fam)} models from {len(provs)} providers",
         "Distinct model families with any usage", "crate")

    day, dv = by_day.most_common(1)[0]
    peak_time = None
    if hourly:
        hrs = [(h, v) for h, v in by_hour.items() if h.date() == day and any(r["hourly"] and r["local"].date() == day for r in rows)]
        if hrs:
            peak_time = max(hrs, key=lambda x: x[1])[0]
    fact("busiest_day", "Busiest day", day.isoformat(), fmt_date(day) + (f" around {fmt_time(peak_time)}" if peak_time else ""),
         "Day with the most tokens" + ("; peak hour from hourly data" if peak_time else "; exports are daily, so no time of day"), "moment")
    first = min(rows, key=lambda r: r["local"])
    fact("first_call", "First usage of the year", first["local"].isoformat(), fmt_date(first["local"]) + (f" at {fmt_time(first['local'])}" if first["hourly"] else ""),
         "Earliest usage row in any export", "moment")
    mon, mv = by_month.most_common(1)[0]
    fact("biggest_month", "Biggest month", f"{mon[0]}-{mon[1]:02d}", datetime(mon[0], mon[1], 1).strftime("%B"), "Month with the most tokens", "reveal")
    facts["biggest_month"]["values"] = [by_month.get((a.year, m), 0) for m in range(1, 13) if (a.year, m) <= (end.year, end.month)]
    facts["biggest_month"]["tokens"] = mv
    months = sorted(by_month)
    if len(months) >= 2 and by_month[months[0]] > 0:
        g = by_month[months[-1]] / by_month[months[0]]
        fact("growth", "Growth from first to last month", round(g, 1), f"{g:.1f}x", f"Tokens in {datetime(*months[-1], 1):%B} divided by tokens in {datetime(*months[0], 1):%B}", "statement")

    inp = sum(r["input"] + r["cache_read"] + r["cache_write"] for r in rows); outp = sum(r["output"] for r in rows)
    split_ok = not any(r.get("split_unknown") for r in rows)
    if split_ok and outp:
        ratio = inp / outp
        fact("read_write_ratio", "Tokens read per token written", round(ratio, 1), f"{ratio:.0f} to 1", "Input tokens (including cached) divided by output tokens", "reveal")
    else:
        missing.append("Read to write ratio: one export only gives total tokens, not input and output.")
    rs = sum(r["reasoning"] for r in rows)
    if rs and outp:
        fact("reasoning_share", "Output spent reasoning", round(rs / outp, 3), f"{rs/outp:.0%}", "Reasoning tokens divided by output tokens (only providers that report them)", "statement")
    if hourly:
        night = sum(v for h, v in by_hour.items() if h.hour >= 22 or h.hour < 6)
        fact("night_share", "Tokens used between 10 PM and 6 AM", round(night / total, 3), f"{night/total:.0%}", "Hourly tokens in that window, local time", "statement")
    wk = sum(v for d, v in by_day.items() if d.weekday() >= 5)
    fact("weekend_share", "Tokens used on weekends", round(wk / total, 3), f"{wk/total:.0%}", "Saturday and Sunday tokens", "statement")
    # early adopter: first day each model shows up in the exports vs its public launch date
    try:
        launches = [x for x in json.loads(Path(a.launches).read_text()).get("launches", []) if x.get("name") and x.get("date")]
    except Exception:
        launches = []
    if launches:
        first_use = {}
        for r in rows:
            if r["tokens"] > 0:
                f = model_family(r["model"], a.keep_versions); d = r["local"].date()
                if f not in first_use or d < first_use[f]: first_use[f] = d
        best = None
        for x in launches:
            ld = date.fromisoformat(x["date"]); fu = first_use.get(x["name"])
            if fu and ld.year == a.year and 0 <= (fu - ld).days <= 30 and (best is None or (fu - ld).days < best[2]):
                best = (x["name"], ld, (fu - ld).days, fu)
        if best:
            fact("early_adopter", "Earliest pickup of a new model", best[0], f"{best[0]}, {best[2]} days after launch",
                 f"First day {best[0]} appears in the exports compared with its launch date in model-launches.json", "adopter")
            facts["early_adopter"].update(launch=best[1].isoformat(), first=best[3].isoformat(), gap=best[2],
                launches=[{"name": x["name"], "date": x["date"]} for x in launches if x["date"].startswith(str(a.year))])
        else:
            missing.append("Early adopter: no model was picked up within 30 days of its launch, so the page is left out.")
    else:
        missing.append("Early adopter: assets/model-launches.json has no launch dates yet. Add them from the providers' announcements.")
    fact("weekend_tokens", "Tokens used on Saturdays and Sundays", wk, human(wk), "Saturday and Sunday tokens, all year", "weekend")
    wd_tok = [sum(v for d, v in by_day.items() if d.weekday() == i) for i in range(7)]
    if any(wd_tok):
        bi = max(range(7), key=lambda i: wd_tok[i]); avg = sum(wd_tok) / 7
        names = ["Mondays", "Tuesdays", "Wednesdays", "Thursdays", "Fridays", "Saturdays", "Sundays"]
        fact("best_weekday", "Best day of the week (tokens)", names[bi], f"{names[bi]}, {round((wd_tok[bi] / avg - 1) * 100)}% above your average day",
             "Tokens summed by weekday across the year", "weekday")
        facts["best_weekday"]["values"] = wd_tok
    sats = sorted(d for d in by_day if d.weekday() == 5) + sorted(d - timedelta(days=1) for d in by_day if d.weekday() == 6)
    if sats and wk:
        hw = max(set(sats), key=lambda d: by_day.get(d, 0) + by_day.get(d + timedelta(days=1), 0))
        su = hw + timedelta(days=1); hv = by_day.get(hw, 0) + by_day.get(su, 0)
        rng = f"{hw.strftime('%b')} {hw.day} to {su.day}" if hw.month == su.month else f"{hw.strftime('%b')} {hw.day} to {su.strftime('%b')} {su.day}"
        fact("hardest_weekend", "Busiest weekend (tokens)", hw.isoformat(), f"{rng}, {human(hv)} tokens", "Saturday plus Sunday with the most tokens", "weekend")
        facts["hardest_weekend"]["range"] = rng; facts["hardest_weekend"]["tokens"] = hv
    words = total * 0.75
    fact("novels", "Total tokens as novels", round(words / 90000), f"about {human(words/90000)} novels",
         "Tokens x 0.75 words per token, divided by 90,000 words per novel. A rough comparison, label it as one", "statement", approx=True)

    # cost win: biggest month-on-month drop in cost per million tokens (internal lead only)
    costs = [r for r in rows if r["cost"] is not None]
    if costs:
        cm, tm = Counter(), Counter()
        for r in costs:
            k = (r["local"].year, r["local"].month); cm[k] += r["cost"]; tm[k] += r["tokens"]
        ks = [k for k in sorted(cm) if tm[k] > 0]
        best = None
        for k1, k2 in zip(ks, ks[1:]):
            c1, c2 = cm[k1] / tm[k1] * 1e6, cm[k2] / tm[k2] * 1e6
            if c1 > 0 and (c1 - c2) / c1 >= .15 and (not best or (c1 - c2) / c1 > best[0]):
                best = ((c1 - c2) / c1, k1, k2)
        if best:
            fact("cost_win_lead", "Biggest drop in cost per million tokens", round(best[0], 3),
                 f"{best[0]:.0%} cheaper per token from {datetime(*best[1], 1):%B} to {datetime(*best[2], 1):%B}",
                 "Monthly cost divided by monthly tokens. A lead only: ask the team what changed, and use their story", "statement", public=False)
        else:
            missing.append("Cost win: no month-on-month drop of 15% or more in cost per token. Ask the team for their best saving instead.")
    else:
        missing.append("Cost win: no cost columns in the exports. Ask the team for their best saving and the before and after numbers.")

    # request logs: longest prompt, exact peak minute
    if a.logs:
        recs = read_records(a.logs); cols = set().union(*[r.keys() for r in recs]) if recs else set()
        ci, cd, cm_ = pick(cols, "input"), pick(cols, "date"), pick(cols, "model")
        if ci:
            longest = max(recs, key=lambda r: num(r.get(ci)))
            n = num(longest.get(ci)); lt = parse_time(longest.get(cd)) if cd else None
            fact("longest_prompt", "Longest single prompt", n, f"{n:,.0f} tokens (about {human(n*0.75/300)} pages)",
                 "Largest input token count in the request logs; pages at 300 words", "reveal", approx=False)
            if lt:
                facts["longest_prompt"]["when"] = lt.astimezone(tz).isoformat()
            if cm_:
                facts["longest_prompt"]["model"] = model_family(longest.get(cm_), a.keep_versions)
            if cd:
                mins = Counter()
                for r in recs:
                    t = parse_time(r.get(cd))
                    if t and t.astimezone(tz).year == a.year:
                        mins[t.astimezone(tz).replace(second=0, microsecond=0)] += 1
                if mins:
                    pm, pv = mins.most_common(1)[0]
                    fact("peak_minute", "Busiest minute (requests)", pm.isoformat(), f"{fmt_date(pm)} at {fmt_time(pm)}, {pv} requests", "Minute with the most requests in the logs", "moment")
        else:
            missing.append("Longest prompt: the request logs have no input token column.")
        # please and thank you: counted on this machine from the prompt text; no text is kept or written out
        tcol = next((c for c in LOG_TEXT if c in cols and any(isinstance(r.get(c), str) and not r.get(c).strip().replace(".", "").isdigit() for r in recs[:50])), None)
        if tcol:
            pl = sum(1 for r in recs if isinstance(r.get(tcol), str) and re.search(r"\bplease\b|\bpls\b", r[tcol], re.I))
            ty = sum(1 for r in recs if isinstance(r.get(tcol), str) and re.search(r"\bthank(s| you)\b|\bty\b|\bthx\b", r[tcol], re.I))
            if pl + ty >= 10:
                fact("manners", "Please and thank you", pl + ty, f"{pl:,} pleases and {ty:,} thank yous", "Prompts containing please or thank you, counted locally; no prompt text is stored", "manners")
                facts["manners"]["please"] = pl; facts["manners"]["thanks"] = ty
            else:
                missing.append("Please and thank you: fewer than 10 in the logs, so the page is left out.")
        else:
            missing.append("Please and thank you: the request logs have no prompt text column.")
        # most frustrating moment: the longest run of near-repeat prompts sent within minutes of each other.
        # Only the count and the date are kept; the person writes a short, safe version of the attempts themselves.
        if tcol and cd:
            seq = sorted(((parse_time(r.get(cd)), r.get(tcol)) for r in recs if isinstance(r.get(tcol), str) and parse_time(r.get(cd))), key=lambda x: x[0])
            best_run, run = (0, None), 1
            for (t1, a1), (t2, a2) in zip(seq, seq[1:]):
                if (t2 - t1).total_seconds() <= 600 and similar(a1, a2) >= 0.5:
                    run += 1
                    if run > best_run[0]: best_run = (run, t2)
                else:
                    run = 1
            if best_run[0] >= 3:
                when = best_run[1].astimezone(tz)
                fact("retry_run", "Most retries in a row", best_run[0], f"{best_run[0]} tries on {fmt_date(when)}",
                     "Longest run of similar prompts sent within 10 minutes of each other; prompt text is not stored", "retry")
                facts["retry_run"]["when"] = f"{when:%b} {when.day}"
        # AI hours: requests less than 15 minutes apart are one session; each session counts at least 5 minutes
        if cd:
            ts = sorted(t.astimezone(tz) for t in (parse_time(r.get(cd)) for r in recs) if t and t.astimezone(tz).year == a.year)
            if len(ts) > 1:
                secs, s0, last = 0.0, ts[0], ts[0]
                for t in ts[1:] + [None]:
                    if t is None or (t - last).total_seconds() > 15 * 60:
                        secs += max((last - s0).total_seconds(), 5 * 60)
                        if t is not None: s0 = t
                    if t is not None: last = t
                hrs = secs / 3600
                weeks = max(1.0, (end - date(a.year, 1, 1)).days / 7)
                per_week = hrs / weeks
                fact("ai_hours", "Hours with AI", round(hrs), f"about {round(per_week)} hours a week ({round(hrs):,} hours this year, about {max(1, round(hrs / 40))} work weeks)",
                     "Requests less than 15 minutes apart grouped into sessions (5 minute minimum each), summed, divided by weeks so far", "hours", approx=True)
                facts["ai_hours"]["per_week"] = round(per_week, 1); facts["ai_hours"]["work_weeks"] = max(1, round(hrs / 40))
            # busiest day by prompts: requests per calendar day, for the year heatmap
            if ts:
                per_day = Counter(t.date() for t in ts)
                n_days = (end - date(a.year, 1, 1)).days + 1
                daily = [per_day.get(date(a.year, 1, 1) + timedelta(days=i), 0) for i in range(n_days)]
                bi = max(range(n_days), key=lambda i: daily[i]); bd_ = date(a.year, 1, 1) + timedelta(days=bi)
                fact("busiest_prompts", "Busiest day (prompts)", bd_.isoformat(), f"{fmt_date(bd_)}, {daily[bi]:,} prompts",
                     "Day with the most requests in the logs", "heatmap")
                facts["busiest_prompts"]["count"] = daily[bi]; facts["busiest_prompts"]["index"] = bi
                facts["busiest_prompts"]["daily"] = daily
        else:
            missing.append("AI hours: the request logs have no timestamp column.")
    else:
        missing.append("AI hours: needs request-level logs with timestamps.")
        missing.append("Longest prompt: needs request-level logs (an observability tool, AgentFlow run logs or cloud logs). Usage exports only have totals.")

    # assistant questions: most-asked question (Claude and the person pick the final wording)
    if a.assistant:
        recs = read_records(a.assistant); cols = set().union(*[r.keys() for r in recs]) if recs else set()
        ct = next((c for c in LOG_TEXT if c in cols), None)
        if ct:
            qs = Counter(re.sub(r"[^a-z0-9 ]+", "", str(r.get(ct, "")).lower()).strip() for r in recs)
            qs.pop("", None)
            clusters = []
            for q, n in qs.most_common(3000):
                for cl in clusters:
                    if similar(q, cl["rep"]) >= .5:
                        cl["count"] += n; cl["examples"].append(q); break
                else:
                    clusters.append(dict(rep=q, count=n, examples=[q]))
            clusters.sort(key=lambda c: -c["count"])
            fact("top_questions", "Most asked assistant questions", [[c["rep"], c["count"]] for c in clusters[:15]],
                 "; ".join(f'"{c["rep"]}" ({c["count"]})' for c in clusters[:3]),
                 "Questions normalized and grouped when half of their meaningful words match. Review: questions can contain confidential details", "reveal", public=False)
        else:
            missing.append("Most-asked question: the assistant file has no question or prompt column.")
    else:
        missing.append("Most-asked question: needs the internal assistant's question log (CSV or JSON export).")

    # Personality uses uncached input and output. Reported usage above still includes the cache.
    personality_by_family = Counter()
    for row in rows:
        personality_by_family[row["family"]] += row["input"] + row["output"]
    personality_tokens = sum(personality_by_family.values())
    personality_ratio = sum(row["input"] for row in rows) / outp if split_ok and outp else 0
    output_share = outp / personality_tokens if personality_tokens else 0

    def personality_model_share(pattern):
        tokens = sum(v for model, v in personality_by_family.items() if re.search(pattern, model, re.I))
        return tokens / personality_tokens if personality_tokens else 0

    big_share = personality_model_share(r"opus|OpenAI o\d|pro|fable")
    small_share = personality_model_share(r"haiku|mini|nano|flash|fast")
    scores = personality_scores(big_share, personality_ratio, output_share, small_share, len(provs), len(by_fam))
    pick_c = max(scores, key=scores.get)
    titles = {"think": "The Thinker", "know": "The Reader", "act": "The Builder", "measure": "The Efficient One", "lead": "The Explorer"}
    why = {
        "think": f"Big reasoning models handled {big_share:.0%} of the tokens used for this score" + (f" and {facts['reasoning_share']['display']} of output was reasoning." if "reasoning_share" in facts else "."),
        "know": f"For every token the models wrote, they read {personality_ratio:.0f} uncached input tokens.",
        "act": f"{output_share:.0%} of the tokens used for this score were output. You put the models to work building.",
        "measure": f"Fast, small models handled {small_share:.0%} of the tokens used for this score.",
        "lead": f"You worked across {len(provs)} providers and {len(by_fam)} model families.",
    }
    fact("personality", "Model personality", pick_c, f"{titles[pick_c]}: {why[pick_c]}",
         "Highest score, each scored against a realistic range so typical use lands in the middle: big-model share 5% to 60% (think), read to write ratio 10:1 to 200:1 (know), output share 3% to 25% (act, The Builder), small-model share 5% to 50% (measure, The Efficient One), 1 to 4 providers averaged with 2 to 12 models (lead). Token shares exclude reported cache reads and writes. The read-to-write score uses uncached input and requires a known input/output split. Scores: " + ", ".join(f"{k} {v:.2f}" for k, v in sorted(scores.items(), key=lambda x: -x[1])),
         "crewReveal")

    # ---------- draft pages ----------
    T = facts
    tm = T["top_models"]["value"]
    pages = [
        {"type": "intro", "headline": "Buckle up", "sub": f"Here's your {a.year} in AI.", "bg": "bands"},
    ]
    if "requests" in T:
        pages.append({"type": "counter", "number": int(T["requests"]["value"]), "line": "times you called a model this year.", "kicker": "And counting.", "bg": "bands", "_fact": "requests"})
    f0 = first["local"]
    pages.append({"type": "moment", "setup": "Let's start at the very beginning", "date": fmt_date(f0), **({"time": fmt_time(f0)} if first["hourly"] else {}),
                  "reveal": f"Your first model call of {a.year}", "detail": first["family"], "playing": f"{first['family']} · {PROVIDERS[first['provider']]}", "bg": "corner", "_fact": "first_call"})
    tot_disp = round(total)
    pages.append({"type": "bigNumber", "setup": "You kept the models busy", "setupSub": "We kept a tally.", "number": tot_disp, "unit": "tokens processed",
                  "steps": ["Nice", "Bravo", "Very chatty", "That's a lot of thinking"], "bg": "swoosh", "_fact": "total_tokens"})
    pages.append({"type": "statement", "theme": "mint", "line": f"That's {T['novels']['display']}", "sub": "Give or take a plot twist.", "bg": "corner", "_fact": "novels"})
    if "ai_hours" in T:
        pages.append({"type": "hours", "style": "flip", "hoursPerWeek": T["ai_hours"]["per_week"], "workWeeks": T["ai_hours"]["work_weeks"],
                      "kicker": "Every week you spent about", "unit": "hours a week with AI", "bg": "rich", "_fact": "ai_hours"})
    if "biggest_month" in T and len(T["biggest_month"]["values"]) >= 2:
        pages.append({"type": "months", "values": T["biggest_month"]["values"], "kicker": "Your biggest month", "bg": "rich", "_fact": "biggest_month"})
    if "busiest_prompts" in T:
        bp = T["busiest_prompts"]
        pages.append({"type": "heatmap", "year": a.year, "daily": bp["daily"], "peakIndex": bp["index"],
                      "kicker": "Your busiest day", "unit": "prompts in one day", "bg": "rich", "_fact": "busiest_prompts"})
    if "best_weekday" in T:
        pages.append({"type": "weekday", "values": T["best_weekday"]["values"], "kicker": "Your favorite day to build", "bg": "rich", "_fact": "best_weekday"})
    if "hardest_weekend" in T:
        pages.append({"type": "weekend", "style": "kinetic", "endStyle": "stack", "start": T["hardest_weekend"]["value"], "range": T["hardest_weekend"]["range"],
                      "weekendTokens": T["weekend_tokens"]["value"], "line": "You were having more fun *coding*.", "bg": "rich", "_fact": "hardest_weekend"})
    if "manners" in T:
        pages.append({"type": "manners", "please": T["manners"]["please"], "thanks": T["manners"]["thanks"], "bg": "rich", "_fact": "manners"})
    if "read_write_ratio" in T:
        pages.append({"type": "reveal", "question": "Do you talk more, or listen more?", "questionSub": "Let's find out.", "answerLead": "For every token the models wrote, you handed them",
                      "answer": str(round(T["read_write_ratio"]["value"])), "answerNote": "tokens to read. Context is everything.", "bg": "low", "_fact": "read_write_ratio"})
    pages.append({"type": "interlude", "line": "You and your models had chemistry", "sub": "But one stood out.", "bg": "glow"})
    cd = [x[0] for x in tm[:3]]
    while len(cd) < 3:
        cd.append("")
    fam_prov = {}
    for r in rows:
        fam_prov.setdefault(r["family"], Counter())[PROVIDERS[r["provider"]]] += r["tokens"]
    byp = lambda m: fam_prov[m].most_common(1)[0][0] if m in fam_prov else ""
    pages.append({"type": "countdown", "intro": "Let's look at your model mix", "introSub": f"You used {T['models_used']['display']}. But one rose above them all. Cue the countdown.", "oneLabel": "Your most used model",
                  "items": [{"name": cd[2], "by": byp(cd[2]), "note": f"{tm[2][1]/total:.0%} of all tokens." if len(tm) > 2 else ""},
                            {"name": cd[1], "by": byp(cd[1]), "note": f"{tm[1][1]/total:.0%} of all tokens." if len(tm) > 1 else ""},
                            {"name": cd[0], "by": byp(cd[0]), "note": f"{tm[0][1]/total:.0%} of all tokens."}], "bg": "calm", "_fact": "top_models"})
    if "early_adopter" in T:
        ea = T["early_adopter"]
        pages.append({"type": "adopter", "year": a.year, "launches": ea["launches"], "pick": {"name": ea["value"], "launch": ea["launch"], "first": ea["first"]},
                      "bg": "rich", "_fact": "early_adopter"})
    # loyal or switcher: how much of the work went to the top model
    tot_m = sum(v for _, v in tm) if tm else 0
    if tm and tot_m and len(tm) >= 2:
        share = tm[0][1] / sum(by_fam.values()); n_m = len(by_fam)
        score = max(0.0, min(1.0, (1 - share) / 0.8))
        if score < 0.42:
            det = f"You stuck with {tm[0][0]} {share:.0%} of the time."
        elif score > 0.62:
            det = f"You spread your work across {n_m} models."
        else:
            det = f"{tm[0][0]} led, but you kept {n_m - 1} other models busy."
        pages.append({"type": "gauge", "score": round(score, 2), "detail": det, "bg": "rich", "_fact": "top_models"})
    if "retry_run" in T:
        rr = T["retry_run"]
        pages.append({"type": "retry", "when": rr["when"], "attempts": [f"STORY NEEDED: attempt {i + 1}" for i in range(min(5, rr["value"]))],
                      "bg": "rich", "_fact": "retry_run",
                      "_todo": "Ask the person what they were trying to do and write each attempt as a short, safe line (no client names, no code, nothing private). They approve the wording."})
    bd = by_day.most_common(1)[0][0]
    if not peak_time and "peak_minute" in T and T["peak_minute"]["value"][:10] == bd.isoformat():
        peak_time = datetime.fromisoformat(T["peak_minute"]["value"])
    # biggest day (most tokens) is kept on the fact sheet but no longer gets a page
    if "longest_prompt" in T:
        lp = T["longest_prompt"]
        pages.append({"type": "reveal", "question": "How long was your longest prompt?", "questionSub": "Get comfortable.", "answerLead": "One prompt was",
                      "answer": f"{lp['value']:,.0f}", "answerNote": f"tokens long. That's about {human(lp['value']*0.75/300)} pages.", "bg": "low", "_fact": "longest_prompt"})
    for k, line, sub in (("night_share", "{d} of your tokens were used after 10 PM", "The models never sleep. Apparently, neither do you."),
                         ("reasoning_share", "{d} of model output was thinking", "Show your work, they said.")):
        if k in T:
            pages.append({"type": "statement", "line": line.format(d=T[k]["display"]), "sub": sub, "bg": "corner", "_fact": k})
    if "cost_win_lead" in T:
        pages.append({"type": "statement", "line": "STORY NEEDED: your best cost win", "sub": T["cost_win_lead"]["display"], "bg": "swoosh", "_fact": "cost_win_lead", "_todo": "Ask the person what changed. Use percentages only, never dollars (this is for LinkedIn)."})
    else:
        pages.append({"type": "statement", "line": "STORY NEEDED: your best cost win", "sub": "Ask the person for one change that cut cost or time, as a percentage.", "bg": "swoosh", "_todo": "No cost data in the exports."})
    if "top_questions" in T:
        pages.append({"type": "reveal", "question": "What did you ask your assistant most?", "questionSub": "Brace yourself.", "answerLead": "Your most asked question",
                      "answer": T["top_questions"]["value"][0][0], "answerStyle": "quote", "answerNote": f"Asked {T['top_questions']['value'][0][1]:,} times.", "bg": "glow", "_fact": "top_questions", "_todo": "Pick the final question with the person. It must not name a client or contain anything confidential."})
    # three clear lines that build up to the personality, using the person's own numbers
    rw = round(facts.get("read_write_ratio", {}).get("value", 0))
    PHRASES = {"think": ["You reached for the biggest models", f"{big_share:.0%} of your tokens went to reasoning models", "Hard problems were your thing"],
               "know": ["You gave the models a lot to read", f"{rw} tokens in for every 1 out" if rw else "Long prompts, big documents", "You never asked without context"],
               "act": ["You asked the models to make things", f"{outp/total:.0%} of your tokens were output", "Code, drafts, specs. On repeat."],
               "measure": ["You picked the fast models", f"{small_share:.0%} of your tokens ran on small models", "Why pay more for the same answer?"],
               "lead": [f"You worked across {len(provs)} providers", f"{len(by_fam)} different models in one year", "If it was new, you tried it"]}
    pages.append({"type": "marquee", "phraseStyle": "clean", "phrases": PHRASES[pick_c], "line": "Your model personality is...", "bg": "calm"})
    pages.append({"type": "crewReveal", "crew": pick_c, "label": "Your model personality", "title": titles[pick_c], "why": why[pick_c], "bg": "glow", "_fact": "personality"})
    pages.append({"type": "summary", "crew": pick_c, "lists": [{"title": "Top models", "items": [m for m, _ in tm[:5]]}, {"title": "Providers", "items": [p for p, _ in by_prov.most_common(5)]}],
                  "stats": [{"label": "Tokens processed", "value": human(total)}, {"label": "Models used", "value": str(len(by_fam))}, {"label": "Model personality", "value": titles[pick_c]}], "bg": "low"})
    pages.append({"type": "finale", "line": f"See you in {a.year + 1}", "sub": "esconsulting.io",
                  "numbers": [f"{human(total)} tokens", f"{len(by_fam)} models", f"{len(provs)} providers", titles[pick_c]] + ([f"{T['requests']['value']:,.0f} calls"] if "requests" in T else []), "bg": "bands"})

    (out / "facts.json").write_text(json.dumps(dict(year=a.year, timezone=a.tz, providers=provs, sources=sources, facts=facts, missing=missing, notes=notes), indent=1, default=str))
    (out / "pages-draft.json").write_text(json.dumps(dict(year=a.year, company="ES Consulting", crew=pick_c, pages=pages), indent=1, ensure_ascii=False), encoding="utf-8")
    lines = [f"# AI usage fact sheet, {a.year}", "", f"Providers: {', '.join(provs)}. Time zone: {a.tz}.", "",
             "| Fact | Value | How it was counted | Page | Public |", "|---|---|---|---|---|"]
    for k, f in facts.items():
        lines.append(f"| {f['label']} | {f['display']}{' (approximate)' if f['approximate'] else ''} | {f['how']} | {f['page']} | {'yes' if f['public'] else 'internal only'} |")
    lines += ["", "## Missing or needs a person", ""] + [f"- {m}" for m in missing] + ([""] + ["## Notes", ""] + [f"- {n}" for n in notes] if notes else [])
    lines += ["", "## Sources", ""] + [f"- {p}: {', '.join(fs)}" for p, fs in sources.items()]
    (out / "fact-sheet.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(rows)} usage rows from {len(provs)} providers. Wrote {out}/fact-sheet.md, facts.json, pages-draft.json, table.csv")
    for m in missing:
        print("missing:", m)


if __name__ == "__main__":
    main()
