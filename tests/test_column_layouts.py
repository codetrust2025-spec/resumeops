"""A job's lines are found in a resume laid out in columns. Seen 30 December 2026 with a two-column PDF: the model left out all
three work lines, and the step that restores left-out lines looked for them only at the start of a row."""
import unittest
from unittest.mock import patch

from resume_bot.document_evidence import image_text
from resume_bot.ingest import _recover_bullets

SIDEBAR = '''Asha Example                           Backend Developer, Example Parking Systems
Java Backend Developer                 (fictional)
asha@example.com | +91 90000 00009     May 2024 - Present
Kochi, Kerala                          - rest api for slot booking
SKILLS                                 - exit charge calculation for night
Java, Spring Boot, MySQL                 parking and monthly passes
LANGUAGES                              - Assisted with the refund module.
English, Malayalam                     EDUCATION
                                       - B.E. Computer Science, 2024
'''


def recovered(source, bullets=(), company='Example Parking Systems'):
    out = {'experience': [{'company': company, 'position': 'Backend Developer', 'bullets': list(bullets)}]}
    _recover_bullets(out, source)
    return out['experience'][0]['bullets']


class ColumnLayouts(unittest.TestCase):
    WORK = ['rest api for slot booking', 'exit charge calculation for night parking and monthly passes', 'Assisted with the refund module.']

    def test_lines_beside_a_sidebar_are_restored_whole_and_nothing_else_is(self):
        self.assertEqual(recovered(SIDEBAR), self.WORK)
        self.assertEqual(recovered(SIDEBAR, self.WORK), self.WORK, 'nothing is added twice')

    def test_a_job_in_the_first_column_takes_nothing_from_the_second(self):
        source = ('Backend Developer, Example Parking Systems        SKILLS\n'
                  '- Built the slot booking API                      Java, MySQL\n'
                  '- Wrote tests for exit charges                    - Kubernetes course\n'
                  'EDUCATION                                         - Chess club\n')
        self.assertEqual(recovered(source), ['Built the slot booking API', 'Wrote tests for exit charges'])

    def test_one_column_reads_as_before_and_a_wrapped_line_is_whole(self):
        source = ('Backend Developer, Example Parking Systems\nMay 2024 - Present\n- Built the slot booking API for\n'
                  '  three parking lots\n- Wrote tests for exit charges\nEDUCATION\n- B.E. Computer Science\n')
        self.assertEqual(recovered(source), ['Built the slot booking API for three parking lots', 'Wrote tests for exit charges'])

    def test_a_scanned_ui_title_is_read_as_ui(self):
        with patch('resume_bot.document_evidence.shutil.which', return_value='tesseract'), \
                patch('resume_bot.document_evidence.subprocess.run') as run:
            run.return_value.returncode, run.return_value.stdout = 0, 'Ul Engineer, Ulhas Systems\n'
            self.assertEqual(image_text('scan.png'), 'UI Engineer, Ulhas Systems')


if __name__ == '__main__':
    unittest.main()
