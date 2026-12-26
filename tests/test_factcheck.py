"""The shared fact check: nothing prints that the candidate neither stated nor confirmed, and nothing of theirs is lost."""
import ast
import copy
import json
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from resume_bot.language import repair_line
from resume_bot import factcheck, pipeline
from resume_bot.ai_sections import polish_language, rewrite_problems, split_project, told_whole, write_sections
from resume_bot.automation import CONSENT_VERSION, verified_automation
from resume_bot.claims import LEADERSHIP, added_facts
from resume_bot.compile import BuildError
from resume_bot.factcheck import CheckedResume, Unconfirmed, confirmed_only, passed, seal, settle, told, unconfirmed

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
from automation_jobs import AutomationJobs  # noqa: E402
from resume_dashboard import Workspace  # noqa: E402

OWNER = 'e' * 64
LEADS = 'Monitors system performance and leads incident follow-up for production services.'
LED = 'Monitored system performance and led incident follow-up for production services.'
OWN = ['Developed ASP.NET Core APIs for lab test orders.', 'Tuned SQL Server queries for the billing reports.']


def resume(bullets, skills=('ASP.NET Core', 'SQL Server'), projects=()):
    return {'full_name': 'Asha Example (fictional)', 'headline': '.NET Developer', 'email': '', 'phone': '+91 90000 00009', 'location': '',
            'linkedin': '', 'github': '', 'summary': '', 'skills': list(skills), 'certifications': [], 'achievements': [],
            'projects': list(projects), 'education': [],
            'experience': [{'company': 'Example Systems (fictional)', 'position': 'Software Engineer', 'start': 'Jan 2021',
                            'end': 'Dec 2024', 'location': '', 'bullets': list(bullets)}]}


def record(own=OWN, ticked=None, detailed=None, unticked=(), **facts):
    ticked, detailed = ticked or {}, detailed or {}
    given = resume([*(line for line in own if line not in detailed.values()), *ticked, *(line for line in detailed if line not in ticked)], **facts)
    origin = {'bullets': [*own, *ticked], 'confirmed_lines': [*ticked, *detailed], 'confirmed_facts': ticked,
              'detailed': detailed, 'unticked': list(unticked)}
    return factcheck.record_of(given, origin, '\n'.join([*given['skills'], *own]))


class TheSharedRule(unittest.TestCase):
    def test_every_kind_of_claim_is_found_whatever_the_wording(self):
        for line, claim in ((LED, LEADERSHIP), ('Mentored developers on ASP.NET Core APIs for lab test orders.', LEADERSHIP),
                            ('Developed ASP.NET Core APIs for lab test orders with RabbitMQ.', 'mentions RabbitMQ'),
                            ('Developed 12 ASP.NET Core APIs for lab test orders.', 'mentions 12')):
            self.assertIn(claim, unconfirmed(line, OWN), line)
        self.assertTrue(unconfirmed('Developed ASP.NET Core APIs for pharmacy refunds.', OWN), 'another business subject')
        self.assertTrue(unconfirmed('Wrote the API documentation.', ['Assisted with the API documentation.']), 'helped only')
        self.assertEqual(unconfirmed('Developed APIs in ASP.NET Core for lab test orders.', OWN), [])

    def test_the_candidates_own_words_are_never_judged(self):
        own = ['Led a team of 4.', 'Cut Kubernetes costs by 30%.']
        self.assertEqual([unconfirmed(line, own) for line in own], [[], []])
        stated = resume(own)
        kept, held = confirmed_only(stated, record(own))
        after, _, back = settle(kept, kept, record(own))
        self.assertEqual((after['experience'][0]['bullets'], held, back), (own, [], []))
        self.assertEqual(passed(seal(after, kept, record(own)))['experience'][0]['bullets'], own)

    def test_the_rewrite_check_and_the_language_pass_use_it(self):
        with patch('resume_bot.factcheck.unconfirmed', return_value=['a claim']) as rule:
            problems = rewrite_problems(resume(OWN), resume([OWN[0], 'Tuned SQL Server queries for billing reports.']))
        self.assertIn('job 0: a claim', problems)
        rule.assert_called()

    def test_no_model_is_involved(self):
        tree = ast.parse((ROOT / 'resume_bot' / 'factcheck.py').read_text(encoding='utf-8'))
        modules = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)} | {
            alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
        self.assertFalse(modules & {'ollama', 'cloud', 'model_runtime', 'model_settings', 'generate', 'requests', 'urllib'}, modules)
        self.assertFalse([arg.arg for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) for arg in node.args.args if arg.arg == 'ai'])


class AfterEveryChange(unittest.TestCase):
    def test_leads_is_caught_again_after_the_tense_repair(self):
        # The benchmark case of 25 Dec 2026: "leads" was ticked without a question, and printed as "led".
        never_asked = record(ticked={LEADS: []})
        kept, held = confirmed_only(resume([*OWN, LEADS]), never_asked)
        self.assertEqual(kept['experience'][0]['bullets'], OWN)
        self.assertIn(LEADERSHIP, held[0]['claims'])
        self.assertIn('Not printed', told(held)[0])
        self.assertIn('which you did not confirm', told(held)[0])
        # Even when the line got past every earlier step, no PDF is made with it, in either tense.
        for line in (LEADS, LED):
            with self.assertRaises(Unconfirmed):
                seal(resume([*OWN, line]), resume([*OWN, LEADS]), never_asked)
        confirmed = record(ticked={LEADS: [LEADERSHIP]})
        self.assertEqual(passed(seal(resume([*OWN, LED]), resume([*OWN, LEADS]), confirmed))['experience'][0]['bullets'][-1], LED)

    def test_a_repair_that_adds_a_claim_is_undone_word_for_word(self):
        for changed in ('Tuned SQL Server queries for the billing reports with Redis.', 'Tuned 40 SQL Server queries for the billing reports.',
                        'Led tuning of SQL Server queries for the billing reports.', 'Tuned SQL Server queries for payroll reports.'):
            after, _, held = settle(resume([OWN[0], changed]), resume(OWN), record())
            self.assertEqual(sorted(after['experience'][0]['bullets']), sorted(OWN), changed)
            self.assertEqual(held[0]['line'], changed)
            self.assertIn(OWN[1], told(held)[0])
            seal(after, resume(OWN), record())

    def test_an_unticked_line_or_detail_never_prints(self):
        offered = 'Tuned SQL Server queries with covering indexes for reports.'
        rec = record(unticked=[offered, 'expiry times'])
        kept, held = confirmed_only(resume([*OWN, offered]), rec)
        self.assertEqual(kept['experience'][0]['bullets'], OWN)
        self.assertEqual(held[0]['claims'], [factcheck.NEVER_TICKED])
        with self.assertRaises(Unconfirmed):
            seal(resume([OWN[0], OWN[1][:-1] + ', with expiry times.']), resume(OWN), rec)

    def test_ticked_details_print_and_a_refused_one_leaves_the_line_as_typed(self):
        full = OWN[1][:-1] + ', with query plans.'
        rec = record(detailed={full: OWN[1]}, unticked=['date filters'])
        stated = resume([OWN[0], full])
        kept, held = confirmed_only(stated, rec)
        self.assertEqual((kept['experience'][0]['bullets'], held), ([OWN[0], full], []))
        self.assertEqual(passed(seal(kept, kept, rec))['experience'][0]['bullets'][1], full)
        after, _, _ = settle(resume(OWN), resume(OWN), record(unticked=['query plans']))
        self.assertEqual(after['experience'][0]['bullets'], OWN)

    def test_a_completed_line_that_does_not_pass_leaves_the_line_as_typed(self):
        # Seen in the fifth unseen set: the completed line was held back, and what the person had typed was lost with it.
        full = OWN[1][:-1] + ', with Redis caching.'
        rec = record(detailed={full: OWN[1]}, ticked={full: []})
        kept, held = confirmed_only(resume([OWN[0], full]), rec)
        self.assertEqual(kept['experience'][0]['bullets'], OWN)
        self.assertEqual((held[0]['line'], held[0]['instead']), (full, [OWN[1]]))
        self.assertIn(OWN[1], told(held)[0])
        self.assertEqual(passed(seal(kept, kept, rec))['experience'][0]['bullets'], OWN)

    def test_a_confirmed_line_whose_words_are_only_scattered_over_the_others_is_put_back_whole(self):
        # Seen when the fifth unseen set was run again: "resource limits" was only in the line on the Helm charts, and "ticket
        # gate services" only in the one on Terraform, so the line that tells them together was gone and nothing noticed.
        own = ['Handled Kubernetes deployments for ticket gate services, with rolling updates and resource limits.',
               'Wrote Helm charts for each environment, with resource limits.',
               'Used Terraform to manage infrastructure for ticket gate services.']
        tools = ('Kubernetes', 'Helm', 'Terraform')
        scattered = ['Implemented rolling updates for Kubernetes deployments.', *own[1:]]
        self.assertFalse(told_whole(own[0], scattered))
        after, _, held = settle(resume(scattered, skills=tools), resume(own, skills=tools), record(own=own, skills=tools))
        self.assertIn(own[0], after['experience'][0]['bullets'])
        self.assertIn(own[0], told(held)[0])
        # A long line told in two lines that say nothing else is told whole.
        self.assertTrue(told_whole('Wrote Helm charts for each environment and tuned Redis for ticket gates.',
                                   ['Wrote Helm charts for each environment.', 'Tuned Redis for ticket gates.']))

    def test_a_tool_typed_in_its_short_form_is_their_own_word(self):
        own = 'Express APIs for shift swaps.'
        self.assertEqual(added_facts(own[:-1] + ', with request validation, error handling and pagination.', own, [own]), [])
        self.assertEqual(added_facts('Developed ' + own, own, [own]), [])

    def test_what_was_confirmed_by_name_holds_for_the_line_they_edited(self):
        offered = 'Automated unit tests for claim validation logic using JUnit and Mockito.'
        edited = 'Automated unit tests for claim validation logic using JUnit.'
        question = {'id': 'experience.0.bullets', 'field': 'bullets', 'value': '', 'suggestions': [offered],
                    'suggestion_facts': [['JUnit', 'Mockito']]}
        named, _ = factcheck.confirmations([question], {question['id']: [edited]}, {question['id']: ['JUnit']}, {})
        self.assertEqual(named, {edited: ['JUnit']})
        named, _ = factcheck.confirmations([question], {question['id']: [edited]}, {}, {})
        self.assertEqual(named, {edited: []}, 'never without their tick')

    def test_projects_and_skills_are_checked_too(self):
        project = 'Clinic Queue - ASP.NET Core - Built the token screen for a clinic queue.'
        given = resume(OWN, projects=[project])
        rec = record(projects=[project])
        self.assertIsInstance(seal(given, given, rec), CheckedResume)
        with self.assertRaises(Unconfirmed):
            seal(resume(OWN, projects=[project[:-1] + ' with Kafka.']), given, rec)
        with self.assertRaises(Unconfirmed):
            seal(resume(OWN, projects=[project], skills=('ASP.NET Core', 'SQL Server', 'Terraform')), given, rec)
        after, _, held = settle(resume(OWN, projects=[project[:-1] + ' with Kafka.']), given, rec)
        self.assertEqual(after['projects'], [project])
        self.assertIn('Kafka', json.dumps(held))


class FailsClosed(unittest.TestCase):
    def test_an_error_inside_the_check_prints_only_the_candidates_words(self):
        full = OWN[1][:-1] + ', with query plans.'
        rec = record(ticked={LEADS: [LEADERSHIP]}, detailed={full: OWN[1]})
        stated = resume([OWN[0], full, LEADS])
        with patch('resume_bot.factcheck.unconfirmed', side_effect=RuntimeError('broken rule')):
            kept, held = confirmed_only(stated, rec)
            self.assertEqual(kept['experience'][0]['bullets'], OWN)
            self.assertEqual({item['line'] for item in held}, {full, LEADS})
            after, sources, back = settle(resume(['Tuned SQL queries.', LED]), stated, rec)
            self.assertEqual(after['experience'][0]['bullets'], OWN)
            self.assertEqual(sources['experience'][0]['bullets'], OWN)
            self.assertTrue(all(factcheck.NOT_CHECKED in item['claims'] for item in back))
            seal(after, sources, rec)  # the candidate's own words need no rule to be true
            with self.assertRaises(Unconfirmed):
                seal(resume([*OWN, LED]), stated, rec)

    def test_a_check_that_takes_too_long_is_a_failed_check(self):
        with patch.object(factcheck, 'SECONDS', -1), patch.object(factcheck._Clock.__init__, '__defaults__', (-1,)):
            kept, held = confirmed_only(resume([*OWN, LEADS]), record(ticked={LEADS: [LEADERSHIP]}))
        self.assertEqual(kept['experience'][0]['bullets'], OWN)
        self.assertEqual(held[0]['claims'], [factcheck.NOT_CHECKED])

    def test_a_missing_record_builds_nothing(self):
        approval = {'automation': {'v': 10, 'sources': resume(OWN)}}
        with self.assertRaises(BuildError):
            pipeline._final_check(resume(OWN), resume(OWN), None, approval)
        approval['automation']['record'] = record()
        self.assertIsInstance(pipeline._final_check(resume(OWN), resume(OWN), None, approval), CheckedResume)


class TheBuilderTakesOnlyACheckedResume(unittest.TestCase):
    def test_unchecked_forged_or_changed_text_is_refused(self):
        checked = seal(resume(OWN), resume(OWN), record())
        with self.assertRaises(TypeError):
            CheckedResume(resume(OWN))
        forged = object.__new__(CheckedResume)
        forged._profile, forged._digest, forged._mark = resume([LED]), factcheck._digest(resume([LED])), object()
        changed = seal(resume(OWN), resume(OWN), record())
        changed._profile['experience'][0]['bullets'].append(LED)
        with tempfile.TemporaryDirectory() as folder, patch('resume_bot.pipeline.compile_latex') as compiler:
            folder = Path(folder)
            for given in (resume(OWN), json.dumps(resume(OWN)), None, forged, changed):
                with self.assertRaises(Unconfirmed):
                    pipeline._write_latex(folder, given, 'standard', None)
                (folder / 'main.tex').write_text('x', encoding='utf8')
                with self.assertRaises(Unconfirmed):
                    pipeline._timed_compile(folder, given, 'standard', None)
            pipeline._write_latex(folder, checked, 'standard', None)
            pipeline._timed_compile(folder, checked, 'standard', None)
            compiler.assert_called_once()
            text = (folder / 'main.tex').read_text(encoding='utf8')
            (folder / 'main.tex').write_text(text.replace('Tuned', 'Led the team that tuned'), encoding='utf8')
            with self.assertRaises(BuildError):
                pipeline._timed_compile(folder, checked, 'standard', None)
            compiler.assert_called_once()

    def test_no_other_code_makes_a_resume_pdf(self):
        callers = []
        for path in [*(ROOT / 'resume_bot').glob('*.py'), ROOT / 'dashboard' / 'automation_jobs.py', ROOT / 'dashboard' / 'resume_dashboard.py']:
            for function in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    callers += [f'{path.name}:{function.name}' for node in ast.walk(function) if isinstance(node, ast.Call)
                                and getattr(node.func, 'id', getattr(node.func, 'attr', '')) == 'compile_latex']
        self.assertEqual(set(callers), {'pipeline.py:_timed_compile'})


class LinesPrintAsTyped(unittest.TestCase):
    def test_complete_lines_are_not_sent_to_the_model_and_print_as_confirmed(self):
        given = resume(['Built the donor retention dashboards in Power BI, with DAX measures.', 'Scheduled the jobs in Airflow.'], skills=('Power BI', 'Airflow'))
        with patch('resume_bot.ai_sections.write_experience', side_effect=AssertionError('nothing to rewrite')), \
                patch('resume_bot.generate.generate', side_effect=RuntimeError('no model')):
            out, report = write_sections(given, {}, 'Data Analyst', None)
        self.assertEqual(out['experience'][0]['bullets'], given['experience'][0]['bullets'])
        self.assertIn('printed as confirmed', json.dumps(report['sections']['experience_0']))

    def test_a_note_the_rules_can_word_needs_no_model(self):
        given = resume(['Nightly suites in Jenkins.', 'Scheduled the jobs in Airflow.'], skills=('Jenkins', 'Airflow'))
        with patch('resume_bot.ai_sections.write_experience', side_effect=AssertionError('nothing to rewrite')), \
                patch('resume_bot.generate.generate', side_effect=RuntimeError('no model')):
            out, _ = write_sections(given, {}, 'QA Engineer', None)
        self.assertEqual(out['experience'][0]['bullets'], ['Ran nightly suites in Jenkins.', 'Scheduled the jobs in Airflow.'])

    def test_only_the_line_that_needs_it_is_reworded(self):
        given = resume(['Scheduled the jobs in Airflow.', 'Report generation in Excel for the sales offices.'], skills=('Airflow', 'Excel'))
        rewritten = (['Scheduled jobs in Airflow.', 'Generated reports in Excel for the sales offices.'], [])
        with patch('resume_bot.ai_sections.write_experience', return_value=rewritten), \
                patch('resume_bot.generate.generate', side_effect=RuntimeError('no model')):
            out, _ = write_sections(given, {}, 'Data Analyst', None)
        self.assertEqual(out['experience'][0]['bullets'], ['Scheduled the jobs in Airflow.', 'Generated reports in Excel for the sales offices.'])


class TheWholeJob(unittest.TestCase):
    """From the form to the packet for the builder, with a model that breaks the rules at one step."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Workspace(Path(self.temp.name), code_root=ROOT)
        self.jobs = AutomationJobs(self.workspace)
        self.jobs.start = lambda: None
        self.identifier = self.jobs.enqueue(OWNER, {'consent': CONSENT_VERSION, 'role': 'Python Backend Developer', 'candidate': {
            'full_name': 'Asha Example (fictional)', 'phone': '+91 9000000002', 'email': 'asha@example.com', 'skills': 'Python, Django, Redis',
            'work_experience': [{'company': 'Example Cloud (fictional)', 'position': 'Backend Engineer', 'start': 'Jan 2022',
                                 'end': 'Present', 'responsibilities': 'Built refund APIs in Django.\nCached price lists in Redis.'}],
            'education': [{'degree': 'B.E. Computer Engineering', 'university': 'Example Institute (fictional)',
                           'graduation_year': '2019'}]}})
        self.prepare()
        self.questions = self.jobs.list(OWNER, self.identifier)[0]['questions']
        self.work = next(q for q in self.questions if q['field'] == 'bullets')

    def prepare(self, *patches):
        with closing(self.jobs.connection()) as db:
            row = db.execute('SELECT * FROM automation WHERE id=?', (self.identifier,)).fetchone()
        with patch('resume_bot.generate.generate', side_effect=RuntimeError('no usable answer')), \
                patch('resume_bot.automation.generate', return_value={}), \
                patch.object(self.workspace, 'enqueue', return_value={'name': f'private-{OWNER}-{"7" * 64}.json'}) as enqueue:
            for item in patches:
                item.start()
            try:
                self.jobs._prepare(row)
            finally:
                for item in patches:
                    item.stop()
        return enqueue

    def printed(self, *patches, **details):
        self.jobs.answer(OWNER, self.identifier, {q['id']: q['value'] for q in self.questions}, **details)
        enqueue = self.prepare(*patches)
        packet, approval = json.loads(enqueue.call_args[0][0]), enqueue.call_args.kwargs['approval']
        self.assertTrue(verified_automation(packet['profile'], packet['target'], approval), 'the builder accepts it')
        self.assertIsInstance(pipeline._final_check(packet['profile'], packet['profile'], packet['target'], approval), CheckedResume)
        return packet['profile'], approval, self.jobs.list(OWNER, self.identifier)[0]['notice']

    def test_a_claim_brought_in_by_any_one_step_is_held_back_and_the_candidate_is_told(self):
        bad = 'Led the team that cached price lists in Redis and Memcached.'

        def rewritten(profile, *_, **__):
            out = copy.deepcopy(profile)
            out['experience'][0]['bullets'][1] = bad
            return out, {'sections': {}}

        profile, approval, notice = self.printed(patch('resume_bot.ai_sections.write_sections', rewritten))
        self.assertEqual(sorted(profile['experience'][0]['bullets']), ['Built refund APIs in Django.', 'Cached price lists in Redis.'])
        self.assertTrue(any('Memcached' in note and 'Cached price lists in Redis.' in note for note in notice), notice)
        self.assertEqual(approval['automation']['writing']['held_back'][0]['line'], bad)

    def test_a_repeated_ai_line_costs_the_ai_wording_not_the_resume(self):
        # Seen in the fifth unseen set: the reworded line printed beside the line it was made from, and no resume was built.
        def rewritten(profile, *_, **__):
            out = copy.deepcopy(profile)
            out['experience'][0]['bullets'] = ['Built refund APIs in Django.', 'Cached price lists in Redis.', 'Cached the price lists using Redis.']
            return out, {'sections': {}}

        profile, _, notice = self.printed(patch('resume_bot.ai_sections.write_sections', rewritten))
        self.assertEqual(profile['experience'][0]['bullets'], ['Built refund APIs in Django.', 'Cached price lists in Redis.'])
        self.assertTrue(any('repeated work lines' in note for note in notice), notice)

    def test_an_error_in_the_check_leaves_the_candidates_own_resume(self):
        details = {self.work['id']: {'1': ['expiry times']}}
        profile, approval, notice = self.printed(patch('resume_bot.factcheck.unconfirmed', side_effect=RuntimeError('broken')),
                                                 details_confirmed=details)
        self.assertEqual(profile['experience'][0]['bullets'], ['Built refund APIs in Django.', 'Cached price lists in Redis.'])
        self.assertTrue(any('expiry times' in note and factcheck.NOT_CHECKED in note for note in notice), notice)

    def test_what_was_ticked_and_what_was_not_is_kept_with_the_approval(self):
        profile, approval, _ = self.printed(details_confirmed={self.work['id']: {'1': ['expiry times']}})
        told_line = 'Cached price lists in Redis, with expiry times.'
        self.assertIn(told_line, profile['experience'][0]['bullets'])
        kept = approval['automation']['record']
        self.assertEqual(kept['detailed'], {told_line: 'Cached price lists in Redis.'})
        self.assertEqual(kept['jobs'], [['Built refund APIs in Django.', 'Cached price lists in Redis.']])
        offered = self.work['line_details'][1]['details']
        self.assertTrue(set(offered) - {'expiry times'} <= set(kept['unticked']))
        self.assertNotIn('expiry times', kept['unticked'])


class AVerbIsNeutralItsNounIsNot(unittest.TestCase):
    """"Reviewed" may open a reworded line; "code reviews" in a line that never spoke of them is a claim (26 Dec 2026)."""

    def test_an_act_named_beside_the_work_must_be_said(self):
        for line, own in (('Guided 2 juniors through code reviews.', 'Guided 2 juniors.'),
                          ('Guided 2 juniors, with code reviews.', 'Guided 2 juniors.'),
                          ('Built APIs in Java, reviewing code.', 'Built APIs in Java.'),
                          ('Built APIs in Java, with documentation.', 'Built APIs in Java.'),
                          ('Built APIs in Java, with testing.', 'Built APIs in Java.'),
                          ('Built APIs in Java, with updates.', 'Built APIs in Java.'),
                          ('Built APIs in Java, with background processes.', 'Built APIs in Java.')):
            self.assertTrue(unconfirmed(line, [own]), line)

    def test_what_was_said_in_another_form_still_passes(self):
        for line, own in (('Reviewed code for 2 juniors.', 'Code reviews for 2 juniors.'),
                          ('Wrote documentation for the payment APIs.', 'Documented the payment APIs.'),
                          ('Tested the checkout page.', 'Testing of the checkout page.'),
                          ('Performed testing of the checkout page.', 'Tested the checkout page.')):
            self.assertEqual(unconfirmed(line, [own]), [], line)


class TwoTrueLinesMakeNoThird(unittest.TestCase):
    """Facts of two confirmed lines told as one piece of work (26 Dec 2026): each was confirmed, that they belong together was not."""
    SAID = ['Prepared daily attendance reports for 12 warehouses.', 'Merged files with VBA macros.',
            'Spring Boot services for seat blocks.', 'Wrote service classes in Java, with custom exceptions.']

    def test_a_detail_of_another_line_is_refused(self):
        for line in ('Prepared daily attendance reports for 12 warehouses using VBA macros.',
                     'Developed Spring Boot services for seat blocks with custom exceptions.'):
            self.assertTrue(any('ties' in claim for claim in unconfirmed(line, self.SAID)), line)

    def test_each_line_and_a_true_merge_pass(self):
        for line in ('Prepared attendance reports for 12 warehouses daily.', 'Developed Spring Boot services for seat blocks.',
                     'Prepared daily attendance reports for 12 warehouses and merged files with VBA macros.'):
            self.assertEqual(unconfirmed(line, self.SAID), [], line)

    def test_typed_lines_that_stand_beside_each_other_are_not_run_together(self):
        typed = ['split of one big module into 9', 'staged rollouts on Play Store', 'pass top up over NFC']
        self.assertTrue(unconfirmed('Split one big module into 9 staged rollouts on Play Store.', typed))
        self.assertEqual(unconfirmed('Split one big module into 9.', typed), [])

    def test_the_final_step_puts_the_confirmed_line_back(self):
        sources = resume(self.SAID)
        written = resume(['Prepared daily attendance reports for 12 warehouses using VBA macros.', *self.SAID[1:]])
        kept = factcheck.own_record(sources)
        settled, _, held = factcheck.settle(written, sources, kept)
        self.assertCountEqual(settled['experience'][0]['bullets'], self.SAID)
        self.assertTrue(held, 'and it is told')
        self.assertTrue(factcheck.claims_left(written, sources, kept), 'the last check refuses it for every model')


class AnotherActThanTheirs(unittest.TestCase):
    """Wordings of the tenth unseen set and of 340 notes written to look like it (26 December 2026): each says another thing than the note."""
    def test_two_joined_words_become_verbs_only_where_both_are_known_to_be_done_to_it(self):
        for note, wrong in (('build and scan jobs in GitLab CI', 'Built and scan jobs in GitLab CI.'), ('build and scan jobs in GitLab CI', 'Built and scanned jobs in GitLab CI.'),
                            ('access and audit logs', 'Accessed and audited logs.'), ('code and design reviews', 'Coded and designed reviews.'),
                            ('query and index tuning', 'Queried and indexed tuning.'), ('friend requests and blocks', 'Enabled friends to request and blocks.')):
            self.assertTrue(unconfirmed(wrong, [note]), wrong)
            self.assertEqual(unconfirmed(repair_line(note, tense='past'), [note]), [], note)
            self.assertNotEqual(repair_line(note, tense='past'), wrong)
        for note, right in (('build and deploy services', 'Built and deployed services.'), ('process and store invoices', 'Processed and stored invoices.'),
                            ('build and maintain jobs in GitLab CI', 'Built and maintained jobs in GitLab CI.'),
                            ('friends vote for a movie and see the winner', 'Enabled friends to vote for a movie and see the winner.')):
            self.assertEqual(repair_line(note, tense='past'), right)
            self.assertEqual(unconfirmed(right, [note]), [], right)

    def test_a_thing_that_was_only_named_gets_no_act_of_its_own(self):
        typed = ['slot booking for a driving school', 'fee receipts by mail', 'code reviews for a team of 6', 'price list updates']
        self.assertTrue(unconfirmed('Processed fee receipts by mail.', typed))
        beside = ['release steps in Azure DevOps', 'Set up release pipelines for automated deployments.', 'guiding 3 developers']
        self.assertTrue(unconfirmed('Automated release steps in Azure DevOps.', beside), 'the act of the line beside it')
        self.assertEqual(unconfirmed('Guided 3 developers.', beside), [])
        for line in ('Developed fee receipts by mail.', 'Reviewed code for a team of 6.', 'Updated the price list.'):
            self.assertEqual(unconfirmed(line, typed), [], line)

    def test_training_people_in_their_own_words_is_no_new_claim(self):
        self.assertEqual(unconfirmed('Trained new testers.', ['training of new testers']), [])
        self.assertTrue(unconfirmed('Trained new testers.', ['training material for new branches']))
        for line in ('Led the test team.', 'Trained new testers and mentored developers.', 'Mentored new testers.', 'Trained two developers.'):
            self.assertIn(LEADERSHIP, added_facts(line, 'training of new testers'), line + ': still asked about by name')
        typed = ['training of new testers', 'flaky test board in Grafana']
        settled, _, held = factcheck.settle(resume(['Trained new testers on Kubernetes.', typed[1]]), resume(typed), factcheck.own_record(resume(typed)))
        self.assertIn('Training of new testers', settled['experience'][0]['bullets'], 'their line, with a capital')
        self.assertTrue(held)

    def test_a_typed_line_whose_repair_is_refused_still_opens_with_a_capital(self):
        project = 'Home Lab Status - Tech stack: Docker, GitHub Actions, Linux | images built by GitHub Actions | disk and heat graphs in Grafana | backup restore test'
        source = resume([], projects=[project])
        silent = type('Silent', (), {'model': 'silent', 'generate': lambda self, prompt, schema=None: {}})()
        out, _ = polish_language(source, copy.deepcopy(source), silent)
        points = split_project(out['projects'][0])[2]
        self.assertEqual(len(points), 3)
        self.assertTrue(all(point[:1].isupper() for point in points), points)

    def test_how_often_stays_with_what_it_was_said_of(self):
        self.assertTrue(unconfirmed('Reviewed weekly wrong grades.', ['weekly review of wrong grades']))
        self.assertEqual(unconfirmed('Reviewed wrong grades weekly.', ['weekly review of wrong grades']), [])
        self.assertEqual(unconfirmed('Prepared daily sales reports.', ['daily reports of sales']), [])

    def test_a_word_is_not_said_twice_in_two_forms(self):
        self.assertTrue(unconfirmed('Designed price test for pricing.', ['price test design']))
        self.assertEqual(unconfirmed('Designed a price test.', ['price test design']), [])


if __name__ == '__main__':
    unittest.main()
