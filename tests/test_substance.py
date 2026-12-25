"""What an AI line says: empty purposes cut, lines without work refused, no invented subject; and the ordinary work offered
where a model writes too little (resume_bot.substance, resume_bot.workbank)."""
import re
import unittest
from unittest.mock import patch

from resume_bot.generate import (DRAFT_ACHIEVEMENT, LEADING, LEVEL_SCOPE, draft_problem, draft_project_details, draft_role_content,
                                 draft_weakness, named_tools, tools_outside, trimmed_draft)
from resume_bot.language import line_problems, repair_line
from resume_bot.substance import invented_subject, says_nothing, without_empty_purpose, without_live_claim
from resume_bot.workbank import ALSO, WORK, work_lines

try:  # discovered from the tests folder (CI) or run as the tests package
    from test_role_authority import role  # noqa: E402
except ImportError:
    from tests.test_role_authority import role  # noqa: E402


class EmptyPurposes(unittest.TestCase):
    def test_a_purpose_that_says_nothing_is_cut_and_the_work_stays(self):
        for line, told in (
                ('Built a REST API in ASP.NET Core for managing lab records, using Entity Framework for data access.',
                 'Built a REST API in ASP.NET Core for managing lab records, using Entity Framework.'),
                ('Reviewed and provided feedback on team members\' designs and code, contributing to technical excellence.',
                 'Reviewed and provided feedback on team members\' designs and code.'),
                ('Mentored junior engineers on best practices for CI/CD pipelines and infrastructure as code.',
                 'Mentored junior engineers on CI/CD pipelines and infrastructure as code.'),
                ('Cleaned and transformed raw data using Pandas and NumPy, preparing it for analysis.',
                 'Cleaned and transformed raw data using Pandas and NumPy.'),
                ('Automated API testing of the claim forms using Rest Assured to ensure backend services function correctly.',
                 'Automated API testing of the claim forms using Rest Assured.')):
            self.assertEqual(without_empty_purpose(line), told)

    def test_a_real_purpose_stays(self):
        for line in ('Built BigQuery views that join order and refund tables for the weekly finance report.',
                     'Wrote validation checks to reject empty route names and invalid time formats before saving.',
                     'Configured Airflow retries for the nightly load of the lab results.',
                     'Monitored Lambda logs for failed imports.'):
            self.assertEqual(without_empty_purpose(line), line)

    def test_real_time_is_said_only_of_streams(self):
        line = 'Built a status page using React.js, displaying real-time data from MongoDB.'
        self.assertEqual(without_live_claim(line, ['React.js']), 'Built a status page using React.js, displaying data from MongoDB.')
        self.assertEqual(without_live_claim(line, ['Pushed live updates with Socket.IO.']), line)
        self.assertEqual(without_live_claim('Integrated Kafka topics for real-time sensor events.', []),
                         'Integrated Kafka topics for real-time sensor events.')
        self.assertEqual(without_live_claim('Built an API for retrieval in a real-time application.', []),
                         'Built an API for retrieval in an application.')


class LinesThatSayNothing(unittest.TestCase):
    def test_a_line_that_names_only_a_tool_or_a_stock_phrase_is_refused(self):
        tools = named_tools()
        for line in ('Implemented C# and .NET best practices.', 'Automated build and test processes using Android Studio.',
                     'Built a responsive web application using React.js.', 'Configured Spring Boot applications to integrate with MySQL databases.',
                     'Documented technical decisions and standards for data pipelines.', 'Set up monitoring and incident follow-up for Node.js services.',
                     'Collaborated with cross-functional teams on regression testing.'):
            self.assertIsNotNone(says_nothing(line, tools), line)
        for line in ('Wrote unit tests for Room DAOs to verify data insertion, retrieval, and deletion operations.',
                     'Set up CloudWatch alarms on error counts and disk space.', 'Built a login screen in Jetpack Compose with form validation.',
                     'Integrated Azure Service Bus topics for order events.'):
            self.assertIsNone(says_nothing(line, tools), line)

    def test_no_phrase_of_the_level_scope_can_come_back_as_a_line(self):
        # "Documented technical decisions and standards", "monitoring and incident follow-up" were copied from the prompt.
        scope = ' '.join(LEVEL_SCOPE.values())
        for phrase in ('technical decisions', 'team standards', 'incident follow-up'):
            self.assertNotIn(phrase, scope)


class InventedSubjects(unittest.TestCase):
    def test_a_subject_the_candidate_never_named_is_found(self):
        churn = 'Built a regression model using scikit-learn to predict customer churn.'
        self.assertEqual(invented_subject(churn, ['Data Scientist', 'Trained models in Python.']), 'customer')
        self.assertEqual(invented_subject(churn, ['Trained churn models for client accounts.']), '')
        self.assertEqual(invented_subject('Designed tables for student votes.', ['Campus Poll', 'Students vote on menus.']), '')

    def test_words_of_the_trade_are_no_subject(self):
        for line in ('Built Docker images for the services.', 'Added client-side validation to the forms.',
                     'Split the event stream by key and stored offsets.', 'Wrote queries with joins and date filters.'):
            self.assertEqual(invented_subject(line, []), '', line)


class OrdinaryWork(unittest.TestCase):
    def test_every_line_passes_what_an_ai_line_must_pass(self):
        tools = named_tools()
        for tool, lines in WORK.items():
            for line in lines:
                with self.subTest(line=line):
                    self.assertIsNone(draft_problem(line, [tool], tools, [], 'past'))
                    self.assertEqual(tools_outside(line, [tool], tools), [], 'it names no second tool')
                    self.assertRegex(line, r'(?<![\w.])' + re.escape(tool) + r'(?![\w#+])')
                    self.assertEqual(line_problems(line, tense='past'), [])
                    self.assertEqual(repair_line(line, tense='past'), line, 'nothing left to repair')
                    self.assertIsNone(draft_weakness(line), 'detailed')
                    self.assertIsNone(says_nothing(line, tools))
                    self.assertEqual(invented_subject(line, []), '', 'and says nothing about whose business it was')
                    self.assertEqual(trimmed_draft(line), line)
                    self.assertIsNone(DRAFT_ACHIEVEMENT.search(line) or LEADING.search(line))
        self.assertEqual([name for name in ALSO.values() if name and name not in WORK], [])

    def test_only_listed_tools_and_none_told_twice(self):
        lines = work_lines(['React', 'Fortran', 'MySQL 8', 'Git'], ['Resolved Git merge conflicts.'])
        self.assertEqual([tool for tool, _ in lines], ['React.js', 'MySQL', 'React.js'])
        self.assertEqual(work_lines(['Fortran']), [])
        self.assertEqual(work_lines(['SQL', 'Excel'], start=1)[0][0], 'Excel', 'another job starts with another tool')


class WhereTheModelWritesTooLittle(unittest.TestCase):
    FACTS = {'full_name': 'Asha Example', 'skills': ['SQL', 'Power BI', 'Excel'], 'education': [], 'projects': [], 'experience': [
        {'company': 'Example Foods (fictional)', 'position': 'Data Analyst', 'start': 'Jan 2024', 'end': 'Present', 'location': '',
         'bullets': []}]}
    GUESSED = ['Built SQL queries to extract customer demographics for the targeted marketing campaigns.',
               'Configured Power BI dashboards to visualize sales trends and product performance by region.',
               'Integrated Excel pivot tables to summarize the financial figures for the monthly reports.']

    def draft(self, answer, top_up=True, prompts=None):
        def model(ai, prompt, **_):
            if prompts is not None:
                prompts.append(prompt)
            return answer
        with patch('resume_bot.generate.generate', model):
            work, _ = draft_role_content(self.FACTS, role('Data Analyst'), 'Data Analyst', 2, [0], False, object(), top_up=top_up)
        return work.get(0, [])

    def test_ordinary_work_replaces_guessed_subjects(self):
        prompts = []
        lines = self.draft({'roles': [{'index': 0, 'bullets': self.GUESSED}], 'skills': []}, prompts=prompts)
        self.assertEqual(len(lines), 3)
        self.assertEqual([line for line in lines if invented_subject(line, ['Data Analyst'])], [])
        self.assertTrue(set(lines) <= {line for tool in ('SQL', 'Power BI', 'Excel') for line in WORK[tool]})
        self.assertIn('is a subject the facts do not name', prompts[1])

    def test_detailed_neutral_lines_need_no_help(self):
        mine = ['Wrote SQL queries that join the source tables and flag rows with missing keys before each load.',
                'Built Power BI pages with slicers for month and region and a drill-through table of the raw rows.',
                'Checked Excel source files for duplicate rows and wrong date formats before each import.']
        self.assertEqual(self.draft({'roles': [{'index': 0, 'bullets': mine}], 'skills': []}), mine)

    def test_a_model_that_gave_nothing_leaves_the_job_empty(self):
        self.assertEqual(self.draft({'roles': [], 'skills': []}), [])

    def test_a_vague_project_point_gives_way_to_the_projects_own_tools(self):
        project = 'Bus Timings App - Tech stack: Kotlin, SQLite'
        answer = {'details': ['Conducted unit tests and UI tests to ensure the app functions correctly and handles edge cases.',
                              'Built a payment page in Kotlin that shows the ticket price before the customer confirms.']}
        with patch('resume_bot.generate.generate', lambda *_, **__: answer):
            lines = draft_project_details({'skills': ['Kotlin', 'SQLite']}, project, 'Android Developer', 0, object(), top_up=True)
        self.assertEqual(lines, [WORK['Kotlin'][0], WORK['SQLite'][0], WORK['Kotlin'][1]])


if __name__ == '__main__':
    unittest.main()
