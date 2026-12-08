# wrapped.json: the data file

`scripts/build_story.py` turns this file into the story page. `assets/example-wrapped.json` has one of every page type (with made-up values, for testing only).

## Top level

| Field | Required | Meaning |
|---|---|---|
| `year` | yes | The year being wrapped, for example `2026` |
| `company` | yes | `"ES Consulting"` |
| `crew` | yes | The year's character: `lead`, `think`, `know`, `act`, `protect`, `measure` or `under-the-hood` |
| `pages` | yes | The pages, in order |

## Fields every page can have

| Field | Meaning |
|---|---|
| `type` | One of the page types below |
| `theme` | `dark` (default, Green Ink) or `mint` |
| `bg` | Background: `bands` (top and bottom), `swoosh` (diagonal), `corner`, `full`, `top` (top only), `low` (bottom only), `calm` (faint), `glow` (soft spotlight, for characters), `none` (plain) |
| `accent` | Optional text accent: `mint`, `white`, or one secondary (`coral`, `tangerine`, `violet`, `sky`) on at most two dark pages |
| `color` | Optional text color for the whole page: `mint`, `white`, `palemint`, or a secondary (`coral`, `tangerine`, `violet`, `sky`) on at most two dark pages. Rotated automatically when left out |
| `playing` | Optional "now playing" pill text that replaces the logo at the top, for example `"Energy · 5 projects"` |
| `voice` | Optional type voice. Default `extended` (Spotify's wide face). Alternatives: `wide`, `tall`, `block`, `soft` |
| `numberStyle` | Optional, on `counter`, `bigNumber` and `reveal`. Default `extended`. Alternatives: `wide`, `outline`, `stretch`, `stack`, `block`, `serif` |
| `duration` | Optional length in ms, to override the default |
| `image` | Where a page supports it: a path relative to the JSON file (jpg, png, webp). It gets embedded |

## Page types

`loader`: optional `line`. A percent count that blurs away. Use `"bg": "none"`.

`intro`: `headline`, `sub`. The emblem glows and blurs away first.

`counter`: `number`, `line`, `kicker`, optional `prefix` / `suffix` (for example `"$"`, `"+"`). The number keeps ticking slowly at the end, so use it for big running totals.

`moment`: `setup`, `date` (for example `"January 6"`), optional `time` (`"9:15 AM"`), optional `image`, `reveal`, `detail`.

`bigNumber`: `setup`, `setupSub`, `number`, `unit`, `steps` (3 to 5 eyebrow words, last one is the final reaction), optional `prefix`, `suffix`, `accent`.

`reveal`: `question`, `questionSub`, `answerLead`, `answer` (a number counts up; one or two words blur in), `answerNote`, optional `answerStyle: "quote"` for a longer text answer shown in quotes (for example the most-asked question).

`statement`: `line`, `sub`.

`ask`: an interactive question in a chat. `kind` (`guess`, `honest` or `pick`), `question`, `options` (2 to 4, each a string or `{ "label", "reaction" }`), `answer` (index of the true option), optional `right` and `wrong` (reactions when an option has none; `{you}` is replaced by the picked label), optional `skip` (reaction when the viewer taps past), optional `reveal` (text) or `revealNumber` with `revealSuffix`, `revealLead` and `revealNote`. Without a reveal, the next page is the reveal. The tap-through player waits at the options until the viewer answers; renders answer by themselves with `autoPick`, else `answer`. The video highlights cut leaves ask pages out. `make_wrapped.py` adds them from the fact sheet (see `scripts/questions.py`); `--no-questions` turns them off.

`list`: `title`, `items` (up to 5, each `{ "name" }`), optional `hint` (small line under #1, for example "Tap to see the projects").

`mix`: `title`, `items` (up to 6, each `{ "name", "value" }` where value is a percentage), optional `note` (for example "Share of all tokens"). Bars grow while the percentages count up.

`interlude`: `line`, `sub`, `crew` (list of 1 to 6 character names; with 2 or more they frame the line above and below; one name gives the solo version with no text, best on `"bg": "glow"`).

`countdown`: `intro`, `introSub`, `oneLabel`, `items` (exactly 3, in reveal order #3, #2, #1, each `{ "name", "by", "note", "image" }`), optional `crew` (3 character names to show when an item has no image).

`topList`: `title`, `items` (up to 5, each `{ "name", "detail", "image" }`).

`cover`: `title` (two or three words, for example "Our Top Projects"), `caption`, optional `button` (label only), optional `year`.

`collage`: optional `intro` (a lead-in line shown first), `title`, `sub` (for example "Tap to explore"), `cards` (up to 6, each `{ "label", "image" }`), optional `items` (ranked list under the pile, up to 5).

`partners`: `line` (default "4 partnerships shipped this year"), `sub` (default "Dig through the crate."). The partner list comes from `assets/partners/partners.json`, or a top-level `partners` list in the data file with the same fields (`name`, `label`, `logo` file name in `assets/partners/`, optional `logoWidth`).

`crate`: `line`, `sub`, `cards` (list of short labels, up to 8; the front card always shows the year).

`marquee`: `phrases` (three short, plain lines that build up to the personality, ideally one with the person's own number, for example "9 tokens in for every 1 out"), `phraseStyle` (default `clean`: big wide type with no box, blurring in and out; also `band`, `stack`, `kinetic`), `line` (the setup, default "Your model personality is..."). Three rows of crew characters stream across (right, left, right) while the phrases pop up one by one.

`crewReveal`: `crew`, `label` (small line on top, for example "Your 2026 character"), `title` (for example "The Builder"), `why` (two lines on why it fits, in the Spotify tone). The character pops out of a glowing laptop with light rays and sparks, then the title lands.

`summary`: `crew`, `lists` (two columns, each `{ "title", "items": [up to 5 strings] }`), `stats` (2 or 4, each `{ "label", "value" }`; value is short, like `"48,210"`), `footer` (defaults to ESCONSULTING.IO).

`finale`: `line`, `sub`, `numbers` (short strings that fall and pile up, like `"32 projects"`).

## Accent words

In any text, `*word*` switches that word to the page's accent face (an italic serif in most voices, condensed capitals in the `soft` voice). One or two per headline at most.

## Text rules the build checks

The build refuses em dashes, en dashes and double hyphens anywhere in the text, and refuses a countdown without exactly 3 items. It warns if more than half the pages are Mint.
