import copy
import importlib.util
import json
from pathlib import Path
import threading
import unittest
from http.server import ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


voice = load('voice', 'scripts/voice.py')
server = load('voice_server', 'server/voice_server.py')

STORY = {'year': 2026, 'pages': [
    {'type': 'intro', 'headline': 'Buckle up', 'sub': "Here's your 2026 in AI, Sam."},
    {'type': 'statement', 'line': "That's about 1,234 novels", 'sub': 'Give or take a plot twist.', '_fact': 'novels'},
    {'type': 'statement', 'line': 'You hit stop *85* times', 'sub': 'That is once every 11 prompts.'},
    {'type': 'bigNumber', 'setup': 'A catchphrase', 'setupSub': 'We counted in the logs still on your machine.'},
    {'type': 'ask', 'kind': 'pick', 'question': 'Which model?', 'right': 'Loyal.', 'wrong': '{you}? Close.',
     'options': [{'label': 'Model A'}, {'label': 'Model B'}]},
    {'type': 'ask', 'kind': 'guess', 'question': 'How many?', 'right': 'Yes.', 'options': [{'label': 'About 10'}]},
]}


def fake_writer(year, slots):
    """Stands in for the model: a good line for most, a bad one for some."""
    out = {}
    for s in slots:
        if s['id'] == '4.right':
            out[s['id']] = 'Costs $40 a month, worth it.'        # money: rejected
        elif s['id'] == '4.wrong':
            out[s['id']] = '{you}? Bold. Not quite.'
        else:
            out[s['id']] = 'Read them all? *Sure* you did.'
    return out


class VoiceTests(unittest.TestCase):
    def test_only_captions_without_facts_are_sent(self):
        ids = [s['id'] for s in voice.slots(STORY)]
        self.assertEqual(ids, ['1.sub', '4.right', '4.wrong'])   # no digits, no coverage note, no guess reactions
        ctx = voice.slots(STORY)[0]['context']
        self.assertIn("1,234 novels", ctx)
        self.assertNotIn('novels', voice.slots(STORY)[0]['text'])

    def test_guard_rejects_new_numbers_money_emoji_and_length(self):
        s = voice.slots(STORY)[0]
        self.assertEqual(voice.guard(s, '  A plot   twist, maybe. '), 'A plot twist, maybe.')
        self.assertIsNone(voice.guard(s, 'That is 9,999 books.'))
        self.assertEqual(voice.guard(s, 'All 1,234 of them.'), 'All 1,234 of them.')    # number already on the page
        self.assertIsNone(voice.guard(s, 'Worth $5.'))
        self.assertIsNone(voice.guard(s, 'Wow 🔥'))
        self.assertIsNone(voice.guard(s, 'x' * 200))
        self.assertIsNone(voice.guard(s, 'Odd *stars'))
        self.assertIsNone(voice.guard(s, 'Ask {you}'))                                      # placeholder not in original
        wrong = [x for x in voice.slots(STORY) if x['id'] == '4.wrong'][0]
        self.assertIsNone(voice.guard(wrong, 'Close, but no.'))                             # dropped the placeholder

    def test_apply_keeps_the_fixed_line_and_can_revoice(self):
        story = copy.deepcopy(STORY)
        self.assertEqual(voice.apply(story, fake_writer(2026, voice.slots(story))), 2)
        self.assertEqual(story['pages'][1]['sub'], 'Read them all? *Sure* you did.')
        self.assertEqual(story['pages'][1]['_fixed']['sub'], 'Give or take a plot twist.')
        self.assertEqual(story['pages'][4]['right'], 'Loyal.')                             # rejected line kept fixed
        self.assertEqual(voice.slots(story)[0]['text'], 'Give or take a plot twist.')      # revoicing starts from fixed

    def test_teasers_never_see_the_answer_and_interludes_stay(self):
        story = {'pages': [{'type': 'reveal', 'question': 'How long?', 'questionSub': 'Brace yourself.', 'answer': '1,850',
                            'answerNote': 'tool calls in a row.'},
                           {'type': 'interlude', 'line': 'Enough about the models', 'sub': 'Let us talk about you.'}]}
        (s,) = voice.slots(story)
        self.assertEqual((s['id'], s['role']), ('0.questionSub', 'teaser'))
        self.assertNotIn('1,850', s['context'])
        self.assertIsNone(voice.guard(s, 'Spoiler: 1,850.'))

    def test_no_voice_restores_the_fixed_lines(self):
        story = copy.deepcopy(STORY)
        voice.apply(story, fake_writer(2026, voice.slots(story)))
        voice.restore(story)
        self.assertEqual(story, STORY)

    def test_unreachable_server_keeps_every_fixed_line(self):
        story = copy.deepcopy(STORY)
        self.assertEqual(voice.run(story, 'http://127.0.0.1:9/api/voice', timeout=2), (0, 3))
        self.assertEqual(story, STORY)


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.calls = []

        def writer(year, slots):
            cls.calls.append(len(slots))
            return fake_writer(year, slots)
        cls.srv = ThreadingHTTPServer(('127.0.0.1', 0), server.make_handler(server.Voice(writer)))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f'http://127.0.0.1:{cls.srv.server_port}/api/voice'

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_round_trip_guards_and_caches(self):
        story = copy.deepcopy(STORY)
        self.assertEqual(voice.run(story, self.url), (2, 3))
        self.assertEqual(story['pages'][4]['wrong'], '{you}? Bold. Not quite.')
        before = len(self.calls)
        voice.run(copy.deepcopy(STORY), self.url)
        self.assertEqual(len(self.calls), before)                                         # same story: served from cache

    def test_request_is_trimmed_to_known_fields(self):
        year, slots = server.clean_request({'year': 2026, 'slots': [
            {'id': 'a', 'text': 't', 'context': 'c' * 999, 'prompt': 'secret', 'max': 10**6}] * 99, 'logs': 'x'})
        self.assertEqual(len(slots), server.MAX_SLOTS)
        self.assertEqual(set(slots[0]), {'id', 'page', 'role', 'text', 'context', 'max'})
        self.assertEqual(len(slots[0]['context']), 400)
        self.assertEqual(slots[0]['max'], 120)
        with self.assertRaises(ValueError):
            server.clean_request({'slots': 'nope'})

    def test_rate_limit(self):
        v = server.Voice(fake_writer)
        self.assertTrue(all(v.allowed('1.2.3.4') for _ in range(server.RATE)))
        self.assertFalse(v.allowed('1.2.3.4'))
        self.assertTrue(v.allowed('5.6.7.8'))


if __name__ == '__main__':
    unittest.main()
