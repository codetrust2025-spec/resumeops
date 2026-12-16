import unittest
from threading import Event
from unittest.mock import patch

from resume_bot.execution import Execution, observe, stage
from resume_bot.ollama import Ollama, OllamaBudgetError


class ExecutionTests(unittest.TestCase):
    def test_in_flight_placement_and_device_samples_survive_until_final_counters(self):
        placement = {'model': 'model-a', 'size': 1000, 'size_vram': 700, 'gpu_percent': 70}
        cpu = dict(placement, size_vram=0, gpu_percent=0)
        gpu = {'index': 0, 'utilization': 91, 'memory_mib': 5210, 'capacity_mib': 8188}
        snapshots, seen = {}, Event()

        def save(events):
            row = events[-1]
            request = row.get('ai_request')
            if request and 'checked' in request:
                snapshots.setdefault(request['state'], row)
                if len(snapshots) == 4:
                    seen.set()

        def response(client, prompt, schema, on_progress, final_counters):
            self.assertTrue(seen.wait(3), snapshots)
            final_counters({'eval_duration': 700_000_000, 'prompt_eval_duration': 200_000_000,
                            'load_duration': 100_000_000})
            return {'answer': 'fixture'}

        states = iter([None, placement, OSError('Ollama temporarily unavailable')])
        devices = iter([[], [gpu]])

        def sample(timeout):
            value = next(states, cpu)
            if isinstance(value, OSError):
                raise value
            return value

        execution = Execution(save=save)
        with (observe(execution), patch.object(Ollama, '_response', response),
              patch.object(Ollama, '_placement', side_effect=sample),
              patch('resume_bot.ollama._gpu_devices', side_effect=lambda url: next(devices, [])),
              patch('resume_bot.ollama.GPU_SAMPLE_INTERVAL', 0.02)):
            stage('draft')
            self.assertEqual(Ollama('model-a')._generate_unlimited('prompt'), {'answer': 'fixture'})
        self.assertEqual(list(snapshots), ['loading', 'gpu', 'unavailable', 'cpu'])
        measured = snapshots['gpu']['models']['model-a']
        self.assertNotIn('inference_seconds', measured)
        self.assertEqual(measured['gpu_samples'], [gpu])
        self.assertEqual(measured['placement']['gpu_percent'], 70)
        missing = snapshots['unavailable']['models']['model-a']
        self.assertEqual(missing['gpu_sampled_at'], measured['gpu_sampled_at'])
        self.assertEqual(missing['placement'], measured['placement'])
        final = execution.events[-1]
        self.assertNotIn('ai_request', final)
        self.assertEqual(final['models']['model-a']['gpu_samples'], [gpu])
        self.assertEqual(final['models']['model-a']['placement']['gpu_percent'], 0)
        self.assertAlmostEqual(final['models']['model-a']['inference_seconds'], 0.9)

    def test_slow_telemetry_does_not_delay_generation_or_publish_after_completion(self):
        polling, release = Event(), Event()

        def placement(timeout):
            polling.set()
            release.wait(5)
            return {'model': 'model-a', 'size': 1, 'size_vram': 1, 'gpu_percent': 100}

        def response(client, prompt, schema, on_progress, final_counters):
            self.assertTrue(polling.wait(3))
            return {'answer': 'fixture'}

        execution = Execution()
        try:
            with (observe(execution), patch.object(Ollama, '_placement', side_effect=placement),
                  patch.object(Ollama, '_response', response)):
                stage('draft')
                self.assertEqual(Ollama('model-a')._generate_unlimited('prompt'), {'answer': 'fixture'})
                self.assertNotIn('ai_request', execution.events[-1])
                self.assertLess(execution.events[-1]['models']['model-a']['request_seconds'], 3)
        finally:
            release.set()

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
