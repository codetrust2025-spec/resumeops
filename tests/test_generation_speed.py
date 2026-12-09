"""Time that resume generation spent waiting instead of working (production job, 9 Dec 2026)."""
import json
import re
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from resume_bot import pipeline, workflow
from resume_bot.generate import catalog_terms, named_tools

ROOT = Path(__file__).resolve().parents[1]


def reference_matched_terms(terms, text):
    """matched_terms as it was before its patterns were cached (the behaviour that must not change)."""
    normalized = ' '.join(text.split())
    found = []
    for term in terms:
        spellings = sorted({' '.join(t.split()) for t in [term, *workflow.ALIASES.get(term, [])]}, key=len,
                           reverse=True)
        body = '|'.join(re.escape(spelling) for spelling in spellings)
        pattern = re.compile(r'(?<![\w.#+])(?:' + body + r')s?(?:\s?v?\d+(?:\.\d+)*\+?)?(?![\w#+])', re.IGNORECASE)
        if pattern.search(normalized):
            found.append(term)
    return found


class WatcherWakeTests(unittest.TestCase):
    def test_a_hand_off_starts_the_next_scan_without_waiting_for_the_interval(self):
        # The dashboard hands an approved resume to the watcher by writing a job file into inbox-private. The
        # watcher looked only every 30 s: the production hand-off waited 21.7 s before its build started.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            inbox, private = root / 'inbox', root / 'inbox-private'
            inbox.mkdir()
            private.mkdir()
            scans = []

            def scan_once(folder, output, **kwargs):
                scans.append(Path(folder).name)
                if scans.count('inbox-private') == 2:
                    (inbox / pipeline.RESTART_FILE).write_text('stop', encoding='utf-8')
                return {}

            def hand_off():
                time.sleep(1.5)
                (private / 'private-job.json').write_text('{}', encoding='utf-8')

            with patch('resume_bot.pipeline._scan_once', side_effect=scan_once), \
                    patch('resume_bot.pipeline._write_health'):
                threading.Thread(target=hand_off, daemon=True).start()
                started = time.monotonic()
                pipeline.scan(inbox, root / 'output', ai=object(), automate=True, interval=30)
                elapsed = time.monotonic() - started
            self.assertEqual(scans, ['inbox', 'inbox-private', 'inbox', 'inbox-private'])
            self.assertLess(elapsed, 6, 'the hand-off waited for the end of the scan interval')

    def test_a_quiet_inbox_waits_for_the_interval(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            inbox = root / 'inbox'
            inbox.mkdir()
            (inbox / 'done.json').write_text('{}', encoding='utf-8')  # handled before: not a new arrival
            scans = []

            def scan_once(folder, output, **kwargs):
                scans.append(time.monotonic())
                if len(scans) == 2:
                    (inbox / pipeline.RESTART_FILE).write_text('stop', encoding='utf-8')
                return {}

            with patch('resume_bot.pipeline._scan_once', side_effect=scan_once), \
                    patch('resume_bot.pipeline._write_health'):
                pipeline.scan(inbox, root / 'output', ai=object(), automate=True, interval=10)
            self.assertGreaterEqual(scans[1] - scans[0], 9)


class TermMatchingTests(unittest.TestCase):
    def test_cached_matching_finds_exactly_what_the_uncached_patterns_found(self):
        workflow.load_roles()
        terms = list(dict.fromkeys([*named_tools(), *catalog_terms(), *workflow.ALIASES,
                                    *(a for aliases in workflow.ALIASES.values() for a in aliases),
                                    'Java', 'REST APIs', 'C#', 'C++', '.NET', 'Node.js', 'K8s', 'Spring Boot']))
        texts = []
        for name in ('examples/sample_candidate.json', 'tests/fixtures/java_backend_fictional.json'):
            facts = json.loads((ROOT / name).read_text(encoding='utf-8'))
            texts += [*facts['skills'], *(line for job in facts['experience'] for line in job['bullets'])]
        texts += ['Built REST APIs with Java 17,Spring Boot v3.2 and JAVA17 services.',
                  'Used node.js, NodeJS, React.js and reactjs with C# / C++ and .NET Core 8+',
                  'Deployed to K8s and \u212a8s clusters (Kelvin sign) with \u017fpring and \u0130ntegration tests',
                  'Wrote   SQL\nqueries\tand Kafka   Streams jobs; APIs, API, apis.', 'java', 'JAVA', '',
                  'Python3 Pythons']
        self.assertGreater(len(terms), 300)
        for text in texts:
            with self.subTest(text=text):
                self.assertEqual(workflow.matched_terms(terms, text), reference_matched_terms(terms, text))

    def test_an_objective_check_no_longer_recompiles_the_catalog(self):
        from resume_bot.ai_sections import objective_brief
        facts = json.loads((ROOT / 'tests/fixtures/java_backend_fictional.json').read_text(encoding='utf-8'))
        brief = objective_brief(facts, 'Java Backend Developer')
        text = (brief['opening'] + '. I aim to bring clear technical judgment and attention to quality to backend '
                'services. I am committed to writing careful code that helps colleagues. I value working with teams.')
        brief['check'](text)
        built = workflow._term_pattern.cache_info().misses
        started = time.perf_counter()
        for _ in range(20):
            brief['check'](text)
        self.assertEqual(workflow._term_pattern.cache_info().misses, built, 'a term pattern was built again')
        # About 13 ms per check before (every catalog pattern recompiled), under 3 ms after, on the RTX laptop.
        self.assertLess((time.perf_counter() - started) / 20, 0.008)


if __name__ == '__main__':
    unittest.main()
