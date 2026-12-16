"""The dashboard's model calls follow OLLAMA_URL, so checks never reach the Ollama that serves production.

ci/run_checks.py points OLLAMA_URL at a closed port because CI runs on the production PC. The dashboard's import
reader (behind the public form's AI prefill) named 127.0.0.1:11434 itself, so dashboard/check_intake.py sent its
upload to the production GPU there, and passed or failed by when the reading came back (it never came back on GitHub).
"""
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'dashboard'))


class DashboardOllamaUrl(unittest.TestCase):
    def test_import_reader_follows_ollama_url(self):
        from resume_dashboard import Workspace

        used = []
        reading = ('Kiran Example\nJava developer at Example Health Services Pvt Ltd, 2022 to 2025.\n' * 4).encode()
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {'OLLAMA_URL': 'http://127.0.0.1:9'}), \
                patch('resume_bot.ingest.extract_profile', lambda text, model, **_: used.append(model.url) or {}):
            Workspace(Path(temp), code_root=ROOT).draft('.txt', reading)
        self.assertEqual(used, ['http://127.0.0.1:9'])

    def test_no_dashboard_module_names_an_ollama_address(self):
        # The checks start their own fake model servers and pass those addresses on purpose (check_live.py).
        for path in sorted((ROOT / 'dashboard').glob('*.py')):
            if path.name.startswith('check_'):
                continue
            text = path.read_text(encoding='utf-8')
            self.assertIsNone(re.search(r'Ollama\([^)]*\burl\s*=', text), path.name)
            self.assertFalse(':11434' in text, f'{path.name} names the Ollama port')


if __name__ == '__main__':
    unittest.main()
