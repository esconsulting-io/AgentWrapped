import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f'scripts/{name}.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


questions = load('questions')
builder = load('build_story')

AI = {'facts': {
    'total_tokens': {'value': 21_505_460_305.0},
    'top_models': {'value': [['Model A', 9.0], ['Model B', 5.0], ['Model C', 1.0]]},
    'manners': {'value': 510, 'please': 447, 'thanks': 63},
}}
LOCAL = {'facts': {
    'interrupts': {'value': 85, 'display': '85 interruptions, one every 11 prompts'},
    'prompts': {'value': 2912},
    'right': {'value': 110},
}}


class QuestionTests(unittest.TestCase):
    def test_ballparks_are_readable(self):
        self.assertEqual(questions.ballpark(21_505_460_305), 'About 20 billion')
        self.assertEqual(questions.ballpark(110), 'About 100')
        self.assertEqual(questions.ballpark(1_100), 'About 1,000')

    def test_guess_has_four_distinct_options_and_the_true_ballpark_is_the_answer(self):
        for v in (3, 110, 4_321, 21_505_460_305):
            with self.subTest(v=v):
                labels, ans = questions.guess_options(v)
                self.assertEqual(len(set(labels)), 4)
                self.assertEqual(labels[ans], questions.ballpark(v))

    def test_every_question_comes_from_a_fact_and_points_at_a_real_option(self):
        asks = questions.build(AI, LOCAL)
        self.assertEqual(set(asks), {'total_tokens', 'interrupts', 'manners', 'top_models', 'right'})
        for fact, page in asks.items():
            with self.subTest(fact=fact):
                self.assertEqual(builder.ask_problems(page), [])
                self.assertEqual(page['_fact'], fact)
        self.assertEqual(asks['interrupts']['answer'], 1)       # one every 11 prompts: "Now and then"
        self.assertEqual(asks['manners']['answer'], 1)          # 510 of 2,912 prompts: "When I remember"
        top = asks['top_models']
        self.assertEqual(top['options'][top['answer']]['label'], 'Model A')

    def test_missing_facts_ask_nothing(self):
        self.assertEqual(questions.build({'facts': {}}, {'facts': {}}), {})

    def test_insert_goes_before_the_reveal_page_and_is_idempotent(self):
        story = {'pages': [{'type': 'intro'}, {'type': 'bigNumber', '_fact': 'total_tokens'}, {'type': 'finale'}]}
        asks = questions.build(AI, LOCAL)
        questions.insert(story, asks)
        questions.insert(story, asks)
        self.assertEqual([p['type'] for p in story['pages']], ['intro', 'ask', 'bigNumber', 'finale'])

    def test_builder_rejects_a_broken_ask_page(self):
        bad = {'type': 'ask', 'question': '', 'options': ['only one'], 'answer': 3}
        problems = builder.ask_problems(bad)
        self.assertTrue(any('question' in p for p in problems))
        self.assertTrue(any('2 to 4' in p for p in problems))
        self.assertTrue(any('answer' in p for p in problems))

    def test_highlights_cut_leaves_ask_pages_out_of_the_video(self):
        story = {'year': 2026, 'company': 'X', 'pages': [{'type': 'intro'}, dict(questions.build(AI, LOCAL)['right'])]}
        self.assertEqual([p['type'] for p in builder.highlights(story)['pages']], ['intro'])


class ShareTests(unittest.TestCase):
    def test_share_link_keeps_the_code_after_the_hash(self):
        cli = load('make_wrapped')
        self.assertEqual(cli.share_link('https://example.test/w/#old', 'W26.abc'), 'https://example.test/w/#W26.abc')

    def test_web_player_builds_without_story_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'index.html'
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/build_story.py'), '--web', str(out)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            html = out.read_text(encoding='utf-8')
            self.assertIn('window.__AW_DATA', html)
            self.assertIn('DecompressionStream', html)
            self.assertEqual(html.count('class="aw-main"'), 2)
            self.assertNotIn('"pages": [{', html)    # no story baked in: it comes from the link


if __name__ == '__main__':
    unittest.main()
