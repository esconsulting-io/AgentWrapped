#!/usr/bin/env python3
"""Build a self-contained ES Wrapped story page from a data file.

Usage:
  python3 build_story.py wrapped.json out/es-wrapped-2026.html               # full story (tap-through, share cards)
  python3 build_story.py wrapped.json out/es-wrapped-highlights.html --highlights   # about 90 seconds, for the video

Everything (fonts, logos, crew icons, images) is inlined so the HTML works
offline, can be published as an artifact, and can be rendered to video.
"""
import base64
import json, mimetypes, re, shutil, sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
ASSETS = SKILL / "assets"
CREW = ["lead", "think", "know", "act", "protect", "measure", "under-the-hood"]
TYPES = {"retry", "adopter", "gauge", "manners", "months", "weekday", "weekend", "heatmap", "hours", "loader", "cover", "mix", "partners", "marquee", "intro", "counter", "moment", "bigNumber", "reveal", "statement", "list", "interlude",
         "countdown", "topList", "collage", "crate", "crewReveal", "summary", "finale", "ask"}
BANNED = [("—", "em dash"), ("–", "en dash"), ("--", "double hyphen")]


def data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if path.suffix == ".woff2":
        mime = "font/woff2"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def svg_uri(svg: str) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def crew_variants(name: str) -> dict:
    src = (ASSETS / "crew" / f"{name}.svg").read_text(encoding="utf-8")
    # Light pages (Mint or white): the original artwork.
    light = src
    # Dark pages: the Forest acorn would vanish on Green Ink, so recolor (approved):
    # Forest -> Mint, Mint accents -> Fashion White, paper white stays, shadow darker.
    dark = (src.replace("#CCF664", "@@WHITE@@").replace("#12492E", "#CCF664")
               .replace("@@WHITE@@", "#F7F3EA")
               .replace('fill="#0E251B" opacity=".14"', 'fill="#000000" opacity=".35"'))
    # Solid variants for the 3D characters: no painted ground shadow (the page draws a real one).
    noshadow = lambda t: re.sub(r'<ellipse[^>]*opacity="\.(14|35)"[^>]*/>', "", t)
    return {"light": svg_uri(light), "dark": svg_uri(dark),
            "solidLight": svg_uri(noshadow(light)), "solidDark": svg_uri(noshadow(dark))}


def partner_list(data):
    """Partners for the partners page: from the data file if given, else assets/partners/partners.json.
    Logos are official badge files, embedded exactly as provided."""
    src = data.get("partners")
    if src is None:
        f = ASSETS / "partners" / "partners.json"
        src = json.loads(f.read_text(encoding="utf-8"))["partners"] if f.exists() else []
    out = []
    for p in src:
        logo = p.get("logo")
        path = ASSETS / "partners" / logo if logo else None
        mark = ASSETS / "partners" / p["mark"] if p.get("mark") else None
        out.append({"name": p["name"], "label": p.get("label", "Partner"), "logoWidth": p.get("logoWidth", 480),
                    "logo": data_uri(path) if path and path.exists() else None,
                    "mark": data_uri(mark) if mark and mark.exists() else None})
    return out


def walk_strings(obj, path="pages"):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k != "image":
                yield from walk_strings(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_strings(v, f"{path}[{i}]")


def inline_images(obj, base: Path, problems: list):
    if isinstance(obj, dict):
        for k, v in list(obj.items()):
            if k == "image" and isinstance(v, str) and v and not v.startswith("data:"):
                p = (base / v).expanduser()
                if p.exists():
                    obj[k] = data_uri(p)
                else:
                    problems.append(f"image not found: {v}")
                    obj[k] = ""
            else:
                inline_images(v, base, problems)
    elif isinstance(obj, list):
        for v in obj:
            inline_images(v, base, problems)


def remove_retired_content(story):
    """Clean up saved reports that still contain cache and management-style slides."""
    pages = []
    for page in story["pages"]:
        if page.get("_fact") in ("cache_share", "style"):
            continue
        if page.get("type") == "marquee" and page.get("line") == "Your management style is...":
            continue
        if page.get("type") == "summary" and page.get("stats"):
            page["stats"] = [stat for stat in page["stats"] if stat.get("label") != "Management style"]
        pages.append(page)
    story["pages"] = pages


# The highlights cut for the video: about 90 seconds. Page type -> playback speed. Only the first page of each
# type is kept (the token bigNumber, not the commits one). The full story and the share cards keep every page.
HIGHLIGHTS = [("intro", 1.6), ("bigNumber", 1.25), ("hours", 1.0), ("heatmap", 1.35), ("weekend", 1.2),
              ("countdown", 1.0), ("gauge", 1.3), ("retry", 1.25), ("manners", 1.2), ("marquee", 1.4),
              ("crewReveal", 1.35), ("summary", 1.3), ("finale", 1.5)]


def highlights(data):
    """Cut a full story down to the highlights, in story order, with the tokens and novels pages merged."""
    want = dict(HIGHLIGHTS); seen = set(); pages = []
    novels = next((p for p in data["pages"] if p.get("_fact") == "novels"), None)
    for p in data["pages"]:
        t = p.get("type")
        if t in want and t not in seen:
            seen.add(t); q = dict(p, speed=want[t])
            if t == "bigNumber" and novels:
                q["unit"] = "tokens, " + novels["line"].replace("That" + chr(39) + "s ", "")
            pages.append(q)
    return dict(data, pages=pages)


def ask_problems(p):
    """An ask page needs a question, two to four options and an answer that points at one of them.
    reveal or revealNumber is optional: without it the next page is the reveal."""
    out = []
    opts = p.get("options") or []
    if not str(p.get("question", "")).strip():
        out.append("ask needs a question")
    if not 2 <= len(opts) <= 4:
        out.append("ask needs 2 to 4 options")
    labels = [o.get("label") if isinstance(o, dict) else o for o in opts]
    if any(not isinstance(l, str) or not l.strip() for l in labels):
        out.append("every ask option needs a label")
    for key in ("answer", "autoPick"):
        v = p.get(key, 0 if key == "answer" else None)
        if v is not None and (not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < max(1, len(opts))):
            out.append(f"ask {key} must be the index of an option")
    if p.get("kind") not in (None, "guess", "honest", "pick"):
        out.append("ask kind must be guess, honest or pick")
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--web" in sys.argv and len(args) == 1:
        build_web(Path(args[0]))
        return
    if len(args) != 2:
        print(__doc__)
        sys.exit(1)
    src, out = Path(args[0]), Path(args[1])
    data = json.loads(src.read_text(encoding="utf-8"))
    if "pages" in data:
        remove_retired_content(data)
    if "--highlights" in sys.argv:
        data = highlights(data)
    problems, warnings = [], []

    for key in ("year", "company", "pages"):
        if key not in data:
            problems.append(f"missing top-level field: {key}")
    if data.get("crew") and data["crew"] not in CREW:
        problems.append(f"crew must be one of {CREW}")
    for i, p in enumerate(data.get("pages", [])):
        if p.get("type") not in TYPES:
            problems.append(f"page {i+1}: unknown type {p.get('type')!r}")
        if p.get("type") == "ask":
            problems += [f"page {i+1}: {m}" for m in ask_problems(p)]
        if p.get("type") == "countdown" and len(p.get("items", [])) != 3:
            problems.append(f"page {i+1}: countdown needs exactly 3 items (#3, #2, #1 in that order)")
        if p.get("voice") not in (None, "extended", "wide", "tall", "block", "soft"):
            problems.append(f"page {i+1}: voice must be extended, wide, tall, block or soft")
        if p.get("numberStyle") not in (None, "extended", "wide", "outline", "stretch", "stack", "block", "serif"):
            problems.append(f"page {i+1}: numberStyle must be extended, wide, outline, stretch, stack, block or serif")
        if p.get("color") not in (None, "mint", "white", "palemint", "coral", "tangerine", "violet", "sky"):
            problems.append(f"page {i+1}: color must be mint, white, palemint, coral, tangerine, violet or sky")
        if p.get("theme") not in (None, "dark", "mint"):
            problems.append(f"page {i+1}: theme must be dark or mint")
    sec = [p for p in data.get("pages", []) if p.get("color") in ("coral", "tangerine", "violet", "sky")]
    if len(sec) > 2:
        warnings.append("more than two pages use a secondary text color; the brand keeps secondaries sparing")
    themes = [p.get("theme", "dark") for p in data.get("pages", [])]
    for i, (a, b) in enumerate(zip(themes, themes[1:])):
        if a == b == "mint":
            warnings.append(f"pages {i+1} and {i+2} are both Mint; keep Mint pages apart")
    if themes.count("mint") > len(themes) // 2:
        warnings.append("more than half the pages are Mint; the agreed look is mostly dark with some Mint")

    for path, s in walk_strings(data):
        for ch, name in BANNED:
            if ch in s:
                problems.append(f"{path}: contains an {name}: {s!r}")

    inline_images(data, src.parent, problems)

    if problems:
        print("Cannot build:\n  - " + "\n  - ".join(problems))
        sys.exit(2)

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html(data, music=add_music(out)), encoding="utf-8")
    for w in warnings:
        print("warning:", w)
    print(f"built {out} ({out.stat().st_size // 1024} KB, {len(data['pages'])} pages)")


MUSIC = ASSETS / "music" / "es-wrapped-music.mp3"
MUSIC_NAME = "agentwrapped-music.mp3"


def add_music(out):
    """Copy the soundtrack next to a built page, which plays it from there. Returns its relative URL, or None."""
    if "--no-music" in sys.argv or not MUSIC.exists():
        return None
    dest = out.parent / MUSIC_NAME
    if not dest.exists() or dest.stat().st_size != MUSIC.stat().st_size:
        shutil.copyfile(MUSIC, dest)
    return MUSIC_NAME


def render_html(data, web=False, music=None):
    """The self-contained story page. With web=True the story data is left out: web/share.js builds it in the
    browser from the share code after #, then runs the player."""
    assets = {
        "logoInk": svg_uri((ASSETS / "logos" / "es-logo-on-ink.svg").read_text(encoding="utf-8")),
        "logoPaper": svg_uri((ASSETS / "logos" / "es-logo-on-paper.svg").read_text(encoding="utf-8")),
        "crew": {c: crew_variants(c) for c in CREW},
        "partners": partner_list(data),
        "music": music,
    }
    F = ASSETS / "fonts"
    faces = [  # family, file, weight range, extra descriptors
        ("Geist", "Geist-Variable.woff2", "100 900", ""),
        ("Geist Mono", "GeistMono-Variable.woff2", "100 900", ""),
        ("Unbounded", "Unbounded-Variable.woff2", "200 900", ""),
        ("Anybody", "Anybody-Variable.woff2", "100 900", "font-stretch:50% 150%;"),
        ("Big Shoulders", "BigShouldersDisplay-Variable.woff2", "100 900", ""),
        ("Dela Gothic", "DelaGothicOne-Regular.woff2", "400", ""),
        ("Fraunces", "Fraunces-Variable.woff2", "100 900", ""),
        ("Instrument Serif", "InstrumentSerif-Regular.woff2", "400", "font-style:normal;"),
        ("Instrument Serif", "InstrumentSerif-Italic.woff2", "400", "font-style:italic;"),
    ]
    fonts = "".join(
        "@font-face{font-family:'%s';src:url(%s) format('woff2');font-weight:%s;%sfont-display:block}"
        % (fam, data_uri(F / f), w, extra) for fam, f, w, extra in faces)
    html = (ASSETS / "story-template.html").read_text(encoding="utf-8")
    title = "AgentWrapped" if web else f"{data['company']} Wrapped {data['year']}"
    html = html.replace("__TITLE__", title)
    html = html.replace("/*__FONTS__*/", fonts)
    html = html.replace("/*__ASSETS__*/null", json.dumps(assets))
    if not web:
        return html.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    html = html.replace("<body>", '<body class="aw-web">', 1)
    html = html.replace("/*__DATA__*/null", "window.__AW_DATA")
    if html.count("<script>") != 2:
        raise SystemExit("story-template.html: expected two <script> blocks for the web player")
    html = html.replace("<script>", '<script type="text/x-agentwrapped" class="aw-main">')
    web_assets = SKILL / "web"
    share = (web_assets / "share.js").read_text(encoding="utf-8").replace("</", "<\\/")
    landing = (web_assets / "landing.html").read_text(encoding="utf-8").replace("__ES_LOGO_ON_INK__", assets["logoInk"])
    icons = web_assets / "icons"
    for agent in ("claude", "codex", "cursor"):
        landing = landing.replace(f"__{agent.upper()}_ICON__", data_uri(icons / f"{agent}.svg"))
    notice = (icons / "LICENSE").read_text(encoding="utf-8")
    return html.replace("</body>", f'<!-- {notice}-->\n<template id="aw-landing">\n{landing}</template>\n<script>\n{share}\n</script>\n</body>', 1)


def build_web(out):
    """web/: the static share player. Host the one file anywhere; links look like <url>#W26.xxxx"""
    out.parent.mkdir(parents=True, exist_ok=True)
    html = render_html({"year": 0, "company": "AgentWrapped", "pages": []}, web=True, music=add_music(out))
    out.write_text(html, encoding="utf-8")
    print(f"built share player {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
