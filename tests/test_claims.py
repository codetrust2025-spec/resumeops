"""No claim reaches a resume unless the candidate stated it or confirmed it by name (resume_bot.claims).

A benchmark of 25 Dec 2026 (39 resumes of fictional candidates) printed nine tools the candidates never used: each was
in an AI-suggested line that was ticked although the review never said the tool was new. NINE holds those lines, with
what each application says about the job. The candidates are fictional; the model is faked."""
import copy
import json
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import MagicMock, patch

import claim_judge
from resume_bot.ai_sections import additions, polish_language, rewrite_problems, write_experience
from resume_bot.automation import CONSENT_VERSION, AnswerError, apply_answers, verified_request
from resume_bot.claims import (LEADERSHIP, added_facts, confirmed_lines, overstates, plain_part, reviewable, vocabulary,
                               with_added_tools, without_tools)
from resume_bot.generate import draft_role_content, tools_outside
from resume_bot.language import line_problems, repair_line
from resume_bot.polish import grounded

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
from automation_jobs import AutomationJobs  # noqa: E402
from resume_dashboard import Workspace  # noqa: E402
from tests.earlier_reviews import earlier_review

OWNER = 'd' * 64
DEVOPS = 'Jenkins, Docker, Kubernetes, Terraform, Git, Microservices'
DATA = 'Spark, PySpark, Python, SQL, Hive'
# (the tool never used, the suggested line, the candidate's stated skills, the line without the tool or '')
NINE = [
    ('AWS Glue', 'Automated testing and deployment of Spark jobs using AWS Glue.', DATA, ''),
    ('AWS Glue', 'Integrated AWS Glue with PySpark jobs to automate metadata extraction and schema validation.', DATA, ''),
    ('Groovy', 'Developed Jenkins pipelines using Groovy to automate testing and deployment of microservices.', DEVOPS,
     'Developed Jenkins pipelines to automate testing and deployment of microservices.'),
    ('DNS', 'Automated load balancing and DNS updates with Terraform.', DEVOPS, ''),
    ('ASP.NET Core Web API', 'Developed REST APIs using ASP.NET Core Web API to expose payment service functionalities.',
     'C#, ASP.NET Core, SQL Server', 'Developed REST APIs to expose payment service functionalities.'),
    ('AWS CodePipeline', 'Automated testing and deployment of PySpark jobs using AWS CodePipeline to ensure reliable '
     'data pipelines.', DATA, 'Automated testing and deployment of PySpark jobs to ensure reliable data pipelines.'),
    ('GitLab CI/CD', 'Integrated Jenkins pipelines with GitLab CI/CD for automated testing and deployment of '
     'microservices.', DEVOPS, 'Integrated Jenkins pipelines for automated testing and deployment of microservices.'),
    ('GitLab', 'Integrated Jenkins pipelines with GitLab for automated testing and deployment of microservices.', DEVOPS,
     'Integrated Jenkins pipelines for automated testing and deployment of microservices.'),
    ('MVC', 'Designed the architecture using MVC pattern for better code organization.', 'Node.js, MongoDB', ''),
]


def facts(skills, bullets=(), projects=()):
    return {'full_name': 'Asha Example (fictional)', 'email': '', 'phone': '+91 90000 00009', 'location': '',
            'skills': [s.strip() for s in skills.split(',')], 'certifications': [], 'achievements': [],
            'projects': list(projects),
            'experience': [{'company': 'Example Systems (fictional)', 'position': 'Software Engineer', 'start': 'Jan 2021',
                            'end': 'Present', 'location': '', 'bullets': list(bullets)}],
            'education': [{'institution': 'Example Institute of Technology', 'degree': 'B.Tech', 'start': '',
                           'end': '2020', 'details': ''}]}


def role(title):
    from resume_bot.ai_review import role_intelligence
    intelligence = role_intelligence(title)
    return {'role': intelligence['role'], 'keywords': intelligence['terms']}


def question(lines, value='', **extra):
    return {'id': 'experience.0.bullets', 'section': 'experience', 'entry': 0, 'field': 'bullets', 'drafted': True,
            'label': 'Work', 'value': value, 'suggestions': list(lines), **extra}


class TheNineTools(unittest.TestCase):
    def test_each_is_named_beside_its_line_and_must_be_confirmed(self):
        for tool, line, skills, _ in NINE:
            with self.subTest(tool=tool, line=line):
                card = reviewable(question([line]), facts(skills))
                self.assertIn(tool, card['suggestion_facts'][0], 'the card says what the line adds')
                self.assertIn(tool, card['confirm_facts'], 'and asks for it by name')

    def test_an_unconfirmed_one_is_never_printed(self):
        for tool, line, skills, shorter in NINE:
            with self.subTest(tool=tool, line=line):
                given = facts(skills)
                card = reviewable(question([line]), given)
                if shorter:
                    done = apply_answers(copy.deepcopy(given), [card], {card['id']: line})
                    self.assertEqual(done['experience'][0]['bullets'], [shorter], 'the work is kept, without the tool')
                    self.assertEqual(claim_judge.unsupported_names(shorter, given['skills']), [])
                else:
                    with self.assertRaises(AnswerError) as caught:
                        apply_answers(copy.deepcopy(given), [card], {card['id']: line})
                    self.assertIn(tool, str(caught.exception))
                    self.assertEqual(caught.exception.field, card['id'])

    def test_a_confirmed_one_is_printed_as_suggested(self):
        for tool, line, skills, _ in NINE:
            with self.subTest(tool=tool, line=line):
                given = facts(skills)
                card, ticked = reviewable(question([line]), given), {}
                done = apply_answers(copy.deepcopy(given), [card], {card['id']: line}, ticked=ticked,
                                     facts_confirmed={card['id']: card['confirm_facts']})
                self.assertEqual(done['experience'][0]['bullets'], [line], 'no realistic detail is lost')
                self.assertEqual(ticked, {card['id']: [line]})


class AddedFacts(unittest.TestCase):
    def test_a_name_is_stated_only_as_a_whole_and_in_any_known_spelling(self):
        self.assertEqual(added_facts('Wrote Docker Compose files for local databases.', 'Docker'), ['Docker Compose'])
        self.assertEqual(added_facts('Wrote Docker Compose files for local databases.', 'Docker Compose'), [])
        self.assertEqual(added_facts('Tuned PostgreSQL queries behind the reports.', 'Postgres'), [])
        self.assertEqual(added_facts('Built React.js pages for the booking flow.', 'React'), [])
        self.assertEqual(added_facts('Built ETL jobs in AWS Glue for the finance team.', 'AWS'), ['AWS Glue'])

    def test_a_product_the_catalog_does_not_know_is_still_named(self):
        self.assertNotIn('Nodemailer', vocabulary())
        self.assertEqual(added_facts('Integrated Nodemailer for booking reminders.', 'Node.js'), ['Nodemailer'])

    def test_everyday_words_and_the_verb_are_not_facts(self):
        for line in ('Render booking pages from JSON returned by the REST API.', 'Built an express checkout for the shop.',
                     'Reviewed CSV exports with the finance team every Monday in January.'):
            self.assertEqual(added_facts(line, ''), [], line)

    def test_a_way_of_working_is_a_claim_too(self):
        line = 'Built Jenkins pipelines for automated testing and deployment of microservices.'
        self.assertEqual(added_facts(line, 'Jenkins'), ['Microservices'])
        self.assertEqual(without_tools(line, ['Microservices']),
                         'Built Jenkins pipelines for automated testing and deployment of services.')
        self.assertEqual(added_facts('Wrote unit tests for the MVC controllers.', 'Model-View-Controller'), [])

    def test_numbers_and_leading_others_are_facts(self):
        self.assertEqual(added_facts('Reduced report time by 40% for 12 teams.', ''), ['40%', '12'])
        self.assertEqual(added_facts('Stored exports in S3 behind Route 53 records.', 'S3, Route 53'), [])
        self.assertEqual(added_facts('Mentored junior engineers on Docker builds.', 'Docker'), [LEADERSHIP])
        self.assertEqual(added_facts('Mentored junior engineers on Docker builds.', 'Docker\nMentored two interns.'), [])

    def test_a_line_is_shortened_only_to_a_complete_line_without_the_tool(self):
        self.assertEqual(without_tools('Built nightly pipelines using Airflow, Groovy and Python to refresh sales tables.',
                                       ['Groovy']),
                         'Built nightly pipelines using Airflow and Python to refresh sales tables.')
        self.assertEqual(without_tools('Migrated Groovy scripts using Groovy to shared Jenkins libraries for builds.',
                                       ['Groovy']), '', 'the sentence is about it')
        for tool, line, _, shorter in NINE:
            if shorter:
                self.assertEqual(line_problems(shorter), line_problems(line), shorter)


class ReviewQuestions(unittest.TestCase):
    LINE = 'Configured Prometheus alerts for the order service and routed them to the support channel.'

    def test_nothing_is_prefilled_for_any_source(self):
        for grounded_ in (True, False):
            card = AutomationJobs._draft_question(facts(DEVOPS, ['Built Docker images for the order service.']), 0,
                                                  ['Wrote Terraform modules for the staging network.', self.LINE],
                                                  'DevOps Engineer', grounded=grounded_)
            self.assertEqual(card['value'], 'Built Docker images for the order service.')
            self.assertEqual(card['suggestions'], ['Wrote Terraform modules for the staging network.', self.LINE])
            # Terraform is new to this job but in the candidate's skills; Prometheus is nowhere in their details.
            self.assertEqual(card['suggestion_facts'], [['Terraform'], ['Prometheus']])
            self.assertEqual(card['confirm_facts'], ['Prometheus'])

    def test_a_question_stored_with_prefilled_drafts_gets_them_unticked(self):
        own = 'Built Docker images for the order service.'
        old = question([], value=own + '\n' + self.LINE)
        old.pop('suggestions')
        card = reviewable(old, facts(DEVOPS, [own]))
        self.assertEqual((card['value'], card['suggestions']), (own, [self.LINE]))
        self.assertEqual(reviewable(card, facts(DEVOPS, [own])), card, 'done once')

    def test_a_project_with_a_stated_stack_asks_about_any_other_tool(self):
        given = facts('React.js, Firebase', projects=['Recipe Box - Tech stack: React.js, Express.js | Built recipe search.'])
        line = 'Stored favourite recipes in Firebase so signed-in users see them on every device.'
        card = reviewable({'id': 'projects.0.details', 'section': 'projects', 'entry': 0, 'field': 'project_details',
                           'value': '', 'suggestions': [line]}, given)
        self.assertEqual(card['confirm_facts'], ['Firebase'], 'Firebase is a skill, but not of this project')
        with self.assertRaises(AnswerError):
            apply_answers(copy.deepcopy(given), [card], {card['id']: line})
        done = apply_answers(copy.deepcopy(given), [card], {card['id']: line}, facts_confirmed={card['id']: ['Firebase']})
        self.assertIn(line, done['projects'][0])

    def test_an_edited_suggestion_is_still_asked_about_and_own_words_are_not(self):
        card = reviewable(question([self.LINE]), facts(DEVOPS))
        edited = self.LINE.replace('support channel', 'on-call channel')
        _, from_ai, refused = confirmed_lines(card, [edited], [])
        self.assertEqual((from_ai, refused), ([], ['Prometheus']))
        typed = 'Moved the build servers to Hetzner and wrote the rollback steps.'
        self.assertEqual(confirmed_lines(card, [typed], []), ([typed], [], []), 'typed work is the candidate\'s statement')

    def test_leading_others_is_confirmed_or_left_out(self):
        line = 'Mentored junior engineers on Terraform reviews before each release.'
        card = reviewable(question([line]), facts(DEVOPS))
        self.assertEqual(card['confirm_facts'], [LEADERSHIP])
        self.assertEqual(confirmed_lines(card, [line], [])[2], [LEADERSHIP])
        self.assertEqual(confirmed_lines(card, [line], [LEADERSHIP])[0], [line])

    def test_suggested_projects_say_which_tools_are_new(self):
        shown = with_added_tools([{'name': 'Shop API', 'stack': ['Docker', 'Redis'],
                                   'bullets': ['Cached product pages in Redis behind Nginx.']}], facts(DEVOPS))
        self.assertEqual(shown[0]['added'], ['Redis', 'Nginx'])


class WhatTheDetailsState(unittest.TestCase):
    """What counts as stated: a whole name and a whole number, in one statement."""

    def test_two_skills_never_make_a_third(self):
        line = 'Configured GitLab CI/CD for releases of the booking app.'
        self.assertEqual(added_facts(line, 'GitLab\nCI/CD'), ['GitLab CI/CD'])
        self.assertEqual(added_facts(line, 'GitLab CI/CD'), [])
        boards = 'Set up Azure DevOps pipelines for the booking app.'
        self.assertEqual(tools_outside(boards, ['Azure', 'DevOps']), ['Azure DevOps'])
        self.assertEqual(tools_outside(boards, ['Azure DevOps']), [])

    def test_a_tool_is_named_in_any_case_but_an_everyday_word_is_not(self):
        self.assertEqual(added_facts('Automated the release with groovy scripts in Jenkins.', 'Jenkins'), ['Groovy'])
        self.assertEqual(added_facts('Used glue code to render the page and combine the fields.', ''), [])

    def test_a_number_is_stated_whole_and_with_its_unit(self):
        for other in ('15 files', '5% of files', '5.1 files', '5,000 files'):
            self.assertIn('5', added_facts('Processed 5 files each night with the loader.', other), other)
        self.assertEqual(added_facts('Processed 5 files each night with the loader.', 'Processed 5 files'), [])
        self.assertEqual(added_facts('Managed DNS records in Route 53 for the shop.', 'Route 53, DNS'), [])

    def test_another_spelling_of_a_stated_tool_is_not_asked_again(self):
        for line, stated in (('Configured AWS CloudWatch alarms for the service.', 'CloudWatch'),
                             ('Configured CloudWatch alarms for the service.', 'AWS CloudWatch'),
                             ('Explored the sales data in Jupyter Notebooks.', 'Jupyter Notebook'),
                             ('Built Apache Spark jobs for the order feed.', 'Spark'),
                             ('Built ASP.NET Core Web API endpoints for orders.', 'ASP.NET Core\nWeb API')):
            self.assertEqual(added_facts(line, stated), [], line)
        self.assertEqual(added_facts('Set up Azure DevOps boards for the team.', 'DevOps Engineer'), ['Azure DevOps'])


class ShownByTheFirstUnseenPeople(unittest.TestCase):
    """What the first 13 of 52 unseen candidates showed on 25 Dec 2026."""
    HELPED = 'Helped set up EC2 instances and S3 buckets for a training environment.'
    WHOLE_LINE = ('Configured EC2 instances for a training environment, setting up security groups and IAM roles for access '
                  'control.')

    def card(self, line, own, title='Cloud Intern'):
        facts = {'skills': ['AWS', 'Linux'], 'projects': [], 'certifications': [], 'achievements': [],
                 'experience': [{'position': title, 'bullets': own}]}
        return reviewable({'id': 'experience.0.bullets', 'field': 'bullets', 'entry': 0, 'value': '\n'.join(own),
                           'suggestions': [line]}, facts)

    def test_the_whole_of_a_task_they_helped_with_is_not_offered_or_is_confirmed_by_name(self):
        from resume_bot.claims import WHOLE
        self.assertNotIn(self.WHOLE_LINE, self.card(self.WHOLE_LINE, [self.HELPED])['suggestions'])
        # Words this task shares with other work they did themselves: the card asks.
        line = 'Optimized PostgreSQL queries for the bookings table by reading their query plans.'
        card = self.card(line, ['Helped tune slow PostgreSQL queries.', 'Wrote PostgreSQL queries for the reports page.'])
        self.assertEqual(card['suggestion_facts'], [[WHOLE]])
        self.assertEqual(card['confirm_facts'], [WHOLE])
        self.assertEqual(confirmed_lines(card, [line], []), ([], [], [WHOLE]))
        self.assertEqual(confirmed_lines(card, [line], [WHOLE])[0], [line])

    def test_the_candidate_can_correct_their_own_line_on_the_card(self):
        card = {'value': self.HELPED, 'suggestions': [], 'suggestion_facts': [], 'confirm_facts': []}
        corrected = 'Set up EC2 instances and S3 buckets for a training environment.'
        self.assertEqual(confirmed_lines(card, [corrected], []), ([corrected], [], []))
        # Beside their own line, or saying more than it did, it is not a correction.
        self.assertTrue(confirmed_lines(card, [self.HELPED, corrected], [])[2])
        self.assertTrue(confirmed_lines(card, [self.WHOLE_LINE], [])[2])

    def test_a_task_they_helped_with_is_found_in_other_words(self):
        for own, line in ((self.HELPED, 'Created CloudFormation templates to automate the setup of EC2 instances and S3 buckets.'),
                          ('Helped tune slow PostgreSQL queries.', 'Optimized PostgreSQL queries for the bookings table.')):
            self.assertTrue(overstates([own, 'Wrote PostgreSQL queries for the reports page.'], line, strict=True), line)
        self.assertFalse(overstates([self.HELPED], 'Wrote Bash scripts that archive old server logs every week.', strict=True))

    def test_the_whole_product_and_its_version_are_named(self):
        for line, stated, fact in (
                ('Configured Entity Framework Core for the claims database.', 'Entity Framework', 'Entity Framework Core'),
                ('Migrated the invoice service to .NET 8 with Docker.', '.NET, Docker', '.NET 8'),
                ('Integrated Kafka streams with the orders service.', 'Kafka', 'Kafka Streams')):
            self.assertEqual(added_facts(line, stated), [fact])
            self.assertEqual(added_facts(line, stated + ', ' + fact), [])

    def test_a_lead_title_does_not_say_they_mentored_anyone(self):
        line = 'Mentored junior engineers on best practices in test automation for the claims portal.'
        card = self.card(line, ['Wrote Selenium tests for the claims portal.'], 'Lead Automation Engineer')
        self.assertIn('leading or mentoring others', card['confirm_facts'])
        self.assertEqual(self.card(line, ['Mentored two junior testers on Selenium.'], 'Test Engineer')['confirm_facts'], [])

    def test_a_draft_never_tells_the_helped_task_as_done_nor_repeats_an_own_line(self):
        drafts = LinesACandidateCanConfirm()
        own = 'Assisted with moving the staging network into Terraform modules.'
        whole = 'Moved the staging network, its subnets and its firewall rules into Terraform modules.'
        told_again = 'Supported the triaging of nightly failures by running the Jenkins jobs again and reading their logs.'
        lines, _ = drafts.draft([whole, told_again, *drafts.OWN], own=[own, 'Helped the team triage nightly failures.'])
        self.assertFalse({whole, told_again} & set(lines))
        self.assertTrue(lines)

    def test_a_helping_line_is_printed_once_in_one_wording(self):
        from resume_bot.ai_sections import keep_as_written, unsaid
        printed = 'Contributed to setting up EC2 instances and S3 buckets for a training environment.'
        self.assertEqual(plain_part(self.HELPED), printed)
        self.assertEqual(unsaid(self.HELPED, [printed]), [])
        self.assertEqual(keep_as_written([self.HELPED], [printed]), [printed])

    def test_a_rewrite_that_changes_one_word_does_not_print_beside_its_source(self):
        # Fifth unseen set: "Analyzed sign-up drop-off ..." beside "Studied sign-up drop-off ...", and no resume was built.
        from resume_bot.ai_sections import keep_as_written
        from resume_bot.generate import _near_duplicate
        source = ['Studied sign-up drop-off for a language course app.', 'Created Looker dashboards for course managers.']
        lines = keep_as_written(source, ['Analyzed sign-up drop-off for a language course app.', 'Developed Looker dashboards for course managers.'])
        self.assertEqual(sorted(lines), ['Developed Looker dashboards for course managers.', source[0]])
        self.assertFalse(any(_near_duplicate(line, lines[:index]) for index, line in enumerate(lines)))
        # What else the dropped line told is kept.
        joined = 'Analyzed sign-up drop-off for a language course app and course dashboards.'
        kept = keep_as_written([source[0], 'Reviewed course dashboards.'], [joined])
        self.assertIn(source[0], kept)
        self.assertTrue(any('dashboards' in line for line in kept))
        self.assertTrue(overstates([self.HELPED], 'Set up EC2 instances and S3 buckets for a training environment.'))

    def test_helping_a_team_is_worded_as_working_with_it(self):
        line = plain_part('Helped the team triage nightly failures.')
        self.assertEqual(line, 'Collaborated with the team to triage nightly failures.')
        self.assertEqual(line_problems(line, kind='work'), [])
        self.assertTrue(overstates(['Helped the team triage nightly failures.'], 'Triaged nightly failures.'))

    def test_two_true_lines_joined_into_a_claim_about_leading_are_found(self):
        confirmed = ['Designed the test framework for the pension portal, with Selenium.', 'Led three testers.']
        self.assertEqual(claim_judge.joined_lead('Led a team of three testers.', confirmed), [])
        self.assertEqual(claim_judge.joined_lead(confirmed[1], confirmed), [])
        self.assertIn('framework', claim_judge.joined_lead(
            'Led three testers in developing the test framework for the pension portal using Selenium.', confirmed))

    def test_a_short_task_the_candidate_only_helped_with_is_not_offered_again(self):
        from resume_bot.generate import _own_task
        self.assertTrue(_own_task('Supported IAM access reviews with monthly user lists.', ['Helped with IAM access reviews.']))
        self.assertFalse(_own_task('Set up CloudWatch alarms for the ticketing servers.', ['Helped with IAM access reviews.']))

    def test_guiding_others_is_named_in_any_wording(self):
        from resume_bot.claims import LEADERSHIP, added_facts
        own = 'Built the vendor module with TypeScript and React.js.'
        for line in ("Reviewed and provided feedback on junior developers' TypeScript and React.js code.",
                     'Trained new analysts on the reporting tools.', 'Guided the team on branching in Git.',
                     'Onboarded new engineers to the React.js codebase.', 'Mentored a junior engineer on React.js.'):
            self.assertIn(LEADERSHIP, added_facts(line, own), line)
            self.assertIn('leading others', claim_judge.claims(line, ['TypeScript', 'React.js', 'Git'], own, False), line)
        for line in ('Built a Spring Boot service for merchant onboarding.', 'Trained models on customer feedback data.',
                     'Reviewed Terraform configurations for the team.', 'Built training pages for the staff portal in React.js.'):
            self.assertNotIn(LEADERSHIP, added_facts(line, own), line)
            self.assertNotIn('leading others', claim_judge.claims(line, ['TypeScript', 'React.js', 'Git'], own, False), line)

    def test_leading_others_in_the_present_tense_is_asked_about_too(self):
        """A current job is drafted in the present. "Monitors system performance and leads incident follow-up" was offered
        without a question, then printed as "led incident follow-up" for a person who never led anything."""
        from resume_bot.claims import LEADERSHIP, added_facts
        own = 'Built the vendor module with TypeScript and React.js.'
        for line in ('Monitors system performance and leads incident follow-up for production services.',
                     'Leads sprint planning for the vendor module.', 'Currently leads a team of testers.',
                     'Guides the team on branching in Git.', 'Trains new analysts on the reporting tools.',
                     'Onboards new engineers to the React.js codebase.', 'Manages the team that runs the release calendar.'):
            self.assertIn(LEADERSHIP, added_facts(line, own), line)
        for line in ('Monitors system performance and leads incident follow-up for production services.',
                     'Leads sprint planning for the vendor module.', 'Guides the team on branching in Git.'):
            self.assertIn('leading others', claim_judge.claims(line, ['TypeScript', 'React.js', 'Git'], own, False), line)
        for line in ('Imported contacts and leads into the Salesforce database.', 'Built a dashboard of sales leads by region.',
                     'Fixed a race condition that leads to duplicate orders.', 'Validates leads captured from web forms.',
                     'Exports accounts, leads and orders to CSV files every night.', 'Trains models on customer feedback data.'):
            self.assertNotIn(LEADERSHIP, added_facts(line, own), line)
            self.assertNotIn('leading others', claim_judge.claims(line, ['TypeScript', 'React.js', 'Git'], own, False), line)

    def test_a_present_tense_lead_is_stated_only_by_the_verb(self):
        from resume_bot.claims import LEADERSHIP, added_facts
        line = 'Led incident follow-up for the billing service.'
        self.assertNotIn(LEADERSHIP, added_facts(line, 'Runs the billing service.\nLeads incident follow-up every week.'))
        self.assertIn(LEADERSHIP, added_facts(line, 'Imported contacts and leads into Salesforce.'))

    def test_the_card_names_leading_before_a_present_tense_line_can_be_printed(self):
        from resume_bot.claims import LEADERSHIP, confirmed_lines
        line = 'Monitors system performance and leads incident follow-up for production services.'
        card = self.card(line, ['Built the billing service.'], 'Solution Architect')
        self.assertIn(LEADERSHIP, card['confirm_facts'])
        lines, _, refused = confirmed_lines(card, [line], [])
        self.assertEqual((lines, refused), ([], [LEADERSHIP]))

    def test_the_candidates_own_leading_line_prints_as_typed_and_asks_nothing(self):
        from resume_bot.claims import LEADERSHIP, confirmed_lines
        from resume_bot.language import repair_lines
        suggestion = 'Configured nightly backups for the billing service.'
        for own, ended in (('Leads a team of 4 on the billing service.', False), ('Leads a team of 4', False),
                           ('Led the migration of the billing service to Azure.', True)):
            card = self.card(suggestion, [own], 'Solution Architect')  # typed in the application
            self.assertNotIn(LEADERSHIP, card['confirm_facts'], own)
            self.assertEqual(confirmed_lines(card, [own], []), ([own], [], []))
            card = self.card(suggestion, ['Built the billing service.'], 'Solution Architect')  # typed on the card
            self.assertEqual(confirmed_lines(card, [own], []), ([own], [], []))
            repaired = repair_lines([own], ended=ended)
            self.assertEqual([str(line).rstrip('.') for line in repaired], [own.rstrip('.')])

    def test_what_the_app_does_is_not_reworded_as_helping(self):
        from resume_bot.ai_sections import additions
        own = 'Sellers upload book photos to Cloudinary.'
        self.assertIn('only helped', additions(own, 'Supported sellers in uploading book photos to Cloudinary.', own))
        self.assertEqual(additions(own, 'Enabled sellers to upload book photos to Cloudinary.', own), '')
        for helped, line in (('Assisted with IIS server patching.', 'Supported IIS server patching.'),
                             ('Worked on WCF services.', 'Contributed to WCF services.')):
            self.assertEqual(additions(helped, line, helped), '')

    def test_a_rewrite_adds_no_second_action(self):
        from resume_bot.ai_sections import additions
        own = "Designed the Airflow DAG structure and naming standards for the team's pipelines."
        for added in ('Designed and implemented Airflow DAG structure', 'Designed, built and tested the Airflow DAG structure'):
            line = own.replace('Designed the Airflow DAG structure', added)
            self.assertIn('adds an action', additions(own, line, own), line)
        for source, line in (
                (own, own.replace('Designed the', 'Developed the')),
                ('Designed and built the order screens in Angular.', 'Designed and built order screens in Angular.'),
                ('Worked on stock and price reports in SQL.', 'Developed stock and price reports in SQL.')):
            self.assertEqual(additions(source, line, source), '', line)

    def test_the_same_work_in_other_words_is_not_suggested(self):
        from resume_bot.generate import told_again
        for own, again in (
                ('Queued invoice emails with Celery and RabbitMQ.',
                 'Configured Celery tasks to queue invoice notifications with RabbitMQ.'),
                ('Designed asynchronous FastAPI services for the claims workflow.',
                 'Built asynchronous FastAPI services for real-time claim processing.')):
            self.assertEqual(told_again(again, ['Wrote unit tests with Pytest for the tax rules.', own]), own)
        for one, other in (
                ('Built Django REST endpoints for courier bookings.', 'Built Django REST endpoints for driver payouts.'),
                ('Queued invoice emails with Celery and RabbitMQ.', 'Monitored Celery workers with Flower for failed tasks.')):
            self.assertEqual(told_again(one, [other]), '')
        drafts = LinesACandidateCanConfirm()
        own = 'Deployed the tracking service to Kubernetes with Helm charts.'
        again = 'Configured Helm charts that deploy the tracking service to a Kubernetes cluster for the team.'
        unreal = "Wrote checks with Terraform's built-in testing framework to verify the network modules before review."
        self.assertFalse({again, unreal} & set(drafts.draft([again, unreal, *drafts.OWN], own=[own])[0]))

    def test_an_empty_user_experience_is_cut(self):
        from resume_bot.generate import plain_words, without_generic_tail
        self.assertEqual(without_generic_tail(plain_words('Created booking screens with Jetpack Compose for a seamless user experience.')),
                         'Created booking screens with Jetpack Compose.')


class SuggestedSkills(unittest.TestCase):
    def test_a_suggested_skill_names_no_version(self):
        """Seen on 25 Dec 2026: ".NET 6/8" was ticked for a developer who had only said .NET."""
        from resume_bot.generate import catalog_skill_suggestions
        for title, plain_name, versioned in (('.NET Developer', '.NET', '.NET 6/8'), ('Java Backend Developer', 'Java', 'Java 8/11/17')):
            offered = catalog_skill_suggestions(role(title), ['Git'])
            self.assertIn(plain_name, offered)
            self.assertNotIn(versioned, offered)
            self.assertNotIn(plain_name, catalog_skill_suggestions(role(title), [plain_name]), 'their own skill is not asked')
        self.assertIn('Route 53', catalog_skill_suggestions(role('AWS Cloud Engineer'), ['Git']), 'a number in the name stays')


class LinesACandidateCanConfirm(unittest.TestCase):
    """Drafts built on the candidate's own tools come first, and are asked for until the job has its level's minimum:
    lines naming tools they never listed took those places in a benchmark (25 Dec 2026)."""
    BORROWED = ['Configured Prometheus alert rules for the order service and routed them to the support channel.',
                'Wrote Ansible playbooks that patch the build servers before each monthly maintenance window.',
                'Stored container images in Artifactory with retention rules for old release candidates.',
                'Set up Grafana dashboards that show queue length and response time for the order service.',
                'Automated certificate renewal with HashiCorp Vault for the internal service endpoints.']
    OWN = ['Built multi-stage Docker images for the order service so each release ships only what it runs.',
           'Wrote Terraform modules that create the staging network, its subnets and its firewall rules.',
           'Added Jenkins pipeline stages that run unit tests and image scans before every merge.',
           'Deployed the order service to Kubernetes with rolling updates and readiness checks for each pod.']

    def draft(self, *answers, own=()):
        prompts, answers = [], list(answers)

        def model(ai, prompt, **_):
            prompts.append(prompt)
            return {'roles': [{'index': 0, 'bullets': answers.pop(0) if answers else []}], 'skills': []}
        with patch('resume_bot.generate.generate', model):
            profile = facts('Jenkins, Docker, Kubernetes, Terraform, Git')
            profile['experience'][0]['bullets'] = list(own)
            work, _ = draft_role_content(profile, role('DevOps Engineer'), 'DevOps Engineer', 4, [0], False, object())
        return work[0], prompts

    def test_own_tool_lines_are_asked_for_and_offered_first(self):
        lines, prompts = self.draft(self.BORROWED + self.OWN[:1], self.OWN)
        self.assertIn('work done only with these: Docker, Jenkins', prompts[1].replace('Jenkins, Docker', 'Docker, Jenkins'))
        self.assertEqual(lines[:4], self.OWN, 'what a truthful candidate can tick comes first')
        self.assertTrue(set(lines[4:]) <= set(self.BORROWED) and lines[4:], 'lines with other tools are still offered')

    def test_an_apps_robustness_is_a_generic_ending(self):
        """Seen on 25 Dec 2026 in a suggested project detail."""
        line = "Created unit tests for the habit reminders to ensure the app's reliability and robustness."
        self.assertTrue([p for p in line_problems(line, kind='work') if 'generic ending' in p])
        self.assertEqual(line_problems('Created unit tests for the habit reminders and the streak counter.', kind='work'), [])

    def test_a_culture_claim_at_the_end_is_not_offered(self):
        """Seen on 25 Dec 2026: "Mentored junior engineers..., fostering a knowledge-sharing culture." """
        from resume_bot.generate import without_generic_tail
        self.assertEqual(without_generic_tail('Mentored junior engineers on Kubernetes deployments, fostering a '
                                              'knowledge-sharing culture.'),
                         'Mentored junior engineers on Kubernetes deployments.')

    def test_the_request_for_own_tools_is_not_told_as_work(self):
        leaked = 'Monitored API endpoints with Docker health checks each night, but focused on Jenkins and Terraform.'
        lines, _ = self.draft([leaked, *self.OWN])
        self.assertEqual(lines, self.OWN)

    def test_enough_own_tool_lines_need_no_second_request(self):
        lines, prompts = self.draft(self.OWN + self.BORROWED[:4])
        self.assertEqual((lines[:4], len(prompts)), (self.OWN, 1))


class AHelpingPartStaysAPart(unittest.TestCase):
    JOB = {'company': 'Example Systems (fictional)', 'position': 'Developer', 'start': 'Jan 2020', 'end': 'Dec 2022',
           'location': '', 'bullets': ['Assisted with API documentation in Swagger for the billing service.',
                                       'Built the invoice export in Python for the finance team.']}

    def profile(self, bullets=None):
        return {**facts('Swagger, Python'), 'summary': '', 'linkedin': '', 'github': '',
                'experience': [{**self.JOB, 'bullets': list(bullets or self.JOB['bullets'])}]}

    def test_resume_wording_never_makes_it_bigger(self):
        for before, after in (
                ('Assisted with the Oracle version upgrade.', 'Supported the Oracle version upgrade.'),
                ('Helped move shared components into a library.', 'Contributed to moving shared components into a library.'),
                ('Helped set up EC2 instances for testing.', 'Contributed to setting up EC2 instances for testing.'),
                ('Worked on WCF services for the dealer portal.', 'Contributed to WCF services for the dealer portal.'),
                ('Participated in sprint testing for the claims app.', 'Contributed to sprint testing for the claims app.'),
                ('Helped the team triage nightly failures.', 'Collaborated with the team to triage nightly failures.'),
                ('Helped customers with billing questions.', 'Helped customers with billing questions.'),
                ('Worked on fixing login bugs in Angular.', 'Worked on fixing login bugs in Angular.')):
            self.assertEqual(plain_part(before), after)
            self.assertEqual(repair_line(before), after)

    def test_a_rewrite_that_takes_the_credit_is_found(self):
        sources = self.JOB['bullets']
        self.assertTrue(overstates(sources, 'Wrote API documentation in Swagger for the billing service.'))
        self.assertFalse(overstates(sources, 'Supported API documentation in Swagger for the billing service.'))
        self.assertFalse(overstates(sources, 'Built the invoice export in Python for the finance team.'))
        self.assertFalse(overstates(['Worked on fixing login bugs in Angular.'], 'Fixed login bugs in Angular.'))
        self.assertIn('only helped', grounded(sources[0], 'Wrote API documentation in Swagger for the billing service.',
                                              sources[0]))

    def test_the_watcher_refuses_it(self):
        source, taken = self.profile(), self.profile()
        taken['experience'][0]['bullets'][0] = 'Wrote API documentation in Swagger for the billing service.'
        self.assertEqual(additions(self.JOB['bullets'][0], taken['experience'][0]['bullets'][0], ''), '',
                         'word by word it adds nothing: only this rule sees it')
        self.assertTrue(any('only helped' in p for p in rewrite_problems(source, taken)))
        project = 'Billing Portal - Tech stack: Swagger | Assisted with API documentation in Swagger for the billing service.'
        inflated = project.replace('Assisted with', 'Wrote')
        self.assertTrue(rewrite_problems({**source, 'projects': [project]}, {**source, 'projects': [inflated]},
                                         preserve_project_details=True))

    def test_no_writer_prints_it(self):
        taken = {'lines': [{'text': 'Wrote API documentation in Swagger for the billing service.', 'from': [0]},
                           {'text': 'Built the invoice export in Python for the finance team.', 'from': [1]}]}
        with patch('resume_bot.generate.generate', return_value=taken):
            lines, _ = write_experience(self.JOB, [], 'Developer', object())
        self.assertNotIn('Wrote API documentation in Swagger for the billing service.', lines or [])
        for own, printed, claimed, reported in (
                ('Helped the team triage nightly failures in Jenkins.',
                 'Collaborated with the team to triage nightly failures in Jenkins.', 'Triaged nightly failures in Jenkins.', 0),
                ('Helped customers reset passwords in Keycloak.', 'Helped customers reset passwords in Keycloak.',
                 'Reset passwords in Keycloak.', 1)):
            source = self.profile([own])
            with patch('resume_bot.generate.generate', return_value={'line': claimed}):
                out, report = polish_language(source, source, object())
            self.assertEqual(out['experience'][0]['bullets'], [printed])
            self.assertEqual(len(report['remaining']), reported, 'a weak opening is reported, never turned into a claim')


class Provenance(unittest.TestCase):
    OWN = 'Built Docker images for the order service.'
    AI = 'Wrote Terraform modules that create the staging network and its firewall rules.'

    def test_a_confirmed_ai_line_is_never_recorded_as_verified_from_the_source(self):
        profile = {**facts(DEVOPS, [self.OWN, self.AI]), 'headline': 'DevOps Engineer', 'summary': 'I am a DevOps Engineer.'}
        intelligence = {'role': 'devops-engineer', 'terms': ['Docker', 'Terraform']}
        by_line = lambda own: {c['text']: c['provenance'] for c in verified_request(  # noqa: E731
            copy.deepcopy(profile), 'DevOps Engineer', 3, intelligence, own_lines=own)[1] if c['section'] == 'Responsibility'}
        self.assertEqual(by_line([[self.OWN]]), {self.OWN: 'verified_from_source', self.AI: 'candidate_confirmed'})
        self.assertEqual(set(by_line(None).values()), {'verified_from_source'}, 'no AI line was ticked')


class OneReview(unittest.TestCase):
    """The whole path of an operator's upload: the review, the refusal, the confirmation and the record."""
    LINES = ['Developed Jenkins pipelines using Groovy to automate testing and deployment of microservices.',
             'Built Docker images for each service and pushed them to the internal registry after every merge.',
             'Automated load balancing and DNS updates with Terraform for the staging environment.']

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.temp.cleanup)
        self.workspace = Workspace(Path(self.temp.name), code_root=ROOT)
        self.jobs = AutomationJobs(self.workspace)
        self.jobs.start = lambda: None
        candidate = {'full_name': 'Asha Example (fictional)', 'phone': '+91 9000000009', 'skills': DEVOPS + ', Linux, Python',
                     'work_experience': [{'company': 'Example Systems (fictional)', 'position': 'DevOps Engineer',
                                          'start': 'Jan 2022', 'end': 'Present'}],
                     'education': [{'degree': 'B.Tech', 'university': 'Example Institute (fictional)', 'graduation_year': '2021'}]}
        self.id = self.jobs.enqueue(OWNER, {'consent': CONSENT_VERSION, 'role': 'DevOps Engineer', 'candidate': candidate})

    def prepare(self):
        with closing(self.jobs.connection()) as db:
            row = db.execute('SELECT * FROM automation WHERE id=?', (self.id,)).fetchone()
        with patch('resume_bot.generate.draft_role_content', return_value=({0: self.LINES}, [])), \
                patch('resume_bot.generate.propose_projects', return_value=[]), \
                patch('resume_bot.generate.generate', side_effect=RuntimeError('no model')), \
                patch('resume_bot.automation.generate', return_value={}), \
                patch.object(self.workspace, 'enqueue', return_value={'name': f'private-{OWNER}-{"5" * 64}.json'}) as sent:
            self.jobs._prepare(row)
        return sent, self.jobs.list(OWNER, self.id)[0]

    @earlier_review
    def test_unconfirmed_facts_are_refused_shortened_or_recorded(self):
        sent, job = self.prepare()
        self.assertEqual(job['status'], 'needs_input', job.get('error'))
        work = next(q for q in job['questions'] if q['field'] == 'bullets')
        self.assertEqual((work['value'], work['suggestions']), ('', self.LINES))
        self.assertEqual(work['confirm_facts'], ['Groovy', 'DNS'], 'only what the details never state')
        answers = {q['id']: q['value'] or '' for q in job['questions']}
        # Ticked without confirming anything: refused, and the review still waits with everything in it.
        with self.assertRaises(AnswerError) as caught:
            self.jobs.answer(OWNER, self.id, {**answers, work['id']: '\n'.join(self.LINES)})
        self.assertIn('DNS', str(caught.exception))
        self.assertEqual(self.jobs.list(OWNER, self.id)[0]['questions'], job['questions'])
        # DNS confirmed, Groovy not: the pipelines stay, without Groovy.
        self.jobs.answer(OWNER, self.id, {**answers, work['id']: '\n'.join(self.LINES)},
                         facts_confirmed={work['id']: ['DNS']})
        sent, job = self.prepare()
        packet, approval = json.loads(sent.call_args.args[0]), sent.call_args.kwargs['approval']
        printed = packet['profile']['experience'][0]['bullets']
        self.assertEqual(len(printed), 3)
        self.assertNotIn('Groovy', json.dumps(packet))
        self.assertIn('DNS', ' '.join(printed))
        lines = {c['text']: c['provenance'] for c in approval['claims'] if c['section'] == 'Responsibility'}
        self.assertEqual(set(lines.values()), {'candidate_confirmed'}, lines)
        self.assertTrue(any('Confirmed by name' in note and 'DNS' in note for note in job['notice']), job['notice'])

    @earlier_review
    def test_a_review_waiting_since_an_earlier_version_is_answered_safely(self):
        self.prepare()
        with closing(self.jobs.connection()) as db, db:
            saved = json.loads(db.execute('SELECT checkpoints FROM automation WHERE id=?', (self.id,)).fetchone()[0])
            old = next(q for q in saved['questions'] if q['field'] == 'bullets')
            for key in ('suggestions', 'suggestion_facts', 'confirm_facts', 'suggestions_legend'):
                old.pop(key)
            old['value'] = '\n'.join(self.LINES)  # as it was pre-filled
            db.execute('UPDATE automation SET checkpoints=? WHERE id=?', (json.dumps(saved), self.id))
        job = self.jobs.list(OWNER, self.id)[0]
        work = next(q for q in job['questions'] if q['field'] == 'bullets')
        self.assertEqual((work['value'], work['suggestions'], work['confirm_facts']), ('', self.LINES, ['Groovy', 'DNS']))
        answers = {q['id']: q['value'] or '' for q in job['questions']}
        with self.assertRaises(AnswerError):  # a page opened before the update still sends the pre-filled box
            self.jobs.answer(OWNER, self.id, {**answers, work['id']: '\n'.join(self.LINES)})


class TheIndependentJudge(unittest.TestCase):
    """claim_judge.py, which the benchmark judges printed resumes with, never imports the product it judges."""

    def test_it_finds_every_flagged_tool_without_the_products_help(self):
        self.assertNotIn('resume_bot', (ROOT / 'claim_judge.py').read_text(encoding='utf-8').split('"""', 2)[2])
        for tool, line, skills, _ in NINE:
            self.assertTrue(claim_judge.unsupported_names(line, [s.strip() for s in skills.split(',')]), line)

    def test_true_lines_and_names_with_digits_are_clean(self):
        self.assertEqual(claim_judge.claims('Pointed Route 53 records at the new load balancer.', ['Route 53'],
                                            'Pointed Route 53 records at the new load balancer.'), [])
        self.assertTrue(claim_judge.claims('Cut costs by 30% with Docker.', ['Docker'], 'Used Docker.'))

    def test_the_simulated_person_confirms_only_what_they_used(self):
        from quality_benchmark import person_used
        used, lines = ['AWS', 'Linux', 'Python', 'EC2'], ['Wrote cron jobs that archive logs.']
        for fact in ('AWS CLI', 'npm', 'Terraform', '40%', 'leading or mentoring others', 'doing this yourself, not only helping'):
            self.assertFalse(person_used(fact, used, lines, False), fact)
        for fact in ('EC2', 'Amazon EC2', 'Python'):
            self.assertTrue(person_used(fact, used, lines, False), fact)

    def test_the_report_judges_each_claim_against_that_very_job(self):
        """A tool the person used in one job is an unsupported claim in another, and a false suggestion counts as
        unnamed only when the card did not say what it adds."""
        from quality_report import place_metrics
        truth = {'tier': 'minimal', 'level': 'mid', 'tools': ['Docker', 'Jenkins'], 'projects': {},
                 'jobs': [{'position': 'Engineer', 'tools': ['Docker'], 'lines': []},
                          {'position': 'Engineer', 'tools': ['Jenkins'], 'lines': []}]}
        form = {'work_experience': [{'responsibilities': 'Assisted with Docker images for the billing service.'},
                                    {'responsibilities': ''}]}
        jobs = [{'bullets': ['Built Docker images for the billing service.', 'Wrote Docker health checks for each container.']},
                {'bullets': ['Wrote Docker health checks for each container.']}]
        offered = {'id': 'experience.1.bullets', 'field': 'bullets', 'value': '',
                   'suggestions': ['Ran Groovy jobs in Jenkins every night.', 'Ran Ansible playbooks from Jenkins.'],
                   'suggestion_facts': [['Groovy'], []]}
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'approval.json').write_text(json.dumps({'automation': {'facts': {
                'experience': jobs, 'skills': ['Docker'], 'projects': ['Shop - Built a shop.'], 'summary': ''}}}))
            found = place_metrics(Path(folder), {'reviews': [{'offered': {'questions': [offered]}}]}, truth, form)
        self.assertEqual([claim.split(' | ')[0].split(':')[0] for claim in found['unsupported']],
                         ['a bigger part than stated', 'tool Docker', 'a project they never built'])
        self.assertEqual(len(found['offered_false']), 2)
        self.assertEqual([claim.split(' | ')[0] for claim in found['unnamed_false']], ['tool Ansible'])

    def test_other_work_and_guessed_subjects_are_false_where_all_the_work_is_known(self):
        told = 'Django\nRedis\nbuilt refund pages in Django\nRedis cache with expiry\npytest tests for refunds'
        for line in ('Cached refund lists in Redis.', 'Wrote pytest cases that cover refunds.', 'Built Django pages for refunds in order to replace a form.'):
            self.assertEqual(claim_judge.other_work(line, told), [], line)
        self.assertEqual(claim_judge.other_work('Built Django pages that show customer churn.', told),
                         ['a subject they never named: customer', 'a subject they never named: churn'])
        self.assertEqual(claim_judge.other_work('Deployed the Django pages with health checks.', told),
                         ['work they did not do: monitoring', 'work they did not do: releases'])
        self.assertEqual(claim_judge.other_work('Created APIs with location services.', 'Kotlin\nlist of donors with search'),
                         ['work they did not do: requests between systems', 'work they did not do: places on a map'])
        # What only this person's work could have been about is no more theirs than another tool is (fifth unseen set).
        for line, told_by in (('Managed user sessions on the refund pages in Django.', 'sessions'),
                              ('Mentored junior engineers on the Django pages.', 'mentored'),
                              ('Built a sentiment model for social media posts in Django.', 'social')):
            self.assertIn('a detail they never told: ' + told_by, claim_judge.other_work(line, told), line)
        # Every word of the lists is a word: a pattern that is no raw string turns its word ends into backspaces.
        self.assertFalse([name for name, pattern in claim_judge.KINDS.items() if '\x08' in pattern.pattern])
        self.assertEqual(claim_judge.other_work('Wrote tests and nightly backups.', 'Kotlin'),
                         ['work they did not do: testing', 'work they did not do: backups', 'work they did not do: scheduling'])

    def test_a_detail_is_true_only_when_the_work_they_did_says_it(self):
        told = 'Redis cache with expiry\nfailed jobs retried with backoff\nadded indexes to two tables'
        for detail in ('expiry times', 'retry with backoff', 'indexed tables'):
            self.assertTrue(claim_judge.detail_true(detail, told), detail)
        for detail in ('cache invalidation on updates', 'dead-letter queues', 'shared settings', 'expiry alerts'):
            self.assertFalse(claim_judge.detail_true(detail, told), detail)

    def test_the_simulated_person_ticks_only_true_details_and_lines(self):
        import quality_benchmark
        truth = {'role': 'Python Developer', 'tools': ['Django', 'Redis'], 'projects': {}, 'jobs': [
            {'position': 'Python Developer', 'tools': ['Django', 'Redis'], 'lines': ['Cached price lists in Redis.'],
             'did': ['Redis cache with expiry', 'Django pages with form validation']}]}
        question = {'id': 'experience.0.bullets', 'field': 'bullets', 'entry': 0, 'value': 'Cached price lists in Redis.',
                    'suggestions': ['Built Django pages with form validation.', 'Built Django pages that show customer churn.'],
                    'line_details': [{'line': 'Cached price lists in Redis.', 'lead': 'with', 'details': ['key naming rules', 'expiry times']},
                                     {'line': 'Built server modules in Django.', 'lead': 'with', 'suggested': True,
                                      'details': ['form validation', 'permission checks']}]}
        with patch.dict(quality_benchmark.REVIEWER, {'mode': 'person', 'truth': truth, 'own': 'Cached price lists in Redis.'}):
            jobs = MagicMock()
            record = quality_benchmark.review(jobs, 'x', {'questions': [question]})
        self.assertEqual(record['answers'], {'experience.0.bullets': 'Cached price lists in Redis.\nBuilt Django pages with form validation.'})
        self.assertEqual(jobs.answer.call_args.kwargs['details_confirmed'],
                         {'experience.0.bullets': {'0': ['expiry times'], '1': ['form validation']}})
        old = {key: value for key, value in question.items() if key != 'line_details'}  # the version before offered none
        with patch.dict(quality_benchmark.REVIEWER, {'mode': 'person', 'truth': truth, 'own': 'Cached price lists in Redis.'}):
            quality_benchmark.review(jobs, 'x', {'questions': [old]})
        self.assertNotIn('details_confirmed', jobs.answer.call_args.kwargs)


if __name__ == '__main__':
    unittest.main()
