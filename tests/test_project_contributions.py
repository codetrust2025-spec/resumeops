"""Project contributions and acronyms in a live Full Stack Developer resume (fictional data that reproduces each
pattern), for every designation:

1. "...with route search, traveller details, and booking functionality." became three points and the booking
   functionality was lost: "booking" was in another point (the website's name) and "functionality" in a third, so the
   check took the contribution as kept.
2. Two projects stayed one line: the model left a tool out of the points, although the tech stack beside the title
   prints it.
3. "JNTU" was printed "Jntu": Ollama's title case was accepted because only the words were compared, not their case.
"""
import unittest
from unittest.mock import patch

from resume_bot.ai_sections import (fragment_problem, missing_contributions, project_point_problem, project_tasks,
                                    rewrite_problems, split_project, write_education, write_project)
from resume_bot.facts_quality import acronym_case, acronym_problems, deliberate_case, normalize_facts, smart_title

BUS = ('Bus Booking Website - Tech stack: HTML, CSS, JavaScript | Developed a bus booking website using HTML, CSS, and '
       'JavaScript with route search, traveller details, and booking functionality.')
SHOP = ('Shop Portal - Tech stack: React.js, Node.js, Express.js, MySQL | Built a responsive web application using '
        'React.js, Node.js, Express.js, and MySQL with REST API integration and database management.')
LIBRARY = ('Library Tracker - Tech stack: Java, MySQL | Built a library management system in Java with MySQL. | '
           'Implemented book issue and return tracking. | Added member search and fine calculation.')


class Scripted:
    model = 'scripted'

    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def generate(self, prompt, schema=None):
        self.prompts.append(prompt)
        return self.replies.pop(0) if self.replies else {}


def parts(project):
    return split_project(project)


class Contributions(unittest.TestCase):
    def test_every_listed_contribution_is_a_task_and_tools_are_not(self):
        name, stack, details = parts(BUS)
        self.assertEqual(project_tasks(details, stack), ['Developed a bus booking website using HTML',
                                                         'JavaScript with route search', 'traveller details',
                                                         'booking functionality'])
        name, stack, details = parts('Spam Filter - Tech stack: Python, scikit-learn, Pandas | Developed a machine '
                                     'learning model using Python, Scikit-learn, and Pandas to flag spam emails.')
        self.assertNotIn('Scikit-learn', project_tasks(details, stack))

    def test_a_contribution_split_across_points_is_missing(self):
        name, stack, details = parts(BUS)
        dropped = ['Developed a bus booking website using HTML.', 'Implemented route search with JavaScript.',
                   'Implemented traveller details functionality.']
        self.assertEqual(missing_contributions(name, details, dropped, stack), ['booking functionality'])
        self.assertEqual(missing_contributions(name, details, [*dropped, 'Enabled booking functionality.'], stack),
                         [])

    def test_the_watcher_refuses_a_rewrite_that_lost_a_contribution(self):
        name, stack, details = parts(BUS)
        lost = name + ' - Tech stack: ' + ', '.join(stack) + ' | ' + ' | '.join([
            'Developed a bus booking website using HTML.', 'Implemented route search with JavaScript.',
            'Implemented traveller details functionality.'])
        sources = {'experience': [], 'projects': [BUS], 'education': []}
        problems = rewrite_problems(sources, {**sources, 'projects': [lost]}, preserve_project_details=True)
        self.assertIn('project 0: lost original contributions: booking functionality', problems)

    def test_a_tool_the_tech_stack_prints_is_not_lost(self):
        name, stack, details = parts(SHOP)
        points = ['Built a responsive web application using React.js.', 'Integrated MySQL with REST API.',
                  'Managed database using MySQL.']
        sources = {'experience': [], 'projects': [SHOP], 'education': []}
        rewritten = name + ' - Tech stack: ' + ', '.join(stack) + ' | ' + ' | '.join(points)
        self.assertEqual(rewrite_problems(sources, {**sources, 'projects': [rewritten]},
                                          preserve_project_details=True), [])

    def test_a_point_names_a_contribution_not_only_tools(self):
        name, stack, details = parts(LIBRARY)
        self.assertTrue(project_point_problem(name, stack, details, 'Integrated Java and MySQL.'))
        self.assertEqual(project_point_problem(name, stack, details, 'Performed fine calculation.'), '')
        self.assertEqual(fragment_problem('Performed fine calculation.'), '')


class ProjectWriting(unittest.TestCase):
    def test_a_lost_contribution_keeps_the_candidates_own_text(self):
        dropped = {'points': ['Developed a bus booking website using HTML', 'Implemented route search with JavaScript',
                              'Implemented traveller details functionality']}
        ai = Scripted(dropped, dropped, {}, {})
        _, problems = write_project(BUS, [], 'Full Stack Developer', ai)
        self.assertTrue(any('booking functionality' in p for p in problems), problems)

    def test_a_repair_point_restores_the_missing_contribution(self):
        dropped = {'points': ['Developed a bus booking website using HTML', 'Implemented route search with JavaScript',
                              'Implemented traveller details functionality']}
        ai = Scripted(dropped, dropped, {'point': 'Enabled booking functionality for the website'})
        written, problems = write_project(BUS, [], 'Full Stack Developer', ai)
        self.assertEqual(problems, [])
        self.assertIn('Enabled booking functionality for the website.', split_project(written)[2])
        self.assertEqual(len(split_project(written)[2]), 4)

    def test_a_copied_sentence_becomes_one_point_per_contribution(self):
        copy = {'points': ['Built a responsive web application using React.js, Node.js, Express.js, and MySQL with '
                           'REST API integration and database management']}
        ai = Scripted(copy, {'point': 'Built a responsive web application using React.js'},
                      {'point': 'Integrated MySQL with REST API'}, {'point': 'Managed database using MySQL'})
        written, problems = write_project(SHOP, [], 'Full Stack Developer', ai)
        self.assertEqual(problems, [])
        self.assertEqual(split_project(written)[2], ['Built a responsive web application using React.js.',
                                                     'Integrated MySQL with REST API.', 'Managed database using MySQL.'])

    def test_acronyms_in_a_point_keep_the_casing_of_the_text(self):
        self.assertEqual(deliberate_case('Integrated Mysql with Rest API.', SHOP), 'Integrated MySQL with REST API.')


class Acronyms(unittest.TestCase):
    def test_institution_acronyms_are_printed_in_capitals(self):
        self.assertEqual(acronym_case('Example Engineering College, Jntu Anantapur'),
                         'Example Engineering College, JNTU Anantapur')
        self.assertEqual(smart_title('example engineering college, jntu anantapur'),
                         'Example Engineering College, JNTU Anantapur')
        self.assertEqual(smart_title('srm institute of science and technology'), 'SRM Institute of Science and Technology')
        self.assertEqual(smart_title("st. ann's college for women"), "St. Ann's College for Women")
        facts = normalize_facts({'skills': [], 'experience': [], 'projects': [], 'education': [
            {'institution': 'Example College, Jntu Anantapur', 'degree': 'Intermediate – Mpc', 'details': 'mpc'}]})
        self.assertEqual(facts['education'][0], {'institution': 'Example College, JNTU Anantapur',
                                                 'degree': 'Intermediate – MPC', 'details': 'MPC'})

    def test_title_case_from_ollama_never_unmakes_an_acronym(self):
        education = [{'institution': 'Example Engineering College, JNTU Anantapur', 'degree': 'B.Tech – CSE',
                      'details': ''}]
        ai = Scripted({'education': [{'institution': 'Example Engineering College, Jntu Anantapur',
                                      'degree': 'B.tech – Cse', 'details': ''}]})
        written, problems = write_education(education, ai)
        self.assertEqual(problems, [])
        self.assertEqual(written[0]['institution'], 'Example Engineering College, JNTU Anantapur')
        self.assertEqual(written[0]['degree'], 'B.Tech – CSE')

    def test_validators_find_a_recased_acronym(self):
        self.assertEqual(acronym_problems('Example College, Jntu Anantapur'), ['Jntu'])
        self.assertEqual(acronym_problems('Example College, JNTU Anantapur'), [])
        before = {'experience': [], 'education': [{'institution': 'Example College, JNTU Anantapur', 'degree': 'SSC'}]}
        after = {'experience': [], 'education': [{'institution': 'Example College, Jntu Anantapur', 'degree': 'SSC'}]}
        self.assertIn('education institution: write Jntu in capitals', rewrite_problems(before, after))
        from resume_bot.generate import content_problems
        profile = {'experience': [], 'skills': [], 'summary': '', 'education': after['education']}
        self.assertIn('acronyms printed in the wrong case in education: Jntu', content_problems(profile, 'Developer'))

    def test_the_standards_report_names_a_recased_acronym(self):
        from resume_bot.standards import standards_report
        profile = {'full_name': 'Ravi Example', 'headline': 'Full Stack Developer', 'summary': '', 'skills': [],
                   'experience': [], 'projects': [], 'certifications': [],
                   'education': [{'institution': 'Example College, Jntu Anantapur', 'degree': 'B.Tech', 'end': '2025'}]}
        with patch('resume_bot.standards.work_skills', return_value=[]):
            report = standards_report(profile, {'role': 'fullstack-developer', 'template': 'standard'}, 0)
        education = next(c for c in report['checks'] if c['id'] == 'education')
        self.assertFalse(education['ok'])
        self.assertIn('Jntu', education['detail'])


if __name__ == '__main__':
    unittest.main()
