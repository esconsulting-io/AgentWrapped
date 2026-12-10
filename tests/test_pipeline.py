import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('make_wrapped', ROOT / 'scripts/make_wrapped.py')
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


class PipelineTests(unittest.TestCase):
    def test_weekly_estimate_does_not_replace_the_original_log_measurement(self):
        story = {'pages': [{'type': 'hours', 'hoursPerWeek': 20}]}
        facts = {'facts': {'ai_hours': {'value': 100, 'per_week': 20}}}
        cli.apply_hours(story, facts, 55)
        cli.apply_hours(story, facts, 42)
        self.assertEqual(story['pages'][0]['hoursPerWeek'], 42)
        self.assertEqual(facts['facts']['ai_hours']['original_log_estimate'], {'value': 100, 'per_week': 20})
        self.assertEqual(facts['facts']['ai_hours']['source'], 'User-provided estimate')

    def test_browser_export_and_home_ledger_are_opt_in(self):
        args = cli.parse_args([])
        self.assertFalse(args.cursor_browser)
        self.assertFalse(args.remember)

    def test_impossible_or_nonfinite_weekly_estimates_are_rejected(self):
        for n in ('nan', 'inf', '-1', '169'):
            with self.subTest(n=n), self.assertRaises(Exception):
                cli.weekly_hours(n)

    def test_missing_timezone_data_allows_utc_and_explains_named_zones(self):
        with patch('report_timezone.ZoneInfo', side_effect=ZoneInfoNotFoundError) as lookup:
            self.assertEqual(cli.parse_args(['--tz', 'UTC']).tz, 'UTC')
            lookup.assert_not_called()
        result = subprocess.run(
            [sys.executable, '-S', str(ROOT / 'scripts/ai_usage.py'), '--tz', 'America/New_York'],
            env={**os.environ, 'PYTHONTZPATH': ''}, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('install tzdata', result.stderr)
        self.assertIn('--tz UTC', result.stderr)

    def test_cache_changes_usage_totals_without_changing_personality(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            source = work / 'usage.json'
            cases = [
                ('uncached', 0, 0, 0),
                ('cache reads', 0, 500_000, 0),
                ('cache writes', 0, 0, 500_000),
                ('cache on other models', 500_000, 0, 500_000),
            ]
            personality = None
            for i, (label, big_reads, reads, writes) in enumerate(cases):
                with self.subTest(label=label):
                    rows = [
                        dict(model='gpt-5.1', uncached_input_tokens=10_000, output_tokens=2_000,
                             cache_read=reads, cache_creation_input_tokens=writes),
                        dict(model='o3', uncached_input_tokens=1_000, output_tokens=200, cache_read=big_reads),
                        dict(model='gpt-5.1-mini', uncached_input_tokens=1_000, output_tokens=200),
                    ]
                    cli.write_json(source, [dict(row, date='2026-06-01') for row in rows])
                    out = work / str(i)
                    result = subprocess.run([
                        sys.executable, str(ROOT / 'scripts/ai_usage.py'), '--usage', f'openai:{source}',
                        '--out', str(out), '--tz', 'UTC', '--year', '2026', '--end', '2026-12-10',
                    ], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    facts = cli.read_json(out / 'facts.json')['facts']
                    pages = cli.read_json(out / 'pages-draft.json')['pages']
                    cache = big_reads + reads + writes
                    self.assertEqual(facts['total_tokens']['value'], 14_400 + cache)
                    self.assertEqual(facts['read_write_ratio']['value'], round((12_000 + cache) / 2_400, 1))
                    self.assertEqual([p['title'] for p in pages if p['type'] == 'crewReveal'], ['The Builder'])
                    if personality is None:
                        personality = facts['personality']
                    self.assertEqual(facts['personality'], personality)

    def test_synthetic_collection_to_story_and_rebuild_stay_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            codex = home / '.codex'
            sessions = codex / 'sessions'
            sessions.mkdir(parents=True)
            def event(kind, payload, minute=0):
                return dict(type=kind, timestamp=f'2026-06-01T12:{minute:02d}:00Z', payload=payload)
            def token(inp, out, minute):
                usage = dict(input_tokens=inp, cached_input_tokens=inp // 2, output_tokens=out,
                             reasoning_output_tokens=0, total_tokens=inp + out)
                return event('event_msg', dict(type='token_count', info=dict(total_token_usage=usage,
                              last_token_usage=usage)), minute)
            records = [event('session_meta', dict(id='synthetic-root', source='cli')),
                       event('turn_context', dict(model='gpt-6.1')), token(100, 20, 0)]
            records += [event('event_msg', dict(type='user_message', message=f'Please help with example {i}, thank you.'), i)
                        for i in range(1, 11)]
            records.append(token(140, 30, 11))
            (sessions / 'rollout-synthetic.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in records))
            env = os.environ.copy()
            env.update(HOME=tmp, USERPROFILE=tmp, CODEX_HOME=str(codex), CLAUDE_CONFIG_DIR=str(home / '.claude'),
                       PYTHONDONTWRITEBYTECODE='1', PYTHONTZPATH='')
            out = home / 'report'
            cmd = [sys.executable, str(ROOT / 'scripts/make_wrapped.py'), '--out', str(out), '--no-render', '--no-voice']
            result = subprocess.run(cmd + ['--name', 'Taylor', '--year', '2026', '--tz', 'UTC', '--hours-per-week', '55'],
                                    env=env, cwd=tmp, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            story = cli.read_json(out / 'wrapped.json')
            self.assertIn('Taylor', story['pages'][0]['sub'])
            self.assertTrue(any(p['type'] == 'hours' and p['hoursPerWeek'] == 55 for p in story['pages']))
            self.assertTrue(any(p['type'] == 'manners' and p['please'] == 10 and p['thanks'] == 10 for p in story['pages']))
            self.assertFalse(any(p.get('_todo') for p in story['pages']))
            ai_facts = cli.read_json(out / 'ai/facts.json')
            self.assertEqual(ai_facts['facts']['total_tokens']['value'], 170)
            self.assertNotIn('cache_share', ai_facts['facts'])
            self.assertFalse((home / '.es-wrapped').exists())
            self.assertNotIn('Please help with example', (out / 'local/requests.jsonl').read_text())
            self.assertTrue((out / 'agentwrapped-2026.html').exists())
            asks = [p for p in story['pages'] if p['type'] == 'ask']
            self.assertTrue(asks, 'expected interactive ask pages from the synthetic facts')
            # Rebuilding a saved report removes slides and facts generated by older versions.
            old_story = story.copy()
            old_story['pages'] = story['pages'][:-1] + [
                {'type': 'statement', 'line': '50% of your input came from the cache', '_fact': 'cache_share'},
                {'type': 'marquee', 'line': 'Your management style is...'},
                {'type': 'crewReveal', 'label': 'Your management style', 'title': 'The Delegator', '_fact': 'style'},
                story['pages'][-1],
            ]
            summary = next(p for p in story['pages'] if p['type'] == 'summary')
            summary['stats'].append({'label': 'Management style', 'value': 'The Delegator'})
            ai_facts['facts']['cache_share'] = {'label': 'Input served from cache', 'display': '50%', 'how': 'Synthetic'}
            cli.write_json(out / 'wrapped.json', old_story)
            cli.write_json(out / 'ai/facts.json', ai_facts)
            (sessions / 'rollout-synthetic.jsonl').unlink()
            result = subprocess.run(cmd + ['--rebuild', '--hours-per-week', '42'], env=env, cwd=tmp,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            rebuilt = cli.read_json(out / 'wrapped.json')
            self.assertTrue(any(p['type'] == 'hours' and p['hoursPerWeek'] == 42 for p in rebuilt['pages']))
            self.assertEqual([p['type'] for p in rebuilt['pages']], [p['type'] for p in story['pages']])
            self.assertEqual([p for p in rebuilt['pages'] if p['type'] == 'ask'], asks)
            rebuilt_summary = next(p for p in rebuilt['pages'] if p['type'] == 'summary')
            self.assertNotIn('Management style', [stat['label'] for stat in rebuilt_summary['stats']])
            self.assertNotIn('Input served from cache', (out / 'fact-sheet.md').read_text())


if __name__ == '__main__':
    unittest.main()
