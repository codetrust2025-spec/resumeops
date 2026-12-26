"""What an AI line says: empty purposes cut, lines without work refused, no invented subject; and the ordinary work offered
where a model writes too little (resume_bot.substance, resume_bot.workbank)."""
import re
import unittest
from unittest.mock import patch

from resume_bot.detail import with_details
from resume_bot.generate import (DRAFT_ACHIEVEMENT, LEADING, LEVEL_SCOPE, draft_problem, draft_role_content, named_tools,
                                 tools_outside, trimmed_draft)
from resume_bot.language import line_problems, repair_line
from resume_bot.substance import invented_subject, says_nothing, without_empty_purpose, without_live_claim
from resume_bot.workbank import ALSO, WORK, known_tool, ordinary_work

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

    def test_what_was_only_ensured_goes_and_the_thing_itself_stays(self):
        for line, told in (
                ('Implemented data validation checks to ensure the integrity of loan records before analysis.',
                 'Implemented data validation checks for loan records before analysis.'),
                ('Automated unit tests using JUnit to ensure robustness and reliability of payment processing APIs.',
                 'Automated unit tests using JUnit for payment processing APIs.'),
                ('Automated data validation using Great Expectations to ensure data quality in Snowflake warehouses.',
                 'Automated data validation using Great Expectations in Snowflake warehouses.'),
                ('Added form validation using TypeScript to ensure user inputs are correct before submission.',
                 'Added form validation using TypeScript before submission.'),
                ('Integrated validation checks on the claim form to ensure data integrity and prevent duplicate entries.',
                 'Integrated validation checks on the claim form to prevent duplicate entries.'),
                ('Built end-to-end tests for the claims portal using pytest to ensure the stability of releases.',
                 'Built end-to-end tests for the claims portal using pytest.')):
            self.assertEqual(without_empty_purpose(line), told)
        self.assertEqual(without_empty_purpose('Automated unit tests with pytest to ensure invoice processing accuracy and reliability.'),
                         'Automated unit tests with pytest for invoice processing.')
        self.assertEqual(without_empty_purpose('Developed and maintained order services using .NET and Azure, supporting business growth.'),
                         'Developed and maintained order services using .NET and Azure.')
        self.assertEqual(without_empty_purpose('Automated Docker image builds with Jenkins pipelines to streamline release processes.'),
                         'Automated Docker image builds with Jenkins pipelines.')
        self.assertEqual(without_empty_purpose('Wrote xUnit tests for the invoice rules to maintain code reliability for C# and .NET components.'),
                         'Wrote xUnit tests for the invoice rules.')
        self.assertEqual(without_empty_purpose('Created tables for invoices, applying foreign keys to maintain referential integrity.'),
                         'Created tables for invoices, applying foreign keys to maintain referential integrity.')
        self.assertEqual(without_empty_purpose('Reviewed pull requests for the billing services, ensuring adherence to C# and .NET coding standards.'),
                         'Reviewed pull requests for the billing services.')
        for line in ('Validated user inputs to ensure only valid habits and check-ins were recorded.',
                     'Conducted unit tests on the site to ensure all links and resources were accessible from the menu.'):
            self.assertEqual(without_empty_purpose(line), line, 'it says what was checked')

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
        for text in ('real-time', 'real time'):  # was "data in using Python scripts"
            self.assertEqual(without_live_claim(f'Processed library loan data in {text} using Python scripts.', []),
                             'Processed library loan data using Python scripts.')


class HowWellNobodyToldUs(unittest.TestCase):
    def test_a_closing_adverb_goes_unless_the_candidate_said_it(self):
        from resume_bot.generate import trimmed_draft
        line = 'Implemented the MongoDB data model to store and manage poll data securely.'
        self.assertEqual(trimmed_draft(line), 'Implemented the MongoDB data model to store and manage poll data.')
        self.assertEqual(trimmed_draft(line, ['Stored the votes securely.']), line)
        self.assertEqual(trimmed_draft('Stored the exam papers and tokens separately.'), 'Stored the exam papers and tokens separately.')


class LinesThatSayNothing(unittest.TestCase):
    def test_a_line_that_names_only_a_tool_or_a_stock_phrase_is_refused(self):
        tools = named_tools()
        for line in ('Implemented C# and .NET best practices.', 'Automated build and test processes using Android Studio.',
                     'Built a responsive web application using React.js.', 'Configured Spring Boot applications to integrate with MySQL databases.',
                     'Documented technical decisions and standards for data pipelines.', 'Set up monitoring and incident follow-up for Node.js services.',
                     'Collaborated with cross-functional teams on regression testing.',
                     'Implemented security checks to ensure log data was handled securely.', 'Automated unit tests with Jest and Mockito.',
                     'Conducted thorough testing to ensure the model\'s accuracy.', 'Validated the platform for production readiness.',
                     'Integrated client-side validation to ensure data integrity before submission.'):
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
    def test_every_line_passes_what_an_ai_line_must_pass_with_any_details_ticked(self):
        tools = named_tools()
        for tool, entry in WORK.items():
            details = entry['details']
            self.assertGreaterEqual(len(details), 4, tool)
            for ticked in [[detail] for detail in details] + [details[:2], details[1:4], details]:
                line = with_details(entry['line'], ticked, entry['lead'])
                with self.subTest(line=line):
                    problem = draft_problem(line, [tool], tools, [], 'past')
                    self.assertTrue(problem is None or len(line.split()) < 8 and 'complete sentences' in problem, problem)
                    self.assertEqual(tools_outside(line, [tool], tools), [], 'it names no second tool')
                    self.assertRegex(line, r'(?<![\w.])' + re.escape(tool) + r'(?![\w#+])')
                    self.assertEqual(line_problems(line, tense='past'), [])
                    self.assertEqual(repair_line(line, tense='past'), line, 'nothing left to repair')
                    self.assertEqual(invented_subject(line, []), '', 'and says nothing about whose business it was')
                    self.assertEqual(trimmed_draft(line), line)
                    self.assertIsNone(DRAFT_ACHIEVEMENT.search(line) or LEADING.search(line))
        self.assertEqual([name for name in ALSO.values() if name and name not in WORK], [])

    def test_only_listed_tools_and_none_told_twice(self):
        self.assertEqual([known_tool(tool) for tool in ('React', 'MySQL 8', 'Fortran')], ['React.js', 'MySQL', ''])
        more = ordinary_work(['React', 'Fortran', 'MySQL 8', 'Git'], ['Resolved Git merge conflicts.'])
        self.assertEqual([item['line'] for item in more], [WORK['React.js']['line'], WORK['MySQL']['line']])
        self.assertEqual(ordinary_work(['Fortran']), [])
        self.assertEqual(ordinary_work(['SQL', 'Excel'], start=1, most=1), [WORK['Excel']], 'another job starts elsewhere')


class GuessedSubjects(unittest.TestCase):
    def test_the_model_is_told_and_asked_again_but_not_for_ever(self):
        facts = {'full_name': 'Asha Example', 'skills': ['SQL', 'Power BI', 'Excel'], 'education': [], 'projects': [], 'experience': [
            {'company': 'Example Foods (fictional)', 'position': 'Data Analyst', 'start': 'Jan 2024', 'end': 'Present', 'location': '',
             'bullets': []}]}
        guessed = ['Built SQL queries to extract customer demographics for the targeted marketing campaigns.',
                   'Configured Power BI dashboards to visualize sales trends and product performance by region.']
        prompts = []

        def model(ai, prompt, **_):
            prompts.append(prompt)
            return {'roles': [{'index': 0, 'bullets': guessed}], 'skills': []}
        with patch('resume_bot.generate.generate', model):
            work, _ = draft_role_content(facts, role('Data Analyst'), 'Data Analyst', 2, [0], False, object())
        self.assertIn('"customer" is a subject the facts do not name', prompts[1])
        self.assertEqual(work[0], guessed, 'the drafting itself only prefers other lines; the card decides (test_detail)')


class Benefits(unittest.TestCase):
    """Endings that praise the work: nobody measured them (recorded answers of four models, Dec 2026)."""

    def test_a_benefit_told_after_the_work_is_cut(self):
        for line, told in (
                ('Configured Hilt modules for the login screens, simplifying code structure and maintainability.',
                 'Configured Hilt modules for the login screens.'),
                ('Set up Redis for caching session records, reducing the load on MongoDB and improving response times.',
                 'Set up Redis for caching session records.'),
                ('Implemented Hilt for dependency injection, simplifying code management and testing.',
                 'Implemented Hilt for dependency injection.'),
                ('Ran Playwright suites on headless Chrome agents for faster feedback.',
                 'Ran Playwright suites on headless Chrome agents.'),
                ('Stored base URLs in environment variables for consistent API testing across staging environments.',
                 'Stored base URLs in environment variables for API testing across staging environments.'),
                ('Configured Tailwind CSS for consistent and responsive claim forms.',  # never "for and responsive ..."
                 'Configured Tailwind CSS for claim forms.'),
                ('Defined the resource settings in YAML files for easy modification.',
                 'Defined the resource settings in YAML files.'),
                ('Designed the data model to store and manage user votes and movie options in a structured way.',
                 'Designed the data model to store and manage user votes and movie options.'),
                ('Configured S3 buckets with IAM roles to ensure secure photo storage.', 'Configured S3 buckets with IAM roles for photo storage.'),
                ('Wrote PostgreSQL queries to ensure accurate search results.', 'Wrote PostgreSQL queries for search results.'),
                ('Automated deployment pipelines using Jenkins, ensuring consistent and reliable releases.',
                 'Automated deployment pipelines using Jenkins.'),
                ('Automated ETL jobs in BigQuery to ensure consistent data flow and reduce manual effort.', 'Automated ETL jobs in BigQuery.'),
                ('Implemented Dagger for dependency injection in a new component.', 'Implemented Dagger for dependency injection.'),
                ('Built REST endpoints in Spring Boot for a new microservice.', 'Built REST endpoints in Spring Boot.'),
                ('Added retries to the upload queue to ensure accurate counts of parcels.',  # names a thing of its own
                 'Added retries to the upload queue to ensure accurate counts of parcels.'),
                ('Configured S3 buckets for static site hosting to ensure fast and secure file storage.',
                 'Configured S3 buckets for static site hosting.'),
                ('Built loan servicing APIs with Spring MVC, ensuring seamless data exchange between frontend and backend services.',
                 'Built loan servicing APIs with Spring MVC.'),
                ('Designed the recipe screens using Jetpack Compose for a clean and intuitive design.',
                 'Designed the recipe screens using Jetpack Compose.'),
                ('Monitored nightly data loads using CloudWatch, identifying and resolving issues promptly.',
                 'Monitored nightly data loads using CloudWatch.'),
                ('Deployed the ledger application using Docker containers for consistent and reliable deployment.',
                 'Deployed the ledger application using Docker containers.'),
                ('Created unit tests for React components using Jest to ensure robust functionality and quick debugging.',
                 'Created unit tests for React components using Jest.')):
            self.assertEqual(without_empty_purpose(line), told)

    def test_a_purpose_that_names_something_stays(self):
        for line in ('Built Kafka consumers in Java for analytics on user behavior.',
                     'Integrated IAM policies to restrict access to VPC resources for specific users.',
                     'Wrote Bash scripts that rotate log files, identifying servers with full disks.',
                     'Set up GitHub Actions builds, automating release signing for the store upload.'):
            self.assertEqual(without_empty_purpose(line), line)

    def test_moving_from_one_tool_to_another_says_something(self):
        self.assertIsNone(says_nothing('Migrated the app from Java to Kotlin.', named_tools()))
        self.assertIsNotNone(says_nothing('Automated unit tests for a complex feature using JUnit.', named_tools()))


if __name__ == '__main__':
    unittest.main()
