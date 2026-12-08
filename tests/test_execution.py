import unittest
from unittest.mock import patch

from resume_bot.execution import Execution, observe, stage
from resume_bot.ollama import Ollama, OllamaBudgetError


class ExecutionTests(unittest.TestCase):
    def test_review_survives_restart_and_watcher_interruption_has_no_guessed_duration(self):
        wall, tick = [100.0], [2.0]
        clock = lambda: wall[0]
        monotonic = lambda: tick[0]
        first = Execution(clock=clock, monotonic=monotonic)
        first.start('confirmation', status='awaiting_confirmation')

        wall[0] = 500
        resumed = Execution(first.events, clock=clock, monotonic=monotonic)
        resumed.finish()
        self.assertEqual(resumed.events[0]['seconds'], 400)
        resumed.start('pdf')
        wall[0] = 2000
        watcher = Execution(resumed.events, clock=clock, monotonic=monotonic)
        watcher.finish('interrupted', 'Worker restarted.')
        watcher.start('pdf')
        tick[0] += 1.5
        watcher.finish()
        self.assertNotIn('ended', watcher.events[1])
        self.assertNotIn('seconds', watcher.events[1])
        self.assertEqual(watcher.events[2]['retries'], 1)
        self.assertEqual(watcher.events[2]['seconds'], 1.5)

    def test_measures_actual_model_requests_budget_retry_and_model_switch(self):
        tried = []

        def response(client, prompt, schema, on_progress, final_counters):
            tried.append(client.model)
            final_counters({'eval_duration': 700_000_000, 'prompt_eval_duration': 200_000_000,
                            'load_duration': 100_000_000, 'request_seconds': 1.0, 'num_ctx': client.num_ctx})
            if len(tried) == 1:
                raise OllamaBudgetError('context limit')
            return {'answer': 'fixture'}

        execution = Execution()
        with observe(execution), patch.object(Ollama, '_response', response), patch.object(Ollama, 'runtime', return_value=None):
            stage('draft')
            Ollama('model-a', num_ctx=2048)._generate_unlimited('prompt')
            stage('experience')
            Ollama('model-b', num_ctx=2048)._generate_unlimited('prompt')
            execution.finish()
        self.assertEqual(tried, ['model-a', 'model-a', 'model-b'])
        draft, work = execution.events
        self.assertEqual(draft['ai_requests'], 2)
        self.assertEqual(draft['ai_retries'], 1)
        self.assertEqual(draft['models']['model-a']['failed_requests'], 1)
        self.assertAlmostEqual(draft['models']['model-a']['inference_seconds'], 1.8)
        self.assertEqual(work['models']['model-b']['switches'], 1)
        self.assertAlmostEqual(work['models']['model-b']['switch_load_seconds'], 0.1)
