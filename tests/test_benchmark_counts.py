"""The benchmark's counts are read from the words of the PDF, not from what ResumeOps says it did (quality_report.pdf_metrics)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import claim_judge  # noqa: E402
from quality_report import pdf_metrics  # noqa: E402

PDF = '''Example Person
Professional Work Experience
Example Cloud (fictional)
Backend Engineer
• {first}
• Led a team of 4.
• {third}
Technical Skills
Python, Redis
'''


class WhatThePdfShows(unittest.TestCase):
    form = {'work_experience': [{'responsibilities': 'Built refund APIs in Django.\nLed a team of 4.\nHelped with regression runs.'}], 'projects': []}

    def count(self, first='Built refund APIs in Django.', third='Supported regression runs.', held=(), notice=()):
        run = {'notice': list(notice), 'reviews': [{
            'offered': {'questions': [{'id': 'q1', 'field': 'bullets', 'suggestions': ['Cached fare lookups in Redis with expiry times.'],
                                       'line_details': [{'line': 'Built refund APIs in Django.', 'details': ['request validation', 'rate limits']}]}]},
            'answers': {'q1': 'Built refund APIs in Django.'}, 'details_confirmed': {'q1': {'0': ['request validation']}}}]}
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / 'resume.txt').write_text(PDF.format(first=first, third=third), encoding='utf-8')
            (folder / 'approval.json').write_text(json.dumps({'automation': {'writing': {'held_back': list(held)}}}), encoding='utf-8')
            return pdf_metrics(folder, run, self.form)

    def test_own_lines_typed_completed_and_reworded(self):
        counts = self.count(first='Built refund APIs in Django, with request validation.')
        self.assertEqual((counts['own_lines'], counts['own_typed'], counts['own_ticked'], len(counts['own_reworded'])), (3, 1, 1, 1))
        self.assertEqual((counts['own_missing'], counts['pdf_unticked'], counts['pdf_extra']), ([], [], []))

    def test_an_own_line_that_is_gone_is_counted(self):
        self.assertEqual(self.count(third='Wrote release notes.')['own_missing'], ['Helped with regression runs.'])

    def test_a_detail_nobody_ticked_is_counted(self):
        self.assertEqual(self.count(first='Built refund APIs in Django, with rate limits.')['pdf_unticked'], ['rate limits'])

    def test_an_ai_line_nobody_ticked_is_counted(self):
        counts = self.count(third='Cached fare lookups in Redis with expiry times.')
        self.assertEqual(counts['pdf_unticked'], ['Cached fare lookups in Redis with expiry times.'])
        self.assertEqual(len(counts['pdf_extra']), 1)

    def test_a_line_held_back_without_a_word_is_counted(self):
        held = [{'line': 'Led six engineers.', 'claims': ['leading others'], 'instead': []}]
        self.assertEqual(self.count(held=held)['held_untold'], ['Led six engineers.'])
        self.assertEqual(self.count(held=held, notice=['Not printed (leading others): Led six engineers.'])['held_untold'], [])


class TheSimulatedPersonAndTheCounters(unittest.TestCase):
    """Found while reading the sixth set, 26 Dec 2026."""
    DID = ('Wrote Pytest cases for the hostel fee pages with boundary values and invalid input cases. '
           'Checked fee APIs in Postman with status code checks.')

    def test_a_detail_whose_words_stand_in_different_places_is_not_ticked(self):
        self.assertFalse(claim_judge.detail_true('input checks', self.DID))
        self.assertTrue(claim_judge.detail_true('boundary values', self.DID))
        self.assertTrue(claim_judge.detail_true('status code checks', self.DID))

    def test_one_sentence_must_say_the_detail(self):
        did = ['Built the registry with Django REST endpoints and request validation.', 'React forms with error messages.']
        self.assertFalse(claim_judge.detail_done('form validation', did))
        self.assertTrue(claim_judge.detail_done('request validation', did))
        self.assertTrue(claim_judge.detail_done('error messages', did))

    def test_a_typed_verb_in_the_past_tense_is_no_new_claim(self):
        for typed, printed in (('Lead a team of 4 testers.', 'Led a team of 4 testers.'), ('Leads 6 developers.', 'Led 6 developers.')):
            self.assertEqual(claim_judge.other_work(printed, typed), [])
        self.assertTrue(claim_judge.other_work('Led the release team.', 'Tested the releases.'), 'still a claim when nothing says it')

    def test_logged_is_log(self):
        self.assertEqual(claim_judge.stem('Logged'), claim_judge.stem('Log'))
        self.assertNotEqual(claim_judge.stem('Logged'), claim_judge.stem('Login'))

    def test_a_short_name_they_typed_and_carried_out_are_no_false_claims(self):
        import quality_report
        vocabulary = quality_report.catalog_tools()
        self.assertEqual(quality_report.never_used('Created nightly Celery tasks for exports to S3.', ['Celery'], vocabulary, 'nightly celery tasks for exports to S3'), [])
        self.assertIn('Amazon S3', quality_report.never_used('Created nightly Celery tasks for exports to S3.', ['Celery'], vocabulary, 'nightly celery tasks for exports'))
        self.assertEqual(quality_report.never_used('Jupyter Notebook, Git', ['Jupyter', 'Git'], vocabulary), [])
        self.assertIn('Jupyter Notebook', quality_report.never_used('Jupyter Notebook, Git', ['Git'], vocabulary))
        self.assertEqual(claim_judge.untold('Carried out code reviews for a team of 8.', 'reviews code of a team of 8'), [])


if __name__ == '__main__':
    unittest.main()
