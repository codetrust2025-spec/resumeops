"""Regression checks use fictional facts only."""
import unittest
from unittest.mock import patch

from resume_bot.ai_sections import additions, plainly, told_whole
from resume_bot.factcheck import unconfirmed
from resume_bot.generate import broad_objective_problems, write_summary
from resume_bot.phrasing import as_work


class DepthTests(unittest.TestCase):
    def test_only_stated_connectors(self):
        job = {'company': 'Example', 'position': 'Engineer', 'end': 'Present'}
        raw = 'Checked invoices; using: SQL; for: duplicate entries'
        text = 'Checked invoices using SQL for duplicate entries.'
        self.assertEqual(as_work(raw), text)
        self.assertEqual(plainly(job, raw), text)
        self.assertTrue(told_whole(raw, [text]))
        self.assertFalse(unconfirmed(text, [raw]))
        self.assertTrue(unconfirmed(text.replace('SQL', 'Redis'), [raw]))
        for ambiguous in ['Invoice notes by branch', 'Reviewed invoices; possibly: SQL', 'Checked payments; using: not known']:
            self.assertEqual(plainly(job, ambiguous), ambiguous)

    def test_document_title_alone_is_not_authorship(self):
        for source, claim in [('Release checklist', 'Created a release checklist.'),
                              ('Meeting notes in Confluence', 'Wrote meeting notes in Confluence.'),
                              ('Shift runbook', 'Prepared a shift runbook.')]:
            self.assertEqual(as_work(source), source)
            self.assertTrue(unconfirmed(claim, ['Updated billing forms.', source]), source)
            self.assertTrue(unconfirmed(claim, [source]))
            self.assertFalse(unconfirmed(source, [source]))
        self.assertEqual(as_work('Reviewed the release checklist.'), 'Reviewed the release checklist.')

    def test_document_topics_are_not_incomplete_action_bullets(self):
        from resume_bot.latex import render, expected_text
        profile = dict(full_name='Fictional River', skills=[], education=[], projects=[], experience=[
            dict(position='Engineer', company='Example', start='2020', end='Present',
                 bullets=['Helped test the payment flow.', 'Support guide', 'Monthly review notes'])])
        tex = render(profile)
        self.assertIn('Work topics:', tex)
        self.assertIn('Support guide; Monthly review notes', tex)
        self.assertIn(r'\item Helped test the payment flow.', tex)
        self.assertNotIn(r'\item Support guide', tex)
        self.assertIn('Monthly review notes', ' '.join(expected_text(profile)))

    def test_no_new_scope_or_completion(self):
        for before, after in [('Did not deploy the changes.', 'Deployed the changes.'),
                              ('Planned to test backups.', 'Tested backups.'),
                              ('I never wrote reports.', 'Wrote reports.')]:
            self.assertTrue(additions(before, after, before))
            self.assertTrue(unconfirmed(after, [before]))
            self.assertFalse(unconfirmed(before, [before]))
        self.assertTrue(unconfirmed('Built payment services.', ['Helped build payment services.']))

    def test_a_held_line_never_holds_the_rest_of_its_job_to_typed_words(self):
        # The watcher's check (rewrite_problems) refused every reworded line of a job with a document's name or a qualified
        # note in it, so the whole job printed as typed ("argo cd rollouts" beside "Runbooks for on call").
        from resume_bot.ai_sections import rewrite_problems
        typed = ['runbooks for on call', 'argo cd rollouts', 'Did not deploy the billing changes.']
        source = {'experience': [dict(position='Site Reliability Engineer', company='Example', start='2021', end='Present',
                                      bullets=typed)], 'projects': []}

        def problems(lines):
            out = {'experience': [{**source['experience'][0], 'bullets': lines}], 'projects': []}
            return rewrite_problems(source, out, preserve_project_details=True)
        self.assertEqual(problems(['runbooks for on call', 'Carried out argo cd rollouts.', typed[2]]), [])
        for claim in (['Wrote runbooks for on call.', 'Carried out argo cd rollouts.', typed[2]],
                      ['runbooks for on call', 'Carried out argo cd rollouts.', 'Deployed the billing changes.']):
            self.assertTrue(problems(claim), claim)

    def test_goals_follow_work_without_copying_it(self):
        def evidence(line):
            return {'experience': [dict(position='Software Engineer', company='Fictional Studio', bullets=[line])],
                    'education': [], 'skills': [], 'projects': []}
        first, second = evidence('Checked keyboard navigation.'), evidence('Reviewed backup logs.')
        with patch('resume_bot.generate.generate', return_value={'strengths': ['clear communication', 'attention to detail']}):
            a, b = [write_summary(profile, 'Software Engineer', 3, [], object())[0] for profile in (first, second)]
        self.assertNotEqual(a, b)
        for text, profile in ((a, first), (b, second)):
            self.assertTrue(40 <= len(text.split()) <= 55)
            self.assertEqual(broad_objective_problems(text, profile, 'Software Engineer', 'first'), [])
        self.assertTrue(broad_objective_problems(a, second, 'Software Engineer', 'first'))
