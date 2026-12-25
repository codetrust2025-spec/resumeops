"""The benchmark's counts are read from the words of the PDF, not from what ResumeOps says it did (quality_report.pdf_metrics)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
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


if __name__ == '__main__':
    unittest.main()
