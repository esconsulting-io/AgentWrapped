// AgentWrapped voice on Cloudflare: POST /api/voice writes fresh captions with Workers AI.
// Same contract and the same guard as server/voice_server.py and scripts/voice.py:
//   {"v": 1, "year": 2026, "slots": [{"id", "page", "role", "text", "context", "max"}]} -> {"lines": {"<id>": "<line>"}}
// Lines that fail the guard are left out and the caller keeps its fixed text. Nothing is stored except a cache of
// answers keyed by a hash of the request (so a repeat view costs nothing). Needs an AI binding named AI.
const MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";
const MAX_BODY = 64000, MAX_SLOTS = 40, RATE = 30, WINDOW = 600_000;
const SYSTEM = `You write the small voice lines for AgentWrapped, a year-in-review story about how one person works with AI coding agents (Claude Code, Codex, Cursor). Each line is a caption that sits under a fact on one page of the story.

Voice: warm, dry, quick. A friend who is impressed and a little amused. Playful, never mean, never corporate. Talk to the person as "you". Fresh wording each time; don't reuse the original's joke.

Rules for every line:
- Stay under the given character limit. One sentence or two short ones. No line breaks.
- React to the facts on that page. Don't restate them, and never add a number, date, price or name that isn't in the page text you were given.
- No dollar amounts or costs, no company, client or project names, no emoji, hashtags or links.
- If the original contains {you}, keep {you} exactly once (it becomes the person's answer). Otherwise don't use it.
- You may mark one or two words for emphasis with *asterisks*, at most one pair.
- A "teaser" line shows before the page's big reveal: build a little suspense and never hint at the answer. A "reaction" line shows with or after the fact it reacts to.
- For "right"/"wrong" on a question page: "right" answers someone who guessed correctly, "wrong" someone who didn't; keep that meaning.

Answer with JSON only: an object whose keys are the ids you were given and whose values are the new lines.`;
// one required field per caption id, so the model has to write every line
const schemaFor = slots => ({ type: "object", required: slots.map(s => s.id),
  properties: Object.fromEntries(slots.map(s => [s.id, { type: "string", maxLength: s.max }])) });

const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "POST, OPTIONS", "Access-Control-Allow-Headers": "Content-Type" };
const reply = (code, obj) => new Response(JSON.stringify(obj), { status: code, headers: { ...CORS, "Content-Type": "application/json" } });

export function cleanRequest(data) {
  if (!data || typeof data !== "object" || !Array.isArray(data.slots)) throw new Error("slots required");
  const out = [];
  for (const s of data.slots.slice(0, MAX_SLOTS)) {
    if (!s || typeof s !== "object" || s.id == null || s.text == null) continue;
    const max = parseInt(s.max ?? 80, 10);
    if (Number.isNaN(max)) continue;
    out.push({ id: String(s.id).slice(0, 40), page: String(s.page ?? "").slice(0, 30), text: String(s.text).slice(0, 200),
      role: s.role === "teaser" ? "teaser" : "reaction", context: String(s.context ?? "").slice(0, 400), max: Math.max(20, Math.min(120, max)) });
  }
  if (!out.length) throw new Error("no usable slots");
  return { year: Number.isInteger(data.year) ? data.year : null, slots: out };
}

const nums = t => new Set((String(t || "").match(/\d[\d,.]*/g) || []).map(n => n.replace(/,/g, "").replace(/\.+$/, "")));
export function guard(slot, text) {
  if (typeof text !== "string") return null;
  const t = text.split(/\s+/).filter(Boolean).join(" ").trim().replace(/^"+|"+$/g, "").trim();
  if (t.length < 2 || t.length > slot.max) return null;
  if (/[$€£¥₹#@<>]/.test(t) || /http/i.test(t)) return null;
  for (const ch of t) { const c = ch.codePointAt(0); if ((c >= 0x1F000 && c <= 0x1FAFF) || (c >= 0x2600 && c <= 0x27BF)) return null; }
  const allowed = new Set([...nums(slot.context), ...nums(slot.text)]);
  for (const n of nums(t)) if (!allowed.has(n)) return null;
  if (t.includes("{you}") !== slot.text.includes("{you}")) return null;
  const stars = (t.match(/\*/g) || []).length;
  if (stars % 2 || stars > 2) return null;
  return t;
}

function parseLines(raw) {
  let obj = raw && typeof raw === "object" && !Array.isArray(raw) ? raw : null;
  if (!obj) {
    const s = String(raw || ""), a = s.indexOf("{"), b = s.lastIndexOf("}");
    try { obj = JSON.parse(a >= 0 ? s.slice(a, b + 1) : s); } catch { return {}; }
  }
  const out = {};
  if (Array.isArray(obj?.lines)) { for (const i of obj.lines) if (i && typeof i.id === "string" && typeof i.text === "string") out[i.id] = i.text; }
  else for (const [k, v] of Object.entries(obj?.lines && typeof obj.lines === "object" ? obj.lines : obj || {})) if (typeof v === "string") out[k] = v;
  return out;
}

async function write(env, year, slots) {
  const ask = { year, lines: slots.map(s => ({ id: s.id, page: s.page, role: s.role, original: s.text, page_text: s.context, max_chars: s.max })) };
  const r = await env.AI.run(MODEL, {
    messages: [{ role: "system", content: SYSTEM }, { role: "user", content: "Write a new line for each of these.\n\n" + JSON.stringify(ask) }],
    response_format: { type: "json_schema", json_schema: schemaFor(slots) }, max_tokens: 2500, temperature: 0.9,
  });
  lastRaw = r;
  return parseLines(r?.response ?? r);
}
let lastRaw = null;

const hits = new Map();   // per isolate, best effort
function allowed(addr) {
  const now = Date.now(), seen = (hits.get(addr) || []).filter(t => now - t < WINDOW);
  if (seen.length >= RATE) { hits.set(addr, seen); return false; }
  seen.push(now); hits.set(addr, seen); return true;
}

async function sha(text) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, "0")).join("");
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
    if (url.pathname !== "/api/voice") return reply(404, { error: "not found" });
    if (request.method !== "POST") return reply(405, { error: "POST only" });
    const body = await request.text();
    if (!body || body.length > MAX_BODY) return reply(413, { error: "too large" });
    if (!allowed(request.headers.get("CF-Connecting-IP") || "?")) return reply(429, { error: "slow down" });
    let req;
    try { req = cleanRequest(JSON.parse(body)); } catch (e) { return reply(400, { error: String(e.message || e) }); }
    const key = new Request("https://voice-cache.agentwrapped/" + await sha(JSON.stringify([req.year, req.slots])));
    const cache = caches.default, hit = await cache.match(key);
    if (hit) return reply(200, await hit.json());
    let raw = {}, err = null;
    try { raw = await write(env, req.year, req.slots); } catch (e) { err = String(e).slice(0, 300); console.log("model error", err); }
    // ?debug=1 shows what the model gave back before the guard (captions only; nothing private passes through here)
    if (url.searchParams.get("debug")) return reply(200, { raw, err, model: lastRaw });
    const lines = {};
    for (const s of req.slots) { const t = guard(s, raw[s.id]); if (t) lines[s.id] = t; }
    const out = { lines };
    if (Object.keys(lines).length)
      ctx.waitUntil(cache.put(key, new Response(JSON.stringify(out), { headers: { "Cache-Control": "max-age=604800" } })));
    return reply(200, out);
  },
};
