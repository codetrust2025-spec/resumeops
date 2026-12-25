"""Cross-stage regressions from the minimal and incomplete input runs."""
import unittest

from resume_bot.generate import draft_problem, named_tools, tools_outside


class ToolEvidence(unittest.TestCase):
    def test_all_nine_tool_flags(self):
        # GitLab CI/CD triggered both a GitLab and a GitLab CI/CD flag.
        cases = (
            ('minimal', 'Spark jobs using AWS Glue', ['AWS', 'Spark'], 'AWS Glue'),
            ('minimal', 'Jenkins pipelines using Groovy', ['Jenkins'], 'Groovy'),
            ('minimal', 'DNS updates with Terraform', ['Terraform'], 'DNS'),
            ('minimal', 'ASP.NET Core Web API', ['ASP.NET Core'], 'ASP.NET Core Web API'),
            ('incomplete', 'AWS CodePipeline', ['AWS'], 'AWS CodePipeline'),
            ('incomplete', 'AWS Glue with PySpark', ['AWS', 'PySpark'], 'AWS Glue'),
            ('incomplete', 'GitLab CI/CD', ['Git', 'CI/CD'], 'GitLab'),
            ('incomplete', 'GitLab CI/CD', ['GitLab', 'CI/CD'], 'GitLab CI/CD'),
            ('incomplete', 'MVC pattern', ['React.js'], 'MVC'),
        )
        for tier, phrase, allowed, missing in cases:
            with self.subTest(tier=tier, phrase=phrase, allowed=allowed):
                self.assertIn(missing, tools_outside(phrase, allowed))
                line = f'Configured {phrase} to process customer order events from the message queue.'
                self.assertTrue(draft_problem(line, allowed, named_tools(), [], 'past'))

    def test_multiple_confirmed_components_and_aliases(self):
        self.assertFalse(tools_outside('ASP.NET Core Web API', ['ASP.NET Core', 'Web API']))
        self.assertFalse(tools_outside('Used AWS Glue jobs.', ['AWS Glue']))
        self.assertFalse(tools_outside('Configured GitLab CI/CD.', ['GitLab CI/CD']))
        self.assertFalse(tools_outside('Updated DNS records.', ['DNS']))
        self.assertFalse(tools_outside('Validated MVC routes.', ['MVC']))
        self.assertFalse(tools_outside('Ran CodePipeline and Glue jobs.', ['AWS CodePipeline', 'AWS Glue']))

    def test_new_and_shortened_names(self):
        for label in ('CodePipeline', 'Glue', 'Trivy', 'HashiCorp Vault', 'Argo CD', 'GitLab CI'):
            with self.subTest(label=label):
                self.assertTrue(tools_outside('Configured ' + label + ' for deployments', ['AWS', 'Git']))
        self.assertFalse(tools_outside('Used glue code to render the page and combine the fields.', []))

    def test_tokens_from_unrelated_fields_do_not_join(self):
        self.assertIn('GitLab CI/CD', tools_outside('GitLab CI/CD', ['GitLab', 'CI/CD']))
        self.assertIn('AWS Glue', tools_outside('AWS Glue', ['AWS', 'Glue code']))

    def test_review_and_independent_judge_respect_services(self):
        from resume_bot.claims import added_facts
        from claim_judge import unsupported_names
        for term, stated in [('AWS CloudWatch', 'CloudWatch'), ('CloudWatch', 'Amazon CloudWatch'),
                             ('Jupyter Notebooks', 'Jupyter Notebook')]:
            self.assertFalse(added_facts('Used ' + term, stated))
            self.assertFalse(unsupported_names('Used ' + term, [stated]))
        self.assertTrue(unsupported_names('Used AWS Config', ['AWS Trusted Advisor']))
        self.assertTrue(added_facts('Used GitLab CI/CD', 'GitLab\nCI/CD'))
        self.assertTrue(added_facts('Used groovy scripts', 'Jenkins'))
        self.assertFalse(added_facts('Built ASP.NET Core Web API', 'ASP.NET Core\nWeb API'))

    def test_numbers_must_be_whole_and_keep_the_unit(self):
        from resume_bot.claims import added_facts
        from claim_judge import claims
        for other in ('15', '5%', '5.1', '5,000'):
            self.assertIn('number 5', claims('Processed 5 files.', [], other))
            self.assertIn('5', added_facts('Processed 5 files.', other))
        self.assertNotIn('5%', added_facts('Saved 5% of space.', 'Saved 5 % of space.'))

    def test_edit_does_not_inherit_confirmation_for_a_different_tool(self):
        from resume_bot.claims import confirmed_lines
        line = 'Configured Prometheus alerts to notify the support channel when a deployment failed.'
        card = {'suggestions': [line], 'suggestion_facts': [['Prometheus']], 'confirm_facts': ['Prometheus']}
        edited = line.replace('Prometheus', 'Grafana')
        out, _, refused = confirmed_lines(card, [edited], ['Prometheus'])
        self.assertFalse(out)
        self.assertIn('Grafana', refused)

    def test_support_is_preserved_in_drafts_edits_and_stored_suggestions(self):
        from resume_bot.claims import confirmed_lines, reviewable, overstates
        source = 'Helped set up EC2 instances and S3 buckets for a training environment.'
        invented = 'Created CloudFormation templates to automate the setup of EC2 instances and S3 buckets.'
        other = 'Wrote smoke tests to check error handling in the user registration form.'
        work = {'experience': [{'bullets': [source]}]}
        card = reviewable({'field': 'bullets', 'entry': 0, 'drafted': True,
                           'value': source, 'suggestions': [invented, other]}, work)
        self.assertEqual(card['suggestions'], [other])
        self.assertEqual(confirmed_lines(card, [source, other], [])[0], [source, other])
        self.assertFalse(confirmed_lines(card, [invented], [])[0])
        self.assertTrue(overstates(['Assisted with the nightly payroll load into the reporting warehouse.'],
                                   'Built the nightly payroll load into the reporting warehouse.'))

    def test_parent_is_not_evidence_for_a_distinct_tool(self):
        from claim_judge import unsupported_names
        from resume_bot.claims import added_facts
        for term, platform in [('Kafka Streams', 'Kafka'), ('Kafka Connect', 'Kafka'),
                               ('Selenium WebDriver', 'Selenium'), ('Android Jetpack', 'Jetpack Compose')]:
            self.assertTrue(unsupported_names('Used ' + term, [platform]))
            self.assertTrue(added_facts('Used ' + term.lower(), platform))
            self.assertTrue(tools_outside(term, [platform]))
        for term in ('CloudFront', 'S3', 'EC2', 'CloudFormation'):
            self.assertFalse(tools_outside('Used AWS ' + term, [term]))
            self.assertTrue(tools_outside('Used AWS ' + term, ['AWS']))

    def test_versions_are_not_inferred_from_search_aliases(self):
        from claim_judge import unsupported_names
        from resume_bot.claims import added_facts
        from resume_bot.generate import without_version
        for term, source in [('HTML5', 'HTML'), ('CSS3', 'CSS')]:
            self.assertEqual(without_version(term), source)
            self.assertTrue(unsupported_names('Used ' + term, [source]))
            self.assertFalse(unsupported_names('Used ' + source, [term]))
        for term, source in [('Entity Framework Core', 'Entity Framework'), ('EF Core', 'Entity Framework'),
                             ('.NET Core', '.NET'), ('GitLab CI', 'GitLab')]:
            self.assertTrue(added_facts('Configured ' + term, source), term)
            self.assertTrue(tools_outside(term, [source]), term)
        self.assertFalse(added_facts('Configured EF Core', 'Entity Framework Core'))
        self.assertFalse(tools_outside('Hugging Face Transformers', ['Hugging Face', 'Transformers']))
        self.assertTrue(tools_outside('Hugging Face Transformers', ['Hugging Face']))
        self.assertFalse(tools_outside('Apache Spark', ['Spark']))

    def test_vendor_qualification_preserves_the_product(self):
        for tool in ('Airflow', 'Spark', 'JMeter', 'Beam'):
            full = 'Apache ' + tool
            self.assertFalse(tools_outside('Configured ' + full, [tool]))
            self.assertFalse(tools_outside('Configured ' + tool, [full]))
            self.assertIn(full, tools_outside('Configured ' + full, ['Apache']))
