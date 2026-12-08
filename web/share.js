// AgentWrapped share player: turns a share code after the # into a short public story, in the browser.
// The code holds only what `wrapped_local.py decode` prints: a first name, about 20 numbers, the top model, the
// agents and a management style. Browsers never send the part after # to the server, so the host sees nothing.
// The story speaks about the owner to whoever opens the link, and asks them to guess.
(function () {
  "use strict";
  const STYLES = {
    supervisor: ["The Supervisor", "protect", "Hits stop when it matters."],
    delegator: ["The Delegator", "lead", "Hands it off and walks away."],
    nightshift: ["The Night Shift", "under-the-hood", "Does the best work after dark."],
    diplomat: ["The Diplomat", "know", "Says please. Means it."],
    minimalist: ["The Minimalist", "measure", "Short prompts. Big results."],
    novelist: ["The Novelist", "think", "Writes prompts like chapters."],
  };
  const fmt = n => Math.round(n).toLocaleString("en-US");
  const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

  // Same rules as scripts/questions.py, so a shared story asks the same way the local one does.
  function ballpark(v) {
    if (v <= 0) return "None at all";
    const e = Math.floor(Math.log10(v)), n = Math.round(v / 10 ** e) * 10 ** e;
    for (const [size, word] of [[1e12, "trillion"], [1e9, "billion"], [1e6, "million"]])
      if (n >= size) return `About ${fmt(n / size)} ${word}`;
    return `About ${fmt(n)}`;
  }
  function guess(v, question) {
    if (!(v >= 1)) return null;
    const slot = Math.floor(v) % 4, lo = Math.max(-slot, -Math.floor(Math.log10(v)));
    const exps = [0, 1, 2, 3].map(i => lo + i), labels = exps.map(e => ballpark(v * 10 ** e)), ans = exps.indexOf(0);
    if (new Set(labels).size < 4) return null;
    return { type: "ask", kind: "guess", question, answer: ans, bg: "calm",
      options: labels.map((label, i) => ({ label, reaction: i < ans ? (ans - i > 1 ? "Higher. Much higher." : "Higher. Keep going.")
        : i > ans ? (i - ans > 1 ? "Not quite that unhinged. Yet." : "Close, but lower.") : "Good read. Let's see it." })) };
  }
  const honest = (question, labels, answer, right, wrong) =>
    ({ type: "ask", kind: "honest", question, answer, right, wrong, bg: "calm", options: labels.map(label => ({ label })) });

  function storyFromCode(c) {
    const who = (c.n || "A friend").trim(), year = c.y || new Date().getFullYear(), since = c.w ? new Date(c.w + "T12:00:00") : null;
    const sinceTxt = since && (since.getMonth() || since.getDate() > 1) ? `Since ${MONTHS[since.getMonth()]} ${since.getDate()}.` : `In ${year}.`;
    const [title, crew, why] = STYLES[c.st] || ["The Explorer", "lead", "Tries every agent going."];
    const pages = [{ type: "intro", headline: "Buckle up", sub: `This is ${who}'s ${year} in AI.`, bg: "bands" }];
    const add = p => p && pages.push(p);
    add(guess(c.t, `Guess how many tokens ${who} went through.`));
    if (c.t) {
      add({ type: "bigNumber", setup: `${who} kept the models busy`, setupSub: sinceTxt, number: c.t, unit: "tokens processed",
        steps: ["Warming up", "Getting serious", "Hold on", "GPUs need a nap"], bg: "swoosh" });
      add({ type: "statement", line: `That's about ${fmt(c.t * 0.75 / 90000)} novels`, sub: "Give or take a plot twist.", bg: "corner" });
    }
    if (c.d) add({ type: "statement", line: `${c.d} days with an agent. *${c.s || 0}* in a row, at best.`, sub: "Consistency is a skill.", bg: "bands" });
    if (c.m) add({ type: "reveal", question: `Who was ${who}'s favorite model?`, questionSub: "Drumroll.", answerLead: "Most tokens went to", answer: c.m, answerNote: "", bg: "low" });
    if (c.ix) {  // stop presses only cover the days transcripts still exist, so no per-prompt rate here
      add(guess(c.ix, `How many times do you think ${who} hit stop on their agent?`));
      add({ type: "statement", line: `${who} hit stop *${fmt(c.ix)}* times`, sub: "Trust, but verify.", bg: "corner" });
    }
    if (c.p && c.pl != null) {
      const r = c.pl / c.p;
      add(honest(`Is ${who} polite to the robots?`, ["Always. Please and thank you.", "When they remember", "No. They're tools."],
        r >= .3 ? 0 : r >= .05 ? 1 : 2, "Spot on.", "The robots kept receipts."));
      add({ type: "statement", line: `${fmt(c.pl)} pleases and thank-yous`, sub: `Across ${fmt(c.p)} prompts.`, bg: "swoosh" });
    }
    if (c.ar) {
      add(guess(c.ar, `How many times did ${who}'s agents say "You're absolutely right"?`));
      add({ type: "bigNumber", numberStyle: "block", setup: "Their agents have a *catchphrase*", setupSub: "\"You're absolutely right.\"",
        number: c.ar, unit: "times an agent said they were right", steps: ["Fair point", "Good catch", "Right again", "Absolutely right"], bg: "swoosh" });
    }
    if (c.sa) add({ type: "reveal", question: "How many helpers did they hire?", questionSub: "Agents had agents.", answerLead: "Their agents called in", answer: fmt(c.sa), answerNote: "subagents to share the load.", bg: "low", theme: "mint" });
    if (c.ap != null) add({ type: "bigNumber", setup: `How AI-pilled is ${who}?`, number: c.ap, unit: "out of 100", steps: ["Measuring", "Calibrating", "The verdict"], bg: "rich" });
    add({ type: "crewReveal", crew, label: `${who}'s management style`, title, why, bg: "glow" });
    add({ type: "finale", line: "Get yours", sub: "Run AgentWrapped on your computer. Your logs never leave it.", bg: "bands",
      numbers: [c.t ? ballpark(c.t).replace("About ", "") + " tokens" : null, c.p ? fmt(c.p) + " prompts" : null, c.s ? c.s + " day streak" : null, title].filter(Boolean) });
    return { year, company: "ES Consulting", crew, pages };
  }

  // The homepage (no share code after #): a short story that tells a new visitor how to get theirs.
  const COMMAND = 'npx github:esconsulting-io/AgentWrapped --name "First name"';
  const LANDING = { year: new Date().getFullYear(), company: "ES Consulting", crew: "lead", landing: true, pages: [
    { type: "intro", headline: "AgentWrapped", sub: "Your year with coding agents. Told like a story.", bg: "bands" },
    { type: "ask", kind: "pick", question: "Quick one. How many tokens do you think you burned this year?", bg: "calm",
      options: [{ label: "A few million", reaction: "Adorable. Let's check." },
                { label: "Billions, probably", reaction: "Bold guess. You might be underselling it." },
                { label: "Please don't tell me", reaction: "Too late. Your agents kept receipts." }] },
    { type: "statement", line: "Your agents kept *receipts*", sub: "Every token, every stop, every late-night session. It's all in the logs on your computer.", bg: "swoosh" },
    { type: "marquee", phraseStyle: "clean", phrases: ["Your busiest day", "Your longest leash", "Your management style"], line: "We turn them into...", bg: "calm" },
    { type: "statement", theme: "mint", line: "Step one: open a terminal", sub: "Paste this command. You need Node and Python.", bg: "corner", command: true, duration: 7000 },
    { type: "statement", line: "Step two: watch it *build*", sub: "It reads your Claude Code, Codex and Cursor logs on your machine. Nothing is uploaded.", bg: "swoosh" },
    { type: "statement", line: "Step three: send the *link*", sub: "Your story plays right here. The link holds a first name and a few numbers. That's it.", bg: "bands" },
    { type: "crewReveal", crew: "lead", label: "Six management styles", title: "Which one are you?",
      why: "Supervisor, Delegator, Night Shift, Diplomat, Minimalist or Novelist. Your logs already know.", bg: "glow" },
    { type: "finale", line: "Get yours", sub: "Copy the command and run it.", bg: "bands", numbers: ["Tokens", "Streaks", "Leash", "Style"], command: true }] };

  // the command, shown by the player on the pages marked command: true, one tap to copy
  function commandDock() {
    const d = document.createElement("div");
    d.id = "awcmd";
    d.innerHTML = '<code></code><button type="button">Copy</button>';
    d.querySelector("code").textContent = COMMAND;
    const css = document.createElement("style");
    css.textContent = "#awcmd{position:fixed;left:50%;bottom:24%;transform:translateX(-50%);z-index:60;display:flex;opacity:0;pointer-events:none;align-items:center;gap:10px;" +
      "max-width:calc(100vw - 24px);background:#0E251B;border:1px solid rgba(204,246,100,.35);border-radius:999px;padding:7px 7px 7px 18px;" +
      "box-shadow:0 10px 40px rgba(0,0,0,.45);font:500 13px 'Geist Mono',ui-monospace,monospace;color:#CCF664}" +
      "#awcmd code{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font:inherit}" +
      "#awcmd button{flex:none;border:0;border-radius:999px;background:#CCF664;color:#0E251B;font:700 13px Geist,system-ui,sans-serif;padding:9px 16px;cursor:pointer}" +
      "body.wide #awcmd{bottom:22%}body:not(.wide) #awcmd{bottom:30%;border-radius:22px;width:calc(100vw - 40px)}body:not(.wide) #awcmd code{white-space:normal;line-height:1.45}";
    document.head.appendChild(css);
    const b = d.querySelector("button");
    b.addEventListener("click", async ev => {
      ev.stopPropagation();
      try { await navigator.clipboard.writeText(COMMAND); b.textContent = "Copied"; } catch (e) { b.textContent = "Select it"; }
      try { localStorage.setItem("aw-copied", "1"); } catch (e) { /* private mode */ }
      setTimeout(() => { b.textContent = "Copy"; }, 1600);
    });
    ["pointerdown", "pointerup"].forEach(t => d.addEventListener(t, ev => ev.stopPropagation()));
    document.body.appendChild(d);
    window.__awCmd = k => { d.style.opacity = k; d.style.pointerEvents = k > .5 ? "auto" : "none"; };
  }

  async function decode(code) {
    const raw = code.trim().replace(/^W\d+\./, "").replace(/-/g, "+").replace(/_/g, "/");
    const bin = Uint8Array.from(atob(raw + "=".repeat((4 - raw.length % 4) % 4)), ch => ch.charCodeAt(0));
    const text = await new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream("deflate"))).text();
    return JSON.parse(text);
  }

  // Voice lines: the small captions under each fact, rewritten by our model on the AgentWrapped server
  // (server/voice_server.py). Same rules as scripts/voice.py: lines that carry a fact are never sent or changed,
  // and the server checks every line before it answers. If it can't answer in time, the fixed lines stay.
  const VOICE = { statement: ["sub"], bigNumber: ["setupSub"], reveal: ["questionSub"], counter: ["kicker"], ask: ["right", "wrong"] };
  const SKIP = new Set(["type", "bg", "theme", "crew", "kind", "style", "endStyle", "numberStyle", "answerStyle", "phraseStyle", "start", "playing"]);
  const ANSWER = new Set(["number", "answer", "answerLead", "answerNote", "unit", "value", "detail"]);
  function voiceSlots(story) {
    const out = [];
    story.pages.forEach((p, i) => (VOICE[p.type] || []).forEach(f => {
      const t = p[f];
      if (typeof t !== "string" || !t.trim() || /\d/.test(t) || /logs still on|since |covers/i.test(t) || (p.type === "ask" && p.kind === "guess")) return;
      const teaser = (p.type === "bigNumber" && f === "setupSub") || (p.type === "reveal" && f === "questionSub");
      const ctx = Object.entries(p).filter(([k, v]) => !k.startsWith("_") && !SKIP.has(k) && !(teaser && ANSWER.has(k)) && !(VOICE[p.type] || []).includes(k) && (typeof v === "string" || typeof v === "number"))
        .map(([, v]) => String(v)).concat((p.options || []).map(o => o.label || String(o))).join(" | ").slice(0, 400);
      out.push({ id: `${i}.${f}`, page: p.type, role: teaser ? "teaser" : "reaction", text: t, context: ctx, max: Math.min(120, Math.max(48, Math.floor(t.length * 1.8))) });
    }));
    return out;
  }
  // our voice service (server/worker/voice-worker.js on Cloudflare Workers AI)
  const VOICE_URL = "https://agentwrapped-voice.tobi-86b.workers.dev/api/voice";
  async function revoice(story) {
    const url = window.AGENTWRAPPED_VOICE_URL || VOICE_URL;
    const slots = url ? voiceSlots(story) : [];
    if (!slots.length) return story;
    const note = document.createElement("div");
    note.textContent = "Writing your story";
    note.style.cssText = "position:fixed;inset:0;display:flex;align-items:center;justify-content:center;color:#CCF664;font:500 15px Geist,system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase;animation:awpulse 1.2s ease-in-out infinite alternate;z-index:9";
    const kf = document.createElement("style"); kf.textContent = "@keyframes awpulse{from{opacity:.35}to{opacity:1}}";
    document.head.appendChild(kf); document.body.appendChild(note);
    try {
      const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 15000);
      const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, signal: ctl.signal,
        body: JSON.stringify({ v: 1, year: story.year, slots }) });
      clearTimeout(t);
      const lines = r.ok ? (await r.json()).lines || {} : {};
      for (const [id, text] of Object.entries(lines)) {
        const [i, f] = id.split("."), p = story.pages[+i];
        if (p && slots.some(s => s.id === id) && typeof text === "string" && text.length <= 120) p[f] = text;
      }
    } catch (e) { /* keep the fixed lines */ }
    note.remove();
    return story;
  }

  async function boot() {
    const code = decodeURIComponent(location.hash.slice(1));
    let data = LANDING;
    if (code) {
      try { data = await revoice(storyFromCode(await decode(code))); }
      catch (e) { console.warn("AgentWrapped: could not read that share code", e); }
    }
    window.__AW_DATA = data;
    // the command shows until this browser has copied it once; after that the homepage is just the story
    let copied = false;
    try { copied = localStorage.getItem("aw-copied") === "1"; } catch (e) { /* private mode */ }
    if (data === LANDING && !copied) commandDock();
    // the player's own scripts wait as inert blocks until the data is ready, then run in order
    for (const block of document.querySelectorAll("script.aw-main")) {
      const s = document.createElement("script"); s.textContent = block.textContent; document.body.appendChild(s);
    }
  }
  window.AgentWrappedShare = { storyFromCode, decode, ballpark, voiceSlots };
  if (document.querySelector("script.aw-main")) boot();
  addEventListener("hashchange", () => location.reload());
})();
