#!/usr/bin/env python3
"""Make fake provider exports for testing ai_usage.py. Every value is random. Never publish them.

Usage: python3 make_sample_exports.py out_dir [--year 2026]

Writes:
  claude_usage.json   shaped like Anthropic's usage report (daily buckets, grouped by model)
  openai_usage.json   shaped like OpenAI's organization usage pages (daily buckets, with request counts)
  grok_usage.csv      a long export, one row per day, model and usage type, with cost
  requests.jsonl      request-level logs (timestamps and token counts)
  assistant.csv       internal assistant questions
"""
import csv, json, math, random, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
year = int(sys.argv[sys.argv.index("--year") + 1]) if "--year" in sys.argv else 2026
R = random.Random(2026)
days = [datetime(year, 1, 5, tzinfo=timezone.utc) + timedelta(days=i) for i in range(330)]
def curve(i):  # usage grows through the year with weekday dips and one busy spike
    d = days[i]; base = 0.25 + 0.75 * i / len(days)
    return base * (0.45 if d.weekday() >= 5 else 1) * (2.6 if d.month == 10 and d.day == 14 else 1) * R.uniform(.8, 1.2)

claude = {"data": [], "has_more": False, "next_page": None}
for i, d in enumerate(days):
    res = []
    for model, scale, ratio in (("claude-sonnet-4-5-20250929", 60e6, 14), ("claude-opus-4-5-20251101", 14e6, 9), ("claude-haiku-4-5-20251001", 26e6, 6)):
        tot = scale * curve(i); inp = tot * ratio / (ratio + 1); out_t = tot - inp
        res.append({"model": model, "uncached_input_tokens": int(inp * .55), "cache_read_input_tokens": int(inp * .4),
                    "cache_creation": {"ephemeral_5m_input_tokens": int(inp * .05), "ephemeral_1h_input_tokens": 0},
                    "output_tokens": int(out_t), "server_tool_use": {"web_search_requests": 0}})
    claude["data"].append({"starting_at": d.strftime("%Y-%m-%dT00:00:00Z"), "ending_at": (d + timedelta(days=1)).strftime("%Y-%m-%dT00:00:00Z"), "results": res})
(out / "claude_usage.json").write_text(json.dumps(claude))

openai = {"object": "page", "data": [], "has_more": False}
for i, d in enumerate(days):
    res = []
    for model, scale in (("gpt-5-2025-08-07", 22e6), ("gpt-5-mini-2025-08-07", 18e6), ("o3-2025-04-16", 5e6), ("text-embedding-3-large", 9e6)):
        tot = scale * curve(i); inp = tot * (0.98 if "embedding" in model else .88)
        res.append({"object": "organization.usage.completions.result", "model": model, "input_tokens": int(inp), "input_cached_tokens": int(inp * .2),
                    "output_tokens": int(tot - inp), "num_model_requests": int(tot / 9000)})
    openai["data"].append({"object": "bucket", "start_time": int(d.timestamp()), "end_time": int((d + timedelta(days=1)).timestamp()), "results": res})
(out / "openai_usage.json").write_text(json.dumps(openai))

with open(out / "grok_usage.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["Date", "Model", "Usage type", "Quantity", "Cost (USD)"])
    for i, d in enumerate(days):
        if d.month < 4:
            continue
        for model, scale in (("grok-4", 8e6), ("grok-4-fast", 6e6)):
            tot = scale * curve(i); price = 3 if model == "grok-4" else .2
            price *= .55 if d.month >= 8 else 1  # a cost drop to find
            for ut, share in (("Input tokens", .7), ("Cached input tokens", .15), ("Output tokens", .1), ("Reasoning tokens", .05)):
                q = int(tot * share); w.writerow([d.strftime("%Y-%m-%d"), model, ut, q, round(q / 1e6 * price, 2)])

with open(out / "requests.jsonl", "w") as fh:
    for _ in range(6000):
        i = R.randrange(len(days)); t = days[i] + timedelta(hours=R.choice([9, 10, 11, 13, 14, 15, 16, 22]), minutes=R.randrange(60))
        model = R.choice(["claude-sonnet-4-5", "claude-opus-4-5", "gpt-5", "grok-4"])
        n = int(R.lognormvariate(8.5, 1.1))
        fh.write(json.dumps({"timestamp": t.isoformat(), "model": model, "input_tokens": n, "output_tokens": int(n / 10)}) + "\n")
    fh.write(json.dumps({"timestamp": f"{year}-10-14T18:03:12Z", "model": "claude-opus-4-5", "input_tokens": 412880, "output_tokens": 3100}) + "\n")
    for s in range(40):  # a burst for the peak minute
        fh.write(json.dumps({"timestamp": f"{year}-10-14T18:03:{s:02d}Z", "model": "claude-haiku-4-5", "input_tokens": 1200, "output_tokens": 90}) + "\n")

qs = ["Where is the latest deck template?", "where's the latest deck template", "Can you summarize this meeting?", "Summarize this meeting for me",
      "What's the client's tech stack?", "How do I set up the eval harness?", "Write a first draft of the status update", "Where are the brand colors?"]
with open(out / "assistant.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["timestamp", "question"])
    for _ in range(900):
        w.writerow([f"{year}-0{R.randrange(1, 10)}-1{R.randrange(0, 9)}", R.choices(qs, weights=[30, 25, 22, 18, 8, 6, 9, 5])[0]])
print("sample exports in", out)
