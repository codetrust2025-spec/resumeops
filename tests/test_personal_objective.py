"""The Career Objective is written for the person, and says nothing their resume does not (resume_bot.objective)."""
import unittest
from unittest.mock import patch

from resume_bot.automation import _verified_role_resume
from resume_bot.generate import broad_objective_problems
from resume_bot.objective import accepted, brief, choose, from_facts, paragraph, problems, work_phrases, write
from resume_bot.profile import validate_profile

ANALYST = validate_profile({
    'full_name': 'Meera Example (fictional)', 'phone': '+91 90000 00011', 'email': 'meera@example.test',
    'skills': ['SQL', 'Power BI', 'Excel'],
    'experience': [{'position': 'MIS Executive', 'company': 'Example Couriers (fictional)', 'start': 'Jun 2021', 'end': 'Present',
                    'bullets': ['Prepared daily delivery sheets for branch managers.',
                                'Compared failed deliveries by route each week.']}],
    'education': [{'degree': 'B.Com', 'institution': 'Example College (fictional)', 'end': '2021'}], 'projects': []})
FRESHER = validate_profile({
    'full_name': 'Tanvi Example (fictional)', 'phone': '+91 90000 00012', 'email': 'tanvi@example.test',
    'skills': ['Kotlin', 'Firebase'], 'experience': [],
    'education': [{'degree': 'B.Tech', 'institution': 'Example University (fictional)', 'end': '2026'}],
    'projects': ['Bus Pass Wallet - Tech stack: Kotlin, Firebase | Stored monthly bus passes offline. | Showed pass expiry reminders.']})

GOOD = ('I am an MIS professional with five years of experience preparing daily delivery sheets and comparing failed deliveries '
        'by route for branch managers. As a Data Analyst, I want to turn the same routine reporting into clear weekly analysis '
        'that helps managers see where deliveries fail.')
FRESH = ('I am a recent B.Tech graduate who built a mobile app that stores monthly bus passes offline and reminds riders before '
         'a pass expires. As an Android Developer, I want to keep building practical offline features and dependable reminders '
         'that people rely on every day.')


class TheCheck(unittest.TestCase):
    def test_an_objective_about_the_person_passes(self):
        self.assertEqual(problems(GOOD, ANALYST, 'Data Analyst', 5), [])
        self.assertEqual(problems(FRESH, FRESHER, 'Android Developer', 0), [])
        self.assertTrue(accepted(GOOD, ANALYST, 'Data Analyst', 5))

    def test_what_the_resume_does_not_say_is_refused(self):
        for text, why in (
                (GOOD.replace('daily delivery sheets', 'daily Power BI sheets'), 'name no tools'),
                (GOOD.replace('five years', 'seven years'), 'the years of experience are 5'),
                (GOOD.replace('I am an MIS professional', 'I am a senior MIS professional'), 'claim no seniority'),
                (GOOD.replace('I want to turn', 'I led a team and want to turn'), 'claim no leading'),
                (GOOD.replace('I am an', 'She is an'), 'write in the first person'),
                (GOOD.replace('As a Data Analyst', 'As an analyst'), 'name the role sought'),
                (GOOD.replace('clear weekly analysis', 'passionate weekly analysis'), 'no clichés'),
                (GOOD.replace('for branch managers', 'at Example Couriers (fictional)'), 'name no employer'),
                (FRESH.replace('I am a recent B.Tech graduate', 'I am an experienced developer'), 'a fresher states no years'),
                ('I am a Data Analyst. I like data.', 'use 40-55 words')):
            with self.subTest(why=why):
                self.assertTrue(any(problem.startswith(why) for problem in problems(text, ANALYST if 'Data' in text else FRESHER,
                                                                                    'Data Analyst' if 'Data' in text else 'Android Developer',
                                                                                    5 if 'Data' in text else 0)),
                                (why, problems(text, ANALYST, 'Data Analyst', 5)))

    def test_the_role_wide_sentence_is_no_longer_the_objective_but_is_still_accepted_as_the_fallback(self):
        thin = validate_profile({**ANALYST, 'experience': [{**ANALYST['experience'][0], 'bullets': ['Daily sheets']}]})
        with patch('resume_bot.generate.generate', side_effect=RuntimeError('model offline')):
            text, how = write(thin, 'Data Analyst', 5, object())
        self.assertEqual(how, 'composed')
        self.assertEqual(broad_objective_problems(text, thin, 'Data Analyst', 'first'), [])
        self.assertIn('write for this person, not the role-wide sentence', problems(text, thin, 'Data Analyst', 5))
        self.assertTrue(accepted(text, thin, 'Data Analyst', 5))

    def test_a_generic_paragraph_is_refused(self):
        generic = ('I am a Data Analyst with five years of experience who enjoys solving problems and learning new things every '
                   'day. As a Data Analyst, I want to contribute to a growing organisation and help the business make better '
                   'decisions with care.')
        self.assertTrue(any('words of their own work' in problem for problem in problems(generic, ANALYST, 'Data Analyst', 5)))

    def test_a_note_that_says_no_action_is_never_told_with_one(self):
        # A model's objective for an unseen person (26 Dec 2026) told "Milk collection entries per farmer" as "I milked collection
        # entries per farmer"; another told "Staged rollouts." as "I guide teams through staged rollouts".
        person = validate_profile({
            'full_name': 'Ravi Example (fictional)', 'phone': '+91 90000 00013', 'email': 'ravi@example.test', 'skills': ['Kotlin'],
            'experience': [{'position': 'Android Developer', 'company': 'Example Dairy Co (fictional)', 'start': 'Aug 2024',
                            'end': 'Present', 'bullets': ['Milk collection entries per farmer',
                                                          'Built an attendance screen for field staff.']}],
            'education': [{'degree': 'BCA', 'institution': 'Example College (fictional)', 'end': '2024'}], 'projects': []})
        guess = ('I am a junior Android Developer with 2 years of experience. I milked collection entries per farmer and built an '
                 'attendance screen for field staff. I am seeking an Android Developer role where I can build on this work.')
        self.assertTrue(any('"Milk collection entries per farmer" says no action' in problem
                            for problem in problems(guess, person, 'Android Developer', 2)))
        told = guess.replace('I milked collection entries per farmer and built', 'I built')
        self.assertFalse(any('says no action' in problem for problem in problems(told, person, 'Android Developer', 2)))
        answer = {'who_i_am': 'I am a junior Android Developer with 2 years of experience',
                  'my_work': 'I milked collection entries per farmer and built an attendance screen for field staff',
                  'what_i_seek': 'I am seeking an Android Developer role where I can build on this work', 'how_i_work': ''}
        text, _ = choose(answer, person, 'Android Developer', 2)
        self.assertNotIn('milk', (text or '').casefold())


def sentences(text):
    """An answer of the model: the paragraph's sentences, the last one without its full stop as models often give it."""
    parts = [part if part.endswith('.') else part + '.' for part in text.split('. ')]
    return {'who_i_am': parts[0], 'what_i_seek': parts[1], 'how_i_work': ' '.join(parts[2:])[:-1]}


class TheWriting(unittest.TestCase):
    def test_the_model_writes_from_the_brief_and_a_failed_answer_is_asked_again(self):
        answers = iter([sentences(GOOD.replace('daily delivery sheets', 'daily Power BI sheets')), sentences(GOOD)])
        prompts = []

        def model(ai, prompt, schema=None, **_):
            prompts.append(prompt)
            self.assertEqual(schema['required'], ['who_i_am', 'my_work', 'what_i_seek', 'how_i_work'], 'asked sentence by sentence')
            return next(answers)
        with patch('resume_bot.generate.generate', model):
            text, how = write(ANALYST, 'Data Analyst', 5, object())
        self.assertEqual((text, how), (GOOD, 'ai'))
        self.assertIn('name no tools', prompts[1])
        self.assertNotIn('Example Couriers', prompts[0], 'employers are never given to the model')
        self.assertNotIn('level', brief(ANALYST, 'Data Analyst', 5))
        self.assertEqual(brief(ANALYST, 'Data Analyst', 5)['work_phrases'],
                         ['preparing daily delivery sheets for branch managers', 'comparing failed deliveries by route each week'])

    def test_a_sentence_that_says_more_than_the_resume_is_left_out_not_the_objective(self):
        answer = {'who_i_am': 'I am an MIS Executive with five years of experience in delivery reporting',
                  'my_work': 'I have prepared daily delivery sheets for branch managers and compared failed deliveries by route',
                  'what_i_seek': 'I am seeking a Data Analyst role where I can turn weekly route figures into clear analysis',
                  'how_i_work': 'I build efficient, scalable reporting pipelines'}
        text, mine = choose(answer, ANALYST, 'Data Analyst', 5)
        self.assertEqual(mine, 3)
        self.assertNotIn('efficient', text)
        self.assertEqual(problems(text, ANALYST, 'Data Analyst', 5), [])
        self.assertTrue(text.startswith('I am an MIS Executive') and text.endswith('into clear analysis.'))

    def test_a_sentence_from_the_facts_stands_in_and_a_missing_i_is_the_only_repair(self):
        answer = {'who_i_am': 'A Power BI expert with five years of experience', 'my_work': '',
                  'what_i_seek': 'a Data Analyst role where I can turn weekly delivery reporting into clear analysis for managers',
                  'how_i_work': 'I compare each week of deliveries by route before writing it up'}
        text, mine = choose(answer, ANALYST, 'Data Analyst', 5)
        self.assertEqual(problems(text, ANALYST, 'Data Analyst', 5), [])
        self.assertNotIn('Power BI', text)
        self.assertIn('I am an MIS Executive with five years of experience.', text, 'told from their title and years')
        self.assertIn('I seek a Data Analyst role', paragraph(answer), 'a sentence is given the "I" it left out')
        self.assertTrue(paragraph(answer).startswith('I am a Power BI expert'), 'and the check still judges it')
        self.assertEqual(from_facts(FRESHER, 'Android Developer', 0)['who_i_am'], 'I am a recent graduate with a B.Tech.')
        self.assertEqual(from_facts(FRESHER, 'Android Developer', 0)['my_work'],
                         'My project work includes storing monthly bus passes offline and showing pass expiry reminders.')

    def test_a_sentence_without_its_subject_gets_its_i_and_nothing_else(self):
        from resume_bot.objective import _sentence
        for key, given, fixed in (
                ('my_work', 'Tested train ticket pages before each release', 'I tested train ticket pages before each release.'),
                ('how_i_work', 'Methodically compared each week of deliveries', 'I methodically compared each week of deliveries.'),
                ('what_i_seek', 'Seek a Data Analyst role to turn reports into analysis',
                 'I seek a Data Analyst role to turn reports into analysis.'),
                ('what_i_seek', 'An Android Developer role to keep building offline features',
                 'I seek an Android Developer role to keep building offline features.'),
                ('who_i_am', 'A recent graduate with a B.Tech', 'I am a recent graduate with a B.Tech.'),
                ('how_i_work', 'Test data reset before each run', 'Test data reset before each run.'),  # a noun: left alone
                ('how_i_work', 'Responsive to field needs', 'Responsive to field needs.')):
            with self.subTest(given=given):
                self.assertEqual(_sentence(given, key), fixed)
        broken = ('I am an MIS Executive with five years of experience. My work includes preparing daily delivery sheets for '
                  'branch managers and comparing failed deliveries by route. I guardrails each route report before it goes out.')
        self.assertIn('write "I" with its verb: not "I guardrails"', problems(broken, ANALYST, 'Data Analyst', 5))

    def test_sentences_that_are_right_but_too_few_are_asked_one_more(self):
        short = {'who_i_am': 'I am an MIS Executive with five years of experience', 'my_work':
                 'I prepare daily delivery sheets for branch managers every morning',
                 'what_i_seek': 'I seek a Data Analyst role in route analysis for delivery teams', 'how_i_work': 'I am always eager'}
        longer = {**short, 'how_i_work': 'I compare failed deliveries by route each week before the sheets go out'}
        answers, prompts = iter([short, longer]), []

        def model(ai, prompt, **_):
            prompts.append(prompt)
            return next(answers)
        told = {'who_i_am': 'I am an MIS Executive.', 'what_i_seek': 'I am seeking a Data Analyst role.'}  # no stand-in long enough
        with patch('resume_bot.generate.generate', model), patch('resume_bot.objective.from_facts', return_value=told):
            text, how = write(ANALYST, 'Data Analyst', 5, object())
        self.assertIn('together your sentences are 32 words', prompts[1])
        self.assertEqual((how, len(prompts)), ('ai', 2))
        self.assertIn('I compare failed deliveries by route each week before the sheets go out.', text)
        self.assertTrue(text.endswith('I seek a Data Analyst role in route analysis for delivery teams.'), 'the role sought closes it')
        self.assertEqual(problems(text, ANALYST, 'Data Analyst', 5), [])

    def test_the_degree_is_told_only_where_the_paragraph_needs_it(self):
        told = from_facts(ANALYST, 'Data Analyst', 5)
        self.assertEqual(told['degree'], 'I hold a B.Com.')
        text, _ = choose({}, ANALYST, 'Data Analyst', 5)
        self.assertNotIn('B.Com', text, 'long enough without it')
        thin = validate_profile({**ANALYST, 'experience': [{**ANALYST['experience'][0], 'bullets': [
            'Prepared daily delivery sheets.', 'Compared failed deliveries by route.']}]})
        text, _ = choose({}, thin, 'Data Analyst', 5)
        self.assertIn('I hold a B.Com.', text)
        self.assertEqual(problems(text, thin, 'Data Analyst', 5), [])

    def test_when_no_model_sentence_passes_the_facts_tell_it_or_the_role_wide_objective(self):
        with patch('resume_bot.generate.generate', return_value={key: 'I deliver efficient synergy' for key in
                                                                ('who_i_am', 'my_work', 'what_i_seek', 'how_i_work')}):
            text, how = write(ANALYST, 'Data Analyst', 5, object())
        self.assertEqual(how, 'facts')
        self.assertEqual(problems(text, ANALYST, 'Data Analyst', 5), [])
        self.assertTrue(accepted(text, ANALYST, 'Data Analyst', 5))
        thin = validate_profile({**FRESHER, 'projects': []})
        with patch('resume_bot.generate.generate', side_effect=RuntimeError('model offline')):
            text, how = write(thin, 'Android Developer', 0, object())
        self.assertEqual(how, 'composed', 'too little to tell: the approved role-wide objective')

    def test_their_work_is_given_in_their_words_without_tools_or_numbers(self):
        profile = validate_profile({**ANALYST, 'experience': [{**ANALYST['experience'][0], 'bullets': [
            'Developed product pages in Next.js, with reusable components.', 'Built Kafka consumers for orders.',
            'Cut build time from 9 to 3 minutes.', 'Hired and guided developers for the app team.',
            'Prepared daily delivery sheets for branch managers.']}]})
        # Only the tool's own words go ("in Next.js"); a second verb is told in the same form ("hiring and guiding").
        self.assertEqual(work_phrases(profile), ['developing product pages with reusable components',
                                                 'hiring and guiding developers for the app team',
                                                 'preparing daily delivery sheets for branch managers'])

    def test_the_sentences_are_joined_and_checked_as_one_paragraph(self):
        self.assertEqual(paragraph(sentences(FRESH)), FRESH)
        self.assertEqual(paragraph({'who_i_am': 'i am a graduate,', 'what_i_seek': '', 'how_i_work': 'I test my work'}),
                         'I am a graduate. I test my work.')
        self.assertEqual(paragraph({'objective': GOOD}), GOOD, 'a model that answers the paragraph whole')
        self.assertEqual(paragraph(None), '')
        short = {'who_i_am': 'I am a Data Analyst', 'what_i_seek': 'I like data', 'how_i_work': ''}
        self.assertTrue(any(problem.startswith('use 40-55 words') for problem in problems(paragraph(short), ANALYST, 'Data Analyst', 5)))

    def test_the_watcher_accepts_the_personal_objective_only_under_approval_11(self):
        approved = {**ANALYST, 'headline': 'Data Analyst', 'summary': GOOD}
        target = {'role': 'data-analyst', 'role_title': 'Data Analyst', 'experience_years': 5}
        self.assertTrue(_verified_role_resume(approved, target, ANALYST, 11))
        self.assertFalse(_verified_role_resume({**approved, 'summary': GOOD.replace('daily delivery', 'daily Power BI')},
                                               target, ANALYST, 11))


if __name__ == '__main__':
    unittest.main()


class OnThePrintedLines(unittest.TestCase):
    """The objective is written before the wording step; the watcher checks it against the lines the resume prints."""

    def setUp(self):
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
        from automation_jobs import final_objective
        from resume_bot import factcheck
        from resume_bot.automation import skill_evidence
        self.final = final_objective
        self.record = lambda facts: {**factcheck.record_of(facts, {'bullets': []}, skill_evidence(facts)), 'years': 5}

    def test_school_leavers_can_finish_without_a_degree_or_detailed_project(self):
        for degree in ('Intermediate', '12th'):
            for projects in ([], ['Travel Log - Stored monthly bus passes offline.']):
                with self.subTest(degree=degree, projects=projects):
                    person = validate_profile({**FRESHER, 'projects': projects,
                                               'education': [{**FRESHER['education'][0], 'degree': degree}]})
                    result, how = self.final({**person, 'summary': 'I am a Senior Developer.'}, person, person,
                                             {**self.record(person), 'years': 0}, 'Data Analyst', 0, 'ai')
                    text = result['summary']
                    self.assertTrue(accepted(text, person, 'Data Analyst', 0))
                    self.assertNotRegex(text.lower(), 'senior|graduate')
                    if not projects:
                        self.assertEqual(how, 'composed')
                        self.assertEqual(broad_objective_problems(text, person, 'Data Analyst', 'first'), [])

    def test_a_description_typed_as_one_paragraph_is_read_a_sentence_at_a_time(self):
        typed = 'Stored monthly bus passes offline. Showed pass expiry reminders.'
        for degree in ('Intermediate', '12th', 'B.Tech'):
            with self.subTest(degree=degree):
                person = validate_profile({**FRESHER, 'projects': ['Travel Log - Tech stack: Kotlin | ' + typed],
                                           'education': [{**FRESHER['education'][0], 'degree': degree}]})
                result, how = self.final(person, person, person, {**self.record(person), 'years': 0}, 'Frontend Developer', 0, 'ai')
                self.assertEqual(how, 'facts')
                self.assertIn('My project work includes storing monthly bus passes offline and showing pass expiry reminders.',
                              result['summary'])
        job = validate_profile({**ANALYST, 'projects': ['Travel Log - ' + typed], 'experience': [{**ANALYST['experience'][0], 'bullets': [
            'Prepared daily delivery sheets for branches. Compared failed deliveries by route.']}]})
        result, how = self.final({**job, 'summary': 'I prepared sheets and compared deliveries.'}, job, job, self.record(job),
                                 'Data Analyst', 5, 'ai')
        self.assertEqual(how, 'facts')
        self.assertIn('My work includes preparing daily delivery sheets for branches and comparing failed deliveries by route.',
                      result['summary'])

    def test_a_sentence_that_is_not_their_action_is_never_told_as_one(self):
        from resume_bot.objective import confirmed_phrases
        for line in ('Guided by my professor.', 'Used daily by the staff.', 'Used by college students.', 'Inspired by daily travel problems.',
                     'Based on a college problem.', 'Learned a lot from this project.', 'Currently adding search by route.',
                     'My friend built the login page.', 'The team built the backend.'):
            for typed in (line, 'Stored monthly bus passes offline. ' + line, 'Stored monthly bus passes offline. | ' + line):
                with self.subTest(typed=typed):
                    phrases = confirmed_phrases({**FRESHER, 'projects': ['Travel Log - ' + typed]})
                    self.assertEqual(phrases, [] if typed == line else ['storing monthly bus passes offline'])
        for line, phrase in (('Reduced late returns by sending reminders.', 'reducing late returns by sending reminders'),
                             ('Compared failed deliveries by route.', 'comparing failed deliveries by route')):
            self.assertEqual(confirmed_phrases({**FRESHER, 'projects': ['Travel Log - ' + line]}), [phrase])

    def test_employment_does_not_turn_project_points_into_job_duties(self):
        for bullets in ([], ANALYST['experience'][0]['bullets'][:1]):
            person = {**ANALYST, 'projects': FRESHER['projects'],
                      'experience': [{**ANALYST['experience'][0], 'bullets': bullets}]}
            result, how = self.final({**person, 'summary': 'Stored monthly bus passes offline.'}, person, person,
                                     self.record(person), 'Data Analyst', 5, 'ai')
            self.assertEqual(how, 'facts')
            self.assertIn('My project work includes storing monthly bus passes', result['summary'])
            self.assertNotRegex(result['summary'], r'My work includes [^.]*bus passes')
            if bullets:
                self.assertIn('My job duties have included preparing daily delivery sheets', result['summary'])

    def test_fallback_cannot_bypass_the_final_fact_check(self):
        from resume_bot import factcheck
        person = {**FRESHER, 'projects': [], 'education': [{**FRESHER['education'][0], 'degree': '12th'}]}
        with patch.object(factcheck, 'seal', side_effect=factcheck.Unconfirmed('unsupported')):
            with self.assertRaises(factcheck.Unconfirmed):
                self.final(person, person, person, self.record(person), 'Data Analyst', 0, 'ai')

    def test_fictional_designations_keep_personalized_objectives(self):
        import json
        from pathlib import Path
        from resume_bot import factcheck
        from resume_bot.automation import attested_profile, skill_evidence
        fixtures = sorted((Path(__file__).parent / 'fixtures' / 'it_roles').glob('*.json'))
        self.assertGreaterEqual(len(fixtures), 13)
        for path in fixtures:
            with self.subTest(fixture=path.stem):
                form = json.loads(path.read_text(encoding='utf-8'))
                person = attested_profile(form)
                label, years = form['role'], form['years_of_experience']
                own = [line for job in person['experience'] for line in job['bullets']]
                record = factcheck.record_of(person, {'bullets': own}, skill_evidence(person))
                result, how = self.final(person, person, person, dict(record, years=years), label, years, 'ai')
                self.assertEqual(how, 'facts')
                self.assertTrue(accepted(result['summary'], person, label, years))
                if path.stem == 'frontend_experienced':
                    self.assertIn('My project work includes developing a recipe search app', result['summary'])

    def test_all_catalogue_roles_have_grounded_objectives(self):
        from resume_bot.workflow import ROLES
        from resume_bot.objective import confirmed_options
        for role in ROLES.values():
            label = role['name']
            for person, years in ((ANALYST, 5), (FRESHER, 0)):
                with self.subTest(label=label, years=years):
                    text = next(confirmed_options(person, label, years), None)
                    self.assertTrue(text)
                    self.assertIn(label, text)
                    self.assertIn('delivery sheets' if years else 'bus passes', text)
                    self.assertTrue(accepted(text, person, label, years))

    def test_an_ambiguous_note_is_not_a_claim(self):
        from resume_bot.objective import confirmed_options
        thin = {**ANALYST, 'experience': [{**ANALYST['experience'][0], 'bullets': ['Milk collection entries per farmer']}]}
        text = next(confirmed_options(thin, 'Data Analyst', 5))
        self.assertNotIn('milk', text.lower())
        self.assertIn('MIS Executive', text)
        self.assertTrue(accepted(text, thin, 'Data Analyst', 5))
        self.assertFalse(accepted(text.replace('MIS Executive', 'Senior MIS Executive'), thin, 'Data Analyst', 5))
        self.assertEqual(list(confirmed_options({}, 'Data Analyst', 0)), [])

    def test_only_the_confirmed_title_can_supply_rank(self):
        for grade in ('junior', 'Jr.', 'mid-level', 'mid level', 'midlevel', 'senior', 'Sr.', 'entry-level',
                      'lead', 'principal', 'staff', 'seasoned', 'trainee', 'expert'):
            with self.subTest(grade=grade):
                guess = GOOD.replace('an MIS professional', f'a {grade} MIS Executive')
                self.assertFalse(accepted(guess, ANALYST, 'Data Analyst', 5))
        from resume_bot.objective import unsupported_level
        held = {'experience': [{'position': 'Junior Data Scientist'}]}
        self.assertFalse(unsupported_level('I am a Junior Data Scientist.', held, 'Data Scientist'))
        self.assertTrue(unsupported_level('I am a Junior Data Engineer.', held, 'Data Engineer'))
        self.assertTrue(unsupported_level('I am a Senior Data Scientist.', held, 'Senior Data Scientist'))
        self.assertFalse(unsupported_level('I am seeking a Senior Data Scientist role.', held, 'Senior Data Scientist'))

    def test_no_unconfirmed_fact_from_a_draft_or_job_description_reaches_the_objective(self):
        draft = GOOD.replace('MIS professional', 'insurance broker').replace('route', 'route and invoice')
        for label in ('Data Analyst', 'Operations Analyst', 'Reporting Specialist'):
            result, how = self.final({**ANALYST, 'summary': draft}, ANALYST, ANALYST, self.record(ANALYST),
                                     label, 5, 'ai', ['mortgage underwriting'])
            self.assertEqual(how, 'facts')
            self.assertIn(label, result['summary'])
            self.assertIn('delivery sheets', result['summary'])
            self.assertNotRegex(result['summary'], r'insurance|broker|invoice|mortgage|underwriting')
            self.assertEqual(problems(result['summary'], ANALYST, label, 5), [])

    def test_project_only_does_not_imply_recent_graduation(self):
        from resume_bot.objective import confirmed_options
        text = next(confirmed_options(FRESHER, 'Android Developer', 0))
        self.assertNotIn('graduate', text)
        self.assertIn('bus passes', text)
        self.assertEqual(problems(text, FRESHER, 'Android Developer', 0), [])

    def test_a_note_is_told_as_the_rules_word_it(self):
        notes = validate_profile({**ANALYST, 'experience': [{**ANALYST['experience'][0], 'bullets': [
            'daily delivery sheets for branch managers', 'failed deliveries by route each week']}]})
        self.assertIn('preparing daily delivery sheets for branch managers', work_phrases(notes))

    def test_the_role_wide_objective_gives_way_to_one_told_from_the_printed_lines(self):
        printed = {**ANALYST, 'summary': 'I am an MIS Executive focused on dependable reporting.'}
        profile, how = self.final(printed, ANALYST, ANALYST, self.record(ANALYST), 'Data Analyst', 5, 'composed')
        self.assertEqual(how, 'facts')
        self.assertTrue(profile['summary'].startswith('I am an MIS Executive with five years of experience.'), profile['summary'])
        self.assertTrue(accepted(profile['summary'], ANALYST, 'Data Analyst', 5))

    def test_drafts_can_rank_facts_but_never_supply_the_final_wording(self):
        written = ('I am an MIS Executive with five years of experience. I prepare daily delivery sheets for branch managers and '
                   'compare failed deliveries by route each week. I seek a Data Analyst role where I can turn this weekly route '
                   'comparison into analysis for delivery teams.')
        self.assertTrue(accepted(written, ANALYST, 'Data Analyst', 5))
        profile, how = self.final({**ANALYST, 'summary': written}, ANALYST, ANALYST, self.record(ANALYST), 'Data Analyst', 5, 'ai')
        self.assertEqual(how, 'facts')
        self.assertIn('daily delivery sheets', profile['summary'])
        self.assertNotIn('analysis for delivery teams', profile['summary'])
        # One the watcher would refuse of the printed lines (leading others they do not state) is told again from them.
        refused = written.replace('and compare failed deliveries', 'and guided two analysts who compare failed deliveries')
        self.assertFalse(accepted(refused, ANALYST, 'Data Analyst', 5))
        profile, how = self.final({**ANALYST, 'summary': refused}, ANALYST, ANALYST, self.record(ANALYST), 'Data Analyst', 5, 'ai')
        self.assertEqual(how, 'facts')
        self.assertTrue(accepted(profile['summary'], ANALYST, 'Data Analyst', 5))

    def test_only_a_tools_own_words_are_cut_from_the_work_told(self):
        from resume_bot.objective import without_tools
        tools = ['Room', 'TestNG', 'Helm', 'Databricks']
        self.assertEqual(without_tools('building a feature for offline save and sync using Room for milk collection entries', tools),
                         'building a feature for offline save and sync for milk collection entries')
        self.assertEqual(without_tools('grouping the test suites in TestNG, with regression groups', tools),
                         'grouping the test suites with regression groups')
        self.assertIsNone(without_tools('creating Helm charts for booking services', tools))
        self.assertEqual(without_tools('running spark jobs in databricks', tools), 'running spark jobs')
        # A tool that only says what a general noun was made with goes; one that names what was made keeps the line out.
        self.assertEqual(without_tools('implementing a MongoDB database schema to store maintenance records', ['MongoDB']),
                         'implementing a database schema to store maintenance records')
        self.assertEqual(without_tools('building an Angular page for refunds', ['Angular']), 'building a page for refunds')
        self.assertIsNone(without_tools('building Kafka consumers for orders', ['Kafka']))
        notes = validate_profile({**ANALYST, 'skills': ['Excel', 'Room'], 'experience': [{**ANALYST['experience'][0], 'bullets': [
            'Built a feature for offline save and sync using Room for collection entries.',
            'Prepared and checked daily delivery sheets for branch managers.']}]})
        self.assertEqual(work_phrases(notes), ['building a feature for offline save and sync for collection entries',
                                               'preparing and checking daily delivery sheets for branch managers'])

    def test_a_product_their_lines_name_is_a_tool_in_any_case_and_the_role_sought_comes_last(self):
        tester = validate_profile({**ANALYST, 'skills': ['Java'], 'experience': [{**ANALYST['experience'][0], 'bullets': [
            'Moved qtp scripts to Selenium.', 'Prepared daily delivery sheets for branch managers.']}]})
        text = ('I am an MIS Executive with five years of experience. My work includes moving qtp scripts to selenium and '
                'preparing daily delivery sheets for branch managers. I am seeking a Data Analyst role where I can build on '
                'this work.')
        self.assertTrue(any(p.startswith('name no tools') and 'Selenium' in p for p in problems(text, tester, 'Data Analyst', 5)))
        self.assertNotIn('moving qtp scripts to', ' '.join(work_phrases(tester)))
        answer = {'who_i_am': 'I am an MIS Executive with five years of experience.',
                  'what_i_seek': 'I am seeking a Data Analyst role where I can build on this work.',
                  'how_i_work': 'My work includes preparing daily delivery sheets for branch managers and comparing failed deliveries by route each week.'}
        told, _ = choose(answer, ANALYST, 'Data Analyst', 5)
        self.assertTrue(told and told.endswith('where I can build on this work.'), told)

    def test_the_years_they_gave_are_stated_and_their_own_level_is_not_leading(self):
        from resume_bot import factcheck
        from resume_bot.generate import LEADING
        text = ('I am a junior MIS Executive with 5 years of experience. My work includes preparing daily delivery sheets and '
                'comparing failed deliveries by route. I am seeking a Data Analyst role where I can build on this work.')
        factcheck.seal({**ANALYST, 'summary': text}, ANALYST, self.record(ANALYST), 'Data Analyst')
        with self.assertRaises(factcheck.Unconfirmed):
            factcheck.seal({**ANALYST, 'summary': text.replace('5 years', '7 years')}, ANALYST, self.record(ANALYST), 'Data Analyst')
        self.assertFalse(LEADING.search('I am a junior Android Developer.'))
        self.assertTrue(LEADING.search('Guided a junior developer through code reviews.'))
        self.assertTrue(LEADING.search('Mentored junior developers.'))
        self.assertTrue(LEADING.search('Guided 2 analysts.'), 'a number of people led is still leading')
        self.assertFalse(LEADING.search('Trained 3 models on leaf photos.'))

    def test_a_title_of_another_field_is_never_told_on_the_roles_resume(self):
        frontend = validate_profile({**ANALYST, 'experience': [{**ANALYST['experience'][0], 'position': 'Frontend Developer',
                                                                'bullets': ['Built streaming pipelines for click events.',
                                                                            'Published simulated clickstream events for tests.']}]})
        told = from_facts(frontend, 'GCP Data Engineer', 3)
        self.assertTrue(told['who_i_am'].startswith('I am a professional with three years of experience'), told)
        text = ('I am a Frontend Developer with three years of experience. My work includes building streaming pipelines and '
                'publishing simulated clickstream events. I am seeking a GCP Data Engineer role where I can build on this work.')
        self.assertIn('name no title of another field ("Frontend Developer"): call yourself a professional',
                      problems(text, frontend, 'GCP Data Engineer', 3))
        self.assertTrue(from_facts(ANALYST, 'Data Analyst', 5)['who_i_am'].startswith('I am an MIS Executive'))
