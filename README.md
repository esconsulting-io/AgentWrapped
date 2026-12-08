# AgentWrapped

Turn your local coding-agent usage into a personal year-in-review: a tap-through story, a short video with music, and share cards.

AgentWrapped reads Claude Code and Codex logs locally, and can include a Cursor usage CSV. It produces a fact sheet alongside the story so you can check every number. It carries the Codex fork-history counting fix and accepts privacy-preserving manners counters without storing prompt text.

**This repository is private for now.** This licensing proposal uses [Apache-2.0](LICENSE) for project code and documentation, with a separate [ES branding policy](BRANDING.md). The ES reference appearance stays in place: the proposed asset permission would let people make and share ES-branded Wrapped outputs, without granting general use of the ES identity. That asset permission is a review draft and is not yet operative. Fonts, partner marks and music retain separate terms; see [third-party notices](THIRD_PARTY_NOTICES.md) and the [public-release checklist](docs/public-release.md).

## Quick start

Use Python 3.11 or newer. Collection, analysis and HTML generation use only the standard library:

```sh
python3 scripts/make_wrapped.py --name "Your name" --tz America/New_York --no-render
```

To render videos and cards, install FFmpeg through your platform's package manager, then:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-render.txt
python -m playwright install chromium
python scripts/make_wrapped.py --name "Your name" --tz America/New_York
```

On Linux, Playwright may also need system browser dependencies; its `python -m playwright install --with-deps chromium` command installs them. FFmpeg must be on `PATH`.

Output goes to the gitignored `out/` directory:

- `agentwrapped-<year>.html`: full story.
- `agentwrapped-<year>-highlights.html`: short video cut.
- `agentwrapped-<year>.mp4`: video, when rendering is enabled.
- `cards/story/`, `cards/feed/`, `preview.png`: share images.
- `fact-sheet.md`, `local/`, `ai/`, `wrapped.json`: facts, normalized usage and editable story data.

## Options

```sh
# Include a Cursor export you downloaded yourself. This does not open your browser.
python scripts/make_wrapped.py --name "Your name" --cursor-csv /path/to/usage.csv

# Supply your own weekly estimate. The fact sheet records its source separately.
python scripts/make_wrapped.py --name "Your name" --hours-per-week 55

# Edit out/wrapped.json, then render again without rescanning logs.
python scripts/make_wrapped.py --rebuild

# Change a weekly estimate in an existing report.
python scripts/make_wrapped.py --rebuild --hours-per-week 55

# Collection and HTML only, or cards without a video.
python scripts/make_wrapped.py --no-render
python scripts/make_wrapped.py --no-video --no-music --no-partners
```

`--year`, `--tz` and `--out` select the reporting period, time zone and output directory. The default year is the current year; the default time zone uses the machine's IANA zone when available, otherwise `TZ` or UTC. For a name change, recollect with `--name` so the story and share code stay consistent.

Cursor browser export is **opt-in** through `--cursor-browser`. It opens cursor.com in your existing browser and waits for a CSV in Downloads; interactive sign-in may be necessary. Use `--cursor-csv` for a browser-free run. `--cursor-note` adds a coverage/freshness note when reusing an export.

`--remember` opts into the collector's local `~/.es-wrapped` token ledger. The main command disables that ledger by default. The standalone `wrapped_local.py` collector retains its legacy defaults; pass `--no-remember` when invoking it directly if you do not want a ledger.

## Counting and privacy

- Codex's cumulative database totals include inherited fork history. They are checked against cumulative session snapshots; only deduplicated events contribute usage. Database-only totals with an unknown inheritance baseline are excluded and noted.
- The original thread header determines whether prompts and replies belong to a person or a subagent. Copied parent metadata cannot change that role.
- Some deleted Claude history is approximated from its local ledger. Cursor exports may cover a smaller date range. Read the fact sheet's coverage and notes before sharing.
- A weekly-hours override is recorded as a user-provided estimate. It does not rewrite the underlying log estimate or infer a new annual total.
- Prompt text is read locally to compute counts. Request summaries contain counts, timestamps and salted word hashes. Generated reports still contain personal usage patterns and local source paths; review them before sharing.
- Nothing in these scripts uploads your logs or reports. `--cursor-browser` requests your CSV from Cursor, and `github_stats.py` is an optional separate GitHub reader. Installing rendering dependencies downloads packages and Chromium.

Do not commit raw logs, exports, tokens, personal reports or real usage fixtures. See [SECURITY.md](SECURITY.md).

## Development

```sh
python3 -m unittest discover -s tests -v
python3 -m compileall -q scripts tests
```

CI uses synthetic logs, runs the counting and pipeline regression tests across supported Python versions, and renders a small synthetic video. It has read-only repository permissions and no deployment or publishing job.

See [CONTRIBUTING.md](CONTRIBUTING.md), [repository governance](docs/governance.md), [NOTICE](NOTICE), and the legacy authoring reference [SKILL.md](SKILL.md). Earlier revisions used MIT; the historical notice is retained in `licenses/LEGACY-MIT.txt`. The proposed change does not revoke earlier grants.
