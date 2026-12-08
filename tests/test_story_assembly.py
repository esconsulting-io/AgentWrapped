import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('make_wrapped', ROOT / 'scripts/make_wrapped.py')
mw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mw)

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
    def test_management_style_replaces_personality(self):
        story = mw.assemble_story(AI, LOCAL, FACTS, 'Sam')
        reveals = [p for p in story['pages'] if p['type'] == 'crewReveal']
        self.assertEqual([p['title'] for p in reveals], ['The Delegator'])
        self.assertEqual(len([p for p in story['pages'] if p['type'] == 'marquee']), 1)
        summary = next(p for p in story['pages'] if p['type'] == 'summary')
        self.assertIn({'label': 'Management style', 'value': 'The Delegator'}, summary['stats'])
        self.assertEqual(summary['crew'], 'lead')
        self.assertNotIn('The Reader', str(story))

    def test_no_partners_page_by_default(self):
        self.assertFalse(any(p['type'] == 'partners' for p in mw.assemble_story(AI, LOCAL, FACTS, 'Sam')['pages']))
        self.assertTrue(any(p['type'] == 'partners' for p in mw.assemble_story(AI, LOCAL, FACTS, 'Sam', True)['pages']))

    def test_personality_kept_when_no_habits(self):
        story = mw.assemble_story(AI, {'pages': []}, FACTS, 'Sam')
        self.assertEqual([p['title'] for p in story['pages'] if p['type'] == 'crewReveal'], ['The Reader'])


if __name__ == '__main__':
    unittest.main()
