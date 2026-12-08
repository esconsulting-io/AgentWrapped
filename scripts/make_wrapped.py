#!/usr/bin/env python3
"""Collect local agent usage, build a personal story, and optionally render it."""
import argparse
import copy
from datetime import datetime
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import shutil

HERE = Path(__file__).resolve().parent
PROVIDERS = {'claude': 'claude', 'codex': 'openai', 'cursor': 'cursor', 'grok': 'grok'}


def read_json(path):
    return json.loads(path.read_text())


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


def local_timezone():
    zone = os.path.realpath('/etc/localtime')
    return zone.split('zoneinfo/', 1)[1] if 'zoneinfo/' in zone else os.environ.get('TZ', 'UTC')


def weekly_hours(value):
    n = float(value)
    if not math.isfinite(n) or not 0 <= n <= 168:
        raise argparse.ArgumentTypeError('hours per week must be between 0 and 168')
    return n


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--name', help='first name for the story; otherwise inferred locally')
    ap.add_argument('--year', type=int, default=datetime.now().year)
    ap.add_argument('--tz', default=local_timezone(), help='IANA time zone')
    ap.add_argument('--out', type=Path, default=Path('out'))
    ap.add_argument('--cursor-csv', type=Path, help='Cursor usage CSV you exported')
    ap.add_argument('--cursor-browser', action='store_true', help='explicitly open the Cursor browser export')
    ap.add_argument('--cursor-note', help='note about the date or coverage of a supplied Cursor export')
    ap.add_argument('--hours-per-week', type=weekly_hours, help='your weekly estimate; records its source in the fact sheet')
    ap.add_argument('--remember', action='store_true', help='opt in to the local ~/.es-wrapped token ledger')
    ap.add_argument('--no-partners', action='store_true')
    ap.add_argument('--no-music', action='store_true')
    ap.add_argument('--no-video', action='store_true', help='render cards and preview only')
    ap.add_argument('--no-render', action='store_true', help='build HTML only; no Playwright or FFmpeg needed')
    ap.add_argument('--rebuild', action='store_true', help='use the existing story and facts, without collecting logs again')
    return ap.parse_args(argv)


def ready(page):
    return not page.get('_todo') and 'STORY NEEDED' not in json.dumps(page)


def add_manners(ai, facts, records):
    prompts = [r for r in records if r.get('kind') == 'prompt']
    please = sum(r.get('please', 0) for r in prompts)
    thanks = sum(r.get('thanks', 0) for r in prompts)
    if please + thanks < 10 or any(p['type'] == 'manners' for p in ai['pages']):
        return
    page = dict(type='manners', please=please, thanks=thanks, bg='rich', _fact='manners')
    index = next((i for i, p in enumerate(ai['pages']) if p.get('_fact') == 'read_write_ratio'), 4)
    ai['pages'].insert(index, page)
    facts['facts']['manners'] = dict(label='Please and thank you', value=please + thanks,
        please=please, thanks=thanks, display=f'{please:,} pleases and {thanks:,} thank yous',
        how='Sum of per-prompt please and thanks flags in the local request log; no prompt text stored',
        page='manners', public=True, approximate=False)
    facts['missing'] = [m for m in facts.get('missing', []) if not m.startswith('Please and thank you:')]


def apply_hours(story, facts, hours):
    if hours is None:
        return
    old = copy.deepcopy(facts['facts'].get('ai_hours', {}))
    original = old.get('original_log_estimate', old)
    facts['facts']['ai_hours'] = dict(label='Hours with AI per week', value=hours, per_week=hours,
        display=f'about {hours:g} hours a week (user-provided estimate)',
        how='Weekly estimate supplied by the person; original log-derived estimate retained in facts JSON',
        source='User-provided estimate', original_log_estimate=original,
        page='hours', public=True, approximate=True)
    hours_pages = [p for p in story['pages'] if p['type'] == 'hours']
    if hours_pages:
        for page in hours_pages:
            page['hoursPerWeek'] = hours
    else:
        story['pages'].insert(2, dict(type='hours', style='flip', hoursPerWeek=hours,
            kicker='Every week you spent about', unit='hours a week with AI', bg='rich', _fact='ai_hours'))


def assemble_story(ai, local, local_facts, name, partners=True):
    story = copy.deepcopy(ai)
    story['pages'] = [p for p in story['pages'] if ready(p)]
    intro = next(p for p in story['pages'] if p['type'] == 'intro')
    intro['sub'] = f"Here's your {story['year']} in AI" + (f', {name}.' if name else '.')
    habits = [copy.deepcopy(p) for p in local['pages'] if ready(p) and
              p['type'] not in ('marquee', 'crewReveal', 'pilled')]
    score = local_facts['facts'].get('pilled')
    if score:
        habits.append(dict(type='bigNumber', number=score['value'], setup='How AI-pilled are you?',
            unit='out of 100', setupSub=score['display'], bg='rich', _fact='pilled'))
    index = next((i for i, p in enumerate(story['pages']) if p['type'] == 'marquee'), len(story['pages']) - 2)
    story['pages'][index:index] = habits + ([{'type': 'partners'}] if partners else [])
    for prev, cur in zip(story['pages'], story['pages'][1:]):
        if prev.get('theme') == cur.get('theme') == 'mint':
            cur.pop('theme', None)
    return story


def fact_sheet(local, ai):
    lines = [f"# AgentWrapped facts, {ai['year']}", '']
    for heading, data in [('Local agents', local), ('AI usage', ai)]:
        lines += [f'## {heading}', '', '| Fact | Value | How counted |', '|---|---|---|']
        for f in data['facts'].values():
            values = (f['label'], f['display'], f['how'])
            lines.append('| ' + ' | '.join(str(v).replace('|', '\\|') for v in values) + ' |')
        lines += ['', '### Notes', ''] + ['- ' + n for n in data.get('notes', [])]
        if data.get('missing'):
            lines += ['', '### Unavailable data', ''] + ['- ' + m for m in data['missing']]
        lines.append('')
    return '\n'.join(lines)


def main(argv=None):
    args = parse_args(argv)
    if not args.no_render and (importlib.util.find_spec('playwright') is None or shutil.which('ffmpeg') is None):
        raise SystemExit('Rendering needs Playwright, Chromium and FFmpeg. Follow README.md or use --no-render.')
    out = args.out.expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    run = lambda *cmd: subprocess.run(list(map(str, cmd)), check=True)
    if args.rebuild:
        story = read_json(out / 'wrapped.json')
        local_facts = read_json(out / 'local/facts.json')
        ai_facts = read_json(out / 'ai/facts.json')
        if args.name:
            raise SystemExit('For a name change, recollect with --name; --rebuild preserves the saved story and share-code identity.')
    else:
        collect = [sys.executable, HERE / 'wrapped_local.py', 'collect', '--year', args.year,
                   '--tz', args.tz, '--out', out / 'local']
        if args.name:
            collect += ['--name', args.name]
        if args.cursor_csv:
            collect += ['--cursor-csv', args.cursor_csv.expanduser().resolve()]
        elif args.cursor_browser:
            collect += ['--cursor']
        if not args.remember:
            collect += ['--no-remember']
        run(*collect)
        usage = []
        for path in sorted((out / 'local').glob('usage-*.jsonl')):
            usage += ['--usage', PROVIDERS[path.stem.split('-', 1)[1]] + ':' + str(path)]
        run(sys.executable, HERE / 'ai_usage.py', '--year', args.year, '--tz', args.tz,
            '--out', out / 'ai', '--logs', out / 'local/requests.jsonl', *usage)
        ai = read_json(out / 'ai/pages-draft.json')
        ai_facts = read_json(out / 'ai/facts.json')
        local_facts = read_json(out / 'local/facts.json')
        records = [json.loads(s) for s in (out / 'local/requests.jsonl').read_text().splitlines() if s.strip()]
        add_manners(ai, ai_facts, records)
        story = assemble_story(ai, read_json(out / 'local/pages-draft.json'), local_facts,
                               local_facts.get('name'), not args.no_partners)
    if args.cursor_note and args.cursor_note not in local_facts['notes']:
        local_facts['notes'].append(args.cursor_note)
    apply_hours(story, ai_facts, args.hours_per_week)
    write_json(out / 'wrapped.json', story)
    write_json(out / 'local/facts.json', local_facts)
    write_json(out / 'ai/facts.json', ai_facts)
    (out / 'fact-sheet.md').write_text(fact_sheet(local_facts, ai_facts))
    full = out / f"agentwrapped-{story['year']}.html"
    short = out / f"agentwrapped-{story['year']}-highlights.html"
    run(sys.executable, HERE / 'build_story.py', out / 'wrapped.json', full)
    run(sys.executable, HERE / 'build_story.py', out / 'wrapped.json', short, '--highlights')
    if not args.no_render:
        # Keep cards from previous builds out of the current contact sheet.
        expected = {f'{i+1:02d}-{p["type"]}.png' for i, p in enumerate(story['pages'])}
        for fmt in ('story', 'feed'):
            for path in (out / 'cards' / fmt).glob('*.png'):
                if path.name not in expected:
                    path.unlink()
        run(sys.executable, HERE / 'render_outputs.py', full, out, '--cards', '--preview')
        if not args.no_video:
            run(sys.executable, HERE / 'render_outputs.py', short, out, '--video',
                *(['--no-music'] if args.no_music else []))
            (out / 'es-wrapped.mp4').replace(out / f"agentwrapped-{story['year']}.mp4")
    print(f'Done: {out}\nStory: {full}\nFacts: {out / "fact-sheet.md"}', flush=True)


if __name__ == '__main__':
    main()
