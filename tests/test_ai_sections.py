"""Ollama writes every resume section; Python accepts an answer only when it adds no fact, loses none and repeats
nothing (resume_bot.ai_sections). A rejected answer is asked once more, then the verified text is kept."""
import unittest

from resume_bot.ai_sections import (additions, coverage, rewrite_problems, write_education, write_experience,
                                    write_objective, write_project, write_sections, write_skill_groups)

JOB = {'company': 'LTM', 'position': 'Senior Data Engineer', 'start': 'Mar 2022', 'end': 'Present',
       'location': 'Hyderabad', 'bullets': [
           'Configured Azure Data Factory pipelines to automate data ingestion from on-premises sources.',
           'Built automated data ingestion pipelines using Azure Data Factory to synchronize on-premises databases.',
           'Developed PySpark scripts to process large datasets in Azure Databricks clusters.']}
PROJECT = ('CAF - Tech stack: Azure Migrate | Handled end-to-end cloud infrastructure migration, Azure VM '
           'provisioning, network configuration, replication, cutover, and post-migration validation using '
           'Azure Migrate and ASR.')
# The same work told as one long paragraph: rewritten into complete points that keep related items together.
LONG_PROJECT = ('CAF - Tech stack: Azure Migrate, ASR | Handled end-to-end cloud infrastructure migration for the finance '
                'workloads of the company, covering discovery and assessment of on-premises servers, Azure VM '
                'provisioning, network configuration, replication, test failover, cutover, and post-migration '
                'validation of every application using Azure Migrate and ASR.')


class Scripted:
    """Answers each request with the next scripted reply and keeps the prompts."""
    model = 'scripted'

    def __init__(self, *replies):
        self.replies = list(replies)
        self.prompts = []

    def generate(self, prompt, schema=None):
        self.prompts.append(prompt)
        return self.replies.pop(0) if self.replies else {}  # out of script: an unusable answer


class FactChecks(unittest.TestCase):
    def test_rephrasing_passes_and_new_facts_fail(self):
        source = JOB['bullets'][2]
        self.assertEqual(additions(source, 'Developed PySpark scripts that process large datasets on Azure '
                                           'Databricks clusters.', source), '')
        self.assertIn('Kubernetes', additions(source, 'Developed PySpark scripts on Kubernetes.', source))
        self.assertIn('40', additions(source, 'Developed 40 PySpark scripts in Azure Databricks.', source))
        self.assertIn('Led', additions(source, 'Led PySpark script development in Azure Databricks.', source))

    def test_lost_technology_is_reported(self):
        self.assertEqual(coverage([JOB['bullets'][2]], ['Developed scripts for large datasets.']),
                         ['azur', 'databrick', 'pyspark'])


class Experience(unittest.TestCase):
    def test_duplicates_merge_into_one_professional_line(self):
        ai = Scripted({'lines': [
            {'text': 'Configured Azure Data Factory pipelines to automate data ingestion from on-premises sources '
                     'and synchronize on-premises databases', 'from': [0, 1]},
            {'text': 'Developed PySpark scripts to process large datasets in Azure Databricks clusters', 'from': [2]}]})
        lines, problems = write_experience(JOB, [], 'Azure Data Engineer', ai)
        self.assertEqual(problems, [])
        self.assertEqual(len(lines), 2)
        self.assertTrue(all(line.endswith('.') for line in lines))

    def test_invented_tool_is_rejected_and_the_line_kept_as_written(self):
        bad = {'lines': [{'text': 'Configured Azure Data Factory and Snowflake pipelines.', 'from': [0, 1]},
                         {'text': JOB['bullets'][2], 'from': [2]}]}
        ai = Scripted(bad, bad, bad)
        lines, problems = write_experience(JOB, [], 'Azure Data Engineer', ai)
        self.assertEqual(problems, [])
        self.assertNotIn('Snowflake', ' '.join(lines))
        self.assertEqual(sorted(lines), sorted(JOB['bullets']), 'every confirmed line, verbatim where not rewritten')
        self.assertTrue(ai.prompts[1].startswith('IMPORTANT: YOUR PREVIOUS ANSWER WAS REJECTED'))

    def test_a_note_the_rules_read_is_told_once_whatever_verb_the_model_gives_it(self):
        # Printed on an unseen candidate's resume (26 Dec 2026): "Implemented Argo CD rollouts." and "Carried out argo cd rollouts.".
        job = {**JOB, 'position': 'Principal SRE', 'bullets': ['Carried out argo cd rollouts.', 'Conducted incident reviews.']}
        both = {'lines': [{'text': 'Implemented Argo CD rollouts.', 'from': [0]}, {'text': 'Carried out argo cd rollouts.', 'from': [0]},
                          {'text': 'Conducted incident reviews.', 'from': [1]}]}
        lines, problems = write_experience(job, [], 'DevOps Engineer', Scripted(both, both, both))
        self.assertEqual(problems, [])
        self.assertEqual(len([line for line in lines if 'rollouts' in line.casefold()]), 1, lines)

    def test_leading_others_is_never_joined_with_another_line(self):
        # Printed on an unseen candidate's resume (26 Dec 2026): each half was true, the whole was never said.
        job = {**JOB, 'position': 'QA Lead', 'bullets': ['Designed the test framework for the pension portal, with Selenium.', 'Led three testers.']}
        joined = 'Led three testers in developing the test framework for the pension portal using Selenium.'
        bad = {'lines': [{'text': 'Designed the test framework for the pension portal using Selenium.', 'from': [0]},
                         {'text': joined, 'from': [1, 0]}]}
        lines, problems = write_experience(job, [], 'QA Automation Engineer', Scripted(bad, bad, bad))
        self.assertEqual(problems, [])
        self.assertIn('Led three testers.', lines)
        self.assertFalse([line for line in lines if 'testers in' in line])
        # The publisher's own check refuses it too, whoever wrote it.
        sources = {'experience': [job], 'skills': [], 'education': []}
        told = lambda line: rewrite_problems(sources, {**sources, 'experience': [{**job, 'bullets': [job['bullets'][0], line]}]})  # noqa: E731
        self.assertTrue(any('others were led' in problem for problem in told(joined)))
        self.assertEqual(told('Led three testers.'), [])

    def test_two_separate_tasks_are_not_told_as_one(self):
        job = {**JOB, 'bullets': ['Wrote release notes for the claims mart.', 'Tuned slow Snowflake queries.']}
        bad = {'lines': [{'text': 'Tuned slow Snowflake queries for the claims mart release notes.', 'from': [0, 1]}]}
        lines, problems = write_experience(job, [], 'Data Engineer', Scripted(bad, bad, bad))
        self.assertIsNone(lines, 'no line can be used: the caller keeps the confirmed ones')
        self.assertTrue(any('joins separate tasks' in problem for problem in problems), problems)

    def test_line_repeating_a_project_is_left_to_the_project(self):
        job = {**JOB, 'bullets': [*JOB['bullets'], 'Handled end-to-end cloud infrastructure migration, Azure VM '
                                  'provisioning, network configuration, replication, cutover, and post-migration '
                                  'validation using Azure Migrate and ASR.']}
        merged = ('Configured Azure Data Factory pipelines to automate data ingestion from on-premises sources '
                  'and synchronize on-premises databases')
        ai = Scripted({'lines': [{'text': merged, 'from': [0, 1]}, {'text': JOB['bullets'][2], 'from': [2]}]})
        lines, problems = write_experience(job, [PROJECT.split(' | ', 1)[1]], 'Azure Data Engineer', ai)
        self.assertEqual(problems, [])
        self.assertNotIn('ASR', ' '.join(lines))


class Projects(unittest.TestCase):
    def test_a_complete_point_is_kept_as_written_without_a_request(self):
        ai = Scripted({'points': ['Built an inventory report using PostgreSQL']})
        source = 'Stock Report - Tech stack: PostgreSQL | Built inventory report using PostgreSQL'
        project, problems = write_project(source, [], 'Data Analyst', ai)
        self.assertEqual((project, problems, ai.prompts), (source, [], []))

    def test_verification_detects_functionality_dropped_from_a_project(self):
        before = {'experience': [], 'projects': ['Stock Report - Tech stack: PostgreSQL | '
                  'Built inventory reports with PostgreSQL and filtered discontinued products.']}
        after = {**before, 'projects': ['Stock Report - Tech stack: PostgreSQL | '
                                        'Built inventory reports with PostgreSQL.']}
        self.assertTrue(any('lost functionality' in problem
                            for problem in rewrite_problems(before, after, preserve_project_details=True)))

    def test_project_rewrite_cannot_reattribute_tools_across_two_tasks(self):
        from resume_bot.ai_sections import project_point_problem

        details = ['Stored stock data in PostgreSQL.', 'Cached stock reports in Redis.']
        changed = 'Cached stock reports in PostgreSQL.'
        self.assertTrue(project_point_problem('Stock Report', ['PostgreSQL', 'Redis'], details, changed))
        self.assertFalse(project_point_problem('Stock Report', ['PostgreSQL', 'Redis'], details, details[1]))

    def test_points_from_the_project_text_only(self):
        ai = Scripted({'points': [
            'Migrated the cloud infrastructure of the finance workloads of the company end-to-end',
            'Performed discovery and assessment of on-premises servers, Azure VM provisioning and network '
            'configuration',
            'Performed replication, test failover, cutover, and post-migration validation of every application using '
            'Azure Migrate and ASR']})
        project, problems = write_project(LONG_PROJECT, [], 'Azure Data Engineer', ai)
        self.assertEqual(problems, [])
        self.assertEqual(project.count(' | '), 3, 'the tech stack and three complete points')
        self.assertTrue(project.startswith('CAF - Tech stack: Azure Migrate, ASR | Migrated the cloud'))
        sources = {'experience': [], 'projects': [LONG_PROJECT], 'education': []}
        self.assertEqual(rewrite_problems(sources, {**sources, 'projects': [project]}, preserve_project_details=True),
                         [])

    def test_invented_result_rejected(self):
        bad = {'points': ['Migrated 200 servers to Azure with zero downtime using Azure Migrate and ASR.']}
        _, problems = write_project(LONG_PROJECT, [], 'Azure Data Engineer', Scripted(bad, bad, bad))
        self.assertTrue(problems)


class Skills(unittest.TestCase):
    def test_every_skill_once_in_allowed_categories(self):
        ai = Scripted({'groups': [{'name': 'Azure Data Services', 'items': ['Azure Data Factory', 'azure databricks']},
                                  {'name': 'Programming Languages', 'items': ['PySpark']}]})
        groups, problems = write_skill_groups(['Azure Data Factory', 'Azure Databricks', 'PySpark'],
                                              ['Programming Languages', 'Azure Data Services'], 'Azure Data Engineer', ai)
        self.assertEqual(problems, [])
        self.assertEqual(groups[0]['items'], ['Azure Data Factory', 'Azure Databricks'])  # verified spelling

    def test_invented_skill_never_listed_and_omitted_skill_never_dropped(self):
        answer = {'groups': [{'name': 'Programming Languages', 'items': ['PySpark', 'Scala']}]}
        groups, problems = write_skill_groups(['PySpark', 'SQL'], ['Programming Languages'], 'X', Scripted(answer))
        self.assertEqual(problems, [])
        self.assertEqual(groups, [{'name': 'Programming Languages', 'items': ['PySpark']},
                                  {'name': 'Other Skills', 'items': ['SQL']}])

    def test_stray_single_skill_groups_join_other_skills(self):
        from resume_bot.ai_sections import compact_groups
        groups = [{'name': 'Azure Data Services', 'items': ['Azure Data Factory', 'Azure Databricks']},
                  {'name': 'Reporting', 'items': ['Power BI']}, {'name': 'Cloud & DevOps', 'items': ['Azure Migrate']},
                  {'name': 'Networking & Security', 'items': ['Networking']}]
        catalog = {'Azure Data Services': [], 'Reporting': []}
        self.assertEqual(compact_groups(groups, catalog), [
            {'name': 'Azure Data Services', 'items': ['Azure Data Factory', 'Azure Databricks']},
            {'name': 'Reporting', 'items': ['Power BI']},
            {'name': 'Other Skills', 'items': ['Azure Migrate', 'Networking']}])


class Education(unittest.TestCase):
    def test_casing_cleaned_words_kept(self):
        entry = {'institution': 'rajamahendri institute of engineering and technology', 'degree': 'B.Tech',
                 'start': '', 'end': '2021', 'details': 'Computer science | CGPA 6.5'}
        ai = Scripted({'education': [{'institution': 'Rajamahendri Institute of Engineering and Technology',
                                      'degree': 'B.Tech', 'details': 'Computer Science | CGPA 6.5'}]})
        rows, problems = write_education([entry], ai)
        self.assertEqual(problems, [])
        self.assertEqual(rows[0]['institution'], 'Rajamahendri Institute of Engineering and Technology')

    def test_expansion_rejected(self):
        entry = {'institution': 'RIET', 'degree': 'B.Tech', 'start': '', 'end': '2021', 'details': ''}
        bad = {'education': [{'institution': 'RIET', 'degree': 'Bachelor of Technology', 'details': ''}]}
        rows, problems = write_education([entry], Scripted(bad, bad))
        self.assertIsNone(rows)


class Objective(unittest.TestCase):
    def test_validator_decides_and_word_count_is_fed_back(self):
        short = {'aim': 'i aim to help.', 'commitment': 'I am committed to ai.', 'value': 'I value teams.'}
        good = {'aim': 'I aim to bring care.', 'commitment': 'I am committed to ai', 'value': 'I value trust.'}
        ai = Scripted({'versions': [short, short, short]}, {'versions': [short, good, short]})
        brief = {'opening': 'I am X focused on Y', 'aim': 'I aim to', 'value': 'I value', 'strengths': 'a, b',
                 'commitment': 'I am committed to', 'emphasis': 'quality', 'rules': '',
                 'check': lambda text: [] if 'bring care' in text and 'trust' in text else ['use 40-55 words']}
        text, problems = write_objective({}, 'Data Engineer', brief, ai)
        self.assertEqual((text, problems),
                         ('I am X focused on Y. I aim to bring care. I am committed to ai. I value trust.', []))
        self.assertIn('yours has 18 words', ai.prompts[1])


class WholeResume(unittest.TestCase):
    def profile(self):
        return {'full_name': 'A B', 'email': '', 'phone': '9999999999', 'location': '', 'linkedin': '',
                'github': '', 'summary': 'old', 'skills': ['PySpark', 'Azure Migrate'], 'certifications': [],
                'experience': [dict(JOB, bullets=list(JOB['bullets']))], 'projects': [PROJECT],
                'education': [{'institution': 'X college', 'degree': 'B.Tech', 'start': '', 'end': '2021',
                               'details': ''}]}

    def test_failed_sections_keep_verified_text_and_watcher_check_passes(self):
        source = self.profile()
        broken = {'lines': [{'text': 'Led Snowflake work.', 'from': [0, 1, 2]}]}
        # The same rejected answer twice ends the retries. The project opens weakly ("Handled ..."): it is
        # rewritten as one complete point, with nothing cut out of it.
        point = ('Migrated cloud infrastructure end-to-end, covering Azure VM provisioning, network configuration, '
                 'replication, cutover, and post-migration validation using Azure Migrate and ASR')
        ai = Scripted(broken, broken, {'points': [point]},
                      {'groups': [{'name': 'Cloud', 'items': ['Azure Migrate']},
                                  {'name': 'Programming Languages', 'items': ['PySpark']}]},
                      {'education': [{'institution': 'X College', 'degree': 'B.Tech', 'details': ''}]})
        out, report = write_sections(source, {'groups': {'Programming Languages': [], 'Cloud': []}}, 'Data Engineer', ai)
        self.assertEqual(out['experience'][0]['bullets'], JOB['bullets'])
        self.assertEqual(report['sections']['experience_0']['by'], 'verified text kept')
        self.assertEqual(report['sections']['project_0']['by'], 'ollama')
        self.assertEqual(out['projects'], ['CAF - Tech stack: Azure Migrate | ' + point + '.'])
        self.assertEqual(out['skills'], ['PySpark', 'Azure Migrate'])  # catalog category order
        self.assertEqual(out['education'][0]['institution'], 'X College')
        self.assertEqual(rewrite_problems(source, out), [])

    def test_watcher_rejects_a_tampered_rewrite(self):
        source = self.profile()
        tampered = self.profile()
        tampered['experience'][0]['bullets'][0] = 'Led a team of 6 engineers on Snowflake.'
        self.assertTrue(rewrite_problems(source, tampered))
        tampered = self.profile()
        tampered['education'][0]['degree'] = 'M.Tech'
        self.assertIn('education degree changed', rewrite_problems(source, tampered))


if __name__ == '__main__':
    unittest.main()


class CatalogPlacement(unittest.TestCase):
    def test_catalog_decides_category_ollama_places_the_rest(self):
        catalog = {'Azure Data Services': ['Azure Data Factory', 'Microsoft Fabric'],
                   'Governance & Security': ['Unity Catalog'], 'Programming Languages': ['Python']}
        ai = Scripted({'groups': [{'name': 'Azure Data Services', 'items': ['Unity Catalog', 'Azure Data Factory']},
                                  {'name': 'Other Skills', 'items': ['Microsoft Fabric', 'Networking', 'Python']}]})
        groups, problems = write_skill_groups(['Azure Data Factory', 'Microsoft Fabric', 'Unity Catalog', 'Python',
                                               'Networking'], list(catalog), 'Azure Data Engineer', ai,
                                              catalog=catalog)
        self.assertEqual(problems, [])
        self.assertEqual(groups, [{'name': 'Azure Data Services', 'items': ['Azure Data Factory', 'Microsoft Fabric']},
                                  {'name': 'Governance & Security', 'items': ['Unity Catalog']},
                                  {'name': 'Programming Languages', 'items': ['Python']},
                                  {'name': 'Other Skills', 'items': ['Networking']}])


class KeepsEveryDetail(unittest.TestCase):
    def test_trimmed_line_is_replaced_by_the_confirmed_line(self):
        trimmed = {'lines': [{'text': 'Configured Azure Data Factory pipelines for data ingestion', 'from': [0, 1]},
                             {'text': 'Developed PySpark scripts that process large datasets in Azure Databricks clusters',
                              'from': [2]}]}
        lines, problems = write_experience(JOB, [], 'Azure Data Engineer', Scripted(trimmed, trimmed, trimmed))
        self.assertEqual(problems, [])
        self.assertIn('Developed PySpark scripts that process large datasets in Azure Databricks clusters.', lines)
        self.assertIn(JOB['bullets'][0], lines)
        self.assertIn(JOB['bullets'][1], lines)
        self.assertNotIn('Configured Azure Data Factory pipelines for data ingestion.', lines, 'no partial duplicate')

    def test_a_noun_sharing_the_stem_of_utilized_or_employed_is_a_detail(self):
        # "Utilized" and "Employed" state no fact, but "employee", "employer" and "utilization" do: a rewrite that
        # drops one of them loses a detail of the confirmed line (review of #158, 20 Dec 2026).
        job = {**JOB, 'bullets': ['Maintained employee payroll records in SAP.',
                                  'Built a job portal for employers to post openings.',
                                  'Monitored CPU utilization of EC2 instances with CloudWatch.']}
        trimmed = {'lines': [{'text': 'Maintained payroll records in SAP', 'from': [0]},
                             {'text': 'Built a job portal to post openings', 'from': [1]},
                             {'text': 'Monitored CPU of EC2 instances with CloudWatch', 'from': [2]}]}
        lines, problems = write_experience(job, [], 'SAP Consultant', Scripted(trimmed, trimmed, trimmed))
        self.assertEqual(problems, [])
        self.assertEqual(sorted(lines), sorted(job['bullets']), 'each confirmed line, with its detail')


class CrossSectionRepeats(unittest.TestCase):
    def test_only_a_fully_stated_line_is_left_to_the_other_section(self):
        from resume_bot.ai_sections import stated_in
        point = 'Integrated Azure Data Factory with Azure Databricks for automated data processing.'
        self.assertTrue(stated_in('Integrated Azure Data Factory with Azure Databricks for automated processing.', [point]))
        self.assertFalse(stated_in('Integrated Azure Data Factory with Azure Databricks for real-time data processing.',
                                   [point]), '"real-time" is said nowhere else: the line stays')

    def test_paraphrases_across_sections_are_reported(self):
        from resume_bot.ai_sections import duplicate_pairs
        profile = {'experience': [{'bullets': ['Automated data validation checks in Azure Databricks.']}],
                   'projects': ['Lakehouse - Tech stack: Azure Databricks | Automated validation checks of data in '
                                'Azure Databricks for consistent quality.']}
        pairs = duplicate_pairs(profile)
        self.assertEqual([(p['a'], p['b']) for p in pairs], [('experience 0', 'project 0')])
