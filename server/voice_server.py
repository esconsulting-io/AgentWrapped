#!/usr/bin/env python3
"""AgentWrapped voice server: writes the story's voice lines with our model.

  pip install -r server/requirements.txt
  ANTHROPIC_API_KEY=... python3 server/voice_server.py --port 8787 [--static out/share]

POST /api/voice takes {"v": 1, "year": 2026, "slots": [{"id", "page", "text", "context", "max"}]} (see
scripts/voice.py) and answers {"lines": {"<id>": "<new line>"}}. Lines that fail the guard are left out, and the
caller keeps its fixed text for those. With --static it also serves a folder, so the share player and the API can
share one origin.

The key stays on this server. Requests are size-capped, rate-limited per address and cached, so a repeat view of
the same story costs nothing. Nothing is written to disk; set AGENTWRAPPED_LOG=1 to log request sizes (never text).
"""
import argparse
import hashlib
import json
import os
from collections import OrderedDict
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import voice  # noqa: E402  (shared guard)

MODEL = os.environ.get("AGENTWRAPPED_MODEL", "claude-opus-5-5")
MAX_BODY, MAX_SLOTS, RATE, WINDOW = 64_000, 40, 30, 600
SYSTEM = """You write the small voice lines for AgentWrapped, a year-in-review story about how one person works with \
AI coding agents (Claude Code, Codex, Cursor). Each line is a caption that sits under a fact on one page of the story.

Voice: warm, dry, quick. A friend who is impressed and a little amused. Playful, never mean, never corporate. Talk \
to the person as "you". Fresh wording each time; don't reuse the original's joke.

Rules for every line:
- Stay under the given character limit. One sentence or two short ones. No line breaks.
- React to the facts on that page. Don't restate them, and never add a number, date, price or name that isn't in \
the page text you were given.
- No dollar amounts or costs, no company, client or project names, no emoji, hashtags or links.
- If the original contains {you}, keep {you} exactly once (it becomes the person's answer). Otherwise don't use it.
- You may mark one or two words for emphasis with *asterisks*, at most one pair.
- A "teaser" line shows before the page's big reveal: build a little suspense and never hint at the answer. A \
"reaction" line shows with or after the fact it reacts to.
- For "right"/"wrong" on a question page: "right" answers someone who guessed correctly, "wrong" someone who \
didn't; keep that meaning.

Return every id you were given, once."""
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["lines"], "properties": {"lines": {
    "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["id", "text"],
                               "properties": {"id": {"type": "string"}, "text": {"type": "string"}}}}}}


def clean_request(data):
    """Only the fields we expect, at the sizes we expect. Anything else is dropped."""
    if not isinstance(data, dict) or not isinstance(data.get("slots"), list):
        raise ValueError("slots required")
    out = []
    for s in data["slots"][:MAX_SLOTS]:
        if not isinstance(s, dict):
            continue
        try:
            slot = {"id": str(s["id"])[:40], "page": str(s.get("page", ""))[:30], "text": str(s["text"])[:200],
                    "role": "teaser" if s.get("role") == "teaser" else "reaction",
                    "context": str(s.get("context", ""))[:400], "max": max(20, min(120, int(s.get("max", 80))))}
        except (KeyError, TypeError, ValueError):
            continue
        out.append(slot)
    if not out:
        raise ValueError("no usable slots")
    year = data.get("year") if isinstance(data.get("year"), int) else None
    return year, out


def claude_writer(year, slots):
    """One request to our model for all lines. Returns {id: text}; {} on any failure."""
    import anthropic
    client = anthropic.Anthropic()
    ask = {"year": year, "lines": [{"id": s["id"], "page": s["page"], "role": s["role"], "original": s["text"], "page_text": s["context"],
                                    "max_chars": s["max"]} for s in slots]}
    try:
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=SYSTEM,
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
            messages=[{"role": "user", "content": "Write a new line for each of these.\n\n" + json.dumps(ask, ensure_ascii=False)}],
        )
    except anthropic.RateLimitError:
        return {}
    except anthropic.APIStatusError as e:
        print(f"model error {e.status_code}", file=sys.stderr)
        return {}
    except anthropic.APIConnectionError:
        print("model unreachable", file=sys.stderr)
        return {}
    if response.stop_reason != "end_turn":
        return {}
    text = next((b.text for b in response.content if b.type == "text"), "")
    try:
        items = json.loads(text)["lines"]
    except (ValueError, KeyError, TypeError):
        return {}
    return {i["id"]: i["text"] for i in items if isinstance(i, dict) and "id" in i and "text" in i}


class Voice:
    def __init__(self, writer=claude_writer, cache_size=2000):
        self.writer, self.cache, self.size = writer, OrderedDict(), cache_size
        self.hits, self.lock = {}, threading.Lock()

    def allowed(self, addr):
        now = time.time()
        with self.lock:
            seen = [t for t in self.hits.get(addr, []) if now - t < WINDOW]
            if len(seen) >= RATE:
                self.hits[addr] = seen
                return False
            self.hits[addr] = seen + [now]
            return True

    def lines(self, data):
        year, slots = clean_request(data)
        key = hashlib.sha256(json.dumps([year, slots], sort_keys=True).encode()).hexdigest()
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key]
        raw = self.writer(year, slots)
        by_id = {s["id"]: s for s in slots}
        out = {i: t for i, t in ((i, voice.guard(by_id[i], raw.get(i))) for i in by_id) if t}
        if out:
            with self.lock:
                self.cache[key] = out
                while len(self.cache) > self.size:
                    self.cache.popitem(last=False)
        return out


def make_handler(service, static=None):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(static or Path(__file__).parent / "empty"), **kw)

        def cors(self):
            # the API holds no cookies or user data, so any page (including a local file) may call it
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")

        def reply(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.cors()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):
            self.send_response(204)
            self.cors()
            self.end_headers()

        def do_POST(self):
            if self.path.split("?")[0] != "/api/voice":
                return self.reply(404, {"error": "not found"})
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 < n <= MAX_BODY:
                return self.reply(413, {"error": "too large"})
            if not service.allowed(self.client_address[0]):
                return self.reply(429, {"error": "slow down"})
            try:
                lines = service.lines(json.loads(self.rfile.read(n)))
            except ValueError as e:
                return self.reply(400, {"error": str(e)})
            if os.environ.get("AGENTWRAPPED_LOG"):
                print(f"voice: {len(lines)} lines", file=sys.stderr)
            self.reply(200, {"lines": lines})

        def do_GET(self):
            if not static:
                return self.reply(404, {"error": "not found"})
            super().do_GET()

        def log_message(self, fmt, *args):
            if os.environ.get("AGENTWRAPPED_LOG"):
                super().log_message(fmt, *args)
    return Handler


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8787)))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--static", type=Path, help="also serve this folder (e.g. the share player)")
    a = ap.parse_args(argv)
    srv = ThreadingHTTPServer((a.host, a.port), make_handler(Voice(), a.static))
    print(f"AgentWrapped voice on http://{a.host}:{a.port}/api/voice (model {MODEL})")
    srv.serve_forever()


if __name__ == "__main__":
    main()
