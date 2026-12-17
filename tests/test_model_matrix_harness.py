"""The model matrix (ci/model_matrix.py, run by hand on the laptop, not in CI) beside production (17 Dec 2026)."""
import importlib.util
import unittest
from pathlib import Path

from resume_bot import model_runtime as rt

HARNESS = Path(__file__).resolve().parents[1] / 'ci' / 'model_matrix.py'
SPEC = importlib.util.spec_from_file_location('model_matrix_harness', HARNESS)
matrix = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(matrix)


class Ports(unittest.TestCase):
    def test_the_scratch_servers_never_use_a_production_port(self):
        # The matrix ran its scratch server on 11441, the port of production's server for phi4:14b, so production
        # would have sent a phi4:14b resume to the matrix's server, with flash attention on, which phi4 cannot load.
        production = {rt.DEDICATED_PORT, rt.DEDICATED_PORT + 1, 11434}
        self.assertEqual({matrix.PORT, matrix.PORT + 1} & production, set())


class Skips(unittest.TestCase):
    KEYS = ['java-backend', 'qa-automation', 'dotnet']

    def row(self, key, status):
        return {'model': 'qwen3:8b', 'candidate': key, 'status': status}

    def test_a_timeout_on_a_later_job_skips_nothing(self):
        results = [self.row('java-backend', 'completed'), self.row('qa-automation', 'timeout')]
        self.assertIsNone(matrix.skip_reason(results, 'qwen3:8b', 'dotnet', self.KEYS[0], 2))

    def test_a_timeout_on_the_first_job_skips_the_others_of_that_model_only(self):
        results = [self.row('java-backend', 'timeout')]
        self.assertEqual(matrix.skip_reason(results, 'qwen3:8b', 'dotnet', self.KEYS[0], 2),
                         'Not run: its first job did not finish within 2 h.')
        self.assertIsNone(matrix.skip_reason(results, 'qwen3:8b', 'java-backend', self.KEYS[0], 2))
        self.assertIsNone(matrix.skip_reason(results, 'qwen3.5:9b', 'dotnet', self.KEYS[0], 2))
        self.assertIsNone(matrix.skip_reason(results, 'qwen3:8b', 'probe', 'probe', 2, probe=True))
