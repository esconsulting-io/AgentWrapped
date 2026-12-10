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

    def test_synthetic_collection_to_story_and_rebuild_stay_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            codex = home / '.codex'
            sessions = codex / 'sessions'
            sessions.mkdir(parents=True)
            def event(kind, payload, minute=0):
                return dict(type=kind, timestamp=f'2026-06-01T12:{minute:02d}:00Z', payload=payload)
            def token(inp, out, minute):
                usage = dict(input_tokens=inp, cached_input_tokens=0, output_tokens=out,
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
            self.assertEqual(cli.read_json(out / 'ai/facts.json')['facts']['total_tokens']['value'], 170)
            self.assertFalse((home / '.es-wrapped').exists())
            self.assertNotIn('Please help with example', (out / 'local/requests.jsonl').read_text())
            self.assertTrue((out / 'agentwrapped-2026.html').exists())
            asks = [p for p in story['pages'] if p['type'] == 'ask']
            self.assertTrue(asks, 'expected interactive ask pages from the synthetic facts')
            # Rebuild must use saved data, even after the source logs are no longer available.
            (sessions / 'rollout-synthetic.jsonl').unlink()
            result = subprocess.run(cmd + ['--rebuild', '--hours-per-week', '42'], env=env, cwd=tmp,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(any(p['type'] == 'hours' and p['hoursPerWeek'] == 42
                                for p in cli.read_json(out / 'wrapped.json')['pages']))
            self.assertEqual([p for p in cli.read_json(out / 'wrapped.json')['pages'] if p['type'] == 'ask'], asks)


if __name__ == '__main__':
    unittest.main()
