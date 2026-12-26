"""Details for the candidate's own short lines: their words stay, only what they tick is added (resume_bot.detail)."""
import copy
import json
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from resume_bot.automation import CONSENT_VERSION, AnswerError, apply_answers
from resume_bot.detail import (DETAILS, TECHNIQUES, apply_details, as_offered, detail_problem, draft_line_details, known_details,
                               lead, short_lines, tidy, with_details)
from resume_bot.language import line_problems, new_defects, repair_line
from resume_bot.ollama import OllamaUnavailableError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
from automation_jobs import AutomationJobs  # noqa: E402
from resume_dashboard import Workspace  # noqa: E402

OWNER = 'd' * 64
CACHED = 'Cached lot details in Redis.'
PROFILE = {'full_name': 'Asha Example (fictional)', 'email': '', 'phone': '+91 90000 00009', 'location': '',
           'skills': ['Redis', 'Node.js'], 'certifications': [], 'achievements': [], 'projects': [],
           'experience': [{'company': 'Example Systems (fictional)', 'position': 'Software Engineer', 'start': 'Jan 2021',
                           'end': 'Present', 'location': '', 'bullets': [CACHED, 'Led four developers.']}],
           'education': [{'institution': 'Example Institute of Technology', 'degree': 'B.Tech', 'start': '', 'end': '2020', 'details': ''}]}


def answered(details):
    return lambda ai, prompt, **_: {'lines': details}


class TheSentence(unittest.TestCase):
    def test_the_candidates_words_stay_and_the_details_follow(self):
        for line, details, told in (
                (CACHED, ['expiry times', 'cache invalidation on updates'],
                 'Cached lot details in Redis, with expiry times and cache invalidation on updates.'),
                ('Scheduled photo uploads with WorkManager.', ['network constraints', 'retry with backoff', 'unique work names'],
                 'Scheduled photo uploads with WorkManager, using network constraints, retry with backoff and unique work names.'),
                ('Wrote Espresso tests for the inspection flow.', ['view matchers'],
                 'Wrote Espresso tests for the inspection flow, covering view matchers.'),
                ('Assisted with Express.js routes for payments.', ['callback verification'],
                 'Assisted with Express.js routes for payments, including callback verification.'),
                ('Reviewed pull requests for a team of five.', ['naming conventions', 'test coverage'],
                 'Reviewed pull requests for a team of five, checking naming conventions and test coverage.'),
                ('Fixed defects raised by the support desk.', ['log analysis'],
                 'Fixed defects raised by the support desk, using log analysis.')):
            self.assertEqual(with_details(line, details), told)
            self.assertEqual(new_defects(repair_line(told), repair_line(line)), [], told)
        self.assertEqual(with_details(CACHED, []), CACHED)

    def test_every_known_detail_is_a_noun_phrase_that_reads_after_a_line(self):
        for _, details in TECHNIQUES:
            self.assertGreaterEqual(len(details), DETAILS)
            for item in details:
                self.assertFalse(' and ' in item and item != 'start and stop schedules' and 'dimension' not in item, item)
                told = with_details('Developed the loan service for branch staff.', [item])
                self.assertEqual(line_problems(told, tense='past'), [], told)

    def test_the_known_details_fit_the_work_of_the_line(self):
        self.assertIn('expiry times', known_details(CACHED))
        self.assertIn('lag features', known_details('Built demand forecasts for spare parts with XGBoost.'))
        self.assertIn('log analysis', known_details('Assisted with crash fixes reported in Firebase.'))
        self.assertNotIn('boundary values', known_details('Classified headlines with logistic regression.'))
        self.assertEqual(lead('Developed ASP.NET Core APIs for lab test orders.'), 'with')  # "test orders" are no tests
        self.assertEqual(known_details('Supported the marketing team with campaign numbers.'), [])
        self.assertEqual(known_details('Worked with designers on page layouts.'), [], 'what was discussed is no list of what was built')
        self.assertEqual(known_details('Collaborated with designers on page layouts.'), [])

    def test_the_joining_word_fits_the_work(self):
        from resume_bot.detail import tidy
        for line, detail, told in (
                ('Guided 2 juniors.', 'code reviews', 'Guided 2 juniors through code reviews.'),
                ('Mentored three analysts.', 'pair programming', 'Mentored three analysts through pair programming.'),
                ('Hosted the notice site on EC2 with Nginx.', 'disk space alarms',
                 'Hosted the notice site on EC2 with Nginx, including disk space alarms.'),
                ('Predicted late rent payments with XGBoost.', 'cross-validation', 'Predicted late rent payments with XGBoost, using cross-validation.'),
                ('Tuned 2 slow jobs.', tidy('partitioning tables'), 'Tuned 2 slow jobs, using table partitioning.')):
            self.assertEqual(with_details(line, [detail]), told)
            self.assertEqual(line_problems(told, tense='past'), [], told)
        for raw, tidied in (('handling errors', 'error handling'), ('loading states', 'loading states'), ('validating inputs', 'input validation'),
                            ('rolling updates', 'rolling updates'), ('missing values', 'missing values')):
            self.assertEqual(tidy(raw), tidied)

    def test_only_short_complete_lines_are_offered_details(self):
        long = 'Built payment status screens in React.js that show each transfer with its bank reference and retry state.'
        self.assertEqual(short_lines([CACHED, long, 'Java, Spring', 'Users save trips. The map shows them.']), [CACHED])


class ProposedDetails(unittest.TestCase):
    def test_vague_claiming_or_foreign_phrases_are_refused(self):
        for detail in ('best practices', 'improved performance', 'high availability', 'user experience', 'various features',
                       'Memcached fallback', 'zero downtime', '40 lots', 'configure the alerts', 'expiry and eviction',
                       'data visualization', 'mentoring juniors', 'lot details', 'API endpoints', 'UI interactions',
                       'background processing', 'in a healthcare setting', 'exported to files', 'across regions'):
            self.assertIsNotNone(detail_problem(CACHED, detail, ['Redis', 'Node.js'], []), detail)
        for detail in ('retry settings', 'retry options'):  # printed as "with retries, using retry settings" (unseen people, 26 Dec 2026)
            self.assertEqual(detail_problem('Airflow DAG with retries', detail, ['Airflow'], []), 'repeats the line', detail)
        self.assertIsNone(detail_problem('Airflow DAG with retries', 'task dependencies', ['Airflow'], []))
        for detail in ('hash keys', 'connection retries', 'eviction settings', 'key prefixes'):
            self.assertIsNone(detail_problem(CACHED, detail, ['Redis', 'Node.js'], []), detail)

    def test_the_same_detail_in_other_words_is_not_offered_twice(self):
        line = 'Assisted with load failures in the morning shift.'
        model = answered([{'index': 0, 'details': ['error logs review', 'late file checks']}])
        with patch('resume_bot.generate.generate', model), patch('resume_bot.detail.known_details', return_value=['log analysis']):
            offered = draft_line_details(PROFILE, [line], 'Data Engineer', object())[line]
        self.assertIn('log analysis', offered)
        self.assertNotIn('error logs review', offered)
        self.assertIn('late file checks', offered)

    def test_a_testing_line_gets_testing_details_whatever_it_checks(self):
        for line in ('Automated login and renewal checks on a loan portal.', 'Tested the checkout and payment pages.'):
            self.assertIn('invalid input cases', known_details(line), line)
            self.assertNotIn('password hashing', known_details(line), line)
        self.assertIn('password hashing', known_details('Added login with Spring Security.'))
        self.assertIn('schema tests', known_details('Wrote data checks in dbt for the claims mart.'))  # its tool decides first

    def test_the_model_only_fills_up_what_is_known(self):
        asked = []

        def model(ai, prompt, **_):
            asked.append(prompt)
            return {'lines': [{'index': 0, 'details': ['with sprint planning.', 'best practices', 'daily stand-ups']}]}
        with patch('resume_bot.generate.generate', model):
            offered = draft_line_details(PROFILE, [CACHED, 'Led four developers.'], 'Software Engineer', object())
            self.assertEqual(offered, {CACHED: known_details(CACHED), 'Led four developers.': ['sprint planning', 'daily stand-ups']})
            self.assertEqual(len(asked), 1)
            self.assertNotIn(CACHED, asked[0], 'only the line nothing is known about')
            draft_line_details(PROFILE, [CACHED], 'Software Engineer', object())
        self.assertEqual(len(asked), 1, 'no request when every line has its details')

    def test_a_model_that_answers_nothing_leaves_the_known_details(self):
        def broken(*_, **__):
            raise ValueError('no JSON')

        def away(*_, **__):
            raise OllamaUnavailableError('stopped')
        with patch('resume_bot.generate.generate', broken):
            self.assertEqual(draft_line_details(PROFILE, [CACHED], 'Software Engineer', object()), {CACHED: known_details(CACHED)})
        with patch('resume_bot.generate.generate', away), self.assertRaises(OllamaUnavailableError):
            draft_line_details(PROFILE, ['Led four developers.'], 'Software Engineer', object())  # the job waits, as for every other request

    def test_a_phrase_is_tidied(self):
        self.assertEqual(tidy(' With implementing Retry limits. '), 'retry limits')
        self.assertEqual(tidy('JSON parsing'), 'JSON parsing')
        self.assertEqual(tidy(None), '')


class Confirming(unittest.TestCase):
    def setUp(self):
        self.offered = as_offered({CACHED: ['expiry times', 'fallback to the database']}, PROFILE['experience'][0]['bullets'])
        self.question = {'id': 'experience.0.bullets', 'section': 'experience', 'entry': 0, 'field': 'bullets', 'drafted': True,
                         'label': 'Work', 'value': '\n'.join(PROFILE['experience'][0]['bullets']), 'line_details': self.offered}

    def answer(self, value, details, **kwargs):
        return apply_answers(copy.deepcopy(PROFILE), [self.question], {'experience.0.bullets': value},
                             details_confirmed={'experience.0.bullets': details}, **kwargs)['experience'][0]['bullets']

    def test_only_ticked_details_are_added_and_remembered_as_confirmed(self):
        ticked, detailed = {}, {}
        lines = self.answer(self.question['value'], {'0': ['expiry times']}, ticked=ticked, detailed=detailed)
        told = 'Cached lot details in Redis, with expiry times.'
        self.assertEqual(lines, [told, 'Led four developers.'])
        self.assertEqual((ticked, detailed), ({'experience.0.bullets': [told]}, {told: CACHED}))
        self.assertEqual(self.answer(self.question['value'], {}), PROFILE['experience'][0]['bullets'])

    def test_nothing_that_was_not_offered_gets_in(self):
        for details in ({'0': ['zero downtime']}, {'7': ['expiry times']}, {'x': ['expiry times']}, {'0': 'expiry times'}, {'-1': ['expiry times']}):
            with self.assertRaises(AnswerError, msg=details):
                self.answer(self.question['value'], details)

    def test_details_of_a_line_that_was_changed_are_refused_with_the_reason(self):
        with self.assertRaises(AnswerError) as caught:
            self.answer('Cached prices in Redis.\nLed four developers.', {'0': ['expiry times']})
        self.assertIn('was changed', str(caught.exception))
        self.assertEqual(caught.exception.field, 'experience.0.bullets')

    def test_too_many_details_for_one_line_are_refused(self):
        many = [f'very long detail phrase number {word}' for word in ('one', 'two', 'three', 'four', 'five', 'six')]
        _, gained, problems = apply_details({'line_details': [{'line': CACHED, 'lead': 'with', 'details': many}]}, [CACHED], {'0': many})
        self.assertEqual(gained, {})
        self.assertIn('too many details', problems[0])

    def test_a_suggested_line_joins_only_with_something_ticked(self):
        question = {**self.question, 'line_details': [*self.offered, {'line': 'Built backend services in Node.js.', 'lead': 'with',
                                                                      'details': ['route handlers', 'request logging'], 'suggested': True}]}
        for details, line, own in (({'1': ['request logging']}, 'Built backend services in Node.js, with request logging.', False),
                                   ({'1': []}, None, False), ({}, None, False)):
            ticked, detailed = {}, {}
            bullets = apply_answers(copy.deepcopy(PROFILE), [question], {'experience.0.bullets': question['value']}, ticked=ticked,
                                    detailed=detailed, details_confirmed={'experience.0.bullets': details})['experience'][0]['bullets']
            self.assertEqual(bullets, [*PROFILE['experience'][0]['bullets'], *([line] if line else [])])
            self.assertEqual((ticked.get('experience.0.bullets'), detailed), ([line] if line else None, {}), 'never their own words')

    def test_project_points_take_details_too(self):
        project = 'Auction Hub - Tech stack: Node.js, Redis | Cached lot details in Redis.'
        question = {'id': 'projects.0.details', 'section': 'projects', 'entry': 0, 'field': 'project_details', 'drafted': True,
                    'label': 'Additional details for Auction Hub', 'value': '', 'line_details': self.offered}
        profile = {**copy.deepcopy(PROFILE), 'projects': [project]}
        out = apply_answers(profile, [question], {'projects.0.details': ''}, details_confirmed={'projects.0.details': {'0': ['expiry times']}})
        self.assertEqual(out['projects'], ['Auction Hub - Tech stack: Node.js, Redis | Cached lot details in Redis, with expiry times.'])


class OnTheReviewCard(unittest.TestCase):
    """The whole way: the card offers details for the typed lines, the ticked ones are printed as candidate-confirmed."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Workspace(Path(self.temp.name), code_root=ROOT)
        self.jobs = AutomationJobs(self.workspace)
        self.jobs.start = lambda: None

    def prepare(self, identifier):
        with closing(self.jobs.connection()) as db:
            row = db.execute('SELECT * FROM automation WHERE id=?', (identifier,)).fetchone()

        def model(ai, prompt, **_):
            raise RuntimeError('no usable answer')
        with patch('resume_bot.generate.generate', model), patch('resume_bot.automation.generate', return_value={}), \
                patch.object(self.workspace, 'enqueue', return_value={'name': f'private-{OWNER}-{"7" * 64}.json'}) as enqueue:
            self.jobs._prepare(row)
        return enqueue

    def submit(self, skills):
        return self.jobs.enqueue(OWNER, {'consent': CONSENT_VERSION, 'role': 'Python Backend Developer', 'candidate': {
            'full_name': 'Asha Example (fictional)', 'phone': '+91 9000000002', 'email': 'asha@example.com', 'skills': skills,
            'work_experience': [{'company': 'Example Cloud (fictional)', 'position': 'Backend Engineer', 'start': 'Jan 2022',
                                 'end': 'Present', 'responsibilities': 'Built refund APIs in Django.\nCached price lists in Redis.'}],
            'education': [{'degree': 'B.E. Computer Engineering', 'university': 'Example Institute (fictional)',
                           'graduation_year': '2019'}]}})

    def test_ticked_details_are_printed_and_recorded_as_confirmed(self):
        identifier = self.submit('Python, Django, Redis')
        self.prepare(identifier)
        job = self.jobs.list(OWNER, identifier)[0]
        work = next(q for q in job['questions'] if q['field'] == 'bullets')
        self.assertEqual([item['line'] for item in work['line_details'] if not item.get('suggested')],
                         ['Built refund APIs in Django.', 'Cached price lists in Redis.'])
        self.assertIn('details for the lines you wrote', job['error'])
        self.jobs.answer(OWNER, identifier, {q['id']: q['value'] for q in job['questions']},
                         details_confirmed={work['id']: {'1': ['expiry times']}})
        enqueue = self.prepare(identifier)
        told = 'Cached price lists in Redis, with expiry times.'
        packet, approval = json.loads(enqueue.call_args[0][0]), enqueue.call_args.kwargs['approval']
        self.assertEqual(packet['profile']['experience'][0]['bullets'], ['Built refund APIs in Django.', told])
        provenance = {claim['text']: claim for claim in approval['claims'] if claim['text'] in (told, 'Built refund APIs in Django.')}
        self.assertIn('candidate_confirmed', json.dumps(provenance[told]))
        self.assertIn('verified_from_source', json.dumps(provenance['Built refund APIs in Django.']))

    def test_unticked_details_change_nothing(self):
        identifier = self.submit('Python, Django, Redis')
        self.prepare(identifier)
        questions = self.jobs.list(OWNER, identifier)[0]['questions']
        self.jobs.answer(OWNER, identifier, {q['id']: q['value'] for q in questions})
        packet = json.loads(self.prepare(identifier).call_args[0][0])
        self.assertEqual(packet['profile']['experience'][0]['bullets'], ['Built refund APIs in Django.', 'Cached price lists in Redis.'])

    def test_usual_work_with_their_tools_is_printed_with_what_they_tick_and_never_as_their_own(self):
        identifier = self.submit('Python, Django, Redis')
        self.prepare(identifier)
        questions = self.jobs.list(OWNER, identifier)[0]['questions']
        work = next(q for q in questions if q['field'] == 'bullets')
        usual = [(place, item) for place, item in enumerate(work['line_details']) if item.get('suggested')]
        self.assertEqual([item['line'] for _, item in usual], ['Wrote scripts in Python.'],
                         'Django and Redis are told in their own lines, and no unlisted tool is asked about')
        self.jobs.answer(OWNER, identifier, {q['id']: q['value'] for q in questions},
                         details_confirmed={work['id']: {str(usual[0][0]): ['input checks', 'run logs']}})
        enqueue = self.prepare(identifier)
        packet, approval = json.loads(enqueue.call_args[0][0]), enqueue.call_args.kwargs['approval']
        told = 'Wrote scripts in Python, with input checks and run logs.'
        self.assertEqual(sorted(packet['profile']['experience'][0]['bullets']),
                         sorted(['Built refund APIs in Django.', 'Cached price lists in Redis.', told]))
        claim = next(claim for claim in approval['claims'] if claim['text'] == told)
        self.assertIn('candidate_confirmed', json.dumps(claim))

    def test_a_model_line_about_the_usual_work_offered_is_not_asked_about_twice(self):
        again, other = 'Built REST APIs using Spring Boot to expose price lists.', 'Reviewed refund rules with the finance team.'
        questions = [{'field': 'bullets', 'entry': 0, 'suggestions': [again, other]}]
        facts = {'experience': [{'company': 'Example Cloud (fictional)', 'position': 'Backend Engineer', 'bullets': [CACHED]}],
                 'skills': ['Spring Boot', 'Redis'], 'projects': []}
        with patch.object(AutomationJobs, '_role_tools', return_value=['Spring Boot']), \
                patch('resume_bot.workbank.ordinary_work', return_value=[{'line': 'Built service endpoints in Spring Boot.', 'details': ['paging']}]):
            AutomationJobs._with_ordinary_work(facts, questions, lambda entry: entry['bullets'], {'role': 'x', 'keywords': []}, 5)
        self.assertEqual(questions[0]['line_details'][0]['line'], 'Built service endpoints in Spring Boot.')
        self.assertEqual(questions[0]['suggestions'], [other])

    def test_the_facts_asked_about_stay_with_their_line(self):
        # Fifth unseen set: one line left the card and its facts stayed, so the next line was asked about with the wrong tools.
        again, other = 'Built REST APIs using Spring Boot to expose price lists.', 'Automated unit tests for the price lists using JUnit.'
        questions = [{'field': 'bullets', 'entry': 0, 'suggestions': [again, other], 'suggestion_facts': [['REST APIs'], ['JUnit']],
                      'confirm_facts': ['REST APIs', 'JUnit']}]
        facts = {'experience': [{'company': 'Example Cloud (fictional)', 'position': 'Backend Engineer', 'bullets': [CACHED]}],
                 'skills': ['Spring Boot', 'Redis'], 'projects': []}
        with patch.object(AutomationJobs, '_role_tools', return_value=['Spring Boot']), \
                patch('resume_bot.workbank.ordinary_work', return_value=[{'line': 'Built service endpoints in Spring Boot.', 'details': ['paging']}]):
            AutomationJobs._with_ordinary_work(facts, questions, lambda entry: entry['bullets'], {'role': 'x', 'keywords': []}, 5)
        self.assertEqual((questions[0]['suggestions'], questions[0]['suggestion_facts'], questions[0]['confirm_facts']),
                         ([other], [['JUnit']], ['JUnit']))

    def test_a_job_the_model_only_guessed_about_is_offered_usual_work_instead(self):
        guessed = ['Built Django pages that show customer churn for the marketing campaigns of each region.',
                   'Wrote Python scripts that total the sales orders for the monthly finance report.']
        identifier = self.submit('Python, Django, Redis')
        with closing(self.jobs.connection()) as db:
            row = db.execute('SELECT * FROM automation WHERE id=?', (identifier,)).fetchone()
        with patch('resume_bot.generate.draft_role_content', return_value=({0: guessed}, [])), \
                patch('resume_bot.generate.generate', side_effect=RuntimeError('no model')), \
                patch('resume_bot.automation.generate', return_value={}):
            self.jobs._prepare(row)
        work = next(q for q in self.jobs.list(OWNER, identifier)[0]['questions'] if q['field'] == 'bullets')
        self.assertFalse(work.get('suggestions'))
        self.assertTrue(any(item.get('suggested') for item in work['line_details']))


if __name__ == '__main__':
    unittest.main()
