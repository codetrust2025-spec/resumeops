"""A generic concept in the alias table named one vendor's product (model matrix, 17 Dec 2026).

The fictional data engineer in tests/fixtures/model_matrix.json never mentions Azure, but has a project called
"Meter Data Lake". "Data Lake" was an alias of "Azure Data Lake", so the shared matcher read that project as the Azure
product: the work-line skills added it to Technical Skills (qwen2.5:7b and qwen3:8b both printed "Lakehouse & Storage:
Azure Data Lake"), and the skill evidence counted it as the candidate's own, so its claim was verified_from_source.
"Databricks" -> "Azure Databricks" and "JPA" -> "Spring Data JPA" made the same mistake.
"""
import copy
import json
import re
import unittest
from pathlib import Path

from resume_bot.automation import (AnswerError, added_skills, apply_answers, skill_evidence, unsupported_skills,
                                   verified_request)
from resume_bot.facts_quality import canonical_case, split_skills
from resume_bot.generate import catalog_terms, named_tools, skill_groups, work_skills
from resume_bot.profile import validate_profile
from resume_bot.workflow import ROLES, load_roles, matched_terms

FIXTURE = Path(__file__).parent / 'fixtures' / 'model_matrix.json'
SOURCE = next(c['source'] for c in json.loads(FIXTURE.read_text(encoding='utf-8'))['candidates']
              if c['key'] == 'data-engineer')
SKILLS = SOURCE.split('\nSkills\n', 1)[1].split('\n', 1)[0].split(', ')
# "Meter Data Lake: Built a PySpark job ..." as the facts store a project: "Name - details".
PROJECTS = [' - '.join(line.split(': ', 1)) for line in SOURCE.split('\nProjects\n', 1)[1].strip().splitlines()]
JOBS = [{'position': m['position'], 'company': m['company'], 'start': m['start'], 'end': m['end'],
         'bullets': [line[2:] for line in m['bullets'].strip().splitlines()]}
        for m in re.finditer(r'^(?P<position>[^,\n]+), (?P<company>[^\n]+)\n(?P<start>\w+ \d{4}) - (?P<end>[^\n]+)\n'
                             r'(?P<bullets>(?:- [^\n]+\n?)+)', SOURCE, re.MULTILINE)]
DATA_ENGINEER = {'role': 'data-engineer', 'keywords': []}
VENDORS = {'azure', 'microsoft', 'aws', 'amazon', 'google', 'gcp', 'oracle', 'ibm', 'spring'}


def words(text):
    return set(re.findall(r'[a-z0-9]+', text.casefold()))


def draft():
    return validate_profile({'full_name': 'Tomasz Nowak', 'email': 'tomasz.nowak@example.test',
                             'phone': '+44 7700 900207', 'skills': SKILLS, 'projects': PROJECTS, 'experience': JOBS,
                             'education': [{'degree': 'MSc Data Science', 'institution': 'Calder University'}],
                             'certifications': [], 'achievements': []})


class DataEngineerWithoutAzure(unittest.TestCase):
    def setUp(self):
        load_roles()

    def test_the_fixture_has_a_data_lake_project_and_never_names_azure(self):
        self.assertTrue(PROJECTS[0].startswith('Meter Data Lake - Built a PySpark job'))
        self.assertEqual([job['company'] for job in JOBS], ['Lakeshore Energy', 'Harrow Mills Bank'])
        self.assertNotIn('azure', SOURCE.casefold())

    def test_a_data_lake_project_names_no_azure_product(self):
        self.assertEqual(matched_terms(['Azure Data Lake'], PROJECTS[0]), [])
        self.assertNotIn('Azure Data Lake', matched_terms(named_tools(), ' '.join(PROJECTS)))
        # The product's own names still match.
        for written in ('Loaded raw files into ADLS.', 'Stored curated files in Azure Data Lake Storage Gen2.',
                        'Built Azure Data Lake zones.'):
            self.assertEqual(matched_terms(['Azure Data Lake'], written), ['Azure Data Lake'], written)

    def test_no_azure_data_lake_is_drafted_into_technical_skills(self):
        profile = draft()
        extra = work_skills(profile, DATA_ENGINEER)
        self.assertNotIn('Azure Data Lake', extra)
        groups = skill_groups([*profile['skills'], *extra], ROLES['data-engineer'])
        self.assertNotIn('Azure Data Lake', [item for group in groups for item in group['items']])

    def test_azure_data_lake_is_never_verified_from_the_candidates_facts(self):
        evidence = skill_evidence(draft())
        self.assertEqual(unsupported_skills(['Azure Data Lake', 'PySpark', 'Snowflake'], evidence), ['Azure Data Lake'])
        # Added in the skills review, it needs the explicit confirmation of use and is recorded candidate_confirmed.
        question = {'id': 'skills', 'section': 'profile', 'entry': None, 'field': 'skills', 'evidence': evidence}
        answer = {'skills': ', '.join([*SKILLS, 'Azure Data Lake'])}
        with self.assertRaises(AnswerError) as caught:
            apply_answers(copy.deepcopy(draft()), [question], answer)
        self.assertIn('Azure Data Lake', str(caught.exception))
        done = apply_answers(copy.deepcopy(draft()), [question], answer, skills_confirmed=True)
        added = added_skills(question, done['skills'])
        self.assertEqual(added, ['Azure Data Lake'])
        profile = {**done, 'headline': 'Data Engineer', 'summary': 'Data Engineer building batch pipelines.'}
        _, claims = verified_request(profile, 'Data Engineer', 5, {'role': 'data-engineer', 'terms': []}, added)
        skills = {c['text']: c['provenance'] for c in claims if c['section'] == 'Skill'}
        self.assertEqual(skills, {**{skill: 'verified_from_source' for skill in SKILLS},
                                  'Azure Data Lake': 'candidate_confirmed'})


class GenericNamesNameNoVendor(unittest.TestCase):
    """A cloud-neutral name the candidate wrote never becomes one vendor's product."""
    CASES = (('data-engineer', 'Meter Data Lake - Built a data lake of partitioned meter readings.', 'Azure Data Lake'),
             ('data-engineer', 'Lake Jobs - Built Delta Lake tables on Databricks with PySpark.', 'Azure Databricks'),
             ('java-backend-developer', 'Order Service - Mapped order entities with JPA and Hibernate in Java.',
              'Spring Data JPA'),
             ('data-engineer', 'Maintained Oracle ADF applications.', 'Azure Data Factory'),
             ('java-backend-developer', 'Built order pages with ADF Faces.', 'Azure Data Factory'),
             ('dotnet-developer', 'Built forms with ASP.NET and SQL Server.', 'ASP.NET Core'),
             ('angular-developer', 'Maintained AngularJS controllers.', 'Angular'))

    def setUp(self):
        load_roles()

    def test_the_vendor_product_is_neither_drafted_nor_the_candidates_own(self):
        for role, project, product in self.CASES:
            with self.subTest(product=product):
                facts = {'skills': [], 'projects': [project], 'experience': [], 'certifications': [],
                         'achievements': []}
                self.assertEqual(matched_terms([product], project), [])
                self.assertNotIn(product, work_skills(facts, {'role': role, 'keywords': []}))
                self.assertEqual(unsupported_skills([product], skill_evidence(facts)), [product])

    def test_the_products_own_names_still_match(self):
        for product, written in (('Azure Databricks', 'Ran notebooks on Azure Databricks.'),
                                 ('Spring Data JPA', 'Wrote Spring Data JPA repositories.'),
                                 ('Azure Data Factory', 'Built Azure Data Factory pipelines.'),
                                 ('Azure Data Factory', 'Used Azure ADF pipelines.'),
                                 ('ASP.NET Core', 'Built ASP.NET Core APIs.'),
                                 ('Angular', 'Built Angular components.'),
                                 ('Azure Data Lake', 'Landed files in ADLS.')):
            self.assertEqual(matched_terms([product], written), [product], written)

    def test_skill_names_retain_their_own_spelling(self):
        for name in ('JPA', 'Oracle ADF', 'ADF', 'ASP.NET', 'AngularJS', 'ASP.NET Core', 'Spring Data JPA'):
            with self.subTest(name=name):
                self.assertEqual(split_skills([name.lower()]), [name])
                self.assertEqual(canonical_case(f'Used {name.lower()} here.'), f'Used {name} here.')

    def test_generic_data_concepts_match_no_vendor_term(self):
        terms = sorted({*catalog_terms(), *named_tools()})
        for concept in ('data lake', 'Data Lakehouse', 'lakehouse', 'data warehouse', 'Databricks', 'Delta Lake',
                        'JPA', 'Hibernate'):
            with self.subTest(concept=concept):
                line = f'Built the {concept} layer for meter readings.'
                self.assertEqual([t for t in matched_terms(terms, line) if (words(t) & VENDORS) - words(concept)], [])


class BareAdfIsAzureDataFactory(unittest.TestCase):
    """ADF on its own is Azure Data Factory, as Azure data resumes and the catalog's own project themes write it.
    Inside Oracle's names ("Oracle ADF", "ADF Faces", "ADF Business Components") it is Oracle's Application
    Development Framework. #164 kept Oracle's apart by dropping the alias, which also cost a bare ADF the Azure Data
    Engineer keyword and its Azure Data Services category."""

    def setUp(self):
        load_roles()

    def test_a_bare_adf_is_azure_data_factory(self):
        for line in ('Built ADF pipelines that load daily sales files.', 'ADF, Databricks, ADLS, PySpark',
                     'Orchestrated the loads with ADF.', 'Used Azure ADF pipelines.', 'adf'):
            self.assertEqual(matched_terms(['Azure Data Factory'], line), ['Azure Data Factory'], line)

    def test_adf_inside_oracles_names_is_not_azure_data_factory(self):
        for line in ('Maintained Oracle ADF applications.', 'Built order pages with ADF Faces.',
                     'Wrote ADF Business Components for invoices.', 'oracle adf', 'ORACLE ADF 12c'):
            self.assertEqual(matched_terms(['Azure Data Factory'], line), [], line)
        self.assertEqual(matched_terms(['Azure Data Factory'], 'Moved Oracle ADF reports to ADF pipelines.'),
                         ['Azure Data Factory'], 'an ADF outside Oracle\'s names is still Azure\'s')

    def test_a_bare_adf_counts_for_the_azure_data_engineer_role(self):
        role = ROLES['azure-data-engineer']
        self.assertIn('Azure Data Factory', matched_terms(role['keywords'], 'ADF, Databricks, ADLS, PySpark'))
        groups = {g['name']: g['items'] for g in skill_groups(['ADF', 'Databricks', 'ADLS', 'PySpark'], role)}
        self.assertIn('ADF', groups['Azure Data Services'])
        facts = {'skills': ['ADF', 'PySpark'], 'projects': [], 'experience': [], 'certifications': [], 'achievements': []}
        self.assertEqual(unsupported_skills(['Azure Data Factory'], skill_evidence(facts)), [])

    def test_skills_keep_their_own_names(self):
        self.assertEqual(split_skills(['adf, oracle adf, ADF Faces, azure data factory']),
                         ['ADF', 'Oracle ADF', 'ADF Faces', 'Azure Data Factory'])


if __name__ == '__main__':
    unittest.main()
