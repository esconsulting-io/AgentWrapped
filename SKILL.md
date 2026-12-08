---
name: es-wrapped
description: Build a person's ES Consulting AI year in review in the style of Spotify Wrapped (video, LinkedIn cards, tap-through story) from their AI usage across providers, GitHub output and favorite moments. Use for ES Wrapped or a Wrapped-style recap.
---

# ES Wrapped

ES Wrapped takes Spotify's 2026 Wrapped as a template: its pages, pacing and animations. It fills them with one person's AI year at ES Consulting (their AI usage across every provider, their engineering output and their favorite moments) in ES colors, type, logo and acorn crew characters, ready to share on LinkedIn.

Each run produces three things from one data file:

1. **Web story:** a tap-through page that plays like the real Wrapped on a phone (auto-advance, tap to skip, hold to pause). It can be shared as a link.
2. **Vertical video:** 1080x1920 MP4 with the ES Wrapped music (`assets/music/es-wrapped-music.mp3`), a highlights cut of about 90 seconds. Every video uses this track; it loops if the story runs longer and fades out at the end.
3. **Share cards:** a PNG of every page in two sizes, 1080x1920 for stories and 1080x1350 for LinkedIn and Instagram feeds.

Read `references/page-breakdown.md` before the storyboard step. It explains every page type: what it does in the story, what is on screen, how it moves, and how ES adapts it. `references/data-schema.md` lists the fields for each page.

## Files

- `assets/story-template.html`: the player and all page animations. Don't edit it for a single run.
- `assets/example-wrapped.json`: one of every page type with made-up values. Use it for testing only. Never publish its numbers.
- `assets/logos/`: the ES Consulting logo, ink version for dark pages and paper version for light pages. Use them as supplied.
- `assets/partners/`: official partner badges and `partners.json`, the partner list for the partners page.
- `assets/crew/`: the seven acorn crew characters. The build recolors them for dark pages, which the brand allows.
- `assets/fonts/`: Geist for small text, plus the Wrapped display faces: Unbounded, Big Shoulders Display, Anybody, Dela Gothic One, Fraunces and Instrument Serif. All use the SIL Open Font License.
- `scripts/build_story.py`: data file to a self-contained HTML story. It refuses em dashes, en dashes and double hyphens, and checks the page fields.
- `scripts/ai_usage.py`: combines AI usage exports from several providers into a fact sheet, a facts file and draft pages. See "AI usage".
- `scripts/github_stats.py`: one person's GitHub year as a fact sheet and draft pages. See "Engineering output".
- `scripts/make_sample_exports.py`: makes fake provider exports for testing `ai_usage.py`.
- `assets/example-individual-wrapped.json`: a full individual story built from fake exports and a fake GitHub response. Never publish its numbers.
- `scripts/render_outputs.py`: HTML story to video, share cards and a contact-sheet preview. It needs Playwright with Chromium, and ffmpeg.

## What every ES Wrapped is (don't ask about these)

- **Whose year:** one person's AI journey at ES Consulting. Copy speaks to them in the second person, the way Spotify does ("You kept the models busy").
- **Dates:** January 1 of the current year to today.
- **Audience:** public, for the person to share on LinkedIn.

## Rules that are never broken

- **Never name a client.** Not in copy, not on a card, not in a now-playing pill, a repository name, a project name, an assistant question or a file name, even if the person names one or says it's fine. Describe the work instead ("an eval suite that catches bad answers"). If a repository, project or question contains a client's name, leave it out or describe it.
- **No dollar amounts.** Cost wins are shown as percentages only.
- **No private repository names,** and nothing a fact sheet marks internal only.
- **Partner logos only as provided.** Use only the official badge files in `assets/partners/` (from the Partners folder in Drive), unchanged. Never draw, recolor or approximate a partner's logo. A partner without a badge file appears as its name in type. Use each partner's approved wording (for example "OpenAI Select Partner").
- **Every number comes from a fact sheet,** and nothing is guessed.
- **Focus:** three chapters, in this order: AI usage (tokens, models, providers), engineering output, and firsts and favorite moments.
- **Images:** none. Pages use the ES look: ribbon art, the acorn crew and type. Don't ask for photos or logos.

## Step 1. Ask only for the data (one question at a time)

Ask these in order, one per message. Use tappable choices where the tool allows, and always allow a free answer. Skip any question the conversation has already answered.

1. **Your name as it should appear, and your GitHub username.**
2. **Which AI providers did you use this year?** Multi-select: Claude (Anthropic), OpenAI, Grok (xAI), Gemini (Google), AWS Bedrock, Azure OpenAI, a router such as OpenRouter, other.
3. **For each provider, a usage export,** plus what identifies your own usage in it (your API key names, email, project or workspace), because org exports include everyone. See "AI usage" for where each export lives. Never ask anyone to paste a key into the chat.
4. **Your request logs** (an observability tool, AgentFlow run logs or cloud logs), with a timestamp on every request and, if possible, the prompt text. Explain why they matter: four of the thirteen pages in the video need them. Timestamps power AI hours and busiest day; prompt text powers please and thank you and the most frustrating moment. Prompt text is only counted and compared on this machine; no prompt is ever stored, quoted or shown. Without logs the video drops those pages and runs about 50 seconds. Also ask for **your assistant's question log** if they have one (most-asked question, full story only).
5. **Three quick story questions,** one at a time:
   - What was the first thing you built or shipped with AI this year, and roughly when?
   - What was your favorite moment of the year?
   - What are you proudest of building? (Describe it without naming the client.)
   - Only if the logs found a run of retries: "On <date> you tried the same prompt <n> times. What were you trying to do?" Turn the answer into one short, safe line per attempt (no client names, no code, nothing private) and get their OK on the wording before it goes on the most frustrating moment page.

## AI usage

Works across every AI provider the person used, not just one.

### Where each export lives

Ask for one file per provider covering January 1 to today, broken down by day and by model if the console allows it, with input tokens, output tokens, cached tokens, requests and cost where available. If an admin or read-only usage key is already set as an environment variable on the machine running this, the provider's API can be used instead.

- Claude: the Claude Console usage page, or the usage and cost reports (Admin API key). Claude Code has its own usage report for admins.
- OpenAI: Export on the platform's Usage page, or the organization usage endpoints (admin key).
- Grok: the xAI Console Usage Explorer, with the dimension set to tokens (it shows cost by default), or the management API with a billing read-only key.
- Gemini, Bedrock, Azure: the cloud console's usage or billing export for the model service.

Ask once whether any usage is counted twice (for example Claude called through Bedrock, or a router that also appears in another export) and count each request once. Leave out anything on client-owned accounts or keys.

### Run it

```bash
python3 <skill>/scripts/ai_usage.py --year <year> --tz America/New_York --out out/ai \
  --usage claude:<file> --usage openai:<file> --usage grok:<file> \
  --mine <their key name, email or project> [--mine ...] \
  [--logs <request logs>] [--assistant <question log>] [--launches <launch dates json>]
```

`--launches` defaults to `assets/model-launches.json`, which starts empty; the early adopter page (full story only) appears once real launch dates are added there.

It reads CSV, JSON and JSONL in each provider's usual shapes (including the Anthropic and OpenAI usage report formats and long exports with one row per usage type) and recognizes common column names. `--mine` keeps only rows whose key, user, project or workspace columns match; files without such columns are counted whole, and the fact sheet says so. If it reports no usable rows for a file, open the file, look at the columns and either add the names to the alias list `A` in the script or convert the file.

### Which result goes on which page

| Result | Page | Needs |
|---|---|---|
| Tokens processed | `bigNumber` (eyebrows like "Nice", "Bravo", "That's a lot of thinking") | usage exports |
| Tokens as novels | `statement` ("That's about 240,000 novels", a rough comparison) | usage exports |
| Busiest day (prompts) | `heatmap` (the year as a grid of days fills in January to December, the busiest square pulses with a soft glow, the camera zooms into it, then a row of day tiles slides in and stops on that day while its neighbors dim, and the prompt count rolls up below) | request logs with timestamps. Skipped without logs |
| Please and thank you | `manners` (two counters stacked, "please" and "thank you", roll up while small hearts pop out and float away, then "The models appreciate it.") | request logs with prompt text; counted on the person's machine and no prompt text is stored. Skipped if fewer than 10 |
| Loyal or juggler | `gauge` (a half circle gauge draws in with Juggler on the left and Loyal on the right (the left word is `otherWord` in the page data), the needle sweeps back and forth twice, then snaps to the person's spot with a springy wobble; the result word lands in big Mint type with one line of proof) | usage exports: the top model's share of tokens (all on one model reads Loyal, spread evenly reads Juggler). Comes right after the model countdown |
| Early adopter | `adopter` (a year timeline of model launches slides past and slows, launch pills pop in, a pin drops with a bounce just after one launch, then "2 days" in big Mint type) | usage exports (first day each model shows up) plus `assets/model-launches.json`. That file starts empty: add each launch date from the provider's own announcement with the link in `source`, never a guessed date. Names must match the fact sheet's model names; to match a specific version, run the usage script with `--keep-versions`. The page is skipped if nothing was picked up within 30 days of launch |
| Most frustrating moment | `retry` (a glitchy shake opens it, then a prompt box types, deletes and retypes; each failed try drops into a tilted stack below with an "Attempt N" chip, the last one turns Mint with a check, then "But you got there.") | request logs with prompt text: the longest run of near-repeat prompts sent within 10 minutes. Only the count and date are kept. The prompt text shown on screen is never the real prompt: ask the person what they were trying to do and write each attempt as a short, safe line they approve (no client names, no code). Skipped under 3 tries |
| Hardest weekend | `weekend` (three giant word pop ups, "WHO SAID", "WEEKENDS WERE FOR", "PARTYING?", each flipping the screen color, then "You were having more fun coding." with a stat stack over the band background: weekend tokens all year, then the busiest weekend. No acorn on this page) | usage exports (daily tokens); no logs needed |
| Biggest month | `months` (a line chart draws itself across the year with a soft fill, a dot drops and bounces onto the peak, a token pill pops in, then the month name in big Mint type and growth vs the first month) | usage exports (monthly tokens) |
| Best day of the week | `weekday` (seven bars grow one at a time Monday to Sunday, the tallest lifts and glows Mint, then "Tuesdays were your day" and how far above the average day it was) | usage exports (daily tokens) |
| AI hours | `hours` (flip board: split-flap tiles flip through numbers and land on hours a week, over the `rich` band background; about 5 seconds) | request logs with timestamps; requests under 15 minutes apart count as one session, 5 minute minimum. Skipped without logs |
| Most used model | `countdown` as a leaderboard: "Let's look at your model mix", then the mosaic plays once: a grid of green and white tiles lights up around the centre tile, which grows into a cover-art square with bands and the #1 mascot, then folds down into an empty outline where the #1 row will land. The rows fill bottom to top, #3 then #2 sliding up, then #1 springs in with a glow while #2 and #3 dim. Each row shows rank, mascot, model name, provider and share of tokens. No full-bleed cards, no now-playing pill, never an empty screen between ranks | usage exports |
| Model mix | the `countdown` intro ("Let's look at your model mix"), the shares on the leaderboard rows, and the summary. No separate bar chart: it would give away the countdown | usage exports |
| First model call of the year | `moment` | usage exports (time of day needs hourly data or logs) |
| Read to write ratio | `reveal` ("For every token the models wrote, you handed them 9 to read") | input and output split |
| Cache share, night share, reasoning share | `statement` | depends on the provider's columns |
| Longest prompt | `reveal` (number counts up, pages as the comparison) | request logs |
| Cost win | `statement`, as a percentage only | cost columns point to the month; the story comes from the person |
| Most asked assistant question | `reveal` with `"answerStyle": "quote"` | assistant question log; check it isn't confidential |
| Model personality | `marquee` (phrases written for the character), then `crewReveal` | usage exports |

### Model personality

The script scores five characters and picks the highest. The person can overrule it, and if two scores are within 0.1 of each other, ask which fits better.

| Character | Title | Scores high when |
|---|---|---|
| `think` | The Thinker | big reasoning models carry the most tokens, or much of the output is reasoning |
| `know` | The Reader | far more tokens are read than written (lots of context), and the cache is used heavily |
| `act` | The Builder | output is a large share of all tokens (code, drafts, content) |
| `measure` | The Efficient One | small, fast models carry the most tokens (the right-sized model for the job) |
| `lead` | The Explorer | many providers and model families |

## Engineering output

```bash
python3 <skill>/scripts/github_stats.py --login <github username> --year <year> --out out/eng
```

It runs one query through the GitHub CLI, so `gh` must already be signed in on this machine as someone who can see the person's contributions. If it isn't, run `--print-query`, ask the person to run it (for example in GitHub's GraphQL explorer) and share the saved JSON, then use `--from-json`. If neither works, ask for their contribution count, commits and pull requests from their GitHub profile.

| Result | Page |
|---|---|
| Contributions | `counter` |
| Commits | `bigNumber` |
| Pull requests merged and reviews | `statement` |
| Longest streak | `reveal` |
| Languages | `mix` |
| Busiest coding day | `moment` |
| Repositories | `crate` with public repo names, or a `statement` when most are private |

Private repository names never appear on a page.

## Firsts and favorite moments

Turn the three story answers into pages:

| Answer | Page |
|---|---|
| First thing built with AI | `moment` (the date, then what it was) |
| Favorite moment | `statement` (one line in their words, tightened, plus a quip) |
| Proudest build | `cover` ("Your Top Build", the name as the title, a one-line caption) |

## Partnerships

Every ES Wrapped includes the `partners` page in place of Spotify's album crate: "4 partnerships shipped this year / Dig through the crate." Each sleeve shows a partner's official badge with a crew character peeking over the edge and a sticker with the partner tier. Confetti bursts as each sleeve comes to the front, and the page ends with every badge fanned out together.

The list lives in `assets/partners/partners.json` and is the same for everyone:

| Partner | Sticker | Badge file |
|---|---|---|
| SpaceX Super Intelligence | Transformation Partner | `spacexsi-transformation-partner-dark.svg` |
| OpenAI | OpenAI Select Partner | `openai-select-partner-badge.svg` |
| Anthropic | Partner | none yet (name in type) |
| Databricks | Partner | none yet (name in type) |

To add a badge, put the official file from the Partners folder in Drive into `assets/partners/`, set `logo` (and `logoWidth` if it looks too big or small) in `partners.json`, and correct the sticker wording to the partner's approved tier name. OpenAI's social guidance allows the Select Partner badge on LinkedIn, used as provided.

## Step 2. The fact sheet

- Show `out/ai/fact-sheet.md` and `out/eng/fact-sheet.md` together, plus the three story answers as you'll use them. Every number says how it was counted.
- Read out the "missing" notes. The scripts never guess: no logs means no longest-prompt page.
- Ask the person to confirm or correct before writing anything.

## Step 3. Storyboard

Start from `out/ai/pages-draft.json` and `out/eng/pages-draft.json`. Polish the copy, resolve every `_todo`, and put the pages in this order. This is the full story (the tap-through link and the share cards); the video is cut from it automatically in Step 4.

1. `intro` ("Buckle up", with "Here's your <year> in AI, <first name>.")
2. `moment`: their first AI build (from the story answer) or first model call
3. AI usage: `bigNumber` tokens, `statement` novels, `hours` AI hours (if logs), `months` biggest month, `heatmap` busiest day by prompts (if logs), `weekday` best day of the week, `weekend` hardest weekend, `manners` please and thank you (if logs), `reveal` read to write ratio, `interlude`, `countdown` top models, then `gauge` loyal or juggler, `adopter` early adopter (if launch dates are filled in), `retry` most frustrating moment (if logs) (opens with "Let's look at your model mix"; each model is announced over a full-screen band scene with a crew character), `reveal` longest prompt (if logs), one `statement` (cache or night share)
4. Engineering: `counter` contributions, `bigNumber` commits (use a different `numberStyle` from the token page), `statement` pull requests, `reveal` streak, `mix` languages
5. `partners`: ES's partnerships this year (always included, see "Partnerships")
6. Moments: `statement` favorite moment, `cover` proudest build, `statement` cost win (if there is one)
7. Close: `marquee` (rows of crew characters streaming across while three plain phrases about their habits appear in the big wide type, one with their own number, ending on "Your model personality is..."), `crewReveal` (their character pops out of a glowing laptop, then the name lands), `summary`, `finale`

Summary card: lists "Top models" and "Top languages"; stats "Tokens processed" and "Commits" (or "Model personality"). Finale numbers: their headline totals.

Rules:

- **Mix of backgrounds:** mostly dark (Green Ink). About one page in four is Mint (`"theme": "mint"`), never two Mint pages in a row. Good Mint pages are `statement`, `collage` and `reveal`.
- **Backgrounds:** like Spotify's, the bands are big: thick stacks of bright stripes with dark gaps, filling roughly the top and bottom third of the screen. Vary `bg` from page to page (`bands`, `swoosh`, `corner`, `full`, `top`, `low`, `calm`), and pick it to keep text clear: `bands`, `swoosh` and `corner` suit centered text; use `top` when the page has content low on the screen (lists, mixes) and `low` when content sits high (reveal answers). Use `glow` behind characters. Check the preview for any band crossing text. Never add ring or arc patterns: ES has retired the tree rings.
- **Type:** like Spotify, almost everything is set in one very wide, heavy face (Anybody at full width, the `extended` voice), and every line of text on a page shares one color. Leave `voice` and `numberStyle` unset on most pages. Use an alternative on at most two or three pages, as a deliberate surprise (see the tables below).
- **Text color per page:** the template rotates Mint, Fashion White and a pale mint across dark pages. Set `color` to force one. A secondary color (`coral`, `tangerine`, `violet`, `sky`) may be the text color on at most two dark pages, never a background.
- **Now playing pill:** set `playing` (for example `"Claude Sonnet · Claude"`) on `moment`, `list`, `topList`, `mix`, `cover`, `crate` or `reveal` pages to show it in place of the logo. The model countdown never shows it.
- **Accent words:** wrap one or two words per headline in asterisks (`"You wrote a *lot* of code"`) to switch them to the italic serif. Use it on the word that carries the joke, never on every line.
- **No client names, anywhere.** Check every page before building (see "Rules that are never broken").
- **Copy:** second person, short, warm and a little funny, in the Spotify rhythm: a setup line, then the number, then a quip. Follow the ES voice and avoid-list in the es-brand-kit skill, if it's available. No em dashes. Every number must come from a fact sheet.
- **Big number steps:** 3 to 5 eyebrow words that build to the final reaction, written for the stat.
- **Countdown order:** items run #3, #2, #1.

Show the storyboard as a numbered list (page type, theme, the lines on screen) and get the person's approval before building.

## Step 4. Build and check

```bash
python3 <skill>/scripts/build_story.py wrapped.json out/es-wrapped-<year>.html
python3 <skill>/scripts/render_outputs.py out/es-wrapped-<year>.html out --cards --preview
```

Look at `out/preview.png`, which has one frame of every page. Check that no text is cut off or overlapping, every line keeps clear space from the left and right edges (the template shrinks any line that comes within 96px of an edge, but a very long single word can still look cramped, so shorten it in the data), long names fit (shorten them in the data if not), the backgrounds vary and stay clear of text, and the summary matches the fact sheets. Fix and rebuild until it's clean, then render the video (about 6 to 8 minutes on a two-core machine):

```bash
python3 <skill>/scripts/build_story.py wrapped.json out/es-wrapped-highlights.html --highlights
python3 <skill>/scripts/render_outputs.py out/es-wrapped-highlights.html out --video
```

Every page plays at a relaxed pace (the story data can set `"pace"`; the default 0.85 runs everything about 15 percent slower than the raw timings, so each move gets an extra 200 to 500ms). A number always lands before the line under it appears, and big lines are fitted inside the side padding.

The video is always the highlights cut, about 95 seconds, because LinkedIn viewers drop off on long videos. It keeps 13 pages and plays some of them faster: intro, tokens (with the novels line merged in), AI hours, busiest day, hardest weekend, the model countdown, please and thank you, loyal or juggler, most frustrating moment, the personality drumroll and reveal, summary and finale. Pages missing from someone's story are simply skipped. The tap-through story and the share cards keep every page. Only make a full-length video if the person asks for one.

## Step 5. Deliver for LinkedIn

- **Video:** `out/es-wrapped.mp4` (1080x1920, with the ES Wrapped music). LinkedIn plays vertical video in the feed and on mobile, muted until the viewer taps for sound, so every page must still read without audio. Use `--no-music` only if someone asks for a silent copy.
- **Feed cards:** the 1080x1350 cards from `out/cards/feed/`, best as a carousel: intro, tokens, top model, model mix, commits, personality, summary. Offer the full set.
- **Web story:** if the session can publish artifacts, publish the built HTML as an artifact so the person has a private link to share when ready. Otherwise send the HTML file.
- Ask before uploading anything to Drive or posting anywhere.

## Type voices and number styles

The default voice is `extended` (Anybody at full width, weight 800, blur-in by word), which matches Spotify's face. The others are optional surprises:

| Voice | Headline face | How words come in |
|---|---|---|
| `extended` (default) | Anybody, very wide and heavy | each word blurs in and rises |
| `wide` | Unbounded, wide and round | blur in and rise |
| `tall` | Big Shoulders, tall condensed capitals | wipe up from a hidden line |
| `block` | Dela Gothic, heavy and blocky | each word pops in and overshoots |
| `soft` | Fraunces, a soft and wonky serif | each word tumbles in with a slight rotation |

| Number style | Look | Motion while counting |
|---|---|---|
| `extended` (default) | Anybody, very wide, Spotify's look | plain count-up |
| `wide` | Unbounded, letters spaced out | letters bounce and pull together |
| `outline` | Big Shoulders in outline | fills from the bottom like a tank, about half full at the end |
| `stretch` | Anybody | grows wider and heavier as the number climbs |
| `stack` | each digit on its own colored tile | tiles wobble, then settle |
| `block` | Dela Gothic with a 3D extruded shadow | the extrusion grows deeper |
| `serif` | Fraunces, soft serif | digits bounce and tilt, then settle |

## Brand rules that always apply

- The name is ES Consulting and the URL is esconsulting.io. No Acorn AI name, wordmark or rebrand mention.
- No client names, ever.
- Logos come only from `assets/logos`. They are never stretched, recolored, outlined or rotated. The template only fades and moves them.
- Colors: Green Ink, Mint, Fashion White and Forest Green lead. Forest Green is never a full-page background.
- Type: ES Wrapped is an approved exception to the Geist-only rule, so it can match Spotify's very wide face. Use only the fonts in `assets/fonts`. Geist stays the face for small text, labels and the footer. Other ES work stays on Geist.
- Text never touches the frame. Every line keeps at least 96px from the left and right edges of the 1080px frame. The template enforces this when it builds, so never override it with a fixed larger font size.
- The video and share cards have no back or sound buttons. Those only exist in the tap-through story, where back works.
- On the interlude page the crew are built as solid 3D characters: stacked layers give them thickness, a shine moves across the face as they turn, and a soft shadow sits on the ground under them. Keep this look when adding new floating crew.
- The personality reveal opens with a drumroll: the marquee rows of acorns speed up into a blur, then slow to a stop. The Reader pops out wearing half-moon reading glasses; the other four personalities keep their original crew art with no costume. Costumes use brand colors only.
- The crew characters can appear on any page where they fit. Keep them playful and use them sparingly outside the interlude, crew reveal and summary.
- Visuals should feel made by a person with taste: vary the pages, and don't fill every page with every effect.

## Adding or changing page types

New page types go in `assets/story-template.html` as a builder in the `T` object. A builder returns `{el, dur, update(t), cards}`, where `update(t)` sets every animated style from the page's local time in milliseconds. Never use CSS animations or timers: the video renderer seeks to exact times, so all motion must come from `t`. Add the type to `TYPES` in `build_story.py`, document it in both reference files, and add an example to `example-wrapped.json`.
