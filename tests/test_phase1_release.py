"""Phase 1 release: permanent approval records, verbatim rendering of approved resumes, and an exhaustive PDF claim
audit. (Its AI builder page and the classic homepage were folded into the dashboard in December 2026: see
tests/test_one_dashboard.py.)"""
import json
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
from durable_imports import RETENTION, DurableImports  # noqa: E402
from resume_dashboard import Workspace  # noqa: E402
from resume_bot.claim_audit import claim_violations, matches_pdf_text
from resume_bot.profile import ProfileError
from resume_bot.workflow import normalize_request

PROFILE = {'full_name': 'Phase One Synthetic', 'email': 'phase1@example.com',
           'summary': 'Engineer focused on Python services.', 'skills': ['Python', 'SQL'],
           'experience': [{'company': 'Example Co', 'position': 'Engineer', 'start': 'Jan 2020',
                           'end': 'Present', 'bullets': ['Maintained billing APIs']}],
           'education': [{'institution': 'Example University', 'degree': 'BSc', 'end': '2019'}]}
CLAIMS = [
    {'id': '0', 'section': 'Summary', 'text': 'Engineer focused on Python services.',
     'provenance': 'unverified_suggestion', 'candidate_confirmed': True},
    {'id': '1', 'section': 'Skill', 'text': 'Python', 'provenance': 'verified_from_source', 'candidate_confirmed': True},
    {'id': '2', 'section': 'Skill', 'text': 'SQL', 'provenance': 'unsupported_role_keyword', 'candidate_confirmed': True},
    {'id': '3', 'section': 'Responsibility', 'text': 'Maintained billing APIs',
     'provenance': 'candidate_confirmed', 'candidate_confirmed': True, 'index': 0},
]
REQUEST = {'profile': PROFILE, 'target': {'role': 'backend-developer', 'template': 'standard', 'experience_years': 5}}


def approval(claims=CLAIMS):
    return {'operation': 'a' * 32, 'approved_by': 'f' * 64, 'claims': claims}


class ApprovedRequestTests(unittest.TestCase):
    def test_approved_marker_must_be_literal_true(self):
        _, target = normalize_request({**REQUEST, 'target': {**REQUEST['target'], 'approved': True}})
        self.assertIs(target['approved'], True)
        with self.assertRaises(ProfileError):
            normalize_request({**REQUEST, 'target': {**REQUEST['target'], 'approved': 'yes'}})
        self.assertNotIn('approved', normalize_request(REQUEST)[1])

    def test_classic_queue_cannot_mark_a_resume_approved(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(Path(directory), code_root=ROOT)
            data = json.dumps({**REQUEST, 'target': {**REQUEST['target'], 'approved': True}}).encode()
            with self.assertRaises(ValueError):
                workspace.enqueue(data)
            self.assertFalse(list(workspace.inbox.glob('*.json')))
            self.assertFalse(workspace.approvals.exists())

    def test_approved_resume_is_rendered_without_ai_rewording(self):
        from resume_bot.pipeline import process
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(Path(directory), code_root=ROOT)
            queued = workspace.enqueue(json.dumps(REQUEST).encode(), approval=approval())
            source = workspace.inbox / queued['name']
            with patch('resume_bot.pipeline.polish', side_effect=AssertionError('approved resume was reworded')):
                result = process(source, Path(directory) / 'output', polish_enabled=True)
            self.assertEqual(result['model'], 'disabled')
            self.assertIs(result['pdf_checks']['approved_claims_match'], True)
            profile = json.loads((Path(result['output']) / 'profile.json').read_text())
            self.assertEqual(profile['summary'], PROFILE['summary'])
            self.assertEqual(profile['experience'][0]['bullets'], PROFILE['experience'][0]['bullets'])


    def test_watcher_rejects_approved_job_with_missing_attestation(self):
        from resume_bot.compile import BuildError
        from resume_bot.pipeline import process
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(Path(directory), code_root=ROOT)
            result = workspace.enqueue(json.dumps(REQUEST).encode(), approval=approval())
            record_path = next(workspace.approvals.rglob('*.json'))
            record_path.unlink()
            with self.assertRaisesRegex(BuildError, 'approval is missing'):
                process(workspace.inbox / result['name'], workspace.output, polish_enabled=False)
            self.assertFalse(list(workspace.output.rglob('resume.pdf')))


class ApprovalRecordTests(unittest.TestCase):
    def test_record_is_written_with_the_job_and_survives_import_purge(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(Path(directory), code_root=ROOT)
            durable = DurableImports(Path(directory), draft=lambda *args: {})
            with patch.object(durable, 'start'):  # keep the row; no background worker in this test
                durable.enqueue('owner', 'b' * 32, '.pdf', b'{}')
            result = workspace.enqueue(json.dumps(REQUEST).encode(), approval=approval())
            self.assertTrue(result['created'])
            job = json.loads((workspace.inbox / result['name']).read_text())
            self.assertIs(job['target']['approved'], True)
            [record] = workspace.approvals_for(result['name'])
            self.assertEqual(record['job'], result['name'])
            self.assertEqual(record['claims'], CLAIMS)
            self.assertTrue(record['attested'])
            with closing(durable.connection()) as db, db:
                db.execute("UPDATE imports SET status='complete', activity=?", (time.time() - RETENTION - 1,))
                durable.purge(db, time.time())
                self.assertEqual(db.execute('SELECT COUNT(*) FROM imports').fetchone()[0], 0)
            self.assertEqual(workspace.approvals_for(result['name']), [record])

    def test_replays_do_not_duplicate_and_new_approvals_never_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(Path(directory), code_root=ROOT)
            first = workspace.enqueue(json.dumps(REQUEST).encode(), approval=approval())
            [original] = workspace.approvals_for(first['name'])
            path = workspace.approvals / Path(first['name']).stem / (original['record_id'] + '.json')
            before = path.read_bytes()
            again = workspace.enqueue(json.dumps(REQUEST).encode(), approval=approval())
            self.assertFalse(again['created'])
            self.assertEqual(len(workspace.approvals_for(first['name'])), 1)
            other = approval([{**claim, 'provenance': 'candidate_confirmed'} for claim in CLAIMS])
            workspace.enqueue(json.dumps(REQUEST).encode(), approval={**other, 'operation': 'c' * 32})
            self.assertEqual(len(workspace.approvals_for(first['name'])), 2)
            self.assertEqual(path.read_bytes(), before)

    def test_approval_lookup_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(Path(directory), code_root=ROOT)
            self.assertEqual(workspace.approvals_for('../../etc/passwd'), [])


class ClaimAuditTests(unittest.TestCase):
    record = {'attested': True, 'claims': CLAIMS}

    def test_every_generated_field_must_trace_to_an_approved_claim(self):
        self.assertEqual(claim_violations(PROFILE, self.record), [])
        for change in ({'summary': 'Award-winning architect.'}, {'skills': ['Python', 'Kubernetes']},
                       {'experience': [{**PROFILE['experience'][0], 'bullets': ['Led 40 engineers']}]},
                       {'certifications': ['AWS Certified Developer']},
                       {'projects': ['Ledger - Scaled to a million users']}):
            with self.subTest(change=change):
                self.assertTrue(claim_violations({**PROFILE, **change}, self.record))
        self.assertTrue(claim_violations(PROFILE, {**self.record, 'attested': False}))
        unapproved = [{**CLAIMS[0], 'candidate_confirmed': False}, *CLAIMS[1:]]
        self.assertTrue(claim_violations(PROFILE, {'attested': True, 'claims': unapproved}))

    def test_pdf_text_outside_the_approved_profile_is_reported(self):
        pdf = ('Phase One Synthetic\nphase1@example.com\nCAREER OBJECTIVE\nEngineer focused on Python\n'
               'services.\nTECHNICAL SKILLS\nSkills: Python • SQL\nPROFESSIONAL WORK EXPERIENCE\nEngineer | Example Co\n'
               'Jan 2020 – Present\n• Maintained billing APIs\nEDUCATION\nBSc | Example University\n2019')
        profile = normalize_request(REQUEST)[0]
        self.assertTrue(matches_pdf_text(pdf, profile, 5))
        self.assertFalse(matches_pdf_text(pdf + '\nLed a team of 40 engineers', profile, 5))
        self.assertFalse(matches_pdf_text(pdf.replace('Maintained billing APIs', 'Maintained APIs billing'), profile, 5))
        self.assertFalse(matches_pdf_text(pdf.replace('Maintained billing APIs', ''), profile, 5))



class ShippedPageTests(unittest.TestCase):
    def test_pages_have_no_double_encoded_characters(self):
        for name in ('automation.html', 'candidates.html', 'roles.html', 'apply.html', 'apply-status.html'):
            with self.subTest(name=name):
                text = (ROOT / 'dashboard' / name).read_text(encoding='utf-8')
                self.assertNotRegex(text, 'Â|â€')


class WatcherClaimAuditTests(unittest.TestCase):
    def test_tex_ligature_sequences_in_approved_text_still_match_the_real_pdf(self):
        from resume_bot.pipeline import process
        summary = "Led the ``Zero downtime'' migration in 2019--2020 --- and later 'C++' work."
        profile = {**PROFILE, 'summary': summary}
        claims = [{**CLAIMS[0], 'text': summary}, *CLAIMS[1:]]
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(Path(directory), code_root=ROOT)
            queued = workspace.enqueue(json.dumps({**REQUEST, 'profile': profile}).encode(), approval=approval(claims))
            result = process(workspace.inbox / queued['name'], workspace.output, polish_enabled=True)
            self.assertIs(result['pdf_checks']['approved_claims_match'], True)

    def test_watcher_fails_an_approved_job_whose_pdf_has_unapproved_text(self):
        from resume_bot import pipeline
        real = pipeline.render

        def injected(profile, template='standard', years=None, **layout):
            return real(profile, template, years, **layout).replace('\\end{document}', 'Led a team of 40 engineers\n\\end{document}')

        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(Path(directory), code_root=ROOT)
            queued = workspace.enqueue(json.dumps(REQUEST).encode(), approval=approval())
            with patch('resume_bot.pipeline.render', side_effect=injected):
                with self.assertRaisesRegex(Exception, 'differs from the candidate-approved resume'):
                    pipeline.process(workspace.inbox / queued['name'], workspace.output, polish_enabled=True)
            self.assertFalse(list(workspace.output.rglob('resume.pdf')))
            plain = Path(directory) / 'plain.json'
            plain.write_text(json.dumps(REQUEST))
            with patch('resume_bot.pipeline.render', side_effect=injected), \
                    patch('resume_bot.pipeline.polish', side_effect=lambda profile, *a, **k: (profile, {'changed': 0, 'rejected': 0})):
                # Non-approved jobs keep their existing checks; the claim audit is only for approved resumes.
                result = pipeline.process(plain, Path(directory) / 'output', polish_enabled=False)
            self.assertNotIn('approved_claims_match', result['pdf_checks'])

if __name__ == '__main__':
    unittest.main()
