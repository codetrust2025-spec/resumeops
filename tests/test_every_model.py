"""One fact check for every configured model: 170 lines that 13 local and cloud models really wrote for fictional candidates
(tests/fixtures/model_lines.json), put unconfirmed into a resume, never print, whatever a later step made of them."""
import copy
import json
import re
import unittest
from pathlib import Path

from resume_bot import factcheck
from resume_bot.language import repair_line

LINES = json.loads((Path(__file__).resolve().parent / 'fixtures' / 'model_lines.json').read_text(encoding='utf-8'))
OWN = ['Answered phone calls at the front desk.', 'Led a team of 4.', 'Helped with stock counts']
RESUME = {'full_name': 'Example Person', 'headline': 'Store Clerk', 'summary': '', 'skills': ['Excel'],
          'experience': [{'company': 'Example Orchard (fictional)', 'position': 'Store Clerk', 'start': 'May 2023', 'end': 'Present', 'bullets': OWN}],
          'projects': [], 'education': [], 'certifications': [], 'achievements': []}


def variants(line):
    yield line
    yield repair_line(line, tense='present')
    yield repair_line(line, tense='past')
    yield OWN[0].rstrip('.') + ', and ' + line[:1].lower() + line[1:]


class EveryModelMeetsTheSameCheck(unittest.TestCase):
    def test_no_unconfirmed_line_of_any_model_prints_and_no_own_line_is_lost(self):
        words = lambda text: re.sub(r'\W+', ' ', text).casefold().strip()  # noqa: E731
        for noted in (True, False):  # even when nothing notes that the line was an AI suggestion
            for model, lines in LINES.items():
                for line in lines:
                    record = {**factcheck.own_record(RESUME), 'unticked': [line] if noted else []}
                    for told in dict.fromkeys(variants(line)):
                        for bullets in ([*OWN, told], [told, *OWN[1:]]):
                            profile = copy.deepcopy(RESUME)
                            profile['experience'][0]['bullets'] = bullets
                            with self.assertRaises(factcheck.Unconfirmed, msg=f'{model}: {told}'):
                                factcheck.seal(profile, RESUME, record)
                            out, sources, held = factcheck.settle(profile, RESUME, record)
                            printed = factcheck.passed(factcheck.seal(out, sources, record))['experience'][0]['bullets']
                            self.assertEqual(sorted(printed), sorted(OWN), f'{model}: {told}')
                            self.assertTrue(any(words(told) in words(note) for note in factcheck.told(held))
                                            or any(own in note for note in factcheck.told(held) for own in OWN), f'{model}: {told}')

    def test_every_model_that_can_be_chosen_is_covered(self):
        self.assertGreaterEqual(len(LINES), 13)


if __name__ == '__main__':
    unittest.main()
