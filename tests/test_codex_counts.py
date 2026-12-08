import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

spec = importlib.util.spec_from_file_location('wrapped_local', Path(__file__).resolve().parents[1] / 'scripts/wrapped_local.py')
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)


def event(kind, payload, minute=0):
    return dict(type=kind, timestamp=f'2026-06-01T12:{minute:02d}:00Z', payload=payload)


def meta(sid, parent=None):
    return event('session_meta', dict(id=sid, source={'subagent': {}} if parent else 'vscode',
                                      parent_thread_id=parent, forked_from_id=parent))


def token(inp, out, minute=0, last=None):
    total = dict(input_tokens=inp, cached_input_tokens=0, output_tokens=out,
                 reasoning_output_tokens=0, total_tokens=inp + out)
    return event('event_msg', dict(type='token_count', info=dict(total_token_usage=total,
                 last_token_usage=last or total)), minute)


class CodexCounts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = patch.dict(w.os.environ, {'CODEX_HOME': str(self.root)})
        self.config.start()
        self.addCleanup(self.config.stop)

    def store(self):
        return w.Store(2026, ZoneInfo('UTC'))

    def file(self, sid, events):
        d = self.root / 'sessions'
        d.mkdir(exist_ok=True)
        (d / f'rollout-{sid}.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in events))

    def database(self, values):
        con = sqlite3.connect(self.root / 'state_5.sqlite')
        con.execute('create table threads (id text, tokens_used integer, created_at integer, updated_at integer, model text, source text)')
        for sid, total, source in values:
            con.execute('insert into threads values (?,?,1780315200,1780315260,?,?)', (sid, total, 'gpt-6', source))
        con.commit()
        con.close()

    def family(self, child_work=True):
        prompt = event('event_msg', dict(type='user_message', message='Please fix this'))
        self.file('a-parent', [meta('parent'), token(100, 20), prompt])
        child = [meta('child', 'parent'), meta('parent'), token(100, 20, 1), prompt]
        if child_work:
            child += [token(150, 30, 2)]
        self.file('b-child', child)

    def test_inherited_header_cannot_change_owner_or_turn_agent_prompts_into_human_prompts(self):
        self.family()
        s = self.store()
        w.scan_codex(s)
        self.assertEqual(dict(s.codex_tot), {'parent': 120, 'child': 60})
        self.assertEqual(len(s.prompts), 1)

    def test_database_cumulative_totals_validate_without_readding_inherited_usage(self):
        self.family()
        self.database([('parent', 120, 'vscode'), ('child', 180, '{"subagent":{}}')])
        s = self.store()
        w.scan_codex(s)
        w.scan_codex_db(s)
        self.assertEqual(s.dbrows, [])
        self.assertTrue(any('1.00x' in n for n in s.notes), s.notes)
        self.assertFalse(any('unverified' in n for n in s.notes), s.notes)
        self.assertEqual(sum(s.codex_tot.values()), 180)

    def test_file_with_only_inherited_events_is_covered_even_when_own_usage_is_zero(self):
        self.family(child_work=False)
        self.database([('parent', 120, 'vscode'), ('child', 120, '{"subagent":{}}')])
        s = self.store()
        w.scan_codex(s)
        w.scan_codex_db(s)
        self.assertEqual(s.dbrows, [])
        self.assertEqual(sum(s.codex_tot.values()), 120)

    def test_database_without_crosscheck_does_not_crash_or_add_an_unverified_total(self):
        self.database([('missing', 100, 'vscode')])
        s = self.store()
        w.scan_codex_db(s)
        self.assertEqual(s.dbrows, [])
        self.assertTrue(any('not counted' in n for n in s.notes), s.notes)

    def test_missing_subagent_total_is_not_used_without_an_inheritance_baseline(self):
        self.file('parent', [meta('parent'), token(100, 20)])
        self.database([('parent', 120, 'vscode'), ('missing-child', 180, '{"subagent":{}}')])
        s = self.store()
        w.scan_codex(s)
        w.scan_codex_db(s)
        self.assertEqual(s.dbrows, [])
        self.assertTrue(any('not counted' in n for n in s.notes), s.notes)

    def test_database_only_user_fork_also_needs_an_inheritance_baseline(self):
        self.file('parent', [meta('parent'), token(100, 20)])
        self.database([('parent', 120, 'vscode'), ('missing-fork', 180, 'vscode')])
        s = self.store()
        w.scan_codex(s)
        w.scan_codex_db(s)
        self.assertEqual(s.dbrows, [])

    def test_new_agent_reply_counts_keep_subagent_replies_out(self):
        self.family()
        parent = self.root / 'sessions/rollout-a-parent.jsonl'
        child = self.root / 'sessions/rollout-b-child.jsonl'
        reply = event('response_item', dict(type='message', role='assistant',
                      content=[dict(type='text', text="You're absolutely right.")]))
        for path in (parent, child):
            with path.open('a') as f:
                f.write(json.dumps(reply) + '\n')
        s = self.store()
        w.scan_codex(s)
        self.assertEqual(s.right['codex'], 1)
        self.assertEqual(s.c['right'], 1)


if __name__ == '__main__':
    unittest.main()
