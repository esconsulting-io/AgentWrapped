# Spotify 2026 Wrapped: page by page breakdown, and how ES Wrapped copies it

This is the study behind the skill. It comes from a frame-by-frame pass over a screen recording of a full 2026 Wrapped run: 2 minutes 22 seconds, iPhone portrait (1206 by 2622), recorded December 3, 2026. Timestamps below are from that recording.

We copy the structure, layout, type treatment, pacing and motion. We do not copy Spotify's logo, artwork, photos, 3D objects, music or exact illustrations. ES uses its own colors, logo, acorn crew and copy.

## 1. The frame every page shares

**What Spotify does**

- **Format:** portrait 9:16, full screen, near-black base.
- **Background:** heavily blurred color bands that drift slowly and never stop. Three families appear: concentric arcs at the top and bottom (most common), diagonal swooshes from a corner, and full-screen soft glows (purple behind the 3D objects). The colors are saturated and chromatic: red, green and blue fringes on every band.
- **Grain:** a fine film grain over everything.
- **Top bar:** a back chevron in a dark translucent circle on the left, the logo in the center, and a speaker (mute) button in a matching circle on the right. On song pages the logo is replaced by a "now playing" pill: a dark translucent capsule with three animated equalizer bars and "Song · Artist".
- **Bottom while a page plays:** a thin white progress line across the bottom.
- **Bottom when a page has finished:** the progress line disappears and a "Next" label over a down-arrow circle fades in on the left. A white "Share this story" pill appears in the center on shareable pages, and list pages get a round "TOP 20" badge on the right.
- **Type:** one very wide, heavy grotesk for almost everything: headlines, numbers, list names and labels. Body lines use a plain semibold sans in the same color. All text is centered. Headlines are modest in size (about 7% of the screen width); numbers are huge.
- **Color:** each page has one text color (lime, teal, violet, coral, amber), used for every line on that page. The color matches the page's bands.
- **Text entrance:** lines start blurred and faint and sharpen into place. Paragraphs arrive a beat after headlines.
- **Page change:** the next page pushes up from below, often with the old background panel visibly sliding off the top.

**ES Wrapped version**

- Same frame and chrome: back and mute circles, the ES logo centered (ink on dark, paper on Mint), a now-playing pill driven by the `playing` field, a progress line, then Next, Share and the TOP badge when the page finishes. In the video and share cards the interactive buttons (Next, Share, badge) are hidden. The video keeps the back and mute circles because they are part of the look.
- Type: Anybody at full width and weight 800 (`extended`) is the match for Spotify's wide face. Geist semibold is the body face. Alternative voices exist for one or two surprise pages.
- Color: one text color per page, rotated through Mint, Fashion White and a pale mint. A secondary may be used on at most two pages.
- Backgrounds: Spotify-scale bands, each a thick stack of separate stripes (Forest, Mint, Fashion White, pale mint, with dark gaps between them), blurred and drifting, filling about a third of the screen at the top, bottom or a corner. Plus a soft spotlight `glow`. **No concentric arcs or rings.** Spotify's arcs read as the retired ES tree rings in green, so ES uses ribbons and swooshes instead.

## 2. Page types, in Spotify's order

### 2.1 Loader (`loader`), 0:07 to 0:13

Spotify: a dark, empty screen with a percent count in the wide face, in lime: 33%, 58%, 75%, then 100%, which blurs out and grows slightly. The count jumps in steps rather than ticking.

ES: the same percent count in Mint on Green Ink, with no background bands (`"bg": "none"`).

### 2.2 Intro (`intro`), 0:31 to 0:35

Spotify: the logo appears as a glowing gradient sphere between the bands, swells, blurs and fades. Then "Buckle up" alone, small and centered, in violet.

ES: the ES emblem in Mint with a soft glow (never rotated or recolored), which swells, blurs and fades. Then the headline alone.

### 2.3 Counter (`counter`), 0:37 to 0:44

Spotify: a slowly spinning globe made of blurred green and blue. It dims behind the text. The number (255,002,571) ticks upward and never stops, with "people have opened their Wrapped." and "You're next." under it, all in violet.

ES: a spinning globe made of dots (generic, with continents from a noise pattern) in Forest and Mint. It dims, and the number counts in and keeps ticking.

### 2.4 Moment (`moment`), 0:44 to 0:51

Spotify: a full-bleed album photo. "Let's start at the very beginning", then "January 1" and "12:00 AM" in large type in the lower third. The time rolls like an odometer to "9:48 AM". The photo then shrinks into a square card near the top with a chromatic glow around it, and the text below resolves into three lines: "On January 1 at 9:48 AM" (small), "The first song you played in 2026" (medium) and "The Tide Is High by Atomic Kitten" (large). The now-playing pill appears. Share this story.

ES: the same sequence. Without a photo, the card shows ribbons and the year's crew character. The halo is a slow-turning Mint, Forest and Fashion White glow.

### 2.5 Big number (`bigNumber`), 0:51 to 1:06

Spotify: "You listened a lot this year" with "We kept a tally." under it. That clears, then the number counts up: 29, 493, 1,958, 10,000, 50,000, 59,410, 62,088. The small word above it steps through "Nice", "Good job", "Bravo", "Stupendous" and "Wow wow wow wow", and the whole block changes color with each step: grey, teal, violet, lime, amber. The final number glows.

ES: identical structure, with color steps through Fashion White, pale mint and Mint. The eyebrow words are written for the stat.

### 2.6 Reveal (`reveal`), 1:06 to 1:14

Spotify: "New year, new listening age? Let's find out." Then the answer page: "You got so much older" at the top, then a huge number that counts up fast (11, 76, 77) in violet, then a paragraph ("Your wisdom overfloweth..."). The now-playing pill appears and Share this story shows.

ES: the same. A numeric answer counts up fast and a text answer blurs in.

### 2.7 Statement (`statement`), 1:14 to 1:20

Spotify: "You jumped between 222 genres" with "Your calves must be sore." under it, in coral, with a big diagonal swoosh.

ES: the same layout. A good place for a Mint page.

### 2.8 Ranked list (`list`), 1:20 to 1:26

Spotify: "Your top genres" (small, colored). Then five rows with thin divider lines: the number, the name in the wide face, an animated equalizer on row 1 with "Tap to change tracks" under it, and a play triangle on rows 2 to 5. The rows blur in one after another. The now-playing pill shows, and Share appears when the page finishes.

ES: the same, with `hint` as the small line under row 1.

### 2.9 Object interlude (`interlude`), 1:26 to 1:32

Spotify: shiny 3D objects (a heart cube, binoculars, a padlock at the top; a clover, cherries and a potion at the bottom) frame "You and your music had chemistry / So, what's your sound status?". Then a single heart box rotates alone in a purple glow and opens to reveal a padlock.

ES: crew characters frame the line, three above and three below, bobbing and turning in 3D. A second, solo interlude shows one character in a glow (`"bg": "glow"`), turning slowly.

### 2.10 Status reveal (`crewReveal`), 1:33 to 1:37

Spotify: "Your sound status" (small), "Open Relationship" (large), the padlock in the middle in a soft glow, then a two-line paragraph at the bottom ("Why commit to one sound when...").

ES: "Your 2026 character" (small), the character's name (large, for example "The Builder"), the characters spinning like a slot machine before landing on the year's character in a glow, and a paragraph on why it fits. In the ES story this page sits near the end, where it sets up the summary.

### 2.11 Countdown (`countdown`), 1:37 to 1:54

Spotify: "1,902 songs kept you company. / But one rose above them all. Cue the countdown." Then a sparse, irregular wall of tiny dim album covers (many gaps). A cluster near the center brightens and drifts inward, and one cover gets a white outline. It grows into a centered square, holds for a beat, then fills the screen as a video. "#3", the title (large), the artist and a note fade in one after another in the lower third, and the now-playing pill switches to the song. This repeats for #2 and, with a longer build, #1, labelled "Your top song".

ES: the same three stages: sparse tiles, a centered square, then full bleed. Without images, the full-bleed panel shows a crew character on Forest.

### 2.12 Top list with art (`topList`), 1:54 to 2:00

Spotify: "Your top songs", then five rows, each with a number, square cover art, the title in the page color and the artist under it. The covers flip in one by one. There is a TOP 20 badge.

ES: the same, with colored squares (or images) for art.

### 2.13 Cover (`cover`), 2:00 to 2:04

Spotify: a square playlist cover made of type: the logo in the corner, "Your Top Songs" in the wide face, and a giant slanted "2026" over chromatic art. Under it: "Tada, all your favorite songs in one playlist" and an "Add to Your Library" pill.

ES: a square card with ribbon art, the ES emblem, a two-line title, a giant slanted outlined year, a caption and a pill (label only).

### 2.14 Collage (`collage`), 2:04 to 2:12

Spotify: "Speaking of playlists, you listened to 98 of them" on a full band page. Then "Your top playlists / Tap to explore", five covers overlapping straight (barely rotated), and a centered numbered list under them. There is a TOP 20 badge.

ES: the same. The cards drop in with a small bounce.

### 2.15 Crate (`crate`), 2:13 to 2:20

Spotify: a stack of sleeves with a record showing "2026", "You played 10 albums / Dig through your crate to find your number one.", "Swipe to browse", then the sleeves flip past.

ES: the same. The disc is a plain circle with a glow, with no grooves, so it doesn't read as rings. In an ES Wrapped this slot is the `partners` page: the sleeves hold ES's official partner badges, each with a crew character peeking over the edge and a tier sticker, confetti bursts as each one reaches the front, and the page ends with every badge fanned out.

### 2.16 Summary card (`summary`), seen at 0:03 ("Revisit your Wrapped")

Spotify: a dark card with a square photo inside a chromatic frame. Below it are two columns ("Top Artists" and "Top Songs", 1 to 5 each), then two stats ("Minutes Listened 62,088", "Top Genre Acoustic Country") in the large colored face, then the logo and "SPOTIFY.COM/WRAPPED" at the bottom.

ES: the same layout, with ribbon art and the crew character in the frame, two top-5 columns, two or four stats, the emblem and "ESCONSULTING.IO".

### 2.17 Mix (`mix`), ES only

Not in Spotify's 2026 run. It is built in Spotify's style for shares such as the model mix: the title in the wide face, then one row per item with the name, a percentage that counts up and a bar that grows, staggered.

### 2.18 Finale (`finale`), ES only

The recording ends before Spotify's ending, so ES closes its own way: the year's numbers fall and pile up like acorns, the pile glows, and the logo rises with a closing line.

## 3. Motion vocabulary

- **Blur-in:** text starts blurred and transparent and sharpens into place. Almost every line uses it.
- **Count-up with easing:** a number climbs fast through small values, then slows into the final value.
- **Eyebrow swap:** the small word above a number changes as the number climbs.
- **Color stepping:** the text color changes in steps while a number counts.
- **Odometer roll:** digits scroll vertically and land one column at a time.
- **Stagger:** items appear one after another with a fixed gap.
- **Scale to full bleed:** a tile grows into a centered square, then fills the screen.
- **Cluster light-up:** in a grid of dim tiles, the tiles near one point brighten and drift toward it.
- **Ambient motion:** the background never stops moving.
- **Hold:** after the motion, nothing moves so the viewer can read. The UI (Next, Share) appears during the hold.
- **Vertical page push:** the next page pushes the current one up and out.
- **Slot spin:** a strip of options spins, blurs, slows and lands on one.

## 4. Pacing (template defaults)

| Page type | Default length |
|---|---|
| loader | 4.2 s |
| intro | 5.2 s |
| counter | 6 s |
| moment | 7.8 s |
| bigNumber | 9.2 s |
| reveal | 8 s |
| statement | 4.8 s |
| list | 6.4 s |
| interlude | 5.4 s (solo 3.6 s) |
| countdown | 21.4 s (intro, #3, #2, #1) |
| topList | 6.6 s |
| cover | 5.8 s |
| collage | 7.8 s |
| crate | 6.4 s and up |
| crewReveal | 7.6 s |
| summary | 6.6 s |
| finale | 7.6 s |

A full story of 15 to 18 pages runs about 2 minutes, the same length as Spotify's.

## ask (interactive question)

**What it does in the story:** turns a number into a game. Before a big reveal, the story asks the viewer to guess, to be honest about a habit, or to pick between their own models. The next page is the answer.

**On screen:** the acorn's name at the top left, then the question typing itself out in Geist Mono inside a soft bubble. Two to four answer pills slide up. The story pauses here until the viewer taps one (or taps past it). The chosen pill pops in as the viewer's own bubble on the right, the acorn types a reaction written for that choice, and then, if the page has a reveal, the real number counts up below.

**Rules:** every option comes from a fact. Wrong guesses are ballparks a factor of ten apart and are never stated as facts. Honest questions are bucketed from the fact sheet (stop presses per prompt, share of polite prompts). Ask pages stay out of the video; the cards show the auto-answered state.

