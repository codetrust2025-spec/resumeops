"""The Career Objective is written for the person, and says nothing their resume does not (resume_bot.objective)."""
import unittest
from unittest.mock import patch

from resume_bot.automation import _verified_role_resume
from resume_bot.generate import broad_objective_problems
from resume_bot.objective import accepted, brief, problems, write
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
        with patch('resume_bot.generate.generate', side_effect=RuntimeError('model offline')):
            text, how = write(ANALYST, 'Data Analyst', 5, object())
        self.assertEqual(how, 'composed')
        self.assertEqual(broad_objective_problems(text, ANALYST, 'Data Analyst', 'first'), [])
        self.assertIn('write for this person, not the role-wide sentence', problems(text, ANALYST, 'Data Analyst', 5))
        self.assertTrue(accepted(text, ANALYST, 'Data Analyst', 5))

    def test_a_generic_paragraph_is_refused(self):
        generic = ('I am a Data Analyst with five years of experience who enjoys solving problems and learning new things every '
                   'day. As a Data Analyst, I want to contribute to a growing organisation and help the business make better '
                   'decisions with care.')
        self.assertTrue(any('words of their own work' in problem for problem in problems(generic, ANALYST, 'Data Analyst', 5)))


class TheWriting(unittest.TestCase):
    def test_the_model_writes_from_the_brief_and_a_failed_answer_is_asked_again(self):
        answers = iter([{'objective': GOOD.replace('daily delivery sheets', 'daily Power BI sheets')}, {'objective': GOOD}])
        prompts = []

        def model(ai, prompt, **_):
            prompts.append(prompt)
            return next(answers)
        with patch('resume_bot.generate.generate', model):
            text, how = write(ANALYST, 'Data Analyst', 5, object())
        self.assertEqual((text, how), (GOOD, 'ai'))
        self.assertIn('name no tools', prompts[1])
        self.assertNotIn('Example Couriers', prompts[0], 'employers are never given to the model')
        self.assertEqual(brief(ANALYST, 'Data Analyst', 5)['level'], 'mid')

    def test_the_watcher_accepts_the_personal_objective_only_under_approval_11(self):
        approved = {**ANALYST, 'headline': 'Data Analyst', 'summary': GOOD}
        target = {'role': 'data-analyst', 'role_title': 'Data Analyst', 'experience_years': 5}
        self.assertTrue(_verified_role_resume(approved, target, ANALYST, 11))
        self.assertFalse(_verified_role_resume({**approved, 'summary': GOOD.replace('daily delivery', 'daily Power BI')},
                                               target, ANALYST, 11))


if __name__ == '__main__':
    unittest.main()
