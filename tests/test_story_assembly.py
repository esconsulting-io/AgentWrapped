import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('make_wrapped', ROOT / 'scripts/make_wrapped.py')
mw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mw)
spec = importlib.util.spec_from_file_location('ai_usage', ROOT / 'scripts/ai_usage.py')
ai_usage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ai_usage)

# synthetic drafts: the token-based personality says The Reader, the habits say The Delegator
AI = {'year': 2026, 'pages': [
    {'type': 'intro', 'headline': 'Hi', 'sub': ''},
    {'type': 'marquee', 'phrases': ['a', 'b', 'c'], 'line': 'Your model personality is...'},
    {'type': 'crewReveal', 'crew': 'know', 'label': 'Your model personality', 'title': 'The Reader', 'why': 'x'},
    {'type': 'summary', 'crew': 'know', 'stats': [{'label': 'Tokens processed', 'value': '1B'},
                                                   {'label': 'Model personality', 'value': 'The Reader'}]},
    {'type': 'finale'}]}
LOCAL = {'pages': [
    {'type': 'statement', 'line': 'You hit stop', 'sub': 'ok'},
    {'type': 'marquee', 'phrases': ['d', 'e', 'f'], 'line': 'Your management style is...'},
    {'type': 'crewReveal', 'crew': 'lead', 'label': 'Your management style', 'title': 'The Delegator', 'why': 'y'}]}
FACTS = {'facts': {}}


class AssemblyTests(unittest.TestCase):
    def test_personality_then_agents_chapter_then_style(self):
        story = mw.assemble_story(AI, LOCAL, FACTS, 'Sam')
        types = [p['type'] for p in story['pages']]
        self.assertEqual([p['title'] for p in story['pages'] if p['type'] == 'crewReveal'], ['The Reader', 'The Delegator'])
        self.assertEqual(types, ['intro', 'marquee', 'crewReveal', 'statement', 'marquee', 'crewReveal', 'summary', 'finale'])
        summary = next(p for p in story['pages'] if p['type'] == 'summary')
        self.assertIn({'label': 'Model personality', 'value': 'The Reader'}, summary['stats'])
        self.assertIn({'label': 'Management style', 'value': 'The Delegator'}, summary['stats'])

    def test_no_partners_page_by_default(self):
        self.assertFalse(any(p['type'] == 'partners' for p in mw.assemble_story(AI, LOCAL, FACTS, 'Sam')['pages']))
        self.assertTrue(any(p['type'] == 'partners' for p in mw.assemble_story(AI, LOCAL, FACTS, 'Sam', True)['pages']))

    def test_personality_alone_when_no_habits(self):
        story = mw.assemble_story(AI, {'pages': []}, FACTS, 'Sam')
        self.assertEqual([p['title'] for p in story['pages'] if p['type'] == 'crewReveal'], ['The Reader'])



class PersonalityTests(unittest.TestCase):
    """Shauna's ranges: typical agent use lands in the middle, so the Reader no longer wins by default."""
    pick = staticmethod(lambda **k: max((s := ai_usage.personality_scores(**k)), key=s.get))

    def test_typical_agent_user_is_not_the_reader(self):
        # 60:1 read to write is normal for agents; it scores low on a 10:1 to 200:1 range
        self.assertEqual(self.pick(big_share=.30, read_write=60, output_share=.02, small_share=.10, n_providers=2, n_models=6), 'think')

    def test_sample_data_ratio_no_longer_picks_the_reader(self):
        s = ai_usage.personality_scores(.10, 9, .05, .20, 2, 5)
        self.assertEqual(s['know'], 0)
        self.assertEqual(max(s, key=s.get), 'measure')

    def test_each_personality_can_win(self):
        self.assertEqual(self.pick(big_share=.02, read_write=250, output_share=.01, small_share=.02, n_providers=1, n_models=2), 'know')
        self.assertEqual(self.pick(big_share=.05, read_write=20, output_share=.20, small_share=.05, n_providers=1, n_models=3), 'act')
        self.assertEqual(self.pick(big_share=.05, read_write=20, output_share=.03, small_share=.45, n_providers=1, n_models=3), 'measure')
        self.assertEqual(self.pick(big_share=.10, read_write=20, output_share=.03, small_share=.05, n_providers=4, n_models=12), 'lead')

    def test_scores_stay_between_0_and_1(self):
        for v in ai_usage.personality_scores(5, 10**6, 3, 9, 40, 400).values():
            self.assertTrue(0 <= v <= 1)


if __name__ == '__main__':
    unittest.main()
