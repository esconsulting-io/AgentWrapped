#!/usr/bin/env python3
"""Render a built ES Wrapped story into a vertical video with the ES Wrapped music, and share cards.

Usage:
  python3 render_outputs.py story.html out_dir [--video] [--cards] [--fps 30] [--preview] [--music file.mp3 | --no-music]

  --video    1080x1920 H.264 MP4 with music (out_dir/es-wrapped.mp4). The track is assets/music/es-wrapped-music.mp3;
             it loops if the story is longer, fades in briefly and fades out over the last 2.5 seconds
  --cards    PNG share cards for every page, in two sizes:
             out_dir/cards/story/*.png  (1080x1920, Instagram/LinkedIn stories)
             out_dir/cards/feed/*.png   (1080x1350, LinkedIn and Instagram feed)
  --preview  quick check: one contact sheet of every card (out_dir/preview.png)

With no flags it does --video --cards --preview.
Needs: playwright (Chromium) and ffmpeg.
"""
import argparse, os, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from playwright.sync_api import sync_playwright


def launch(p):
    # Partial raster updates can leave stale text strokes between captured frames.
    args = ["--disable-partial-raster"]
    try:
        return p.chromium.launch(args=args)
    except Exception:
        return p.chromium.launch(channel="chrome", args=args)


def open_page(browser, html: Path, fmt: str):
    h = 1920 if fmt == "story" else 1350
    page = browser.new_page(viewport={"width": 1080, "height": h}, device_scale_factor=1)
    page.goto(f"{html.resolve().as_uri()}?render=1&format={fmt}")
    page.wait_for_function("window.__ES && window.__ES.ready")
    page.evaluate("window.__ES.ready")
    return page


def seek(page, ms):
    page.evaluate(f"window.__ES.seek({ms})")


def render_cards(browser, html, out):
    files = []
    for fmt in ("story", "feed"):
        page = open_page(browser, html, fmt)
        page.evaluate("window.__ES.setCardMode(true)")
        d = out / "cards" / fmt
        d.mkdir(parents=True, exist_ok=True)
        for c in page.evaluate("window.__ES.cards()"):
            seek(page, c["time"])
            f = d / f"{c['name']}.png"
            page.screenshot(path=str(f))
            files.append(f)
        page.close()
    return files


def _video_chunk(args):
    html, seg, fps, start, end = args
    with sync_playwright() as p:
        browser = launch(p)
        page = open_page(browser, Path(html), "story")
        ff = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", seg],
            stdin=subprocess.PIPE)
        for i in range(start, end):
            seek(page, i * 1000 / fps)
            ff.stdin.write(page.screenshot(type="jpeg", quality=92))
            if (i - start) % (fps * 15) == 0:
                print(f"  frames {start}-{end}: at {i}", flush=True)
        ff.stdin.close()
        ff.wait()
        browser.close()
    return seg


MUSIC = Path(__file__).resolve().parent.parent / "assets" / "music" / "es-wrapped-music.mp3"


def add_music(mp4, music, seconds):
    """Lay the music under the video: loop it if needed, trim to the video, fade in and out."""
    tmp = mp4.with_name("es-wrapped-music.tmp.mp4")
    fo = max(0.0, seconds - 2.5)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp4), "-stream_loop", "-1", "-i", str(music),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-af", f"afade=t=in:d=0.3,afade=t=out:st={fo:.2f}:d=2.5,volume=0.9", "-t", f"{seconds:.3f}",
                    "-movflags", "+faststart", str(tmp)], check=True)
    tmp.replace(mp4)


def render_video(browser, html, out, fps, workers, music=None):
    page = open_page(browser, html, "story")
    total = page.evaluate("window.__ES.total()")
    page.close()
    n = int(total / 1000 * fps)
    tmp = out / "_segments"
    tmp.mkdir(exist_ok=True)
    bounds = [round(n * k / workers) for k in range(workers + 1)]
    jobs = [(str(html.resolve()), str(tmp / f"seg{k}.mp4"), fps, bounds[k], bounds[k + 1]) for k in range(workers)]
    t0 = time.time()
    with ProcessPoolExecutor(workers) as ex:
        segs = list(ex.map(_video_chunk, jobs))
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{Path(s).resolve()}'\n" for s in segs))
    mp4 = out / "es-wrapped.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                    "-movflags", "+faststart", str(mp4)], check=True)
    for s in segs:
        Path(s).unlink()
    lst.unlink()
    tmp.rmdir()
    if music:
        add_music(mp4, Path(music), n / fps)
        print(f"  music: {Path(music).name}")
    print(f"  {n} frames in {time.time() - t0:.0f}s")
    return mp4


def contact_sheet(out):
    imgs = sorted((out / "cards" / "story").glob("*.png"))
    if not imgs:
        return None
    sheet = out / "preview.png"
    cols = 6
    inputs = []
    for f in imgs:
        inputs += ["-i", str(f)]
    n = len(imgs)
    rows = (n + cols - 1) // cols
    filt = "".join(f"[{i}:v]scale=270:480[s{i}];" for i in range(n))
    layout = "|".join(f"{(i % cols) * 270}_{(i // cols) * 480}" for i in range(n))
    filt += "".join(f"[s{i}]" for i in range(n)) + f"xstack=inputs={n}:layout={layout}:fill=black"
    if n == 1:
        filt = "[0:v]scale=270:480"
    subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", filt, "-frames:v", "1", str(sheet)], check=True)
    return sheet


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("out")
    ap.add_argument("--video", action="store_true")
    ap.add_argument("--cards", action="store_true")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--workers", type=int, default=max(1, min(4, os.cpu_count() or 1)))
    ap.add_argument("--music", default=str(MUSIC), help="audio file to put under the video (default: the ES Wrapped track)")
    ap.add_argument("--no-music", action="store_true", help="render a silent video")
    a = ap.parse_args()
    if not (a.video or a.cards or a.preview):
        a.video = a.cards = a.preview = True
    html, out = Path(a.html), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = launch(p)
        if a.cards or a.preview:
            files = render_cards(browser, html, out)
            print(f"cards: {len(files)} files in {out / 'cards'}")
        if a.preview:
            print("preview:", contact_sheet(out))
        if a.video:
            print("video:", render_video(browser, html, out, a.fps, a.workers, None if a.no_music or not Path(a.music).exists() else a.music))
        browser.close()


if __name__ == "__main__":
    main()
