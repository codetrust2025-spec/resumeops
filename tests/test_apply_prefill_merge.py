"""The public form's later reading of an upload completes the entries the form has and adds only the ones it lacks.

The AI reading (dashboard/apply.js, fill with onlyEmpty) arrives after the quick reading, often after the candidate has
typed. It matched an entry on its first two fields, so a typed job title made every job look new: both jobs appeared
twice and the untitled copies blocked the application ("Job 3: enter job title"). These cases run the form's own code.
"""
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'dashboard'))
sys.path.insert(0, str(ROOT / 'tests'))
from test_extraction_recovery import browser_or_skip  # noqa: E402

JOBS, SCHOOLS, PROJECTS = 'work_experience', 'education', 'projects'
CASES = [
    ('a typed job title keeps the job one entry',
     {JOBS: [{'company': 'Example Health Services Pvt Ltd', 'position': 'Software Engineer'},
             {'company': 'Demo Software Pvt Ltd', 'position': 'Associate Engineer'}]},
     {JOBS: [{'company': 'Example Health Services Pvt Ltd', 'position': ''},
             {'company': 'Demo Software Pvt Ltd', 'position': ''}]},
     JOBS, ('company', 'position'), [('Example Health Services Pvt Ltd', 'Software Engineer'),
                                     ('Demo Software Pvt Ltd', 'Associate Engineer')]),
    ('empty fields are filled, typed ones kept (case and punctuation aside)',
     {JOBS: [{'company': 'Demo Software Pvt Ltd', 'position': 'Lead', 'start': ''}]},
     {JOBS: [{'company': 'demo software pvt. ltd.', 'position': 'Developer', 'start': 'Mar 2021'}]},
     JOBS, ('position', 'start'), [('Lead', 'Mar 2021')]),
    ('two jobs at one employer stay two, each completed by its own reading',
     {JOBS: [{'company': 'Example Ltd', 'position': 'Engineer', 'start': 'Jan 2020'},
             {'company': 'Example Ltd', 'position': 'Senior Engineer', 'start': 'Jan 2022'}]},
     {JOBS: [{'company': 'Example Ltd', 'start': 'Jan 2022', 'responsibilities': 'Led the API team.'},
             {'company': 'Example Ltd', 'start': 'Jan 2020', 'responsibilities': 'Built the API.'}]},
     JOBS, ('position', 'responsibilities'), [('Engineer', 'Built the API.'), ('Senior Engineer', 'Led the API team.')]),
    ('an employer the form lacks is added',
     {JOBS: [{'company': 'Example Ltd', 'position': 'Developer'}]},
     {JOBS: [{'company': 'Example Ltd'}, {'company': 'Demo Ltd', 'position': 'Tester'}]},
     JOBS, ('company', 'position'), [('Example Ltd', 'Developer'), ('Demo Ltd', 'Tester')]),
    ('a job without an employer is the same only when it says the same',
     {JOBS: [{'company': '', 'position': 'Intern', 'start': '2019'}]},
     {JOBS: [{'position': 'Intern', 'start': '2019'}, {'position': 'Trainee'}]},
     JOBS, ('position',), [('Intern',), ('Trainee',)]),
    ('the same degree with its institution written differently is one entry',
     {SCHOOLS: [{'degree': 'B.Tech', 'university': 'Example College, Bengaluru', 'graduation_year': ''}]},
     {SCHOOLS: [{'degree': 'B.Tech', 'university': 'Example College', 'graduation_year': '2015'}]},
     SCHOOLS, ('university', 'graduation_year'), [('Example College, Bengaluru', '2015')]),
    ('a second degree at the same institution is added',
     {SCHOOLS: [{'degree': 'B.Tech', 'university': 'Example College'}]},
     {SCHOOLS: [{'degree': 'M.Tech', 'university': 'Example College'},
                {'degree': 'B.Tech', 'university': 'Example College'}]},
     SCHOOLS, ('degree',), [('B.Tech',), ('M.Tech',)]),
    ('a project is matched by its name, accents and case aside',
     {PROJECTS: [{'name': 'Clínica Booking API', 'stack': 'Java'}]},
     {PROJECTS: [{'name': 'CLÍNICA BOOKING API', 'stack': 'Spring Boot', 'description': 'Booking endpoints.'}]},
     PROJECTS, ('stack', 'description'), [('Java', 'Booking endpoints.')]),
]


class ApplyPrefillMerge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from resume_dashboard import DashboardServer, Workspace, handler
        cls.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        workspace = Workspace(Path(cls.temp.name), code_root=ROOT)
        cls.server = DashboardServer(('127.0.0.1', 0), handler(workspace, '', 't'))
        cls.origin = f'http://127.0.0.1:{cls.server.server_port}'
        cls.server.RequestHandlerClass = handler(workspace, cls.origin, 't', automation_first=True)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.RequestHandlerClass.stop_imports()
        cls.server.server_close()
        cls.temp.cleanup()

    def test_later_reading_merges_into_the_entries_the_form_has(self):
        playwright, browser = browser_or_skip(self)
        self.addCleanup(playwright.stop)
        self.addCleanup(browser.close)
        page = browser.new_page()
        page.goto(self.origin + '/apply')
        page.wait_for_function('typeof fill === "function" && document.querySelector("[data-list=work_experience] *")')
        # The first reading replaces the blank entry the form starts with.
        page.evaluate('fill({work_experience: [{company: "Example Ltd", start: "2020"}]}, true)')
        self.assertEqual(page.evaluate('document.querySelector("[data-list=work_experience]").children.length'), 1)
        for name, typed, reading, kind, keys, expected in CASES:
            with self.subTest(name):
                rows = page.evaluate('''([typed, reading, kind]) => {
                    for (const list of Object.keys(LISTS)) {
                        form.querySelector(`[data-list="${list}"]`).replaceChildren();
                        addRow(list);
                    }
                    fill(typed);
                    fill(reading, true);
                    return rowsOf(kind);
                }''', [typed, reading, kind])
                self.assertEqual([tuple(row[key] for key in keys) for row in rows], expected)


if __name__ == '__main__':
    unittest.main()
