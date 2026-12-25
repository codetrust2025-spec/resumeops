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
                                    open_with_verb, project_clauses, project_point_problem, project_tasks,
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
# One sentence too long for one point (over 40 words): the shape that was cut at its commas into fragments.
LONG_BUS = ('Bus Booking Website - Tech stack: HTML, CSS, JavaScript | Developed a bus booking website using HTML, CSS, '
            'and JavaScript with route search by city and date, traveller details with seat selection, ticket booking '
            'with a printable e-ticket, and a booking history page that lists past and upcoming trips for each '
            'signed-in traveller.')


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
    """A complete sentence the candidate wrote is a point as it stands; only a paragraph is rewritten, and then into
    complete points that keep related items together (no point count is forced)."""

    def test_a_complete_sentence_is_kept_without_a_request(self):
        for project in (BUS, SHOP, SPAM):
            ai = Scripted()
            written, problems = write_project(project, [], 'Full Stack Developer', ai)
            self.assertEqual((written, problems, ai.prompts), (project, [], []), project)

    def test_a_lost_contribution_keeps_the_candidates_own_text(self):
        dropped = {'points': ['Developed a bus booking website using HTML, CSS, and JavaScript.',
                              'Added route search by city and date and traveller details with seat selection.',
                              'Added ticket booking with a printable e-ticket.']}
        ai = Scripted(dropped, dropped)
        _, problems = write_project(LONG_BUS, [], 'Full Stack Developer', ai)
        self.assertTrue(any('booking history' in p or 'histor' in p for p in problems), problems)
        profile = {'summary': '', 'experience': [], 'projects': [LONG_BUS], 'education': [], 'skills': []}
        out, report = write_sections(profile, {}, 'Full Stack Developer', Scripted(dropped, dropped))
        self.assertEqual(out['projects'], [LONG_BUS], 'the candidate sentence, never a partial rewrite')
        self.assertEqual(report['sections']['project_0']['by'], 'verified text kept')

    def test_a_second_answer_that_keeps_every_contribution_is_used(self):
        dropped = {'points': ['Developed a bus booking website using HTML, CSS, and JavaScript.',
                              'Added ticket booking with a printable e-ticket.']}
        whole = {'points': ['Developed a bus booking website using HTML, CSS, and JavaScript.',
                            'Added route search by city and date and traveller details with seat selection.',
                            'Added ticket booking with a printable e-ticket.',
                            'Added a booking history page that lists past and upcoming trips for each signed-in '
                            'traveller.']}
        ai = Scripted(dropped, whole)
        written, problems = write_project(LONG_BUS, [], 'Full Stack Developer', ai)
        self.assertEqual(problems, [])
        self.assertEqual(split_project(written)[2], whole['points'])
        self.assertTrue(ai.prompts[1].startswith('IMPORTANT: YOUR PREVIOUS ANSWER WAS REJECTED'))

    def test_points_cut_at_the_commas_are_refused(self):
        # V1-V10 (Dec 2026): one sentence became "Developed a reusable.", "Implemented including record counts.",
        # "Implemented duplicates functionality.": every piece is refused, whatever the model.
        cut = {'points': ['Developed a bus booking website using', 'Implemented including route search.',
                          'Implemented seat selection functionality.', 'Developed a printable.',
                          'CSS for styling.']}
        ai = Scripted(cut, cut)
        written, problems = write_project(LONG_BUS, [], 'Full Stack Developer', ai)
        self.assertIsNone(written)
        for piece in ('Developed a bus booking website using', 'Implemented including route search',
                      'Implemented seat selection functionality', 'Developed a printable', 'CSS for styling'):
            self.assertTrue(any(piece in p for p in problems), (piece, problems))

    def test_the_same_fact_in_two_points_is_refused(self):
        # V1-V10: "Generated discrepancy reports" in two points of one project. A point that another says completely
        # is simply left out; two points that share a fact and each add their own are refused.
        twice = {'points': ['Developed a bus booking website using HTML, CSS, and JavaScript with route search by '
                            'city and date.',
                            'Added traveller details with seat selection.',
                            'Added ticket booking with seat selection and a printable e-ticket.',
                            'Added a booking history page that lists past and upcoming trips for each signed-in '
                            'traveller.']}
        _, problems = write_project(LONG_BUS, [], 'Full Stack Developer', Scripted(twice, twice))
        self.assertTrue(any('repeat' in p or 'restates' in p for p in problems), problems)

    def test_no_point_count_is_asked_for_and_no_functionality_template_is_offered(self):
        ai = Scripted()
        write_project(LONG_BUS, [], 'Full Stack Developer', ai)
        self.assertNotIn('4-5', ai.prompts[0])
        self.assertNotIn('four or five', ai.prompts[0])
        self.assertIn('never "Implemented <item> functionality."', ai.prompts[0])
        self.assertIn('Group related items', ai.prompts[0])

    def test_a_feature_point_loses_a_tool_the_text_never_tied_to_it_without_a_request(self):
        points = {'points': ['Developed a bus booking website using HTML, CSS, and JavaScript.',
                             'Added route search by city and date and traveller details with seat selection using '
                             'JavaScript.',
                             'Added ticket booking with a printable e-ticket.',
                             'Added a booking history page that lists past and upcoming trips for each signed-in '
                             'traveller.']}
        ai = Scripted(points)
        written, problems = write_project(LONG_BUS, [], 'Full Stack Developer', ai)
        self.assertEqual(problems, [])
        self.assertEqual(len(ai.prompts), 1)
        self.assertIn('Added route search by city and date and traveller details with seat selection.',
                      split_project(written)[2])

    def test_a_paragraph_of_complete_sentences_becomes_its_sentences_without_a_request(self):
        ai = Scripted()
        written, problems = write_project(LIBRARY.replace(' | Implemented', ' Implemented'), [], 'Java Developer', ai)
        self.assertEqual((problems, ai.prompts), ([], []))
        self.assertEqual(split_project(written)[2], ['Built a library management system in Java with MySQL.',
                                                     'Implemented book issue and return tracking.',
                                                     'Added member search and fine calculation.'])

    def test_a_point_that_only_says_a_tool_was_utilized_for_the_model_is_a_repeat(self):
        # 13-designation benchmark (13 Dec 2026): "Utilized Scikit-learn for model building." under the whole point.
        project = ('Spam Filter - Tech stack: Python, scikit-learn, Pandas | Developed a machine learning model using '
                   'Python, Scikit-learn, and Pandas to flag spam emails, cleaned and tokenised the message text, '
                   'compared Naive Bayes and logistic regression classifiers on a labelled dataset, and reported the '
                   'precision and recall of each classifier.')
        whole = ('Developed a machine learning model using Python, Scikit-learn, and Pandas to flag spam emails, '
                 'cleaned and tokenised the message text.')
        rest = ['Compared Naive Bayes and logistic regression classifiers on a labelled dataset.',
                'Reported the precision and recall of each classifier.']
        for padding in ('Utilized Scikit-learn for model building', 'Employed Pandas for the model'):
            with self.subTest(padding=padding):
                written, problems = write_project(project, [], 'Data Scientist',
                                                  Scripted({'points': [whole, padding, *rest]}))
                self.assertEqual(problems, [])
                self.assertNotIn(padding, written)

    def test_acronyms_in_a_point_keep_the_casing_of_the_text(self):
        self.assertEqual(deliberate_case('Integrated Mysql with Rest API.', SHOP), 'Integrated MySQL with REST API.')


class VerblessDescription(unittest.TestCase):
    """The 13-designation benchmark (25 Dec 2026): three of five models printed "Recipe search app using React.js and
    ...", the candidate's own words, as a bullet with no verb, because every rewrite was refused."""

    def test_a_verbless_description_opens_with_a_verb_without_a_request(self):
        ai = Scripted()
        written, problems = write_project(RECIPE, [], 'Frontend Developer', ai)
        self.assertEqual((problems, ai.prompts), ([], []))
        self.assertEqual(split_project(written)[2], ['Developed a recipe search app using React.js and a public REST API '
                                                     'with filters, favourites, and a dark mode.'])

    def test_one_point_per_feature_is_refused(self):
        # Gemma 4 26B wrote "Included favourites." and qwen2.5:7b "Implemented favourites functionality.": a list item
        # written up as a point of its own says nothing a recruiter can use.
        recipe = RECIPE.replace('Recipe search app', 'Recipe search app that finds recipes by ingredient, cuisine and '
                                'cooking time, with saved shopping lists, a weekly meal planner, step-by-step cooking '
                                'mode, a grocery price list and printable recipe cards,')
        items = {'points': ['Developed a Recipe search app using React.js.', 'Used a public REST API with filters.',
                            'Included favourites.', 'Implemented favourites functionality.', 'Added a dark mode.']}
        written, problems = write_project(recipe, [], 'Frontend Developer', Scripted(items, items))
        self.assertIsNone(written)
        self.assertTrue(any('Included favourites' in p for p in problems), problems)
        self.assertTrue(any('functionality' in p for p in problems), problems)

    def test_a_point_that_ends_with_the_projects_name_loses_only_that(self):
        for point in ('Developed the Recipe Finder.', 'Worked in Recipe Finder', 'Added a dark mode.'):
            self.assertEqual(drop_project_name('Recipe Finder', point), point)
        self.assertEqual(drop_project_name('Recipe Finder', 'Added a dark mode for the Recipe Finder project.'),
                         'Added a dark mode.')

    def test_the_candidates_own_words_open_with_a_verb_when_no_rewrite_passes(self):
        profile = {'summary': '', 'experience': [], 'projects': [RECIPE], 'education': [], 'skills': []}
        out, report = write_sections(profile, {}, 'Frontend Developer', Scripted())
        self.assertEqual(split_project(out['projects'][0])[2], [
            'Developed a recipe search app using React.js and a public REST API with filters, favourites, and a dark '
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


class AFeatureNamedAlone(unittest.TestCase):
    def test_a_feature_told_by_its_name_gets_a_verb(self):
        from resume_bot.ai_sections import open_with_verb
        project = 'Hostel Laundry Tracker - Tech stack: React.js, Node.js | Built the slot screen in React.js. | Login with JWT.'
        self.assertEqual(open_with_verb(project), project.replace('Login with JWT.', 'Implemented login with JWT.'))
        for line in ('Reports.', 'Search'):  # too little to say more than the candidate did
            kept = 'Example Shop - Tech stack: React.js | ' + line
            self.assertEqual(open_with_verb(kept), kept)


if __name__ == '__main__':
    unittest.main()
