# AgentWrapped

Turn your local coding-agent usage into a personal year-in-review: a tap-through story, a short video with music, and share cards.

AgentWrapped reads Claude Code and Codex logs locally, and can include a Grok Build (Cursor) usage CSV. It produces a fact sheet alongside the story so you can check every number. It carries the Codex fork-history counting fix and accepts privacy-preserving manners counters without storing prompt text.

This licensing proposal uses [Apache-2.0](LICENSE) for project code and documentation, with a separate [ES branding policy](BRANDING.md). The ES reference appearance stays in place: the proposed asset permission would let people make and share ES-branded Wrapped outputs, without granting general use of the ES identity. That asset permission is a review draft and is not yet operative. Fonts, partner marks and music retain separate terms; see [third-party notices](THIRD_PARTY_NOTICES.md) and the [public-release checklist](docs/public-release.md).

## Quick start

Run this in a terminal on the computer where your agent logs are stored. You need Node.js with npm, Git, and Python 3.11 or newer.

```sh
npx github:esconsulting-io/AgentWrapped --name "Your name" --cursor-browser
```

When Grok Build (Cursor) is detected, this requests a usage CSV through your browser. You may need to sign in. Remove `--cursor-browser` to skip the download.

On Windows, use PowerShell. If it blocks `npx.ps1`, use `npx.cmd` in place of `npx`.

To use an agent in the ChatGPT desktop app, switch to **Codex** and choose **Local**. Claude Code and Grok Build (Cursor) can also run the command locally. Paste this prompt as text in the composer.

```text
Make my AgentWrapped in a local Codex, Claude Code, or Grok Build (Cursor) session. If this is ChatGPT Work or a cloud chat, stop and direct me to Codex in Local mode. Run npx github:esconsulting-io/AgentWrapped --name "Your name" --cursor-browser in the local terminal and open the story it creates. If the command fails, show me the error and ask before installing anything.
```

The homepage, [wrapped.esconsulting.io](https://wrapped.esconsulting.io/), has both with your first name filled in. Once the package is published, you can use `npx @esconsulting/agentwrapped` with the same flags. The command builds into `./agentwrapped` and opens the story. Use `--help` to list all flags. From a checkout, run:

```sh
python3 scripts/make_wrapped.py --name "Your name" --no-render --open --cursor-browser
```

In Windows PowerShell, use `py -3` in place of `python3` if Python is installed through the Windows launcher.

Collection, analysis and HTML generation use only the Python standard library. That reads your agent logs, builds the story and opens it in your browser, in a few seconds and with nothing to install. The story is interactive: it stops to ask you things ("How many tokens do you think you went through?", "Be honest. How often do you hit stop?") and the next page shows what your logs say. `--no-questions` leaves those pages out.

The small captions under each fact ("Give or take a plot twist.") are written fresh by our model, so no two stories read the same. While the story is built, those captions and the facts already on the same page are sent to the AgentWrapped voice server; nothing else is. Numbers, names and headlines always come from your logs and are never rewritten, and every line that comes back is checked (no new numbers, no money, no links, length limits) before it is used. If the server can't be reached, the fixed captions stay. `--no-voice` keeps them and sends nothing. On a wide screen the story plays in the middle of the window, lit by its own colors, with arrow and keyboard controls beside it.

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
# Use a Grok Build (Cursor) export you already downloaded.
python scripts/make_wrapped.py --name "Your name" --cursor-csv /path/to/usage.csv

# Supply your own weekly estimate. The fact sheet records its source separately.
python scripts/make_wrapped.py --name "Your name" --hours-per-week 55

# Edit out/wrapped.json, then render again without rescanning logs.
python scripts/make_wrapped.py --rebuild

# Change a weekly estimate in an existing report.
python scripts/make_wrapped.py --rebuild --hours-per-week 55

# Collection and HTML only, or cards without a video.
python scripts/make_wrapped.py --no-render
python scripts/make_wrapped.py --no-video --no-music
```

`--year`, `--tz` and `--out` select the reporting period, time zone and output directory. The default year is the current year. The default time zone uses the machine's IANA zone when available, otherwise `TZ` or UTC. UTC works without a time-zone database. On Windows, install `tzdata` in the same Python environment to use a named zone such as `America/New_York` (`py -3 -m pip install tzdata` if you use the Windows launcher). For a name change, recollect with `--name` so the story and share code stay consistent.

The quick-start examples include `--cursor-browser`. The CLI opens cursor.com only when you pass that flag and it detects Grok Build (Cursor). Use `--cursor-csv` to read a CSV you already have. `--cursor-note` adds a coverage or freshness note when reusing an export.

`--remember` opts into the collector's local `~/.es-wrapped` token ledger. The main command disables that ledger by default. The standalone `wrapped_local.py` collector retains its legacy defaults; pass `--no-remember` when invoking it directly if you do not want a ledger.

## Sharing

Every run prints a share code (`W26.…`): a first name and about 20 numbers, nothing else. `python3 scripts/wrapped_local.py decode <code>` shows all of it.

`python3 scripts/build_story.py --web out/share/index.html` builds a static share player: one HTML file that can be hosted anywhere. A share link is that page with the code after `#`, for example `https://<host>/#W26.…`. Browsers never send the part after `#` to the server. The player builds a shorter public story from the code and asks whoever opens it to guess ("Guess how many tokens Sam went through"). Every run prints your hosted link on https://wrapped.esconsulting.io/ and the story's Share button hands it out (from a hosted page, Share also offers a link to the current slide, `?p=N`). Pass `--share-url https://<host>/` (or set `AGENTWRAPPED_SHARE_URL`) to use another host, or `--share-url ''` for no link. With no code after `#`, the player plays a short homepage story that shows a new visitor the command.

When the player is served over HTTP, it asks `/api/voice` on the same host (or `window.AGENTWRAPPED_VOICE_URL`) to write its captions, sending the captions and the public numbers on each page. That is the one time the host sees a shared story's numbers, and the server keeps no copy beyond an in-memory cache. If the API doesn't answer within 8 seconds, the fixed captions stay.

### Voice server

`server/voice_server.py` writes the captions with our model. The API key stays on the server.

```sh
python -m pip install -r server/requirements.txt
ANTHROPIC_API_KEY=... python server/voice_server.py --port 8787 --static out/share
```

`POST /api/voice` takes the caption slots built by `scripts/voice.py` and returns checked lines. Requests are trimmed to known fields and capped in size, each address is rate-limited, and identical stories are answered from an in-memory cache. It logs nothing unless `AGENTWRAPPED_LOG=1`, and then only counts. `AGENTWRAPPED_MODEL` picks the model (default `claude-opus-5-5`). Point builds at it with `--voice-url` or `AGENTWRAPPED_VOICE_URL`; once it is hosted, set `DEFAULT_VOICE_URL` in `scripts/make_wrapped.py` so every run uses it.

Because the code lives in the fragment, link previews on LinkedIn and elsewhere show the page's generic card, not the person's numbers; a personal preview card would need a server.

## Counting and privacy

- Codex's cumulative database totals include inherited fork history. They are checked against cumulative session snapshots; only deduplicated events contribute usage. Database-only totals with an unknown inheritance baseline are excluded and noted.
- The original thread header determines whether prompts and replies belong to a person or a subagent. Copied parent metadata cannot change that role.
- Some deleted Claude history is approximated from its local ledger. Grok Build (Cursor) exports may cover a smaller date range. Read the fact sheet's coverage and notes before sharing.
- A weekly-hours override is recorded as a user-provided estimate. It does not rewrite the underlying log estimate or infer a new annual total.
- Prompt text is read locally to compute counts. Request summaries contain counts, timestamps and salted word hashes. Generated reports still contain personal usage patterns and local source paths; review them before sharing.
- Nothing in these scripts uploads your logs or reports. The one thing sent is the story's captions and the public facts on the same pages, to the voice server, to write new captions (`--no-voice` turns it off). `--cursor-browser` requests your Grok Build (Cursor) CSV from cursor.com. `github_stats.py` is an optional separate GitHub reader. Installing rendering dependencies downloads packages and Chromium.

Do not commit raw logs, exports, tokens, personal reports or real usage fixtures. See [SECURITY.md](SECURITY.md).

## Development

```sh
python3 -m unittest discover -s tests -v
python3 -m compileall -q scripts tests
```

CI uses synthetic logs, runs the counting and pipeline regression tests across supported Python versions, and renders a small synthetic video. It has read-only repository permissions and no deployment or publishing job.

See [CONTRIBUTING.md](CONTRIBUTING.md), [repository governance](docs/governance.md), [NOTICE](NOTICE), and the legacy authoring reference [SKILL.md](SKILL.md). Earlier revisions used MIT; the historical notice is retained in `licenses/LEGACY-MIT.txt`. The proposed change does not revoke earlier grants.
