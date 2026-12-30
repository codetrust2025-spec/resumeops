"""Language quality of every printed line, and the defects of the V1-V10 resumes (22-25 Dec 2026).

Ten resumes of one candidate, one per model (local and free cloud), all scored 10 or 11 of 11 standards and ATS 89,
while their projects held fragments cut out of one long sentence, padding to reach four or five points, wrong verb
forms, two tenses in one line, the same fact twice and lines cut where a PDF wrapped them. Every test below
reproduces one of those defects with fictional text (no candidate's words), so it stays fixed for every model:

D1  "Developed a reusable."                         incomplete sentence (an adjective that names no thing)
D2  "Implemented including record counts."          a verb with no object before a list
D3  "Implemented duplicates functionality."         a list item padded with "functionality"
D4  "Completed troubleshooting ..."                 an empty opening verb before the real one
D5  "troubleshooted", "Validated ... and troubleshooting ..."    wrong verb form, two tenses in one line
D6  the same fact in two points of one project
D7  "Included record counts primary keys duplicates ..."          a list as a point
D8  "Migrated X pipelines to Y using X and Y."      a tool tail the sentence already states
D9  "Rebuilt data workflows."                       too thin to say what, with what and for what
D10 seven points where five were asked for          no point count is forced or padded to
E1  present-tense lines in a job that ended, mixed tenses in one job
E2  a line cut where the PDF wrapped it ("..., and" + "delivering fixes ...")
E3  near-duplicate lines kept in one job
S1  "ADF" and "Azure Data Factory" both in Technical Skills
C1  "Microsoft fabric DP 600"
Ed1 "B. Tech In Computer Science"
L1  a long tech stack wrapping the project heading
L2  "[Pune]" printed as a location
Q1  a resume with these defects verified to the standards
"""
import unittest
from unittest.mock import patch

from resume_bot.ai_sections import needs_project_rewrite, polish_language, rewrite_problems, split_project
from resume_bot.facts_quality import certification_case, degree_case, normalize_facts
from resume_bot.generate import (draft_lines, draft_project_details, draft_role_content, distinct_skills,
                                 experience_level, job_level)
from resume_bot.language import (harmonize_tense, incoherent_stacks, join_wrapped, line_problems, repair_line,
                                 repair_lines, repeated_facts, resume_findings, section_problems)
from tests.earlier_reviews import earlier_review

try:  # discovered from the tests folder (CI) or run as the tests package
    from test_role_authority import role  # noqa: E402
except ImportError:
    from tests.test_role_authority import role  # noqa: E402


def has(problems, start):
    return any(problem.startswith(start) for problem in problems)


class Scripted:
    model = 'scripted'

    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def generate(self, prompt, schema=None):
        self.prompts.append(prompt)
        return self.replies.pop(0) if self.replies else {}


class LineDefects(unittest.TestCase):
    def test_d1_a_sentence_ending_on_an_adjective_is_incomplete(self):
        for line in ('Developed a reusable.', 'Built a configurable.', 'Created the data-driven.'):
            self.assertTrue(has(line_problems(line, kind='project'), 'incomplete sentence'), line)
        self.assertFalse(has(line_problems('Developed a reusable test harness for the payment service.'),
                             'incomplete sentence'))

    def test_d2_a_verb_followed_by_a_list_has_no_object(self):
        for line in ('Implemented including seat counts and fares.', 'Validated such as dates and amounts.'):
            self.assertTrue(has(line_problems(line, kind='project'), 'incomplete sentence'), line)

    def test_d3_a_list_item_padded_with_functionality_is_padding(self):
        self.assertTrue(has(line_problems('Implemented wishlist functionality.', kind='project'), 'padding'))
        self.assertTrue(has(line_problems('Implemented primary keys.', kind='project'), 'too short'))

    def test_d4_an_empty_opening_verb_is_weak_and_repaired(self):
        line = 'Completed troubleshooting of failed nightly loads in the reporting pipeline.'
        self.assertTrue(has(line_problems(line), 'weak opening'))
        self.assertEqual(repair_line('Completed troubleshooting failed nightly loads in the reporting pipeline.'),
                         'Troubleshot failed nightly loads in the reporting pipeline.')

    def test_correct_english_is_never_changed_by_the_repair(self):
        # Every one of these was damaged once: "routed tables", "reported pages", "using.NET", "Reported generation" ...
        for line in ('Configured VPC subnets and routing tables using Terraform.', 'Built login and reporting pages in React.',
                     'Wrote runbooks and troubleshooting guides for the team.', 'Created training and testing datasets with Pandas.',
                     'Set up logging and monitoring dashboards in Grafana.', 'Automated building and testing the Android app.',
                     'Integrated MongoDB for storing processed event data and ensuring data integrity.',
                     'Built WCF services using .NET and C# for dealer data access.', 'Split the order module into .NET microservices.',
                     'Performed debugging and testing of Android apps.', 'Completed training sessions for new staff.',
                     'Completed training in Power BI.', 'Performed monitoring tasks for the network.',
                     'Process improvement for the billing team.', 'Support tickets handled in Jira for 3 teams.',
                     'Built jobs to extract, transform, and load data.', 'Let patients book and cancel appointments.',
                     'Built a portal that lets sellers create, edit, and publish listings.',
                     'Configured Snowflake to store and manage the sales data.', 'Set up API limits to prevent abuse and ensure fair use.',
                     'Defined pipeline stages for clear build, test, and deploy sequences.',
                     'Checked drift with Terraform plan and apply commands.',
                     'Set up automatic testing with Terraform validate and apply checks.',
                     'Maintained servers, access controls and backups.', 'Wrote scripts, test cases and release notes.'):
            self.assertEqual(repair_line(line, tense='past'), line)
        for line, told in (('Report generation in Power BI for the sales team.', 'Generated reports in Power BI for the sales team.'),
                           ('Test automation with Selenium for the login page.', 'Automated tests with Selenium for the login page.')):
            self.assertTrue(has(line_problems(line, tense='past'), 'fragment'), line)  # no verb: said so, not "Reported"
            self.assertEqual(repair_line(line, tense='past'), told)
        self.assertEqual(line_problems('Let patients book and cancel appointments.', kind='project'), [])

    def test_the_candidates_own_correct_lines_stay_word_for_word(self):
        """Every line the fictional people wrote (three sets, about 400 lines) keeps its words; only a helping part is reworded."""
        import json
        from pathlib import Path
        from resume_bot.claims import plain_part
        from resume_bot.phrasing import as_work
        seen = 0
        fixtures = Path(__file__).parent / 'fixtures'  # the third unseen set is left out: nothing is tuned on it
        for path in (p for name in ('it_roles_truth', 'it_roles_unseen', 'it_roles_unseen2')
                     for p in (fixtures / name).rglob('*.json')):
            form = json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(form, dict):
                continue
            own = [j.get('responsibilities') or '' for j in form.get('work_experience') or []]
            own += [p.get('description') or '' for p in form.get('projects') or [] if isinstance(p, dict)]
            for line in (l.strip() for text in own for l in text.splitlines()):
                if len(line.split()) < 4 or line[-1] != '.' or plain_part(line) != line:
                    continue
                seen += 1
                if has(line_problems(line), 'fragment'):  # "Students vote for the weekly menu": told as the work done
                    self.assertIn(repair_line(line), (line, as_work(line)), path.name)
                    continue
                self.assertEqual(repair_line(line).casefold(), line.casefold(), path.name)
        self.assertGreater(seen, 250)

    def test_every_action_of_a_line_gets_one_tense(self):
        for line, fixed in (
                ('Analyze customer data, develop predictive models, and present the findings.',
                 'Analyzed customer data, developed predictive models, and presented the findings.'),
                ('Analyze sales data, create charts and present findings to the store managers.',
                 'Analyzed sales data, created charts and presented findings to the store managers.'),
                ('Design and implement SQL views for reporting, and prepare reports in Excel.',
                 'Designed and implemented SQL views for reporting, and prepared reports in Excel.'),
                ('Set up Prometheus and Grafana, configure alerts, and manage dashboards.',
                 'Set up Prometheus and Grafana, configured alerts, and managed dashboards.'),
                ('Design ETL processes, manage data quality, schedule and monitor workflows.',
                 'Designed ETL processes, managed data quality, scheduled and monitored workflows.'),
                ('Maintain servers, access controls and backups.', 'Maintained servers, access controls and backups.'),
                ('Work with teams to gather requirements, develop models, and deploy solutions.',
                 'Work with teams to gather requirements, develop models, and deploy solutions.'),
                ('Completed testing of the login page.', 'Tested the login page.')):
            self.assertEqual(repair_line(line, tense='past'), fixed)
        lines = ['Develop APIs in Django.', 'Write tests in pytest.', 'Built the login page, created reports, and deployed the app.']
        self.assertEqual(harmonize_tense(lines, ended=False), (
            ['Developed APIs in Django.', 'Wrote tests in pytest.', lines[2]], 'past'))

    def test_d5_wrong_verb_forms_and_two_tenses_in_one_line(self):
        self.assertTrue(has(line_problems('Troubleshooted failed builds in the release pipeline.'), 'wrong verb form'))
        self.assertEqual(repair_line('Troubleshooted failed builds in the release pipeline.'),
                         'Troubleshot failed builds in the release pipeline.')
        for line in ('Automated server setup and patching with Ansible playbooks.',
                     'Handled deployment and testing of the billing service.',
                     'Automated server setup and monitoring scripts with Ansible.'):
            self.assertFalse(has(line_problems(line), 'mixed tenses'), line)
            self.assertEqual(repair_line(line, tense='past'), line)
        mixed = 'Validated the nightly loads and troubleshooting the failed batches.'
        self.assertTrue(has(line_problems(mixed), 'mixed tenses'))
        self.assertEqual(repair_line(mixed), 'Validated the nightly loads and troubleshot the failed batches.')
        # A list of participles after the main verb is correct English and is left alone.
        fine = 'Migrated the billing jobs to Airflow, rebuilding the schedules, and validating every load.'
        self.assertFalse(has(line_problems(fine), 'mixed tenses'))

    def test_d6_the_same_fact_in_two_points_is_found(self):
        points = ['Generated mismatch reports for the finance team after each load.',
                  'Generated mismatch reports with row-level differences for every table.']
        self.assertTrue(repeated_facts(points))
        # A shared phrase under different verbs is two facts.
        self.assertFalse(repeated_facts(['Built data pipelines in Airflow for the billing exports.',
                                         'Monitored data pipelines with alerts on failed tasks.']))
        # The same verb on the same tool for the same purpose, in other words (local project suggestions, Dec 2026).
        self.assertTrue(repeated_facts(['Implemented the Room database to store user habits locally.',
                                        'Implemented Room for local data storage and retrieval.']))
        # The same verb and tool for different purposes are two facts.
        self.assertFalse(repeated_facts(['Built Spring Boot REST APIs for merchant onboarding.',
                                         'Built Spring Boot batch jobs that reconcile refunds overnight.']))

    def test_d7_a_point_that_only_lists_is_weak(self):
        self.assertTrue(has(line_problems('Included seat counts fares routes and timings.', kind='project'),
                            'weak opening'))

    def test_d8_a_tool_tail_the_sentence_already_names_is_dropped(self):
        line = 'Migrated Azure Data Factory pipelines to Microsoft Fabric using Azure Data Factory and Microsoft Fabric.'
        self.assertTrue(has(line_problems(line), 'repeats the tools'))
        self.assertEqual(repair_line(line), 'Migrated Azure Data Factory pipelines to Microsoft Fabric.')

    def test_d9_a_three_word_point_is_too_thin(self):
        self.assertTrue(has(line_problems('Rebuilt data workflows.', kind='project'), 'too short'))

    def test_d10_confirmed_complete_points_are_never_rewritten_to_a_count(self):
        points = [f'Added the {item} page to the booking portal with server-side validation.'
                  for item in ('search', 'seat map', 'payment', 'ticket', 'history', 'profile', 'refund')]
        project = 'Booking Portal - Tech stack: React.js | ' + ' | '.join(points)
        self.assertFalse(needs_project_rewrite(project))

    def test_generic_purposes_and_vague_objects_are_found(self):
        # As the first local drafts of project details wrote them (Dec 2026).
        for line in ('Wrote unit tests for key functionalities to ensure code reliability.',
                     'Automated unit tests with Jest for React components to ensure functionality and performance.',
                     'Validated user inputs to ensure data integrity and prevent common errors.',
                     'Designed the app architecture using Jetpack Compose for a modern, responsive UI.'):
            problems = line_problems(line, tense='past', kind='project')
            self.assertTrue(has(problems, 'generic ending') or has(problems, 'vague wording'), (line, problems))
        self.assertEqual(line_problems('Wrote unit tests for the streak calculation that run before each release '
                                       'build.', tense='past', kind='project'), [])

    def test_good_lines_have_no_problems(self):
        for line in ('Built Spring Boot REST APIs for merchant onboarding and payment refunds.',
                     'Scheduled the daily loads as Apache Airflow DAGs with retries and SLA alerts.',
                     'Wrote JUnit and Mockito tests for the refund rules.',
                     'Configured CloudWatch alarms on CPU and disk usage that notify the team through SNS.',
                     'Mentored two junior engineers on Kubernetes troubleshooting and Terraform reviews.'):
            self.assertEqual(line_problems(line, tense='past'), [], line)


class JobDefects(unittest.TestCase):
    def test_e1_one_tense_per_job(self):
        lines = ['Design REST APIs for the order service.', 'Built the order database schema in MySQL.']
        self.assertEqual(harmonize_tense(lines, ended=True)[0], ['Designed REST APIs for the order service.',
                                                                 'Built the order database schema in MySQL.'])
        current = ['Design, develop, and maintain REST APIs for orders.', 'Write unit tests for the order service.',
                   'Built the order database schema.']
        fixed, tense = harmonize_tense(current, ended=False)
        self.assertEqual(tense, 'present')
        self.assertEqual(fixed[2], 'Build the order database schema.')
        self.assertIn('mixed tenses within one job', section_problems(current, kind='work'))

    def test_e2_a_line_cut_by_a_pdf_wrap_is_joined(self):
        lines = ['Migrated the reporting jobs to Airflow, performing root-cause analysis, and',
                 'delivering fixes for the failed loads.', 'Wrote SQL checks for the finance tables.']
        for typed in (['split of one big module into 9', 'staged rollouts on Play Store'], ['login page,', 'profile screen,', 'fees report'],
                      ['moved builds to 3', 'fixes for release']):
            self.assertEqual(join_wrapped(typed), typed)  # notes, each a line of its own
        self.assertEqual(repair_lines(['login page,', 'spare part photos;', 'fees report']),
                         ['Developed a login page.', 'Spare part photos', 'Created a fees report.'])
        for typed, printed in (('moved old xml screens to Compose', 'Moved old XML screens to Compose.'), ('api docs', 'Wrote API docs.'),
                               ('selenium grid on Kubernetes', 'Used Selenium grid on Kubernetes.'), ('moved load.sql to Git', 'Moved load.sql to Git.')):
            self.assertEqual(repair_line(typed, tense='past'), printed)
        self.assertEqual(join_wrapped(['bill photos sent to', 'the accounts team']), ['bill photos sent to the accounts team'])
        self.assertEqual(join_wrapped(lines), [
            'Migrated the reporting jobs to Airflow, performing root-cause analysis, and delivering fixes for the '
            'failed loads.', 'Wrote SQL checks for the finance tables.'])
        facts = normalize_facts({'skills': [], 'education': [], 'experience': [
            {'company': 'Example Data (fictional)', 'position': 'Data Engineer', 'start': '', 'end': '',
             'location': '', 'bullets': lines}]})
        self.assertEqual(len(facts['experience'][0]['bullets']), 2)
        # A cut line that cannot be joined stays visibly incomplete: no period is added to hide it.
        self.assertEqual(repair_line('Wrote SQL checks for the finance tables,'), 'Wrote SQL checks for the finance tables,')
        self.assertTrue(has(line_problems('Wrote SQL checks for the finance tables,'), 'incomplete sentence'))

    def test_e3_a_restated_line_is_found(self):
        lines = ['Built Airflow DAGs that load billing data into Snowflake.',
                 'Built Airflow DAGs that load billing data into Snowflake every night.']
        self.assertTrue(any('restates' in p or 'repeat' in p for p in section_problems(lines)))

    def test_repair_lines_keeps_every_line_and_one_tense(self):
        lines = ['Design REST APIs for orders', 'troubleshooted the failed builds in Jenkins.']
        self.assertEqual(repair_lines(lines, ended=True), ['Designed REST APIs for orders.',
                                                           'Troubleshot the failed builds in Jenkins.'])


class SectionDefects(unittest.TestCase):
    def test_s1_an_abbreviation_beside_its_full_name_is_listed_once(self):
        self.assertEqual(distinct_skills(['ADF', 'Python', 'Azure Data Factory']), ['Python', 'Azure Data Factory'])
        self.assertEqual(distinct_skills(['Git', 'GitHub']), ['Git', 'GitHub'], 'both are tools')

    def test_c1_certification_product_names_and_exam_codes(self):
        self.assertEqual(certification_case('Microsoft fabric DP 600'), 'Microsoft Fabric DP-600')
        self.assertEqual(certification_case('AWS Certified Cloud Practitioner'), 'AWS Certified Cloud Practitioner')

    def test_ed1_degree_written_as_degrees_are(self):
        self.assertEqual(degree_case('B. Tech In Computer Science'), 'B.Tech in Computer Science')
        self.assertEqual(degree_case('M. Sc Statistics'), 'M.Sc Statistics')
        self.assertEqual(degree_case('Bachelor Of Engineering'), 'Bachelor of Engineering')
        facts = normalize_facts({'skills': [], 'experience': [], 'certifications': ['Microsoft fabric DP 600'],
                                 'education': [{'institution': 'Example College', 'degree': 'B. Tech In Computer Science',
                                                'details': ''}]})
        self.assertEqual(facts['education'][0]['degree'], 'B.Tech in Computer Science')
        self.assertEqual(facts['certifications'], ['Microsoft Fabric DP-600'])

    def test_l2_a_bracketed_location_is_the_place(self):
        facts = normalize_facts({'skills': [], 'education': [], 'experience': [
            {'company': 'Example (fictional)', 'position': 'Data Engineer', 'start': '', 'end': '',
             'location': '[Pune]', 'bullets': []}]})
        self.assertEqual(facts['experience'][0]['location'], 'Pune')

    def test_l1_a_long_tech_stack_gets_its_own_line(self):
        from resume_bot.latex import render
        try:
            from test_resume_standards import resume
        except ImportError:
            from tests.test_resume_standards import resume
        stack = 'Python, SQL Server, Azure Data Factory, Microsoft Fabric, Azure Databricks, Power BI'
        profile = resume(projects=[f'Ledger Checks - Tech stack: {stack} | Built row-count checks in Python for '
                                   'every migrated table.'])
        tex = render(profile, years=3)
        self.assertIn(r'\textbf{Ledger Checks}\par', tex)
        self.assertIn('Tech stack: ' + stack.replace('Python', 'Python'), tex)

    def test_two_tools_for_one_purpose_in_a_line_or_project_are_found(self):
        # As a baseline draft printed it (Dec 2026).
        profile = {'experience': [{'company': 'X', 'position': 'DevOps Engineer', 'end': 'Present', 'bullets': [
            'Automated CI/CD pipelines with Jenkins and GitHub Actions for the payment services.']}]}
        self.assertTrue(incoherent_stacks(profile))
        profile['experience'][0]['bullets'][0] = 'Migrated the Jenkins pipelines to GitHub Actions workflows.'
        self.assertFalse(incoherent_stacks(profile))
        # Different lines of one job may use tools of one kind: a candidate's own history can.
        profile['experience'][0]['bullets'] = ['Built Jenkins pipelines for the payment services.',
                                               'Wrote GitHub Actions workflows for the web app.']
        self.assertFalse(incoherent_stacks(profile))
        project = {'projects': ['Shop - Tech stack: React.js, Angular | Built the cart page with React.js and the '
                                'admin page with Angular.']}
        self.assertTrue(incoherent_stacks(project))


V10_LIKE = {
    'full_name': 'Asha Example (fictional)', 'email': 'asha@example.com', 'phone': '+91 90000 00077',
    'headline': 'Data Engineer', 'summary': 'I am a Data Engineer.',
    'skills': ['Python', 'SQL', 'Azure Data Factory', 'Microsoft Fabric', 'Power BI', 'Azure Databricks', 'PySpark',
               'SQL Server', 'Git', 'Azure DevOps'],
    'experience': [{'company': 'Example Data (fictional)', 'position': 'Data Engineer', 'start': 'Jan 2022',
                    'end': 'Present', 'location': 'Pune', 'bullets': [
                        'Built Azure Data Factory pipelines that load sales data into SQL Server.',
                        'Wrote PySpark notebooks in Azure Databricks to clean and join the sales tables.',
                        'Published Power BI reports on the sales tables for the finance team.',
                        'Scheduled the pipelines with triggers and alerts on failed runs.']}],
    'projects': ['Ledger Checks - Tech stack: Python, SQL Server | Developed a reusable. | Implemented including record '
                 'counts. | Implemented duplicates functionality. | Generated mismatch reports for the finance team. | '
                 'Generated mismatch reports after every load.'],
    'education': [{'institution': 'Example College', 'degree': 'B.Tech', 'start': '2017', 'end': '2021', 'details': ''}],
    'certifications': ['Microsoft Fabric DP-600']}


class Scoring(unittest.TestCase):
    def test_q1_a_resume_with_fragments_is_never_verified(self):
        from resume_bot.standards import standards_report
        report = standards_report(V10_LIKE, {'role': 'data-engineer', 'template': 'standard'}, 4,
                                  ats={'score': 80, 'ats_readiness': 90}, pdf_checks={'searchable': True, 'pages': 1})
        checks = {c['id']: c for c in report['checks']}
        self.assertFalse(report['verified'])
        self.assertFalse(checks['language']['ok'])
        self.assertIn('Developed a reusable', checks['language']['detail'])
        self.assertFalse(checks['wording']['ok'])

    def test_q1_the_ats_score_counts_ungrammatical_lines(self):
        findings = resume_findings(V10_LIKE)
        self.assertTrue(any(line == 'Developed a reusable.' for _, line, _ in findings['grammar']))
        fixed = {**V10_LIKE, 'projects': ['Ledger Checks - Tech stack: Python, SQL Server | Built row-count, key and '
                                          'duplicate checks in Python for every migrated SQL Server table.']}
        self.assertEqual(resume_findings(fixed)['grammar'], [])

    def test_a_clean_resume_passes_the_language_checks(self):
        from resume_bot.standards import standards_report
        clean = {**V10_LIKE, 'projects': ['Ledger Checks - Tech stack: Python, SQL Server | Built row-count, key and '
                                          'duplicate checks in Python for every migrated SQL Server table. | Generated '
                                          'a mismatch report for the finance team after each load.']}
        report = standards_report(clean, {'role': 'data-engineer', 'template': 'standard'}, 4,
                                  ats={'score': 80, 'ats_readiness': 90}, pdf_checks={'searchable': True, 'pages': 1})
        checks = {c['id']: c for c in report['checks']}
        self.assertTrue(checks['language']['ok'], checks['language'])
        self.assertTrue(checks['wording']['ok'], checks['wording'])
        self.assertTrue(checks['coherence']['ok'], checks['coherence'])


class FinalPass(unittest.TestCase):
    """The last pass of section writing: deterministic repairs, then a model correction that must add nothing."""

    def source(self):
        return {'full_name': 'A', 'email': '', 'phone': '9999999999', 'location': '', 'linkedin': '', 'github': '',
                'summary': '', 'skills': ['Jenkins', 'Python'], 'certifications': [], 'education': [],
                'experience': [{'company': 'Example (fictional)', 'position': 'DevOps Engineer', 'start': 'Jan 2020',
                                'end': 'Dec 2022', 'location': '', 'bullets': [
                                    'Troubleshooted failed builds in Jenkins for the payment services.',
                                    'Write Python scripts that clean up old build artifacts every night.',
                                    'Responsible for the release checklist.']}]}

    def test_repairs_then_a_checked_correction(self):
        source = self.source()
        ai = Scripted({'line': 'Maintained the release checklist.'})
        out, report = polish_language(source, source, ai)
        self.assertEqual(out['experience'][0]['bullets'], [
            'Troubleshot failed builds in Jenkins for the payment services.',
            'Wrote Python scripts that clean up old build artifacts every night.',
            'Maintained the release checklist.'])
        self.assertEqual(report['corrected'], 1)
        self.assertEqual(rewrite_problems(source, out, preserve_project_details=True), [])

    def test_a_correction_that_adds_a_fact_is_refused(self):
        source = self.source()
        ai = Scripted({'line': 'Owned the release checklist for 12 services in Kubernetes.'})
        out, report = polish_language(source, source, ai)
        self.assertEqual(out['experience'][0]['bullets'][2], 'Responsible for the release checklist.')
        self.assertTrue(report['remaining'])


    def test_a_duty_opening_is_no_detail_to_keep(self):
        from resume_bot.ai_sections import unsaid
        self.assertEqual(unsaid('Was responsible for writing unit tests for payments.', ['Wrote unit tests for payments.']), [])
        self.assertTrue(unsaid('Built a responsible lending report.', ['Built a lending report.']), 'a detail elsewhere')

    def test_a_sentence_may_end_in_a_two_word_verb(self):
        """Seen in a benchmark (25 Dec 2026): this complete line was reported as cut after "in"."""
        team = 'Defined the KPI glossary with finance and marketing.'  # a team named last, no second verb
        self.assertEqual(line_problems(team, kind='work'), [])
        self.assertTrue(line_problems('Validated the nightly loads with Python and troubleshooting failed imports.', kind='work'))
        whole = 'Updated the streak counter with a Room query each time a habit is checked in.'
        self.assertEqual([p for p in line_problems(whole) if 'incomplete' in p], [])
        self.assertTrue([p for p in line_problems('Stored the booking history in.') if 'incomplete' in p])
        self.assertTrue([p for p in line_problems('Built the reports the team worked on.') if 'incomplete' in p])


class LevelAwareDrafts(unittest.TestCase):
    def test_levels_and_line_caps(self):
        self.assertEqual([experience_level(y) for y in (0, 1, 3, 6)], ['fresher', 'junior', 'mid', 'senior'])
        self.assertEqual(experience_level(2, 'Senior Data Engineer'), 'senior')
        self.assertEqual(experience_level(8, 'Software Engineer Intern'), 'fresher')
        self.assertEqual(job_level(1, 'System Administrator', 8), 'mid', 'an earlier job is a level lower')
        self.assertEqual(draft_lines(0, 'Software Engineer', 'senior'), 7)
        self.assertEqual(draft_lines(0, 'Software Engineer', 'fresher'), 4)
        self.assertEqual(draft_lines(1, 'Software Engineer', 'junior'), 4)
        self.assertEqual(draft_lines(0, 'Data Engineering Intern', 'mid'), 4)

    def facts(self, position='QA Engineer', skills=('Selenium', 'Java', 'TestNG')):
        return {'full_name': 'Varun Example', 'skills': list(skills), 'education': [], 'projects': [],
                'experience': [{'company': 'Example Labs (fictional)', 'position': position, 'start': 'Aug 2022',
                                'end': 'Present', 'location': '', 'bullets': []}]}

    def test_a_draft_never_brings_a_second_tool_for_the_same_job(self):
        draft = {'roles': [{'index': 0, 'bullets': [
            'Wrote Cypress end-to-end tests for the loan application screens and the approval flow.',
            'Built a Selenium WebDriver framework in Java with page objects for the loan application portal.',
            'Grouped regression and smoke suites in TestNG and ran them in parallel across Chrome and Firefox.']}],
            'skills': []}
        prompts = []
        with patch('resume_bot.generate.generate', lambda ai, prompt, **_: prompts.append(prompt) or draft):
            work, _ = draft_role_content(self.facts(), role('Automation Tester'), 'Automation Tester', 3, [0], False,
                                         object())
        lines = work.get(0, [])
        self.assertFalse(any('Cypress' in line for line in lines), lines)
        self.assertTrue(any('Selenium WebDriver' in line for line in lines), lines)
        self.assertIn('"level": "mid"', prompts[0])
        self.assertIn('UP TO its bullets_wanted', prompts[0])

    def senior(self, *answers):
        facts = {'full_name': 'Karthik Example', 'skills': ['Docker', 'Kubernetes', 'Terraform', 'Jenkins', 'Linux'],
                 'education': [], 'projects': [], 'experience': [
                     {'company': 'Example Platform (fictional)', 'position': 'Senior DevOps Engineer',
                      'start': 'Feb 2021', 'end': 'Present', 'location': '', 'bullets': []}]}
        replies = [{'roles': [{'index': 0, 'bullets': list(lines)}], 'skills': []} for lines in answers]
        with patch('resume_bot.generate.generate', lambda ai, prompt, **_: replies.pop(0) if replies else
                   {'roles': [], 'skills': []}):
            work, _ = draft_role_content(facts, role('DevOps Engineer'), 'DevOps Engineer', 8, [0], False, object())
        return work.get(0, [])

    def test_a_fuller_version_replaces_the_thin_line_it_restates(self):
        # The first after-run (Dec 2026): the retry's fuller line was refused as "a repeated line" and the job kept
        # the eight-word one, or lost it to the cap on thin lines.
        thin = 'Developed Jenkins pipelines for continuous integration and delivery.'
        full = 'Developed Jenkins pipelines that build, test and publish the Docker images of each service.'
        self.assertEqual(self.senior([thin], [full]), [full])
        self.assertEqual(self.senior([full], [thin]), [full], 'a thin version never replaces a full one')

    def test_complete_lines_fill_a_senior_job_to_what_its_level_needs(self):
        # An eight-year engineer was offered three lines although five complete, distinct ones were written.
        lines = ['Wrote Terraform scripts to automate the provisioning of Kubernetes clusters.',
                 'Integrated Prometheus and Grafana for monitoring of the Kubernetes services.',
                 'Developed Jenkins pipelines that build and publish the Docker images.',
                 'Automated Docker container releases with versioned Helm charts.',
                 'Hardened the Linux hosts with Ansible roles for users and firewall rules.']
        self.assertEqual(sorted(self.senior(lines)), sorted(lines))

    def test_leading_is_offered_only_at_a_senior_level(self):
        draft = {'roles': [{'index': 0, 'bullets': [
            'Mentored junior testers on page objects and TestNG groups for the loan application suites.',
            'Built a Selenium WebDriver framework in Java with page objects for the loan application portal.']}],
            'skills': []}
        with patch('resume_bot.generate.generate', lambda ai, prompt, **_: draft):
            junior, _ = draft_role_content(self.facts(), role('Automation Tester'), 'Automation Tester', 2, [0], False,
                                           object())
            senior, _ = draft_role_content(self.facts('Senior QA Engineer'), role('Automation Tester'),
                                           'Automation Tester', 7, [0], False, object())
        self.assertFalse(any('Mentored' in line for line in junior.get(0, [])))
        self.assertTrue(any('Mentored' in line for line in senior.get(0, [])))

    def test_a_draft_with_a_generic_ending_is_offered_without_it(self):
        draft = {'roles': [{'index': 0, 'bullets': [
            'Built a Selenium WebDriver framework in Java with page objects for the loan portal, ensuring code '
            'quality.']}], 'skills': []}
        with patch('resume_bot.generate.generate', lambda ai, prompt, **_: draft):
            work, _ = draft_role_content(self.facts(), role('Automation Tester'), 'Automation Tester', 3, [0], False,
                                         object())
        self.assertEqual(work.get(0), ['Built a Selenium WebDriver framework in Java with page objects for the loan '
                                       'portal.'])


class ProjectSuggestions(unittest.TestCase):
    PROFILE = {'full_name': 'Nila Example', 'skills': ['Kotlin', 'Java', 'Android Studio'], 'experience': [],
               'education': [{'institution': 'Example Institute', 'degree': 'B.Tech'}], 'projects': []}
    PROJECT = 'Habit Tracker App - Tech stack: Kotlin, Jetpack Compose, Room'

    def test_only_checked_details_are_suggested(self):
        answer = {'details': [
            'Stored habits and daily check-ins in a Room database with data access objects and a repository layer.',
            'Built the habit list and check-in screens in Jetpack Compose with state hoisting.',
            'Integrated Firebase Cloud Messaging to send reminder notifications to every user.',
            'Reduced app startup time by 40% by caching the habit list.',
            'Implemented streaks functionality.',
            'Wrote unit tests for the streak calculation logic with Kotlin test assertions.']}
        lines = draft_project_details(self.PROFILE, self.PROJECT, 'Android Developer', 0, Scripted(answer))
        self.assertIn('Stored habits and daily check-ins in a Room database with data access objects and a repository layer.', lines)
        self.assertFalse(any('Firebase' in line for line in lines), 'a tool outside the stack and skills')
        # A product or acronym the facts never state is refused too, however plausible ("DAOs" beside Room).
        self.assertFalse(draft_project_details(self.PROFILE, self.PROJECT, 'Android Developer', 0, Scripted(
            {'details': ['Stored habits in a Room database with DAOs and a repository layer for the check-in screens.']},
            {'details': []})))
        self.assertFalse(any('40' in line or 'Reduced' in line for line in lines), 'a claimed result')
        self.assertFalse(any('functionality' in line for line in lines), 'padding')

    def test_a_detail_that_restates_another_is_not_offered(self):
        answer = {'details': ['Stored habits and daily check-ins in a Room database behind a repository layer.',
                              'Stored habit records in Room for local storage between app launches.',
                              'Built the habit list and check-in screens in Jetpack Compose with state hoisting.']}
        lines = draft_project_details(self.PROFILE, self.PROJECT, 'Android Developer', 0, Scripted(answer))
        self.assertEqual(sum('Room' in line for line in lines), 1, lines)

    def test_the_prompt_asks_for_aspects_not_a_count_to_fill(self):
        ai = Scripted({'details': []}, {'details': []})
        draft_project_details(self.PROFILE, self.PROJECT, 'Android Developer', 0, ai)
        self.assertIn('Write up to 5 bullet points', ai.prompts[0])
        self.assertIn('architecture or structure', ai.prompts[0])
        self.assertIn('ticks only if they did that work', ai.prompts[0])



class ProjectSuggestionReview(unittest.TestCase):
    """A fresher's project given as a name and a tech stack: the review card offers suggested details, unticked, in
    the same confirmation as the skills; a ticked one is the candidate's, an unticked one is never printed."""

    DETAILS = ['Built the habit list and check-in screens in Jetpack Compose with state hoisting and previews.',
               'Stored habits and daily check-ins in a Room database behind a repository layer for the screens.',
               'Wrote unit tests for the streak calculation logic in Kotlin before each release build.']

    def setUp(self):
        import tempfile
        from pathlib import Path
        import sys
        root = Path(__file__).resolve().parents[1]
        sys.path.insert(0, str(root / 'dashboard'))
        from automation_jobs import AutomationJobs
        from resume_dashboard import Workspace
        from resume_bot.automation import CONSENT_VERSION
        from contextlib import closing
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Workspace(Path(self.temp.name), code_root=root)
        self.jobs = AutomationJobs(self.workspace)
        self.jobs.start = lambda: None
        self.owner = 'd' * 64
        candidate = {'full_name': 'Nila Example (fictional)', 'phone': '+91 90000 00010', 'email': '',
                     'skills': 'Kotlin, Java, Android Studio, Jetpack Compose, Room, Git, XML, Gradle, Firebase',
                     'work_experience': [],
                     'education': [{'degree': 'B.Tech', 'university': 'Example Institute of Technology',
                                    'graduation_year': '2026'}],
                     'projects': [{'name': 'Habit Tracker App', 'stack': 'Kotlin, Jetpack Compose, Room',
                                   'description': ''}]}
        self.id = self.jobs.enqueue(self.owner, {'consent': CONSENT_VERSION, 'role': 'Android Developer',
                                                 'candidate': candidate})
        with closing(self.jobs.connection()) as db, db:
            db.execute("UPDATE automation SET source='intake' WHERE owner=? AND id=?", (self.owner, self.id))
        self.closing = closing

    def row(self):
        with self.closing(self.jobs.connection()) as db:
            return db.execute('SELECT * FROM automation WHERE owner=? AND id=?', (self.owner, self.id)).fetchone()

    def prepare(self):
        def model(ai, prompt, **_):
            if prompt.startswith('Suggest details for a project'):
                return {'details': self.DETAILS}
            raise RuntimeError('nothing else is drafted here')
        with patch('resume_bot.generate.generate', model), patch('resume_bot.automation.generate', return_value={}), \
                patch.object(self.workspace, 'enqueue', return_value={'name': f'private-{self.owner}-{"2" * 64}.json'}):
            self.jobs._prepare(self.row())

    @earlier_review
    def test_suggested_details_are_offered_unticked_and_only_a_ticked_one_is_kept(self):
        import json
        self.prepare()
        job = self.jobs.list(self.owner)[0]
        question = next(q for q in job['questions'] if q['field'] == 'project_details')
        self.assertEqual(question['value'], '', 'nothing is pre-filled as the candidate\'s work')
        self.assertEqual(question['suggestions'], self.DETAILS)
        self.assertIn('tick only work actually done', question['suggestions_legend'])
        answers = {q['id']: q['value'] for q in job['questions']}
        answers[question['id']] = self.DETAILS[1]  # what the page sends for one ticked line
        self.jobs.answer(self.owner, self.id, answers)
        facts = json.loads(self.row()['checkpoints'])['facts']
        printed = ' '.join(facts.get('projects') or [])
        self.assertIn(self.DETAILS[1].rstrip('.'), printed)
        self.assertNotIn('streak calculation', printed, 'an unticked suggestion is never printed')
        notice = json.loads(self.row()['notice'] or '[]')
        self.assertIn('Reviewed and confirmed by you (AI draft): Additional details for Habit Tracker App.', notice)


if __name__ == '__main__':
    unittest.main()
