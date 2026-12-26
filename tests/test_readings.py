"""A candidate's short notes read as resume lines: the note with its verb and nothing more (resume_bot.readings)."""
import json
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from resume_bot import factcheck
from resume_bot.automation import CONSENT_VERSION, AnswerError, verified_automation
from resume_bot.readings import (applied, chosen_readings, faithful, needs_reading, read_notes, shape, stands_for_work,
                                 unread)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
from automation_jobs import AutomationJobs  # noqa: E402
from resume_dashboard import Workspace  # noqa: E402

OWNER = 'e' * 64


def answering(readings):
    """A model that reads notes as ``readings`` gives them ({note: ([readings], one_meaning)}) and answers nothing else."""
    def model(ai, prompt, **_):
        if not prompt.startswith('A candidate typed short notes'):
            raise RuntimeError('no usable answer')
        notes = json.loads(prompt.split('\nNOTES: ', 1)[1])['notes']
        return {'notes': [{'index': item['index'], 'readings': readings[item['note']][0], 'one_meaning': readings[item['note']][1]}
                          for item in notes if item['note'] in readings]}
    return model


class TheReading(unittest.TestCase):
    def test_a_reading_is_the_note_with_its_verb(self):
        for note, reading, how in (
                ('member renewals by branch', 'Analysed member renewals by branch.', 'verb'),
                ('trainer hours vs classes held', 'Compared trainer hours with classes held.', 'verb'),
                ('double entries removed from member lists', 'Removed double entries from member lists.', 'fronted'),
                ('images built by GitHub Actions', 'Built images with GitHub Actions.', 'fronted'),
                ('crash fixes', 'Fixed crashes.', 'named'),
                ('backup restore tests', 'Tested backup restores.', 'named'),
                ('seat picker for bus booking site', 'Developed a seat picker for a bus booking site.', 'verb')):
            self.assertEqual(shape(note, reading), how, reading)
            self.assertEqual(faithful(note, reading), '', reading)

    def test_a_reading_that_says_more_or_other_is_refused(self):
        for note, reading in (
                ('load plan for election night', 'Loaded the plan for election night.'),  # a name read as the act
                ('team of 5 developers', 'Led a team of 5 developers.'),  # leading others
                ('release nights', 'Supported release nights to improve uptime.'),  # a purpose
                ('build pipeline', 'Built a Jenkins pipeline.'),  # a tool
                ('build time from 9 to 3 minutes', 'Cut build time from 9 to 3 minutes for 40 teams.'),  # a number
                ('seat picker for bus booking site', 'Developed a seat picker.'),  # a word of the note lost
                ('reviews with photos', 'Reviewed with photos.')):  # an act without what it was done to
            self.assertTrue(faithful(note, reading), reading)

    def test_only_a_verb_that_says_a_thing_was_made_is_used_without_asking(self):
        plain = lambda note, reading, role='Frontend Developer': faithful(note, reading, plain_only=True, role_title=role)  # noqa: E731
        self.assertEqual(plain('seat picker for bus booking site', 'Developed a seat picker for a bus booking site.'), '')
        self.assertEqual(plain('crash fixes', 'Fixed crashes.'), '')
        for note, reading in (('search pages for a matrimony site', 'Designed search pages for a matrimony site.'),
                              ('order board with live status', 'Maintained the order board with live status.'),
                              ('incident reviews', 'Conducted incident reviews.'),
                              ('print of visitor tags', 'Generated print of visitor tags.'),
                              ('airflow schedule with retries', 'Scheduled airflow with retries.'),
                              ('build time from 9 to 3 minutes', 'Reduced build time from 9 to 3 minutes.')):
            self.assertTrue(plain(note, reading), reading)
        # Analysing is the plain act of an analyst's notes, and only there.
        self.assertEqual(plain('member renewals by branch', 'Analysed member renewals by branch.', 'Data Analyst'), '')
        self.assertTrue(plain('member renewals by branch', 'Analysed member renewals by branch.', 'Java Developer'))

    def test_only_a_sentence_with_its_verb_stands_for_work_towards_a_jobs_depth(self):
        for line in ('Built payment APIs in Python and PostgreSQL.', 'Maintained REST services in Django.',
                     'Developed a seat picker for a bus booking site.'):
            self.assertTrue(stands_for_work(line), line)
        for line in ('release nights', 'crash fixes', 'seat picker for bus booking site', 'Fixed crashes.'):
            self.assertFalse(stands_for_work(line), line)

    def test_only_notes_without_a_verb_are_read(self):
        self.assertTrue(needs_reading('seat picker for bus booking site'))
        self.assertFalse(needs_reading('Built refund APIs in Django.'))
        self.assertFalse(needs_reading('React'))


    def test_a_documents_name_is_never_read_without_asking(self):
        # A document's name says nothing of who wrote, read or reviewed it (tests/fixtures/short_notes.json, PR #183): its
        # reading is only ever the candidate's own choice.
        notes = json.loads((ROOT / 'tests' / 'fixtures' / 'short_notes.json').read_text(encoding='utf-8'))['unconfirmed_authorship']
        for note, reading in notes.items():
            with self.subTest(note):
                self.assertTrue(faithful(note, reading, plain_only=True, role_title='DevOps Engineer'))
                self.assertEqual(faithful(note, reading), '', 'the candidate may choose it')
        model = {note: ([reading], True) for note, reading in notes.items()}
        with patch('resume_bot.generate.generate', answering(model)):
            out = read_notes(list(notes), 'DevOps Engineer', object())
        self.assertTrue(out)
        self.assertEqual({entry['use'] for entry in out.values()}, {''})


class ReadingNotes(unittest.TestCase):
    MODEL = {'seat picker for bus booking site': (['Developed a seat picker for a bus booking site.'], True),
             'release nights': (['Supported release nights.', 'Ran release nights.'], False),
             'team of 5 developers': (['Led a team of 5 developers.'], True),
             'incident reviews': (['Conducted incident reviews.'], True)}

    def read(self, notes, role='Frontend Developer'):
        with patch('resume_bot.generate.generate', answering(self.MODEL)):
            return read_notes(notes, role, object())

    def test_a_sure_reading_is_used_and_a_doubtful_one_is_asked(self):
        out = self.read(list(self.MODEL))
        self.assertEqual(out['seat picker for bus booking site'],
                         {'readings': ['Developed a seat picker for a bus booking site.'],
                          'use': 'Developed a seat picker for a bus booking site.', 'ask': False})
        self.assertEqual(out['release nights'], {'readings': ['Supported release nights.', 'Ran release nights.'], 'use': '', 'ask': True})
        self.assertEqual(out['incident reviews']['use'], '', 'a verb other than "made" is the candidate\'s choice')
        self.assertNotIn('team of 5 developers', out, 'a reading that leads others is never offered')

    def test_the_candidate_keeps_their_words_or_chooses(self):
        out = self.read(list(self.MODEL))
        self.assertEqual(chosen_readings(out), {'seat picker for bus booking site': 'Developed a seat picker for a bus booking site.'})
        chosen = chosen_readings(out, {'seat picker for bus booking site': '', 'release nights': 'Ran release nights.',
                                       'incident reviews': 'Held incident reviews.'})  # never offered: ignored
        self.assertEqual(chosen, {'release nights': 'Ran release nights.'})
        self.assertEqual(applied(['release nights', 'Built the login page.'], chosen), ['Ran release nights.', 'Built the login page.'])

    def test_an_unreachable_answer_leaves_every_note_as_typed(self):
        with patch('resume_bot.generate.generate', side_effect=RuntimeError('model offline')):
            self.assertEqual(read_notes(['seat picker for bus booking site'], 'Frontend Developer', object()), {})


class TheFinalCheck(unittest.TestCase):
    NOTE = 'seat picker for bus booking site'
    FACTS = {'experience': [{'position': 'Frontend Developer', 'company': 'Example Labs (fictional)',
                             'bullets': [NOTE, 'Built the login page in React.']}], 'projects': [], 'skills': ['React']}

    def check(self, reading, chosen=False):
        record = factcheck.record_of(self.FACTS, {'bullets': self.FACTS['experience'][0]['bullets']}, 'React',
                                     read={reading: {'note': self.NOTE, 'chosen': chosen, 'role': 'Frontend Developer'}})
        profile = {'experience': [{'position': 'Frontend Developer', 'company': 'Example Labs (fictional)',
                                   'bullets': [reading, 'Built the login page in React.']}], 'projects': [], 'skills': ['React'],
                   'education': []}
        out, held = factcheck.confirmed_only(profile, record)
        return out['experience'][0]['bullets'][0], held, record, out

    def test_a_faithful_reading_prints_and_passes_the_seal(self):
        reading = 'Developed a seat picker for a bus booking site.'
        printed, held, record, profile = self.check(reading)
        self.assertEqual((printed, held), (reading, []))
        factcheck.seal(profile, profile, record, 'Frontend Developer')

    def test_a_reading_that_says_more_prints_the_note_instead(self):
        for reading, chosen in (('Designed a seat picker for a bus booking site.', False),  # not used without asking
                                ('Developed a seat picker in Angular for a bus booking site.', True),  # a tool, even when chosen
                                ('Led a team that developed a seat picker for a bus booking site.', True)):
            printed, held, _, _ = self.check(reading, chosen)
            self.assertEqual(printed, self.NOTE, reading)
            self.assertTrue(held, reading)
        printed, held, _, _ = self.check('Designed a seat picker for a bus booking site.', chosen=True)
        self.assertEqual((printed, held), ('Designed a seat picker for a bus booking site.', []), 'the candidate chose it')

    def test_the_own_words_fallback_never_loses_the_note(self):
        reading = 'Designed a seat picker for a bus booking site.'
        record = factcheck.record_of(self.FACTS, {'bullets': self.FACTS['experience'][0]['bullets']}, 'React',
                                     read={reading: {'note': self.NOTE, 'chosen': False, 'role': 'Frontend Developer'}})
        place = factcheck._Place(record, record['jobs'][0])
        self.assertEqual(factcheck._own_only(place, [reading]), [self.NOTE])

    def test_the_watcher_tells_a_faithful_reading_by_its_note(self):
        """What the candidate typed, for the watcher's comparison with their supplied projects: only faithful readings."""
        role = 'Frontend Developer'
        read = {'Developed a seat picker for a bus booking site.': {'note': self.NOTE, 'chosen': False, 'role': role},
                'Designed a seat picker for a bus booking site.': {'note': self.NOTE, 'chosen': False, 'role': role},
                'Developed a seat picker for a bus booking site in React.': {'note': self.NOTE, 'chosen': True, 'role': role}}
        self.assertEqual(unread(list(read) + ['Cached price lists in Redis.'], read), [
            self.NOTE, 'Designed a seat picker for a bus booking site.',
            'Developed a seat picker for a bus booking site in React.', 'Cached price lists in Redis.'])
        self.assertEqual(unread(['Designed a seat picker for a bus booking site.'],
                                {'Designed a seat picker for a bus booking site.': {'note': self.NOTE, 'chosen': True}}),
                         [self.NOTE], 'a verb the candidate chose')
        self.assertEqual(unread(['x'], None), ['x'])


class OnTheReviewCard(unittest.TestCase):
    """The whole way: the card shows the readings, the chosen ones print, and the record lets the watcher check them again."""
    MODEL = {'seat picker for bus booking site': (['Developed a seat picker for a bus booking site.'], True),
             'incident reviews': (['Conducted incident reviews.', 'Attended incident reviews.'], False),
             'fare calculator for city buses': (['Developed a fare calculator for city buses.'], True)}

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Workspace(Path(self.temp.name), code_root=ROOT)
        self.jobs = AutomationJobs(self.workspace)
        self.jobs.start = lambda: None

    def prepare(self, identifier):
        with closing(self.jobs.connection()) as db:
            row = db.execute('SELECT * FROM automation WHERE id=?', (identifier,)).fetchone()
        with patch('resume_bot.generate.generate', answering(self.MODEL)), patch('resume_bot.automation.generate', return_value={}), \
                patch.object(self.workspace, 'enqueue', return_value={'name': f'private-{OWNER}-{"7" * 64}.json'}) as enqueue:
            self.jobs._prepare(row)
        return enqueue

    def submit(self):
        return self.jobs.enqueue(OWNER, {'consent': CONSENT_VERSION, 'role': 'Python Backend Developer', 'candidate': {
            'full_name': 'Ravi Example (fictional)', 'phone': '+91 9000000003', 'email': 'ravi@example.com',
            'skills': 'Python, Django, Redis',
            'work_experience': [{'company': 'Example Cloud (fictional)', 'position': 'Backend Engineer', 'start': 'Jan 2022',
                                 'end': 'Present', 'responsibilities': 'seat picker for bus booking site\nincident reviews\n'
                                                                       'Cached price lists in Redis.'}],
            'education': [{'degree': 'B.E. Computer Engineering', 'university': 'Example Institute (fictional)',
                           'graduation_year': '2019'}],
            'projects': [{'name': 'Bus Fares', 'stack': 'Python, Django', 'description': 'fare calculator for city buses'}]}})

    def test_the_chosen_readings_print_and_are_recorded(self):
        identifier = self.submit()
        self.prepare(identifier)
        job = self.jobs.list(OWNER, identifier)[0]
        self.assertEqual({item['note']: (item['readings'], item['use']) for item in job['note_readings']}, {
            'seat picker for bus booking site': (['Developed a seat picker for a bus booking site.'],
                                                       'Developed a seat picker for a bus booking site.'),
            'incident reviews': (['Conducted incident reviews.', 'Attended incident reviews.'], ''),
            'fare calculator for city buses': (['Developed a fare calculator for city buses.'],
                                               'Developed a fare calculator for city buses.')})
        self.assertEqual({item['note']: item['place'] for item in job['note_readings']}['fare calculator for city buses'],
                         'Bus Fares')
        self.assertIn('Choose how 1 of your short notes should read', job['error'])
        work = next(q for q in job['questions'] if q['id'] == 'experience.0.bullets')
        self.assertNotIn('Optional: what did', work['explanation'], 'a note the readings ask about is not asked again')
        answers = {q['id']: q['value'] for q in job['questions']}
        with self.assertRaises(AnswerError):
            self.jobs.answer(OWNER, identifier, answers, readings_chosen={'incident reviews': 'Led incident reviews.'})
        self.jobs.answer(OWNER, identifier, answers, readings_chosen={'incident reviews': 'Attended incident reviews.'})
        enqueue = self.prepare(identifier)
        packet, approval = json.loads(enqueue.call_args[0][0]), enqueue.call_args.kwargs['approval']
        self.assertEqual(sorted(packet['profile']['experience'][0]['bullets']),
                         sorted(['Developed a seat picker for a bus booking site.', 'Attended incident reviews.',
                                 'Cached price lists in Redis.']))
        record = approval['automation']['record']
        self.assertEqual(approval['automation']['v'], 11)
        self.assertEqual(record['read']['Attended incident reviews.'], {'note': 'incident reviews', 'chosen': True,
                                                                        'role': 'Python Backend Developer'})
        self.assertFalse(record['read']['Developed a seat picker for a bus booking site.']['chosen'])
        self.assertEqual(packet['profile']['projects'], ['Bus Fares - Tech stack: Python, Django | Developed a fare calculator for city buses.'])
        self.assertEqual(approval['automation']['supplied_projects'], ['Bus Fares - Tech stack: Python, Django | fare calculator for city buses'])
        self.assertTrue(verified_automation(packet['profile'], packet['target'], approval), "the watcher's check passes")
        # A reading the record does not hold, or one that says more than its note, is not the candidate's project.
        for changed in ('Developed a fare calculator for city buses in 3 cities.', 'Designed a fare calculator for city buses.'):
            forged = json.loads(json.dumps(approval))
            for holder in (forged['automation']['sources'], forged['automation']['facts']):
                holder['projects'] = [p.replace('Developed a fare calculator for city buses.', changed) for p in holder['projects']]
            forged['automation']['record']['read'][changed] = forged['automation']['record']['read'].pop('Developed a fare calculator for city buses.')
            profile = {**packet['profile'], 'projects': forged['automation']['facts']['projects']}
            self.assertFalse(verified_automation(profile, packet['target'], forged), changed)

    def test_keeping_their_words_prints_the_notes(self):
        identifier = self.submit()
        self.prepare(identifier)
        job = self.jobs.list(OWNER, identifier)[0]
        self.jobs.answer(OWNER, identifier, {q['id']: q['value'] for q in job['questions']},
                         readings_chosen={'seat picker for bus booking site': ''})
        packet = json.loads(self.prepare(identifier).call_args[0][0])
        self.assertEqual(sorted(packet['profile']['experience'][0]['bullets']),
                         sorted(['Seat picker for bus booking site', 'Incident reviews', 'Cached price lists in Redis.']))
        self.assertEqual(packet['profile']['projects'], ['Bus Fares - Tech stack: Python, Django | Developed a fare calculator for city buses.'])


class RecordedAnswers(unittest.TestCase):
    """Answers models really gave, replayed: the same rules decide for every model."""

    def test_the_readings_a_model_gave_are_used_without_asking_only_where_reviewed(self):
        from resume_bot.openings import unclear
        recorded = json.loads((ROOT / 'tests' / 'fixtures' / 'note_readings.json').read_text(encoding='utf-8'))
        used = sorted(entry['readings'][0] for entry in recorded['notes'] if len(entry['readings']) == 1 and not unclear(entry['note'])
                      and not faithful(entry['note'], entry['readings'][0], plain_only=True, role_title=entry['role']))
        self.assertEqual(used, recorded['used_without_asking'])
        for entry in recorded['notes']:
            for reading in entry['readings']:
                self.assertEqual(faithful(entry['note'], reading), '', reading)

    def test_no_line_any_model_wrote_passes_as_a_reading_of_a_note(self):
        lines = json.loads((ROOT / 'tests' / 'fixtures' / 'model_lines.json').read_text(encoding='utf-8'))
        notes = ['stock counts', 'front desk calls', 'phone calls at the front desk', 'weekly sales sheet', 'billing screens']
        for model, written in lines.items():
            for line in written:
                for note in notes:
                    self.assertTrue(faithful(note, line), f'{model}: {line} as a reading of "{note}"')


if __name__ == '__main__':
    unittest.main()
