#!/usr/bin/env node
// npx entry point: finds Python 3.11+, then runs the AgentWrapped pipeline on this computer's agent logs.
// With no flags it builds the interactive story into ./agentwrapped and opens it. Every flag of
// scripts/make_wrapped.py works here too (try --help). Logs never leave the computer.
"use strict";
const { spawnSync } = require("child_process");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const SCRIPT = path.join(ROOT, "scripts", "make_wrapped.py");

function findPython() {
  const candidates = process.platform === "win32"
    ? [["python"], ["py", "-3"], ["python3"]]
    : [["python3"], ["python"]];
  for (const [command, ...args] of candidates) {
    const r = spawnSync(command, [...args, "-c", "import sys;print(sys.version_info[0]*100+sys.version_info[1])"], { encoding: "utf8" });
    if (r.status === 0 && Number(r.stdout.trim()) >= 311) return [command, ...args];
  }
  return null;
}

const python = findPython();
if (!python) {
  console.error("AgentWrapped needs Python 3.11 or newer. Install it from https://www.python.org/downloads/ and run this again.");
  process.exit(1);
}

const args = process.argv.slice(2);
const has = flag => args.some(a => a === flag || a.startsWith(flag + "="));
if (!has("--help") && !has("-h")) {
  if (!has("--out")) args.push("--out", "agentwrapped");
  // Videos need FFmpeg and Playwright; the quick path builds the story page and opens it.
  if (!has("--render")) { if (!has("--no-render")) args.push("--no-render"); if (!has("--open")) args.push("--open"); }
}
const clean = args.filter(a => a !== "--render");
const [command, ...pythonArgs] = python;
const r = spawnSync(command, [...pythonArgs, SCRIPT, ...clean], { stdio: "inherit" });
process.exit(r.status === null ? 1 : r.status);
