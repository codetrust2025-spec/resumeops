import json
import unittest
from unittest.mock import patch
from dashboard.automation_jobs import AutomationJobs
from resume_bot.ai_sections import draft_joined_lines, evidence, told_by_ticked
from resume_bot.claims import reviewable


class SuggestionEvidence(unittest.TestCase):
    def test_job_specific_support(self):
        own = ['Built the invoice page', 'Helped with database migration']
        facts = {'experience': [{'position': 'Developer', 'bullets': own},
                                {'position': 'Tester', 'bullets': ['Ran Jenkins builds']}],
                 'skills': ['Jenkins']}
        lines = AutomationJobs._without_guesses(facts, None, "Developer", {0: [
            'Built invoice page.', 'Built the invoice page using Jenkins.',
            'Led database migration.', 'Processed 400 payments.', 'Built a sales dashboard.'
        ]})
        q = AutomationJobs._draft_question(facts, 0, lines[0], 'Developer')
        self.assertEqual(q['value'].splitlines(), own)
        self.assertEqual(q.get('suggestions'), ['Built invoice page.'])
        self.assertEqual(q['suggestion_facts'], [[]])

    def test_project_stack_is_not_proof_of_an_action(self):
        facts = {'projects': ['Web - Tech stack: Python | Built the booking form']}
        q = reviewable({'entry': 0, 'field': 'project_details', 'value': '',
                        'suggestions': AutomationJobs._supported_drafts(
                            ['Built booking form.', 'Built a Python payroll service.'], ['Built the booking form'])}, facts)
        self.assertEqual(q['suggestions'], ['Built booking form.'])

    def test_no_evidence_keeps_manual_entry_available(self):
        facts = {'experience': [{'position': 'Developer', 'bullets': []}]}
        lines = AutomationJobs._supported_drafts(['Designed a notification system.'], [])
        q = AutomationJobs._draft_question(facts, 0, lines, 'Developer')
        self.assertFalse(q.get('suggestions'))
        self.assertEqual(q['value'], '')

    def test_no_splicing_or_loss_of_qualifications(self):
        notes = ['Helped with system migration', 'Tested the sales app', 'Planned to build alerts']
        self.assertEqual(AutomationJobs._supported_drafts(
            ['Led system migration.', 'Built alerts.', 'Tested system migration.'], notes), [])


RELATED = ['Built the invoice page', 'added PDF export for invoices', 'Fixed login errors']
JOINED = 'Built the invoice page and added PDF export for invoices.'


class RelatedNotes(unittest.TestCase):
    def test_a_line_several_related_notes_say_is_kept(self):
        self.assertEqual(evidence(JOINED, RELATED), RELATED[:2])
        self.assertEqual(AutomationJobs._supported_drafts([JOINED], RELATED), [JOINED])

    def test_related_notes_never_make_a_third_claim(self):
        for line in ('Built the invoice page and added PDF export for invoices using Jenkins.',  # a tool nobody named
                     'Built the invoice page and added PDF export for 300 invoices.',  # a number
                     'Led the invoice page and added PDF export for invoices.',  # leading
                     'Built the invoice page and fixed login errors.',  # notes about different things
                     'Fixed login errors in PDF export for invoices.'):  # one note's work told of another
            self.assertEqual(evidence(line, RELATED), [], line)
        self.assertEqual(evidence('Built the billing API and tested the billing API.',
                                  ['Built the billing API', 'Helped with testing the billing API']), [])

    def test_only_related_notes_are_sent_and_only_supported_lines_come_back(self):
        sent = []

        def answer(ai, prompt, **_):
            sent.append(prompt)
            return {'lines': [{'place': '0', 'text': JOINED},
                              {'place': '0', 'text': 'Built the invoice page with Kafka and added PDF export for invoices.'},
                              {'place': '1', 'text': JOINED}]}  # another job never lends its notes

        places = {0: RELATED, 1: ['Tested payroll', 'Wrote user guides'], 2: []}
        with patch('resume_bot.generate.generate', side_effect=answer):
            self.assertEqual(draft_joined_lines(places, 'Developer', object()), {'0': [JOINED]})
        shown = json.loads(sent[0].split('PLACES: ')[1])
        self.assertEqual(list(shown), ['0'])
        self.assertNotIn('login', json.dumps(shown))

    def test_no_related_notes_means_no_request(self):
        with patch('resume_bot.generate.generate', side_effect=AssertionError('asked')):
            self.assertEqual(draft_joined_lines({0: [], 1: ['Tested payroll', 'Wrote user guides']}, 'Tester', object()), {})

    def test_a_ticked_joined_line_replaces_its_notes(self):
        self.assertEqual(told_by_ticked([*RELATED, JOINED], {JOINED}), [JOINED, 'Fixed login errors'])
        self.assertEqual(told_by_ticked(RELATED, {JOINED}), RELATED)  # not ticked: nothing changes
        # A short note already told as its reading ("bid history page" as "Created bid history page.") is that same note.
        joined, notes = 'Built the bid history page and added live bid updates.', ['bid history page', 'live bid updates']
        read = {notes[0]: 'Created bid history page.', notes[1]: 'Sent live bid updates.'}
        self.assertEqual(told_by_ticked([*read.values(), joined], {joined}, read), [joined])
        # The line may already stand in the place of the first note it tells: the other notes still go.
        self.assertEqual(told_by_ticked([joined, read[notes[1]]], {joined}, read, {joined: notes[0]}), [joined])
        three = 'Built the invoice page, added PDF export for invoices and tested the invoice page.'
        rest = ['Fixed login errors', RELATED[1], 'Tested the invoice page']
        self.assertEqual(told_by_ticked([three, *rest], {three}, None, {three: RELATED[0]}), [three, rest[0]])
        ticked = 'Set up alerts for failed jobs.'
        self.assertEqual(told_by_ticked([*RELATED, ticked], {ticked}), [*RELATED, ticked])
