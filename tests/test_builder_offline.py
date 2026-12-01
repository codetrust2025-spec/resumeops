"""A waiting resume says when the resume builder is offline instead of holding the same queue place in silence.

Live, 27 Nov - 2 Dec 2026: the watcher was down and then ran different code from the dashboard, so nothing was
prepared, while My Resumes kept showing "Submission saved · 1 ahead in the queue"."""
import base64
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
from resume_dashboard import Workspace  # noqa: E402
from automation_jobs import AutomationJobs  # noqa: E402
from resume_bot.automation import CONSENT_VERSION  # noqa: E402

OWNER = 'a' * 64


class BuilderOfflineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.queue = AutomationJobs(Workspace(Path(self.temp.name), code_root=ROOT))
        text = 'Full name: Sample Candidate\nPhone: +91 9000000000\nSkills: Python, SQL'
        with patch.object(self.queue, 'start'):
            self.queue.enqueue(OWNER, {'consent': CONSENT_VERSION, 'role': 'Python Developer', 'documents': [
                {'extension': 'txt', 'document': base64.b64encode(text.encode()).decode()}]})

    def tearDown(self):
        self.temp.cleanup()

    def waiting(self, ready):
        with patch.object(self.queue.workspace, 'automation_ready', return_value=ready):
            [job] = self.queue.list(OWNER)
        return job

    def test_waiting_job_says_the_builder_is_offline(self):
        job = self.waiting(ready=False)
        self.assertEqual((job['status'], job['queue_ahead'], job['builder_offline']), ('queued', 0, True))

    def test_waiting_job_with_the_builder_online(self):
        self.assertIs(self.waiting(ready=True)['builder_offline'], False)


if __name__ == '__main__':
    unittest.main()
