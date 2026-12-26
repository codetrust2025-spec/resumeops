"""Content-quality defects found in a live Full Stack Developer resume (fictional data that reproduces each pattern).

1. Role suggestions ticked for a candidate were recorded as verified from the source: additions now need the explicit
   confirmation of use and are recorded as candidate-confirmed.
2. A one-sentence project became a verb-less fragment plus a shorter copy above the full sentence.
3. The Career Objective was Ollama free text ("so that it meets all needs"), not the approved role-wide template.
4. "B.Tech - Computer Science & Engineering in Computer Science and Engineering", "MPC in PCM", "SSC in General".
5. One credential typed under Certifications and again under Achievements was printed twice.
6. The ATS report still scored 100: it never looked at project points.
7. Retries that cannot succeed: temperature 0 returns the rejected answer again.
"""
import copy
import json
import unittest
from unittest.mock import patch

from resume_bot.ai_sections import fragment_problem, write_project
from resume_bot.automation import (AnswerError, _degree, _verified_role_resume, added_skills, apply_answers,
                                   attested_profile, skill_evidence, unsupported_skills, verified_request)
from resume_bot.claim_audit import APPROVED_PROVENANCE
from resume_bot.generate import write_summary
from resume_bot.profile import validate_profile
from resume_bot.workflow import load_roles

BLANK = {'full_name': '', 'phone': '', 'email': '', 'years_of_experience': None, 'location': '', 'current_company': '',
         'linkedin': '', 'github': '', 'portfolio': '', 'certifications': '', 'achievements': '', 'skills': '',
         'work_experience': [], 'education': [], 'projects': [], 'coding_platforms': []}
SENTENCE = ('Developed a bus booking website using HTML, CSS, and JavaScript with route search, traveller details, '
            'and ticket booking functionality.')
PROJECT = 'Bus Booking Website - Tech stack: HTML, CSS, JavaScript | ' + SENTENCE


class Scripted:
    model = 'scripted'

    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def generate(self, prompt, schema=None):
        self.prompts.append(prompt)
        return self.replies.pop(0) if self.replies else {}


def form(**typed):
    return attested_profile({**BLANK, 'role': 'Full Stack Developer', 'full_name': 'Ravi Example (fictional)',
                             'phone': '+91 90000 11111',
                             'email': 'ravi@example.test', **typed})


class Education(unittest.TestCase):
    def test_a_specialization_the_degree_already_states_is_not_repeated(self):
        self.assertEqual(_degree('B.Tech – Computer Science & Engineering', 'Computer Science and Engineering '),
                         'B.Tech – Computer Science & Engineering')
        self.assertEqual(_degree('Intermediate – MPC', 'PCM'), 'Intermediate – MPC')
        self.assertEqual(_degree('SSC', 'General '), 'SSC')
        self.assertEqual(_degree('B.Tech', 'N/A'), 'B.Tech')

    def test_a_real_specialization_is_still_printed(self):
        self.assertEqual(_degree('B.E', 'Mechanical Engineering'), 'B.E in Mechanical Engineering')
        self.assertEqual(_degree('Intermediate - MPC', 'BiPC'), 'Intermediate - MPC in BiPC')
        self.assertEqual(_degree('M.Tech', 'Data Science & AI'), 'M.Tech in Data Science & AI')

    def test_the_form_prints_each_degree_once(self):
        profile = form(education=[
            {'degree': 'B.Tech – Computer Science & Engineering', 'university': 'Example Engineering College',
             'graduation_year': '2025', 'specialization': 'Computer Science and Engineering', 'cgpa': '7.9'},
            {'degree': 'SSC', 'university': 'Example High School', 'graduation_year': '2019',
             'specialization': 'General', 'cgpa': '9.0'}])
        self.assertEqual([e['degree'] for e in profile['education']], ['B.Tech – Computer Science & Engineering', 'SSC'])


class Duplicates(unittest.TestCase):
    CERT = 'Example Virtual Internship – AI/ML, Cybersecurity, AWS Data Engineering & Cloud Automation'

    def test_an_achievement_restating_a_certification_is_printed_once(self):
        profile = form(education=[{'degree': 'B.Tech', 'university': 'Example College', 'graduation_year': '2025',
                                   'specialization': 'CSE', 'cgpa': '8.1'}],
                       certifications=self.CERT,
                       achievements='Example Virtual Internship – Completed training in AI/ML, Cybersecurity, AWS '
                                    'Data Engineering, and Cloud Automation.\nWon the college coding contest.')
        self.assertEqual(profile['certifications'], [self.CERT])
        self.assertEqual(profile['achievements'], ['Won the college coding contest.'])

    def test_an_achievement_that_adds_a_fact_is_kept(self):
        profile = form(education=[{'degree': 'B.Tech', 'university': 'Example College', 'graduation_year': '2025',
                                   'specialization': 'CSE', 'cgpa': '8.1'}],
                       certifications=self.CERT,
                       achievements='Example Virtual Internship – Ranked first in AI/ML, Cybersecurity, AWS Data '
                                    'Engineering & Cloud Automation')
        self.assertEqual(len(profile['achievements']), 1)

    def test_a_shortened_restatement_is_printed_once_and_an_achievement_with_its_own_words_is_kept(self):
        # Seen in the 13-designation benchmark (13 Dec 2026): "ISTQB Foundation Level certified" under Achievements
        # was printed beside "ISTQB Certified Tester Foundation Level" under Certifications.
        education = [{'degree': 'B.Tech', 'university': 'Example College', 'graduation_year': '2022',
                      'specialization': 'EEE', 'cgpa': '7.1'}]
        for certification, achievement, kept in (
                ('ISTQB Certified Tester Foundation Level', 'ISTQB Foundation Level certified', False),
                ('Microsoft Certified: Azure Fundamentals (AZ-900)', 'Microsoft Certified Azure Fundamentals AZ-900',
                 False),
                ('AWS Certified Cloud Practitioner', 'Won the AWS Cloud hackathon', True),
                ('Python for Everybody (Coursera)', 'Python certified', True),
                ('ISTQB Certified Tester Foundation Level', 'Mentored 3 testers for the ISTQB Foundation Level', True)):
            with self.subTest(achievement=achievement):
                profile = form(education=education, certifications=certification, achievements=achievement)
                self.assertEqual(profile['certifications'], [certification])
                self.assertEqual(profile.get('achievements', []), [achievement] if kept else [])


class Skills(unittest.TestCase):
    FACTS = {'skills': ['HTML', 'CSS', 'React.js', 'JavaScript', 'SQL', 'Node.js', 'Java', 'Python'],
             'projects': ['Shop Portal - Tech stack: React.js, Node.js, MySQL | Built a web application with REST API '
                          'integration.', PROJECT], 'experience': [], 'certifications': [], 'achievements': []}

    def test_only_skills_the_application_names_are_supported(self):
        evidence = skill_evidence(self.FACTS)
        self.assertEqual(unsupported_skills(['MySQL', 'Java', 'JavaScript', 'TypeScript', 'Angular', 'Docker',
                                             'Spring Boot', 'Amazon Web Services'], evidence),
                         ['TypeScript', 'Angular', 'Docker', 'Spring Boot', 'Amazon Web Services'])
        self.assertEqual(unsupported_skills(['Java', 'Go'], skill_evidence({'skills': ['JavaScript'],
                                                                           'projects': ['Maps - Used Google APIs.']})),
                         ['Java', 'Go'], 'a word inside another name is not that skill')

    def draft(self):
        return validate_profile({'full_name': 'Ravi Example', 'phone': '+91 90000 11111', 'experience': [],
                                 'education': [{'degree': 'B.Tech', 'institution': 'Example College'}],
                                 **{k: v for k, v in self.FACTS.items() if k != 'experience'}})

    def test_added_skills_need_the_explicit_confirmation_of_use(self):
        draft = self.draft()
        question = {'id': 'skills', 'section': 'profile', 'entry': None, 'field': 'skills',
                    'evidence': skill_evidence(draft)}
        answer = {'skills': 'HTML, CSS, JavaScript, TypeScript, Angular'}
        with self.assertRaises(AnswerError) as caught:
            apply_answers(copy.deepcopy(draft), [question], answer)
        self.assertIn('TypeScript, Angular', str(caught.exception))
        done = apply_answers(copy.deepcopy(draft), [question], answer, skills_confirmed=True)
        self.assertEqual(done['skills'], ['HTML', 'CSS', 'JavaScript', 'TypeScript', 'Angular'])
        self.assertEqual(added_skills(question, done['skills']), ['TypeScript', 'Angular'])
        # Skills the candidate's own details name (MySQL is in a project's stack) need no confirmation.
        own = apply_answers(copy.deepcopy(draft), [question], {'skills': 'HTML, CSS, JavaScript, MySQL'})
        self.assertEqual(added_skills(question, own['skills']), [])

    def test_candidate_confirmed_skills_are_recorded_apart_from_source_verified_ones(self):
        profile = {**self.draft(), 'headline': 'Full Stack Developer', 'summary': 'I am an aspiring Full Stack '
                   'Developer.', 'skills': ['HTML', 'JavaScript', 'MySQL', 'TypeScript', 'Angular']}
        intelligence = {'role': 'fullstack-developer', 'terms': ['JavaScript', 'TypeScript']}
        _, claims = verified_request(profile, 'Full Stack Developer', 0, intelligence, ['typescript', 'Angular'])
        skills = {c['text']: c['provenance'] for c in claims if c['section'] == 'Skill'}
        self.assertEqual(skills, {'HTML': 'verified_from_source', 'JavaScript': 'verified_from_source',
                                  'MySQL': 'verified_from_source', 'TypeScript': 'candidate_confirmed',
                                  'Angular': 'candidate_confirmed'})
        self.assertTrue(all(c['candidate_confirmed'] is True for c in claims))
        self.assertTrue(all(c['provenance'] in APPROVED_PROVENANCE for c in claims), 'the watcher accepts both')


class Projects(unittest.TestCase):
    # The model's answers, as recorded for this project shape: fragments first, then the source sentence itself.
    FIRST = {'points': ['Developed bus booking website using HTML', 'CSS for styling', 'JavaScript for functionality',
                        'Implemented route search feature', 'Added traveller details and ticket booking functionality']}

    def test_fragments_and_partial_copies_never_reach_the_project(self):
        from resume_bot.ai_sections import split_project, write_sections
        # A sentence too long for one point (it is rewritten); the model cuts it into fragments, twice.
        long = PROJECT.replace('ticket booking functionality.', 'ticket booking with seat selection, a printable '
                               'e-ticket sent by email, cancellation with refunds to the original payment method, and a '
                               'booking history page for each signed-in traveller.')
        ai = Scripted(self.FIRST, self.FIRST)
        project, problems = write_project(long, [], 'Full Stack Developer', ai)
        self.assertIsNone(project)
        self.assertTrue(any('CSS for styling' in p for p in problems), problems)
        profile = {'summary': '', 'experience': [], 'projects': [long], 'education': [], 'skills': []}
        out, _ = write_sections(profile, {}, 'Full Stack Developer', Scripted(self.FIRST, self.FIRST))
        # The candidate's own sentence is printed, never a fragment.
        self.assertEqual(split_project(out['projects'][0])[2], [split_project(long)[2][0]])

    def test_a_point_without_an_opening_action_verb_is_a_fragment(self):
        self.assertTrue(fragment_problem('JavaScript for functionality.'))
        self.assertTrue(fragment_problem('CSS for styling.'))
        self.assertTrue(fragment_problem('Built it.'), 'too short')
        self.assertEqual(fragment_problem('Performed fine calculation.'), '', 'a verb and its contribution')
        self.assertEqual(fragment_problem('Built an inventory report using PostgreSQL.'), '')
        self.assertEqual(fragment_problem('Wrote unit tests for the booking service.'), '')

    def test_tool_names_are_not_listed_as_tasks(self):
        from resume_bot.ai_sections import project_tasks, split_project
        _, stack, details = split_project(PROJECT)
        tasks = project_tasks(details, stack)
        self.assertNotIn('CSS', tasks)  # a tool is listed with its task, not as one
        self.assertIn('route search', tasks)

    def test_a_repeated_rejected_answer_is_not_asked_again(self):
        bad = {'points': ['Built a web application using React.js', 'Used Node.js for backend']}
        ai = Scripted(bad, bad, bad, {}, {}, {}, {})
        _, problems = write_project('Shop Portal - Tech stack: React.js, Node.js | Built a responsive web application '
                                    'using React.js and Node.js with REST API integration, database management, '
                                    'product search with filters, a shopping cart, order history for each customer, '
                                    'email receipts for every order and an admin page for managing the product '
                                    'catalogue and its stock levels.',
                                    [], 'Full Stack Developer', ai)
        self.assertTrue(problems)
        rewrites = [p for p in ai.prompts if 'the description of one project' in p]
        self.assertEqual(len(rewrites), 2, 'the identical second answer ends the retries')


class CareerObjective(unittest.TestCase):
    def test_new_approvals_accept_only_the_role_wide_template(self):
        load_roles()
        evidence = validate_profile({
            'full_name': 'Ravi Example', 'phone': '+91 90000 11111', 'skills': ['JavaScript', 'React.js', 'Node.js'],
            'experience': [], 'education': [{'degree': 'B.Tech', 'institution': 'Example College', 'end': '2025'}],
            'projects': [PROJECT]})
        title = 'Full Stack Developer'
        with patch('resume_bot.generate.generate',
                   return_value={'strengths': ['clear technical judgment', 'attention to quality']}):
            template, _ = write_summary(evidence, title, 0, [], object())
        free = ('I am an aspiring Full Stack Developer focused on dependable web applications and structured '
                'problem-solving. I aim to bring clear technical judgment and attention to quality to software, so that '
                'it meets all needs. I am committed to delivering high-quality code that benefits users. I value working '
                'collaboratively, encouraging creativity.')
        target = {'role': 'fullstack-developer', 'role_title': title, 'experience_years': 0}
        approved = {**copy.deepcopy(evidence), 'headline': title, 'summary': template}
        self.assertTrue(_verified_role_resume(approved, target, evidence, 9))
        self.assertFalse(_verified_role_resume({**approved, 'summary': free}, target, evidence, 9))
        self.assertTrue(_verified_role_resume({**approved, 'summary': free}, target, evidence, 8),
                        'resumes approved under v8 still verify')

    def test_the_hand_off_no_longer_asks_ollama_for_a_free_text_objective(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / 'dashboard' / 'automation_jobs.py').read_text(encoding='utf-8')
        self.assertIn("label, model, objective=None,", source)
        # Approval 11 (26 Dec 2026): the objective is written for the person by resume_bot.objective, in tailor_role.
        self.assertIn("'automation': {'v': 11,", source)


class Ats(unittest.TestCase):
    def test_fragments_and_partial_copies_in_projects_lose_points(self):
        from resume_bot.workflow import analyze
        base = validate_profile({
            'full_name': 'Ravi Example', 'phone': '+91 90000 11111', 'email': 'ravi@example.test',
            'headline': 'Full Stack Developer', 'summary': 'I am an aspiring Full Stack Developer.',
            'skills': ['HTML', 'CSS', 'JavaScript'], 'experience': [],
            'education': [{'degree': 'B.Tech', 'institution': 'Example College', 'end': '2025'}],
            'projects': [PROJECT]})
        bad = {**base, 'projects': ['Bus Booking Website - Tech stack: HTML, CSS, JavaScript | Developed bus booking '
                                    'website using HTML. | JavaScript for functionality. | ' + SENTENCE]}
        target = {'role': 'fullstack-developer', 'template': 'standard', 'experience_years': 0}
        checks = lambda profile: {c['check'] if c['passed'] else c['tip']: c['passed'] for category in
                                  analyze(profile, target)['categories'] if category['key'] == 'content_quality'
                                  for c in category['checks']}
        good, poor = checks(base), checks(bad)
        self.assertTrue(all(good.values()), good)
        self.assertFalse(poor['Remove repeated bullet points.'])
        self.assertFalse(poor['Keep each bullet a complete line of 5 to 45 words, and each project point at least 3 '
                              'words, that opens with an action verb.'])


if __name__ == '__main__':
    unittest.main()
