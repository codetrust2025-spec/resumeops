"""A line that names the work, or says what users do, is told as the work itself: the same for every model."""
import json
import unittest
from pathlib import Path

from resume_bot.ai_sections import additions, borrowed, polish_language, rewrite_problems, write_experience
from resume_bot.claims import overstates, plain_part
from resume_bot.language import line_problems, repair_line, repair_lines
from resume_bot.phrasing import as_work

TOLD = {
    # The three lines of the last unseen run that were printed with another meaning, or without a verb.
    'Report charts in Matplotlib.': 'Created report charts in Matplotlib.',
    'Report generation in Excel for the sales offices.': 'Generated reports in Excel for the sales offices.',
    'Students order a token and the kitchen marks it ready.':
        'Enabled students to order a token and the kitchen to mark it ready.',
    'Users can filter jobs by city and save them': 'Enabled users to filter jobs by city and save them.',
    'Teams share files and admins approve them.': 'Enabled teams to share files and admins to approve them.',
    'The app sends reminders before a dose.': 'Developed an app that sends reminders before a dose.',
    'A Lambda function creates thumbnails when a photo reaches S3.':
        'Developed a Lambda function that creates thumbnails when a photo reaches S3.',
    'Development of login pages in React.js': 'Developed login pages in React.js.',
    'Testing and debugging of the checkout page': 'Tested and debugged the checkout page.',
    'Data migration from Oracle to PostgreSQL': 'Migrated data from Oracle to PostgreSQL.',
    'Database tuning for the billing system': 'Performed database tuning for the billing system.',
    'Unit testing of payment APIs in xUnit': 'Performed unit testing of payment APIs in xUnit.',
    'Report generation and analysis in Excel': 'Performed report generation and analysis in Excel.',
    'AWS infrastructure setup using Terraform': 'Set up AWS infrastructure using Terraform.',
    'Order management module in Angular': 'Developed an order management module in Angular.',
    'Login and profile screens in Kotlin': 'Developed login and profile screens in Kotlin.',
    'Bug fixes in the payment module': 'Delivered bug fixes in the payment module.',
    'Test cases for the login page': 'Wrote test cases for the login page.',
    'Power BI dashboards for the finance team': 'Created Power BI dashboards for the finance team.',
    'Responsible for writing unit tests for the payments service': 'Wrote unit tests for the payments service.',
    'Responsible for testing and deploying the mobile apps': 'Tested and deployed the mobile apps.',
    'Creating dashboards for the HR team': 'Created dashboards for the HR team.',
}


class AsWork(unittest.TestCase):
    def test_a_line_that_names_the_work_is_told_as_the_work(self):
        for line, told in TOLD.items():
            self.assertEqual(as_work(line), told)
            self.assertEqual(as_work(told), told)  # nothing more to do the second time
            self.assertEqual([p for p in line_problems(told, tense='past') if 'fragment' in p or 'tense' in p], [], told)

    def test_the_watcher_accepts_every_one_of_them(self):
        for line, told in TOLD.items():
            self.assertEqual(additions(line, told, line), '', told)
            self.assertEqual(overstates([line], told), '', told)

    def test_a_line_it_is_not_sure_about_stays_as_written(self):
        for line in ('Test login pages in Chrome', 'Export the reports to Excel', 'Report sales figures to the regional manager',
                     'Customers order history page in React.js', 'Support tickets for the payroll team', 'Amazon Web Services',
                     'Azure App Service', 'Exploratory Data Analysis', 'Training sessions for new staff', 'Lead for the testing team',
                     'Daily standups with the client team', 'Responsible for the backups', 'Building maintenance portal in Django',
                     'Users upload photos, then the app tags them.', 'Designed the merchant onboarding services in Spring Boot.',
                     'Maintaining servers, writing reports and training users'):
            self.assertEqual(as_work(line), line)

    def test_every_action_of_a_list_gets_one_tense(self):
        self.assertEqual(repair_line('Analyze sales data, build interactive dashboards, train models, and share insights.', tense='past'),
                         'Analyzed sales data, built interactive dashboards, trained models, and shared insights.')


class HelpingPart(unittest.TestCase):
    def test_a_failure_is_handled_not_supported(self):
        for line, told in (
                ('Assisted with load failures in the morning shift.', 'Contributed to handling load failures in the morning shift.'),
                ('Assisted with crash fixes reported in Firebase.', 'Contributed to crash fixes reported in Firebase.'),
                ('Assisted with load failure analysis.', 'Supported load failure analysis.'),
                ('Helped junior developers with code reviews.', 'Supported junior developers with code reviews.'),
                ('Worked with the security team on access reviews.', 'Collaborated with the security team on access reviews.'),
                ('Worked with React.js and Redux.', 'Worked with React.js and Redux.')):
            self.assertEqual(plain_part(line), told)
            self.assertEqual(additions(line, told, line), '', told)

    def test_helping_in_the_present_tense_is_still_only_helping(self):
        # "Assist with ..." was not seen as a helping part: a rewrite could tell it as their own work.
        source = 'Assist with server moves to Docker.'
        self.assertEqual(overstates([source], 'Moved the servers to Docker.'), source)
        self.assertEqual(overstates([source], 'Supported server moves to Docker.'), '')
        self.assertEqual(repair_lines(['Built REST APIs in Laravel.', 'Added MySQL views for the reports.', source])[2],
                         'Supported server moves to Docker.')
        self.assertEqual(repair_line('Help desk tickets for 40 users.', tense='past'), 'Help desk tickets for 40 users.')

    def test_a_helping_line_among_others_passes_the_publishers_check(self):
        # Seen on 26 Dec 2026: "Assist with ..." below another line was not seen as helping when all lines are read together,
        # so the finished resume was refused after the candidate had approved it.
        lines = ['Design and develop Laravel modules for the tender portal.', 'Assist with server moves to Docker.', 'Contribute to release notes.']
        job = {'company': 'Example', 'position': 'Developer', 'start': 'April 2022', 'end': 'Present', 'location': '', 'bullets': lines}
        source = {'experience': [job], 'projects': ['Shop - Tech stack: PHP | Built a cart. | Assist with unit tests for the cart.'], 'skills': ['PHP'], 'education': []}
        told = {**source, 'projects': ['Shop - Tech stack: PHP | Built a cart. | Supported unit tests for the cart.'], 'experience': [{**job, 'bullets': [
            'Designed and developed Laravel modules for the tender portal.', 'Supported server moves to Docker.', 'Contributed to release notes.']}]}
        self.assertEqual(rewrite_problems(source, told), [])
        self.assertEqual(rewrite_problems(source, told, preserve_project_details=True), [])
        own = {'experience': [{**job, 'bullets': [lines[0]]}], 'projects': [], 'skills': [], 'education': []}
        self.assertTrue(rewrite_problems(own, {**own, 'experience': [{**job, 'bullets': [
            'Supported Laravel modules for the tender portal.']}]}), 'work they did themselves is still not told as helping')

    def test_a_rewrite_the_publisher_would_refuse_is_told_in_the_candidates_own_lines(self):
        job = {'company': 'Example', 'position': 'Developer', 'start': 'April 2022', 'end': 'May 2024', 'location': '',
               'bullets': ['Develop REST APIs in Laravel for tenders.']}
        source = {'experience': [job, {**job, 'bullets': ['Built MySQL views for monthly reports.']}], 'projects': [], 'summary': '',
                  'skills': [], 'education': []}
        wrong = {**source, 'experience': [{**job, 'bullets': ['Developed 40 REST APIs in Laravel for tenders.']}, source['experience'][1]]}
        self.assertTrue(rewrite_problems(source, wrong, preserve_project_details=True))
        out, report = polish_language(source, wrong, object())
        self.assertEqual([entry['bullets'] for entry in out['experience']],
                         [['Developed REST APIs in Laravel for tenders.'], ['Built MySQL views for monthly reports.']])
        self.assertEqual(report['restored'], 1)
        self.assertEqual(rewrite_problems(source, out, preserve_project_details=True), [])

    def test_working_with_a_team_is_not_supporting_it(self):
        source = 'Worked with the security team on access reviews.'
        self.assertIn('only helped', additions(source, 'Supported the security team on access reviews.', source))
        self.assertEqual(additions(source, 'Contributed to access reviews with the security team.', source), '')


class Scripted:
    def __init__(self, *answers):
        self.answers = list(answers)


class RewritesKeepTheirOwnSubject(unittest.TestCase):
    JOB = {'company': 'Example Freight', 'position': 'Data Analyst', 'start': 'June 2018', 'end': 'September 2021', 'location': '',
           'bullets': ['Report generation in Excel for the sales offices.', 'Developed dashboards in Tableau for sales performance.']}

    def test_words_of_another_line_are_refused(self):
        self.assertEqual(borrowed('Generated reports in Excel for the sales offices.',
                                  'Reported sales performance for the sales offices using Excel.', '\n'.join(self.JOB['bullets'])),
                         ['performance'])
        from unittest.mock import patch
        answer = {'lines': [{'text': 'Reported sales performance for the sales offices using Excel.', 'from': [0]},
                            {'text': 'Developed dashboards in Tableau for sales performance.', 'from': [1]}]}
        with patch('resume_bot.generate.generate', return_value=answer):
            lines, _ = write_experience(self.JOB, [], 'Data Analyst', object())
        self.assertIn('Generated reports in Excel for the sales offices.', lines)
        self.assertFalse([line for line in lines if line.startswith('Reported')], lines)
        self.assertEqual(rewrite_problems({'experience': [self.JOB]}, {'experience': [{**self.JOB, 'bullets': lines}]}), [])

    def test_one_line_that_cannot_be_repaired_does_not_block_the_others(self):
        from unittest.mock import patch
        job = {**self.JOB, 'bullets': ['Built REST APIs in Laravel for tenders.', 'Assist with server moves to Docker.',
                                       'Added MySQL views for monthly reports.']}
        source = {'experience': [job], 'projects': [], 'summary': '', 'skills': [], 'education': []}

        def refuse(sources, facts, **_):
            return ['refused'] if any('MySQL views for monthly reports!' in line for line in facts['experience'][0]['bullets']) else []

        def repair(lines, **_):
            return [line.replace('reports.', 'reports!').replace('Assist with', 'Supported') for line in lines]

        with patch('resume_bot.ai_sections.rewrite_problems', refuse), patch('resume_bot.language.repair_lines', repair):
            out, _ = polish_language(source, source, object())
        self.assertEqual(out['experience'][0]['bullets'], ['Built REST APIs in Laravel for tenders.', 'Supported server moves to Docker.',
                                                           'Added MySQL views for monthly reports.'])


class OneSubjectOneTense(unittest.TestCase):
    def test_a_later_verb_agrees_with_its_own_subject(self):
        from resume_bot.language import repair_line
        for line, told in (
                ('Reviewed pull requests and provides feedback on code design.', 'Reviewed pull requests and provided feedback on code design.'),
                ('Created model classes that map records to MySQL tables and defines field constraints.',
                 'Created model classes that map records to MySQL tables and define field constraints.'),
                ('Built a news app in Java that loads articles with Retrofit and sends alerts with Firebase.',
                 'Built a news app in Java that loads articles with Retrofit and sends alerts with Firebase.')):
            self.assertEqual(repair_line(line, tense='past'), told)

    def test_the_hyphens_gpt_oss_writes_are_kept(self):
        from resume_bot.generate import plain
        self.assertEqual(plain('Wrote end\u2011to\u2011end tests for server\u2010side pages.'), 'Wrote end-to-end tests for server-side pages.')


class PartsNamedAlone(unittest.TestCase):
    def test_a_part_or_a_feature_named_alone_gets_its_verb(self):
        from resume_bot.phrasing import as_work
        for line, told in (
                ('Search filters for nearby hostels.', 'Added search filters for nearby hostels.'),
                ('Offline mode for field visits.', 'Added an offline mode for field visits.'),
                ('Row count checks before every load.', 'Added row count checks before every load.'),
                ('Image upload for listings.', 'Implemented image upload for listings.'),
                ('Login with OTP.', 'Implemented login with OTP.'),
                ('Kafka consumers for order events.', 'Developed Kafka consumers for order events.')):
            self.assertEqual(as_work(line), told)
            self.assertEqual(as_work(told), told)

    def test_work_told_in_the_present_tense_is_not_taken_for_a_name(self):
        from resume_bot.phrasing import as_work
        self.assertEqual(as_work('Filter noisy alerts in Grafana.'), 'Filtered noisy alerts in Grafana.')
        for line in ('Search documents by title.', 'Check limits before release.',
                     'Limit requests per user.', 'Users login with OTP.', 'Port the old reports to Power BI.', 'Port legacy dashboards to Power BI.', 'Book the rooms for training.',
                     'Containers run on ECS.', 'Kubernetes deployments.', 'Track traffic dashboards daily.'):
            self.assertEqual(as_work(line), line)


class PlainNotes(unittest.TestCase):
    """Lines people typed in the fifth unseen set that printed as fragments, or with another meaning (26 Dec 2026)."""

    def test_a_note_becomes_a_sentence_with_its_own_meaning(self):
        from resume_bot.factcheck import unconfirmed
        from resume_bot.phrasing import as_work
        for line, told in (
                ('Port traffic dashboards in Power BI.', 'Created port traffic dashboards in Power BI.'),
                ('Kubernetes deployments for ticket gate services.', 'Carried out Kubernetes deployments for ticket gate services.'),
                ('Nightly suites in Jenkins.', 'Ran nightly suites in Jenkins.'),
                ('Refund events in Kafka.', 'Implemented refund events in Kafka.'),
                ('Alerts in Grafana for failed logins.', 'Set up alerts in Grafana for failed logins.'),
                ('Redis cache for menu prices.', 'Set up a Redis cache for menu prices.'),
                ('Express routes for class bookings.', 'Developed Express routes for class bookings.'),
                ('Databricks notebooks in PySpark.', 'Created Databricks notebooks in PySpark.'),
                ('Choir event calendar in Vue.js.', 'Developed a choir event calendar in Vue.js.'),
                ('Staff issue tracker in React.', 'Developed a staff issue tracker in React.'),
                ('Staff issue meal tokens and count them at closing.', 'Enabled staff to issue meal tokens and count them at closing.'),
                ('Commuters post rides and ask for seats.', 'Enabled commuters to post rides and ask for seats.'),
                ('Shelters post pets and families send adoption requests.',
                 'Enabled shelters to post pets and families to send adoption requests.'),
                ('Shows watering dates for each plant.', 'Displayed watering dates for each plant.'),
                ('Lambda makes thumbnails when a photo reaches S3.', 'Used Lambda to make thumbnails when a photo reaches S3.'),
                ('Jenkins builds and tests the API on every push.', 'Used Jenkins to build and test the API on every push.'),
                ('Ticket photos are stored in S3.', 'Stored ticket photos in S3.')):
            self.assertEqual(as_work(line), told)
            self.assertEqual(as_work(told), told, 'told once')
            self.assertEqual(unconfirmed(told, [line]), [], line)

    def test_a_line_that_is_not_understood_stays_as_typed(self):
        from resume_bot.phrasing import as_work
        for line in ('Drivers log trips and buses reach the depot.', 'Reports are reviewed by the lead.', 'Jenkins builds for the API.',
                     'Tableau views showing sales by region.', 'Servers send logs to Splunk.', 'Orders are placed online and tracked on a map.'):
            self.assertNotIn('Enabled', as_work(line))
            self.assertNotIn('Used', as_work(line))
            self.assertNotIn('Reviewed', as_work(line))

    def test_the_shared_check_refuses_another_act_made_from_a_noun(self):
        from resume_bot.factcheck import unconfirmed
        for line, told in (('Port traffic dashboards in Power BI.', 'Ported traffic dashboards in Power BI.'),
                           ('Kubernetes deployments for ticket gate services.', 'Deployed Kubernetes for ticket gate services.')):
            self.assertTrue(unconfirmed(told, [line]), told)
        for line, told in (('Port legacy dashboards to Power BI.', 'Ported legacy dashboards to Power BI.'),
                           ('Report generation in Excel.', 'Generated reports in Excel.'),
                           ('Docker deployment for the app.', 'Deployed the app with Docker.')):
            self.assertEqual(unconfirmed(told, [line]), [], told)

    def test_the_tense_repair_leaves_a_noun_alone(self):
        from resume_bot.language import repair_line
        self.assertEqual(repair_line('Port traffic dashboards in Power BI.', tense='past'), 'Created port traffic dashboards in Power BI.')
        self.assertEqual(repair_line('Users book rooms for training.', tense='past'), 'Enabled users to book rooms for training.')


class ListsOfThings(unittest.TestCase):
    def test_things_after_with_are_not_told_as_actions(self):
        from resume_bot.language import repair_line
        line = 'Set up VPC networks with public and private subnets, route tables, address translation and security rules per tier.'
        self.assertEqual(repair_line(line, tense='past'), line)
        self.assertEqual(repair_line('Analyze sales data with Power BI, build reports, and share insights.', tense='past'),
                         'Analyzed sales data with Power BI, built reports, and shared insights.')


class NotesOfEveryKind(unittest.TestCase):
    """Notes read in the sixth unseen set and some five hundred others: each is told once, in its own meaning, or left as typed."""

    def test_the_notes_read_in_the_sixth_unseen_set(self):
        for line, told in (
                ('API tests in Rest Assured.', 'Wrote API tests in Rest Assured.'),  # was "Developed an api that tests in Rest Assured."
                ('Model served with FastAPI.', 'Served the model with FastAPI.'),  # was "Modeled served with FastAPI."
                ('Regression checks before releases.', 'Ran regression checks before releases.'),
                ('Releases with Argo CD.', 'Carried out releases with Argo CD.'),
                ('Images in S3.', 'Stored images in S3.'),
                ('Terraform for VPC and RDS.', 'Used Terraform for VPC and RDS.'),
                ('Azure Functions read messages from Service Bus.', 'Used Azure Functions to read messages from Service Bus.'),
                ('Agree metric definitions with the finance team.', 'Agreed metric definitions with the finance team.'),
                ('Laravel modules for school bus passes.', 'Developed Laravel modules for school bus passes.'),
                ('Take backups of the database.', 'Took backups of the database.'),
                ('Interview of candidates.', 'Interviewed candidates.')):
            self.assertEqual(repair_line(line, tense='past'), told)

    def test_every_note_is_told_once_and_the_final_check_knows_it(self):
        from resume_bot.ai_sections import told_whole
        from resume_bot.factcheck import unconfirmed
        notes = json.loads((Path(__file__).parent / 'fixtures' / 'short_notes.json').read_text(encoding='utf-8'))
        self.assertGreater(len(notes['told']), 400)
        for line, told in notes['told'].items():
            with self.subTest(line):
                self.assertEqual(repair_line(line, tense='past'), told)
                self.assertEqual(repair_line(told, tense='past'), told, 'told once')
                self.assertEqual(unconfirmed(told, [line]), [])
                self.assertTrue(told_whole(line, [told]), 'nothing of the note is lost')
                self.assertEqual([p for p in line_problems(told, tense='past') if 'fragment' in p or 'tense' in p or 'incomplete' in p], [])

    def test_what_an_application_does_is_told_in_one_tense(self):
        for line, told in (('Adds and issues units by blood group.', 'Added and issued units by blood group.'),  # was "Added and issues"
                           ('Creates, edits and deletes notes.', 'Created, edited and deleted notes.'),
                           ('Adds units and issues them.', 'Added units and issued them.'),
                           ('Tracks and reports daily expenses.', 'Tracked and reported daily expenses.'),
                           ('Adds and frobs units.', 'Adds and frobs units.')):  # one verb is not known: nothing is left half done
            self.assertEqual(repair_line(line, tense='past'), told)
            self.assertEqual(repair_lines([line], kind='project'), [told])
            self.assertEqual(repair_lines([line], ended=True), [told])

    def test_a_sentence_about_a_thing_does_not_open_with_a_verb(self):
        for line, told in (('Reports are reviewed by the lead.', 'Reports are reviewed by the lead.'),  # was "Reported are reviewed"
                           ('Builds and tests run in Jenkins.', 'Builds and tests run in Jenkins.'),  # was "Built and tested run"
                           ('Python scripts extract and transform data.', 'Python scripts extract and transform data.'),
                           ('Shared components are documented in Storybook.', 'Documented shared components in Storybook.'),
                           ('Unit tests are written in JUnit.', 'Wrote unit tests in JUnit.'),
                           ('Ensured backups were running every night.', 'Ensured backups were running every night.'),
                           ('Fixed bugs that were reported by users.', 'Fixed bugs that were reported by users.')):
            self.assertEqual(repair_line(line, tense='past'), told)

    def test_a_note_that_could_mean_several_things_stays_as_typed(self):
        notes = json.loads((Path(__file__).parent / 'fixtures' / 'short_notes.json').read_text(encoding='utf-8'))
        from resume_bot.factcheck import unconfirmed
        self.assertGreaterEqual(len(notes['unconfirmed_authorship']), 25)
        for line, assumption in notes['unconfirmed_authorship'].items():
            with self.subTest(line):
                self.assertEqual(repair_line(line, tense='past'), line)
                self.assertFalse(unconfirmed(line, [line]))
                self.assertTrue(unconfirmed(assumption, [line]), 'a title cannot establish authorship')
        for line in notes['as_typed']:
            with self.subTest(line):
                self.assertEqual(repair_line(line, tense='past'), line)

    def test_what_the_users_of_a_project_do_is_not_told_as_the_work(self):
        from resume_bot.ai_sections import project_point_problem
        from resume_bot.phrasing import feature_told
        line, told = 'Add a bird sighting with place and date.', 'Enabled users to add a bird sighting with place and date.'
        self.assertEqual(repair_lines([line], kind='project'), [told])
        self.assertEqual(project_point_problem('Bird Watch Log', ['Kotlin'], [line], told), '')
        self.assertNotIn(told, repair_lines([line], kind='work'), 'of a job it is the work itself')
        for line in ('Add a search bar.', 'Add a login page.', 'Submit a report every week.', 'Added a bird sighting.'):
            self.assertIsNone(feature_told(line))

    def test_the_same_work_in_other_words_only_is_another_act(self):
        from resume_bot.factcheck import unconfirmed
        self.assertTrue(unconfirmed('Provided support to end users.', ['Wrote the user guide.']))
        self.assertTrue(unconfirmed('Developed payment APIs.', ['Working on payment APIs.']))
        self.assertTrue(unconfirmed('Interviewed candidates.', ['Interview preparation site in React.']))

    def test_no_model_may_read_the_name_of_a_thing_as_what_was_done_either(self):
        # Two of these reached a finished resume of the seventh set from the rules themselves; no writer may say them.
        from resume_bot.factcheck import unconfirmed
        for note, wrong, right in (
                ('restore drills for RDS every quarter', 'Restored drills for RDS every quarter.', 'Carried out restore drills for RDS every quarter.'),
                ('code walkthroughs for two new joiners', 'Coded walkthroughs for two new joiners.', 'Carried out code walkthroughs for two new joiners.'),
                ('market data feed from the exchange', 'Marketed data feed from the exchange.', None),
                # A resume of the eighth set printed this one: the dashboards were of a chain of stores.
                ('store performance dashboards in Tableau', 'Stored performance dashboards in Tableau.', 'Created store performance dashboards in Tableau.'),
                ('test drive booking form', 'Tested drive booking form.', 'Developed a test drive booking form.'),
                ('follow up calls to patients', 'Followed up calls to patients.', None),
                # Of the ninth set: rules about access, and a Postman collection. Then more of their kind.
                ('access rules per depot in Power BI', 'Accessed rules per depot in Power BI.', None),
                ('payment API collection in Postman', 'Collected payment APIs in Postman.', 'Created a payment API collection in Postman.'),
                ('opening balances for each branch', 'Opened balances for each branch.', None),
                ('building blocks for the page editor', 'Built blocks for the page editor.', None),
                ('claims reports by region', 'Claimed reports by region.', None),
                ('document review with the legal team', 'Documented review with the legal team.', None),
                ('cluster upgrades every quarter', 'Clustered upgrades every quarter.', 'Carried out cluster upgrades every quarter.'),
                ('model registry in MLflow', 'Modeled registry in MLflow.', 'Set up a model registry in MLflow.'),
                ('build and deployment pipeline for two apps', 'Built and deployment pipeline for two apps.', 'Developed a build and deployment pipeline for two apps.')):
            with self.subTest(note):
                self.assertTrue(unconfirmed(wrong, [note]))
                told = repair_line(note, tense='past')
                self.assertEqual(told.rstrip('.').casefold(), (right or note).rstrip('.').casefold())
                if right:
                    self.assertEqual(unconfirmed(right, [note]), [])

    def test_the_first_word_is_a_verb_only_where_something_is_done_to_what_follows(self):
        from resume_bot.openings import doing, opens_with_a_name, plural_name
        for line in ('Restore databases from S3.', 'Restore the login page.', 'Patch servers every month.', 'Test five modules by hand.', 'Lead developers on the portal.',
                     'Build and deploy services.', 'Design, build and test the portal.', 'Set up network access control lists.', 'Clean data for reports.',
                     'Design data modeling structures in Snowflake using SQL to support reporting requirements.', 'Update website content.', 'Check logs daily.'):
            self.assertFalse(opens_with_a_name(line), line)
        for line in ('Restore drills for RDS.', 'Patch rounds on servers.', 'Lead developer for the portal.', 'Build and deployment pipeline.', 'Secure and reliable payments.',
                     'Clean architecture in the notes app.', 'Interview scheduler for HR.', 'Routes planned with Google Maps.', 'Index on the phone column.'):
            self.assertTrue(opens_with_a_name(line) or plural_name(line), line)
        self.assertTrue(plural_name('Changes to the pricing engine.'))
        self.assertFalse(plural_name('Deploys to AWS.'))
        self.assertFalse(plural_name('Tests login pages.'))
        self.assertEqual(doing('Retesting bug fixes before each release.'), ('retest', 'bug fixes before each release.'))
        for line in ('Training sessions for new staff.', 'Building maintenance portal in Django.', 'Booking screens in React.', 'Meeting notes in Confluence.', 'Engineering Lead',
                     'Tagging rules for AWS resources.'):
            self.assertIsNone(doing(line), line)


    def test_what_can_be_read_both_ways_is_neither_reworded_nor_taken_from_a_model(self):
        from resume_bot.factcheck import unconfirmed
        from resume_bot.openings import unclear
        for line in ('Match invoices to payments.', 'Scan documents into SharePoint.', 'Update calls with the vendor.', 'Test scores in a spreadsheet.', 'Design award site.',
                     'Shift old servers to a new rack.', 'Page through results with cursors.', 'Refresh dashboards every hour.', 'Change orders for the building site.', 'Sync errors between two apps.'):
            with self.subTest(line):
                self.assertEqual(repair_line(line, tense='past'), line)
        for line in ('Update stock prices daily.', 'Test payment flows on staging.', 'Name badges for events.', 'Fix the calls from branches.', 'Design login page.', 'Store photos in S3.'):
            self.assertFalse(unclear(line), line)
        self.assertTrue(unconfirmed('Matched invoices for payments.', ['Match invoices for the school championship.']))

    def test_what_befell_a_thing_is_not_told_as_the_persons_deed(self):
        for line in ('Tickets closed per agent.', 'Items damaged in transit.', 'Leads lost by stage.', 'Money spent on ads by channel.', 'Tax calculation in the billing module.'):
            self.assertEqual(repair_line(line, tense='past'), line)
        self.assertEqual(repair_line('Code moved from SVN to Git.', tense='past'), 'Moved code from SVN to Git.')

    def test_a_reworded_line_takes_nothing_from_the_line_beside_it(self):
        # Both printed for people of the ninth set.
        from resume_bot.factcheck import unconfirmed
        own = ['water meter events with Kafka & Spark', 'replay of lost events']
        self.assertTrue(unconfirmed('Replayed lost events with Kafka and Spark.', own))
        self.assertEqual(unconfirmed('Replayed lost events.', own), [])
        own = ['Automated the feature pipeline for the rent score file using Python.', 'monthly score file for the rent team']
        self.assertTrue(unconfirmed('Automated the feature pipeline for the rent score file using Python for the monthly score file for the rent team.', own))
        own = ['Wrote unit tests in JUnit.', 'Fixed login bugs.']
        self.assertEqual(unconfirmed('Wrote unit tests in JUnit and fixed login bugs.', own), [])

    def test_a_reworded_line_is_not_printed_beside_the_line_it_came_from(self):
        from resume_bot.ai_sections import keep_as_written
        own = ['skip a day screen for milk customers', 'delivery route list for staff']
        self.assertEqual(keep_as_written(own, ['Implemented a skip a day feature for milk customers.', 'Prepared a delivery route list for staff.']),
                         ['Prepared a delivery route list for staff.', 'skip a day screen for milk customers'])

    def test_one_migration_is_not_told_twice(self):
        # A resume of the eighth set carried both, the second put back for a word the first already said.
        from resume_bot.ai_sections import keep_as_written, told_whole
        own, told = 'Kotlin migration of the loan agent app', 'Migrated the loan agent app to Kotlin.'
        self.assertTrue(told_whole(own, [told]))
        self.assertEqual(keep_as_written([own], [told]), [told])
        self.assertFalse(told_whole(own, ['Migrated the loan agent app to Java.']))


if __name__ == '__main__':
    unittest.main()
