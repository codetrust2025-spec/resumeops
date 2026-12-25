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

from resume_bot.ai_sections import (drop_project_name, drop_unlinked_tools, fragment_problem, missing_contributions,
                                    name_feature, open_with_verb, project_clauses, project_point_problem, project_tasks,
                                    rewrite_problems, split_project, unlinked_tools, write_education, write_project,
                                    write_sections)
from resume_bot.facts_quality import acronym_case, acronym_problems, deliberate_case, normalize_facts, smart_title

BUS = ('Bus Booking Website - Tech stack: HTML, CSS, JavaScript | Developed a bus booking website using HTML, CSS, and '
       'JavaScript with route search, traveller details, and booking functionality.')
SHOP = ('Shop Portal - Tech stack: React.js, Node.js, Express.js, MySQL | Built a responsive web application using '
        'React.js, Node.js, Express.js, and MySQL with REST API integration and database management.')
SPAM = ('Spam Filter - Tech stack: Python, scikit-learn, Pandas | Developed a machine learning model using Python, '
        'Scikit-learn, and Pandas to flag spam emails.')
LIBRARY = ('Library Tracker - Tech stack: Java, MySQL | Built a library management system in Java with MySQL. | '
           'Implemented book issue and return tracking. | Added member search and fine calculation.')
RECIPE = ('Recipe Finder - Tech stack: React.js, REST API | Recipe search app using React.js and a public REST API with '
          'filters, favourites, and a dark mode.')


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
        self.assertEqual(project_tasks(details, stack), ['Developed a bus booking website using HTML, CSS, and '
                                                         'JavaScript', 'route search', 'traveller details',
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
        points = ['Built a responsive web application using React.js.', 'Integrated REST API.',
                  'Performed database management.']
        sources = {'experience': [], 'projects': [SHOP], 'education': []}
        rewritten = name + ' - Tech stack: ' + ', '.join(stack) + ' | ' + ' | '.join(points)
        self.assertEqual(rewrite_problems(sources, {**sources, 'projects': [rewritten]},
                                          preserve_project_details=True), [])

    def test_a_point_names_a_contribution_not_only_tools(self):
        name, stack, details = parts(LIBRARY)
        self.assertTrue(project_point_problem(name, stack, details, 'Integrated Java and MySQL.'))
        self.assertEqual(project_point_problem(name, stack, details, 'Performed fine calculation.'), '')
        self.assertEqual(fragment_problem('Performed fine calculation.'), '')


class ToolAttribution(unittest.TestCase):
    """A live resume printed "Implemented train search functionality with JavaScript.", "Added passenger details with
    HTML." and "Used Pandas to identify suspicious financial transactions." from sentences that list the project's
    tools once for the whole project: the text never tied a feature (or the model's purpose) to one tool."""

    def test_a_tool_list_stays_with_its_clause(self):
        name, stack, details = parts(SPAM)
        self.assertEqual(project_clauses(details, stack), [(
            'Developed a machine learning model using Python, Scikit-learn, and Pandas to flag spam emails',
            ['Python', 'scikit-learn', 'Pandas'])])
        name, stack, details = parts(BUS)
        self.assertEqual([tools for _, tools in project_clauses(details, stack)],
                         [['HTML', 'CSS', 'JavaScript'], [], [], []])

    def test_a_feature_point_may_not_name_a_tool_the_text_never_tied_to_it(self):
        name, stack, details = parts(BUS)
        for point in ('Implemented route search functionality with JavaScript.', 'Added traveller details with HTML.',
                      'Enabled booking functionality with JavaScript.'):
            self.assertIn('ties', project_point_problem(name, stack, details, point), point)
        for point in ('Developed a bus booking website using HTML, CSS and JavaScript.',
                      'Implemented route search functionality.', 'Enabled booking functionality.'):
            self.assertEqual(project_point_problem(name, stack, details, point), '', point)
        name, stack, details = parts(SHOP)
        self.assertEqual(unlinked_tools(name, stack, details, 'Integrated MySQL with REST API.'), ['MySQL'])

    def test_one_tool_is_not_given_the_purpose_of_the_whole_model(self):
        name, stack, details = parts(SPAM)
        self.assertEqual(unlinked_tools(name, stack, details, 'Used Pandas to flag spam emails.'), ['Pandas'])
        self.assertEqual(project_point_problem(name, stack, details, 'Developed a machine learning model using '
                                               'Python, Scikit-learn and Pandas to flag spam emails.'), '')

    def test_a_tool_the_text_ties_to_its_own_point_stays(self):
        name, stack, details = parts('Bus Booking Website - Tech stack: HTML, JavaScript | Developed a bus booking '
                                     'website using HTML. | Implemented route search with JavaScript.')
        self.assertEqual(project_point_problem(name, stack, details, 'Implemented route search with JavaScript.'), '')

    def test_a_trailing_unlinked_tool_is_dropped_without_a_request(self):
        name, stack, details = parts(BUS)
        self.assertEqual(drop_unlinked_tools(name, stack, details, 'Enabled booking functionality with JavaScript.'),
                         'Enabled booking functionality.')
        # Never to a fragment, and never when the tool sits inside the point.
        name, stack, details = parts(SHOP)
        self.assertEqual(drop_unlinked_tools(name, stack, details, 'Managed database using MySQL.'),
                         'Managed database using MySQL.')
        self.assertEqual(drop_unlinked_tools(name, stack, details, 'Integrated MySQL with REST API.'),
                         'Integrated MySQL with REST API.')

    def test_the_watcher_refuses_a_point_that_ties_a_tool_to_the_wrong_task(self):
        name, stack, details = parts(BUS)
        rewritten = name + ' - Tech stack: ' + ', '.join(stack) + ' | ' + ' | '.join([
            'Developed a bus booking website using HTML, CSS and JavaScript.', 'Implemented route search.',
            'Added traveller details with HTML.', 'Enabled booking functionality.'])
        sources = {'experience': [], 'projects': [BUS], 'education': []}
        problems = rewrite_problems(sources, {**sources, 'projects': [rewritten]}, preserve_project_details=True)
        self.assertTrue(any(p.startswith('project 0: ties HTML') for p in problems), problems)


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
                      {'point': 'Integrated REST API'}, {'point': 'Performed database management'})
        written, problems = write_project(SHOP, [], 'Full Stack Developer', ai)
        self.assertEqual(problems, [])
        self.assertEqual(split_project(written)[2], ['Built a responsive web application using React.js.',
                                                     'Integrated REST API.', 'Performed database management.'])
        # Each one-point request names the tools the text lists with that task, or says to name none.
        self.assertIn('Name these tools, which the text lists with the task: React.js, Node.js, Express.js, MySQL',
                      ai.prompts[1])
        self.assertIn('Name no tool', ai.prompts[2])

    def test_a_feature_point_loses_a_tool_the_text_never_tied_to_it_without_a_request(self):
        # The live Railway project: "Enabled reservation functionality with JavaScript." from a sentence that lists
        # the website's tools and then its features.
        points = {'points': ['Developed a bus booking website using HTML, CSS and JavaScript',
                             'Implemented route search functionality with JavaScript',
                             'Added traveller details with HTML', 'Enabled booking functionality with JavaScript']}
        ai = Scripted(points)
        written, problems = write_project(BUS, [], 'Full Stack Developer', ai)
        self.assertEqual(problems, [])
        self.assertEqual(len(ai.prompts), 1)
        self.assertEqual(split_project(written)[2], ['Developed a bus booking website using HTML, CSS and JavaScript.',
                                                     'Implemented route search functionality.',
                                                     'Added traveller details.', 'Enabled booking functionality.'])

    def test_a_repair_point_may_not_join_its_task_with_another(self):
        # Live: "Managed database with MySQL." was refused (the text never tied MySQL to database management), and
        # the repair "Managed database with REST API integration ..." then pushed the head point out as a repeat.
        first = {'points': ['Built a responsive web application using React.js, Node.js, Express.js, and MySQL',
                            'Enabled REST API integration', 'Managed database with MySQL']}
        ai = Scripted(first, first, {'point': 'Managed database with REST API integration'})
        _, problems = write_project(SHOP, [], 'Full Stack Developer', ai)
        self.assertTrue(any('database management' in p for p in problems), problems)
        self.assertIn('never mention', ai.prompts[2])
        ai = Scripted(first, first, {'point': 'Implemented database management'})
        written, problems = write_project(SHOP, [], 'Full Stack Developer', ai)
        self.assertEqual(problems, [])
        self.assertEqual(split_project(written)[2], [
            'Built a responsive web application using React.js, Node.js, Express.js, and MySQL.',
            'Enabled REST API integration.', 'Implemented database management.'])

    def test_a_point_that_only_says_a_tool_was_utilized_for_the_model_is_a_repeat(self):
        # 13-designation benchmark (13 Dec 2026): "Utilized Scikit-learn for model building." under the whole point.
        whole = 'Developed a machine learning model using Python, Scikit-learn, and Pandas to flag spam emails'
        for padding in ('Utilized Scikit-learn for model building', 'Employed Pandas for the model'):
            with self.subTest(padding=padding):
                written, problems = write_project(SPAM, [], 'Data Scientist', Scripted({'points': [whole, padding]}))
                self.assertEqual(problems, [])
                self.assertEqual(split_project(written)[2], [whole + '.'])

    def test_acronyms_in_a_point_keep_the_casing_of_the_text(self):
        self.assertEqual(deliberate_case('Integrated Mysql with Rest API.', SHOP), 'Integrated MySQL with REST API.')


class VerblessDescription(unittest.TestCase):
    """The 13-designation benchmark (25 Dec 2026): three of five models printed "Recipe search app using React.js and
    ...", the candidate's own words, as a bullet with no verb, because every rewrite was refused. The answers below
    are the ones those models gave."""

    def test_a_one_word_feature_is_completed_not_refused(self):
        # Gemma 4 26B: "Included favourites." was refused as too short, twice, and so was "Implemented favourites.",
        # the very answer the one-task request called right.
        points = {'points': ['Developed a Recipe search app using React.js.', 'Used a public REST API with filters.',
                             'Included favourites.', 'Added a dark mode.']}
        ai = Scripted(points)
        written, problems = write_project(RECIPE, [], 'Frontend Developer', ai)
        self.assertEqual((problems, len(ai.prompts)), ([], 1))
        self.assertEqual(split_project(written)[2], [
            'Developed a Recipe search app using React.js.', 'Used a public REST API with filters.',
            'Included favourites functionality.', 'Added a dark mode.'])
        points['points'].pop(2)
        for answer in ('Implemented favourites.', 'Implemented favourites functionality.'):
            ai = Scripted(points, points, {'point': answer})
            written, problems = write_project(RECIPE, [], 'Frontend Developer', ai)
            self.assertEqual(problems, [])
            self.assertIn('"Implemented favourites functionality." is right', ai.prompts[2])
            self.assertIn('Implemented favourites functionality.', split_project(written)[2])
        for tasks, point in ((['testing'], 'Performed testing.'), (['a dark mode'], 'Added favourites.'),
                             (['favourites'], 'Added a favourites page.')):
            self.assertEqual(name_feature(tasks, point), point)

    def test_work_done_is_not_called_functionality(self):
        project = 'Shop Site - Tech stack: Java | Built a shopping website using Java with order tracking and testing.'
        points = {'points': ['Built a shopping website using Java.', 'Added order tracking.', 'Performed testing.']}
        ai = Scripted(points, points)
        write_project(project, [], 'Java Developer', ai)
        self.assertIn('"testing"', ai.prompts[2])
        self.assertNotIn('testing functionality', ai.prompts[2])

    def test_a_point_that_ends_with_the_projects_name_loses_only_that(self):
        # qwen2.5:7b's repair point was refused for the word "project".
        points = {'points': ['Enabled recipe search functionality with React.js.', 'Implemented favourites feature.',
                             'Added dark mode.']}
        ai = Scripted(points, points, {'point': 'Developed a public REST API with filters for the Recipe Finder project.'})
        written, problems = write_project(RECIPE, [], 'Frontend Developer', ai)
        self.assertEqual(problems, [])
        self.assertIn('Developed a public REST API with filters.', split_project(written)[2])
        for point in ('Developed the Recipe Finder.', 'Worked in Recipe Finder', 'Added a dark mode.'):
            self.assertEqual(drop_project_name('Recipe Finder', point), point)

    def test_the_candidates_own_words_open_with_a_verb_when_no_rewrite_passes(self):
        profile = {'summary': '', 'experience': [], 'projects': [RECIPE], 'education': [], 'skills': []}
        out, report = write_sections(profile, {}, 'Frontend Developer', Scripted())
        self.assertEqual(split_project(out['projects'][0])[2], [
            'Developed Recipe search app using React.js and a public REST API with filters, favourites, and a dark '
            'mode.'])
        self.assertEqual(report['sections']['project_0']['by'], 'verified text kept')
        # The watcher's own check finds nothing added and nothing lost.
        sources = {'experience': [], 'projects': [RECIPE], 'education': []}
        self.assertEqual(rewrite_problems(sources, {**sources, 'projects': out['projects']},
                                          preserve_project_details=True), [])

    def test_only_a_line_that_names_the_thing_built_gets_the_verb(self):
        first = lambda text: split_project(open_with_verb('Demo - Tech stack: React.js | ' + text))[2][0]
        for text, printed in (('A web app that tracks expenses', 'Developed a web app that tracks expenses.'),
                              ('Netflix clone app using React.js.', 'Developed Netflix clone app using React.js.'),
                              ('AI chatbot.', 'Developed AI chatbot.')):
            self.assertEqual(first(text), printed)
        for text in ('Built a chat app using React.js.', 'Developing a chat app in React.js.', 'This is a web app.',
                     'My portfolio website.', 'Responsible for the payments system.', 'System design for a bank.',
                     'Design of a library management system.', 'Weather app built with React.js.', 'Application'):
            self.assertEqual(first(text), text)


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
