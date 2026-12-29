"""A ticked AI line that only continues the candidate's own line prints as one line, and names typed in small letters print
as they are written. Both were seen in resumes of 26 December 2026."""
import unittest

from resume_bot.automation import apply_answers
from resume_bot.detail import continues, told_once
from resume_bot.factcheck import confirmed_only, record_of, seal, settle
from resume_bot.facts_quality import normalize_facts, typed_small
from resume_bot.claims import added_facts
from resume_bot.language import repair_line
from resume_bot.objective import accepted, choose, problems, work_phrases
from resume_bot.phrasing import as_work

NOTE = 'helm charts for booking services'
OTHER = 'Tuned cluster autoscaling for sale days.'
TICKED = 'Created Helm charts for booking services to manage deployment settings across Kubernetes clusters.'


def resume(bullets, skills=('Helm', 'Kubernetes')):
    return {'full_name': 'Asha Example (fictional)', 'headline': 'DevOps Engineer', 'email': 'asha@example.com', 'phone': '+91 90000 00009',
            'location': '', 'linkedin': '', 'github': '', 'summary': '', 'skills': list(skills), 'certifications': [],
            'achievements': [], 'projects': [], 'education': [],
            'experience': [{'company': 'Example Stays (fictional)', 'position': 'DevOps Engineer', 'start': 'Jan 2021',
                            'end': 'Dec 2024', 'location': '', 'bullets': list(bullets)}]}


def answered(readings=()):
    """(facts, ticked, detailed) after a review in which the candidate ticked the suggested line."""
    question = {'id': 'experience.0.bullets', 'section': 'experience', 'entry': 0, 'field': 'bullets', 'label': 'Work lines',
                'value': NOTE + '\n' + OTHER, 'suggestions': [TICKED], 'suggestion_facts': [[]], 'confirm_facts': []}
    ticked, detailed = {}, {}
    facts = apply_answers(resume([NOTE, OTHER]), [question], {question['id']: '\n'.join([NOTE, OTHER, TICKED])},
                          ticked=ticked, detailed=detailed, readings_chosen=readings)
    return facts, ticked[question['id']], detailed


class ToldOnce(unittest.TestCase):
    def test_a_ticked_line_that_continues_their_note_prints_alone_and_stays_theirs(self):
        facts, ticked, detailed = answered()
        self.assertEqual(facts['experience'][0]['bullets'], [TICKED, OTHER])
        self.assertEqual(detailed, {TICKED: NOTE}, 'recorded as their note with the details they ticked')
        origin = {'bullets': [NOTE, OTHER, TICKED], 'confirmed_lines': ticked, 'detailed': detailed, 'confirmed_facts': {TICKED: []}}
        rec = record_of(facts, origin, 'Helm\nKubernetes\n' + OTHER)
        self.assertEqual(rec['jobs'], [[NOTE, OTHER]], 'what they wrote is kept as they wrote it')
        given, held = confirmed_only(facts, rec)
        self.assertEqual(held, [])
        after, sources, held = settle(given, given, rec)
        self.assertEqual((after['experience'][0]['bullets'], held), ([TICKED, OTHER], []))
        seal(after, sources, rec)

    def test_a_note_whose_reading_they_chose_stays_a_line_of_its_own(self):
        self.assertEqual(answered(readings=[NOTE])[0]['experience'][0]['bullets'], [NOTE, OTHER, TICKED])

    def test_only_the_same_words_going_on_are_one_line(self):
        for own, line in ((NOTE, TICKED), ('class calendar page', 'Built a class calendar page with booking slots.'),
                          ('Built the login page.', 'Built the login page with JWT sessions.')):
            self.assertTrue(continues(own, line), (own, line))
        for own, line in (
                ('login page', 'Built login page tests using Cypress.'),  # another thing
                ('Built the login page.', 'Built the login page tests using Cypress.'),
                ('Tested the checkout API.', 'Designed the checkout API with JWT login.'),  # another act
                ('Tested the checkout API.', 'Designed and documented the checkout API.'),
                ('meter reading uploads', 'Implemented a Celery task for meter reading uploads.'),
                ('Assisted with the refund module.', 'Developed the refund module with Kafka.'),
                (NOTE, 'Created Helm charts for booking services.')):  # nothing is added
            self.assertFalse(continues(own, line), (own, line))

    def test_nothing_is_joined_that_was_not_ticked(self):
        detailed = {}
        lines = ['Built the login page.', 'Built the login page with JWT sessions.']
        self.assertEqual(told_once(lines, [], detailed), lines)
        self.assertEqual(detailed, {})


class NamesTypedSmall(unittest.TestCase):
    def test_names_print_as_they_are_written(self):
        for typed, printed in (('argo cd rollouts', 'Argo CD rollouts'), ('google analytics reports', 'Google Analytics reports'),
                               ('ci/cd pipeline', 'CI/CD pipeline'), ('airflow dags', 'airflow DAGs'), ('moved vms to aws', 'moved VMs to AWS')):
            self.assertEqual(typed_small(typed), printed)
        self.assertEqual(repair_line('argo cd rollouts'), 'Carried out Argo CD rollouts.')
        for same in ('vm.max_map_count', 'src/dags/load.py', 'cargo cd', 'render the page', 'my-vm'):
            self.assertEqual(typed_small(same), same)

    def test_a_move_from_one_thing_to_another_is_not_what_a_tool_was_used_for(self):
        for note in ('WPF to web move.', 'MySQL to cloud migration.'):
            self.assertEqual(as_work(note), note)
        for note in ('Jenkins to build the app.', 'Bash to scan the port.', 'Jenkins to run migration scripts.'):
            self.assertEqual(as_work(note), 'Used ' + note)

    def test_react_is_the_library_only_where_a_tool_is_named(self):
        self.assertEqual(typed_small('Implemented case search in react.'), 'Implemented case search in React.')
        self.assertEqual(typed_small('Trained staff to react with care'), 'Trained staff to react with care')

    def test_a_product_in_small_letters_is_a_tool_to_the_fact_check(self):
        for name in ('google analytics', 'talend', 'splunk', 'laravel'):
            self.assertTrue(added_facts(f'Created {name} reports for branch managers.', 'Created reports for branch managers.'), name)
            self.assertEqual(added_facts(f'Created {name} reports.', f'Created {name.title()} reports.'), [], name)
        for word in ('Kept a vault of old forms.', 'Trained the chef team on orders.', 'Cut slack time in builds.'):
            self.assertEqual(added_facts(word, ''), [], word)

    def test_an_objective_claims_no_quality_the_person_did_not_state(self):
        # Seen 30 December 2026: "I create insightful reports and develop user-friendly pages", of two plain work lines.
        lines = ['Created reports for site visits.', 'Developed a returns page for store managers.']
        said = ('I am a junior DevOps Engineer with 2 years of experience. I create insightful reports for site visits and develop '
                'user-friendly pages for store managers. I am seeking a DevOps Engineer role where I can build on this work.')
        self.assertIn('claim no quality', ' '.join(problems(said, resume(lines, skills=['SQL']), 'DevOps Engineer', 2)))
        own = ['Created insightful reports for site visits.', 'Developed user-friendly pages for store managers.']
        self.assertNotIn('claim no quality', ' '.join(problems(said, resume(own, skills=['SQL']), 'DevOps Engineer', 2)))

    def test_rest_is_written_in_capitals_only_as_an_api_style(self):
        self.assertEqual(typed_small('Developed a rest api for slot booking.'), 'Developed a REST API for slot booking.')
        self.assertEqual(typed_small('Tested the rest of the screens'), 'Tested the rest of the screens')
        self.assertEqual(work_phrases(resume(['Developed a REST API for slot booking.'], skills=['Java'])), ['developing a REST API for slot booking'])

    def test_an_objective_never_names_a_product_typed_in_small_letters(self):
        person = resume(['Created google analytics reports for site visits.', 'Developed a returns page for store managers.',
                         'Added checks on late orders for the stock team.'], skills=['SQL'])
        said = ('I am a DevOps Engineer with 3 years of experience. My work includes creating google analytics reports for site visits '
                'and developing a returns page for store managers. I am seeking a DevOps Engineer role where I can build on this work.')
        self.assertIn('name no tools', ' '.join(problems(said, person, 'DevOps Engineer', 3)))
        text, _ = choose({}, person, 'DevOps Engineer', 3)
        self.assertNotIn('analytics', text.casefold())
        self.assertTrue(accepted(text, person, 'DevOps Engineer', 3))
        self.assertTrue(40 <= len(text.split()) <= 55 and text.startswith('I '))

    def test_a_complete_typed_line_gets_only_its_letters_changed(self):
        facts = normalize_facts(resume(['Moved vms to aws ec2 for the billing team.'], skills=['AWS']))
        self.assertEqual(facts['experience'][0]['bullets'], ['Moved VMs to AWS EC2 for the billing team.'])


if __name__ == '__main__':
    unittest.main()
