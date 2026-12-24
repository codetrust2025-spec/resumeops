"""The per-model runtime (resume_bot/model_runtime.py) against loopback stand-ins; no real Ollama or GPU is used."""
import importlib.util
import json
import os
import socket
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from resume_bot import model_runtime as rt
from resume_bot.model_settings import ModelSettings
from resume_bot.ollama import Ollama, OllamaMemoryError, OllamaUnavailableError

MiB = rt.MiB
GiB = rt.GiB
LAYER = 64 * MiB  # one synthetic layer of weights (F16, 32 Mi elements)


def show(layers=8, thinking=True, extra=None):
    tensors = [{'name': f'blk.{index}.ffn_up.weight', 'type': 'F16', 'shape': [4096, 8192]} for index in range(layers)]
    tensors += [{'name': 'token_embd.weight', 'type': 'Q8_0', 'shape': [512, 32000]},
                {'name': 'output.weight', 'type': 'F16', 'shape': [512, 32000]}]
    info = {'general.architecture': 'demo', 'demo.block_count': layers, 'demo.attention.head_count': 8,
            'demo.attention.head_count_kv': 2, 'demo.embedding_length': 1024, **(extra or {})}
    return {'model_info': info, 'tensors': tensors, 'details': {'parameter_size': '1B', 'quantization_level': 'F16'},
            'capabilities': ['completion', 'thinking'] if thinking else ['completion']}


class Fake:
    """A stand-in Ollama server: records each /api/generate body."""

    def __init__(self, test, models=('qwen3:8b',), loaded=(), fail=None):
        self.models, self.loaded, self.fail, self.crash = list(models), list(loaded), fail, None
        self.bodies = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, data, status=200):
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

            def do_GET(self):
                if self.path == '/api/version':
                    return self.reply({'version': '0.40.19'})
                if self.path == '/api/tags':
                    return self.reply({'models': [{'name': name, 'size': 8 * LAYER, 'digest': 'd' * 64}
                                                  for name in fake.models]})
                if self.path == '/api/ps':
                    return self.reply({'models': fake.loaded})
                self.reply({}, 404)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                if self.path == '/api/show':
                    return self.reply(show(thinking=body['model'] != 'phi4:14b'))
                if self.path == '/api/generate':
                    fake.bodies.append(body)
                    if 'prompt' not in body:
                        fake.loaded = []
                        return self.reply({'done': True})
                    if fake.crash and fake.crash(body):
                        return self.reply({'error': 'llama-server process has terminated: exit status 0xc0000409'}, 500)
                    if fake.fail and fake.fail(body):
                        return self.reply({'error': 'llama runner: CUDA error: out of memory'}, 500)
                    fake.loaded = [{'name': body['model'], 'size': 6 * LAYER, 'size_vram': 2 * LAYER,
                                    'context_length': body['options']['num_ctx'], 'digest': 'd' * 64}]
                    final = {'model': body['model'], 'done': True, 'eval_count': 40, 'eval_duration': 8e9,
                             'prompt_eval_count': 200, 'prompt_eval_duration': 4e9, 'load_duration': 9e9}
                    if body.get('stream'):
                        self.send_response(200)
                        self.end_headers()
                        for piece in ('{"ok"', ': true}'):
                            self.wfile.write(json.dumps({'model': body['model'], 'response': piece}).encode() + b'\n')
                        self.wfile.write(json.dumps({**final, 'response': ''}).encode() + b'\n')
                        return
                    return self.reply({**final, 'response': '{"ok": true}'})
                self.reply({}, 404)

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        test.addCleanup(self.server.server_close)
        test.addCleanup(self.server.shutdown)
        self.url = f'http://127.0.0.1:{self.server.server_port}'


def memory_priority(pid):
    """A process's memory priority (Windows): 5 is normal, 1 very low."""
    import ctypes
    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    try:
        value = ctypes.c_ulong(0)
        kernel.GetProcessInformation(handle, 0, ctypes.byref(value), ctypes.sizeof(value))
        return value.value
    finally:
        kernel.CloseHandle(handle)


class Machine:
    """Fixed GPU and memory readings instead of the real machine's."""

    def __init__(self, test, gpu=(8 * GiB, 512 * MiB), commit=12 * GiB, ram=4 * GiB):
        self.gpu, self.commit, self.ram = gpu, commit, ram
        test.enterContext(patch.object(rt, 'gpu_memory', lambda: self.gpu))
        test.enterContext(patch.object(rt, 'system_memory', lambda: {
            'ram_total': 16 * GiB, 'ram_available': self.ram, 'commit_limit': 34 * GiB,
            'commit_available': self.commit}))


class LayoutTests(unittest.TestCase):
    def test_layers_fill_the_budget_from_the_last_layer_and_cpu_only_needs_no_vram(self):
        shape = rt.layout(show())
        self.assertEqual((shape['layers'], shape['vocab'], shape['thinking']), (8, 32000, True))
        self.assertEqual(shape['blocks'], [LAYER] * 8)
        kv = 2 * (128 + 128) * rt.KV_BYTES * 8192
        base = rt.CUDA_CONTEXT + 384 * MiB + 32000 * 256 * 4
        self.assertEqual(rt.plan_placement(shape, 8192, 0)['num_gpu'], 0)
        self.assertEqual(rt.plan_placement(shape, 8192, 0)['vram_bytes'], 0)
        three = rt.plan_placement(shape, 8192, base + 3 * (LAYER + kv) + 1)
        self.assertEqual((three['gpu_layers'], three['num_gpu']), (3, 3))
        self.assertEqual(three['gpu_weight_bytes'], 3 * LAYER)
        whole = rt.plan_placement(shape, 8192, 4 * GiB)
        self.assertEqual((whole['gpu_layers'], whole['num_gpu']), (8, 9))  # the output layer too
        self.assertEqual(rt.plan_placement(shape, 8192, 4 * GiB, max_layers=2)['num_gpu'], 2)
        # The CPU side commits the context cache of its layers, more when fewer layers are on the GPU.
        self.assertGreater(rt.plan_placement(shape, 8192, 0)['commit_bytes'], three['commit_bytes'])

    def test_hybrid_and_sliding_window_layers_hold_less_context(self):
        full = rt.layout(show())
        hybrid = rt.layout(show(extra={'demo.full_attention_interval': 4}))
        windowed = rt.layout(show(extra={'demo.attention.sliding_window': 512,
                                         'demo.attention.sliding_window_pattern': [True, True, True, False] * 2}))
        totals = [rt.plan_placement(item, 16384, 0)['kv_bytes'] for item in (full, hybrid, windowed)]
        self.assertGreater(totals[0], totals[1])
        self.assertGreater(totals[0], totals[2])
        self.assertEqual([entry[0] for entry in hybrid['kv'][:4]], ['state', 'state', 'state', 'full'])
        self.assertEqual([entry[0] for entry in windowed['kv'][:4]], ['window', 'window', 'window', 'full'])


class RoutingTests(unittest.TestCase):
    def test_the_default_model_stays_on_the_shared_service_and_tests_never_start_a_server(self):
        with patch.dict(os.environ, {'OLLAMA_URL': '', 'RESUMEOPS_OLLAMA_PORT': ''}):
            os.environ.pop('OLLAMA_URL')
            os.environ.pop('RESUMEOPS_OLLAMA_PORT')
            self.assertTrue(rt.dedicated_enabled())
            self.assertEqual(rt.endpoint('qwen2.5:7b'), 'http://127.0.0.1:11434')
            self.assertEqual(rt.endpoint('qwen3:8b'), 'http://127.0.0.1:11440')
            with tempfile.TemporaryDirectory() as root:
                self.assertIsNone(ModelSettings(root).client('qwen2.5:7b').profile)
                self.assertEqual(ModelSettings(root).client('qwen3:8b').url, 'http://127.0.0.1:11440')
        for url in ('http://127.0.0.1:9', 'http://gpu.example.test:11434'):
            with patch.dict(os.environ, {'OLLAMA_URL': url}), tempfile.TemporaryDirectory() as root:
                self.assertFalse(rt.dedicated_enabled())
                client = ModelSettings(root).client('qwen3:8b')
                self.assertEqual((client.url, client.profile), (url, None))
        with patch.dict(os.environ, {'RESUMEOPS_OLLAMA_DEDICATED': '0'}):
            self.assertFalse(rt.dedicated_enabled())

    def test_the_ci_runner_names_no_production_server(self):
        path = Path(__file__).resolve().parents[1] / 'ci' / 'run_checks.py'
        spec = importlib.util.spec_from_file_location('run_checks_environment', path)
        with patch.dict(os.environ, {'OLLAMA_URL': '', 'RESUMEOPS_OLLAMA_PORT': ''}):
            spec.loader.exec_module(importlib.util.module_from_spec(spec))
            named = {rt.shared_url(), *rt.dedicated_urls()}
        self.assertEqual(named, {'http://127.0.0.1:9', 'http://127.0.0.1:10'})

    def test_the_catalog_is_the_eleven_requested_models(self):
        self.assertEqual([spec.name for spec in rt.CATALOG], [
            'qwen2.5:7b', 'gemma4:26b-a4b-it-qat', 'qwen3:30b-a3b-instruct-2507-q4_K_M', 'gemma4:31b-it-qat',
            'qwen3.6:27b-q4_K_M', 'qwen3:14b', 'phi4:14b', 'qwen3:8b', 'granite4.1:8b', 'qwen3.5:9b',
            'mistral-small3.2:24b'])
        self.assertTrue(all(spec.download_bytes < 20e9 for spec in rt.CATALOG))


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.shared = Fake(self)
        self.dedicated = Fake(self)
        self.enterContext(patch.dict(os.environ, {'OLLAMA_URL': self.shared.url,
                                                  'RESUMEOPS_GPU_GATE': str(self.root / 'gpu')}))
        # A request first unloads the model on every other ResumeOps server. Without this line those are production's
        # own: a local run told 11440 to unload the model that was writing a real resume (21 Dec 2026).
        self.enterContext(patch.object(rt, 'dedicated_urls', return_value=[self.dedicated.url]))
        self.machine = Machine(self)

    def profile(self, model='qwen3:8b'):
        server = rt.DedicatedServer(self.root, self.dedicated.url, spawn=lambda: None, start_seconds=1)
        rt.Profile._shapes.clear()
        rt.Profile._plans.clear()
        return rt.Profile(model, self.root, url=self.dedicated.url, server=server)

    def test_vram_is_reserved_for_the_shared_model_unless_it_is_resident(self):
        profile = self.profile()
        idle = profile.placement(8192)
        self.assertEqual(idle['budget_bytes'], 8 * GiB - 512 * MiB - rt.SHARED_RESERVE - rt.VRAM_MARGIN)
        self.shared.loaded = [{'name': 'qwen2.5:7b', 'size': 5 * GiB, 'size_vram': 5 * GiB}]
        self.machine.gpu = (8 * GiB, 5 * GiB + 512 * MiB)
        busy = profile.placement(8192)
        self.assertEqual(busy['budget_bytes'], 8 * GiB - 5 * GiB - 512 * MiB - rt.SHARED_RESERVE + 5 * GiB
                         - rt.VRAM_MARGIN)
        self.machine.gpu = None
        self.assertEqual(profile.placement(8192)['mode'], 'cpu')

    def test_a_request_asks_only_the_stand_in_servers(self):
        ask, others = rt._json, []

        def guarded(url, *args, **kwargs):
            if url.startswith((self.shared.url + '/', self.dedicated.url + '/')):
                return ask(url, *args, **kwargs)
            others.append(url)  # never forwarded: it could be a real server
            return {'models': [{'name': 'gemma4:31b-it-qat', 'size': LAYER, 'size_vram': LAYER}]}

        with patch.object(rt, '_json', guarded):
            self.assertEqual(Ollama('qwen3:8b', profile=self.profile()).generate('Synthetic prompt.'), {'ok': True})
        self.assertEqual(others, [])

    def test_requests_carry_the_plan_and_learn_the_measured_speed(self):
        client = Ollama('qwen3:8b', profile=self.profile())
        phases = []
        self.assertEqual(client.generate('Synthetic prompt.', on_progress=lambda m: phases.append(m['phase'])),
                         {'ok': True})
        body = self.dedicated.bodies[-1]
        self.assertEqual(body['model'], 'qwen3:8b')
        self.assertIs(body['think'], False)
        self.assertEqual(body['keep_alive'], '5m')
        options = body['options']
        self.assertTrue(options['use_mmap'])
        self.assertEqual(options['num_gpu'], client.profile.last['num_gpu'])
        self.assertGreater(options['num_gpu'], 0)
        self.assertEqual(options['num_thread'], rt._threads())
        self.assertEqual((options['temperature'], options['num_ctx']), (0, 8192))
        self.assertEqual(phases[0], 'waiting')
        stats = client.profile.stats()
        self.assertEqual((stats['eval_tps'], stats['prompt_tps'], stats['load_seconds']), (5.0, 50.0, 9.0))
        self.assertEqual(self.shared.bodies, [])  # the shared service is never asked to generate
        rt.release(client)
        self.assertEqual(self.dedicated.bodies[-1], {'model': 'qwen3:8b', 'keep_alive': 0})

    def test_a_model_without_thinking_gets_no_think_field_and_copies_keep_the_runtime(self):
        from resume_bot import ai_sections, ingest

        client = Ollama('phi4:14b', profile=self.profile('phi4:14b'))
        client.generate('Synthetic prompt.')
        self.assertNotIn('think', self.dedicated.bodies[-1])
        for copy in (client.derive(max_tokens=99), ai_sections._bounded(client),
                     ingest._extraction_budget(client, 'x' * (ingest.LONG_EXTRACTION_CHARS + 1))):
            self.assertIs(copy.profile, client.profile)
            self.assertEqual((copy.model, copy.url), ('phi4:14b', self.dedicated.url))

    def test_out_of_memory_loads_retry_with_fewer_gpu_layers_never_another_model(self):
        self.dedicated.fail = lambda body: body['options']['num_gpu'] > 1
        client = Ollama('qwen3:8b', profile=self.profile())
        self.assertEqual(client.generate('Synthetic prompt.'), {'ok': True})
        layers = [body['options']['num_gpu'] for body in self.dedicated.bodies]
        self.assertGreater(layers[0], 1)
        self.assertLessEqual(layers[-1], 1)
        self.assertEqual(layers, sorted(layers, reverse=True))
        self.assertEqual({body['model'] for body in self.dedicated.bodies}, {'qwen3:8b'})
        self.dedicated.fail = lambda body: True
        self.dedicated.bodies.clear()
        with self.assertRaisesRegex(OllamaMemoryError, 'could not load even on the CPU'):
            Ollama('qwen3:8b', profile=self.profile()).generate('Synthetic prompt.')
        self.assertEqual(self.dedicated.bodies[-1]['options']['num_gpu'], 0)

    def test_a_runner_that_stops_while_loading_fails_the_job_and_is_shown_until_it_loads(self):
        # phi4:14b stops in Ollama 0.40.19's llama-server on any settings (December 2026): no retry with other
        # layers, no other model, and the model list says so.
        self.dedicated.crash = lambda body: True
        with self.assertRaisesRegex(OllamaUnavailableError, 'terminated'):
            Ollama('qwen3:8b', profile=self.profile()).generate('Synthetic prompt.')
        self.assertEqual(len(self.dedicated.bodies), 1)
        self.assertIn('0xc0000409', self.profile().stats()['load_error'])
        self.dedicated.crash = None
        Ollama('qwen3:8b', profile=self.profile()).generate('Synthetic prompt.')
        self.assertIsNone(self.profile().stats()['load_error'])

    @unittest.skipUnless(os.name == 'nt', 'memory priorities are read on the Windows host only')
    def test_a_runner_keeps_normal_memory_priority(self):
        # 17 Dec 2026: at very low memory priority qwen3:8b's memory-mapped weights were reused first and read from
        # disk again for every token (0.16 tokens/s; 6.5 at normal priority).
        import subprocess
        import sys
        script = ('import subprocess, sys, time; '
                  'subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"]); time.sleep(60)')
        parent = subprocess.Popen([sys.executable, '-c', script])
        self.addCleanup(subprocess.run, ['taskkill', '/PID', str(parent.pid), '/T', '/F'], capture_output=True)
        deadline = time.monotonic() + 20
        while not rt._children(parent.pid) and time.monotonic() < deadline:
            time.sleep(0.2)
        runner = rt._children(parent.pid)[0][0]
        server = rt.DedicatedServer(self.root, self.dedicated.url, spawn=lambda: None, start_seconds=1)
        server.pid = lambda: parent.pid  # the stand-in server's "runner" is that child process
        rt.Profile._plans.clear()
        Ollama('qwen3:8b', profile=rt.Profile('qwen3:8b', self.root, url=self.dedicated.url, server=server)) \
            .generate('Synthetic prompt.')
        time.sleep(3)  # longer than the removed watcher's polling interval
        self.assertEqual(memory_priority(runner), 5)  # MEMORY_PRIORITY_NORMAL

    def test_a_load_that_could_exhaust_memory_is_refused_with_the_fix(self):
        self.machine.commit = 1 * GiB
        with self.assertRaisesRegex(OllamaMemoryError, 'page file') as caught:
            Ollama('qwen3:8b', profile=self.profile()).generate('Synthetic prompt.')
        self.assertIsInstance(caught.exception, OllamaUnavailableError)
        self.assertEqual(self.dedicated.bodies, [])

    def test_timeouts_grow_with_slow_models_down_to_the_speed_a_resume_needs(self):
        from resume_bot.ollama import MIN_PROMPT_TOKENS_PER_SECOND, MIN_TOKENS_PER_SECOND
        profile = self.profile()
        self.assertGreaterEqual(profile.request(8192, 3000, 4096, 240, 600)['timeout'], 240)
        limits = {}
        for name, stats in (('fast', {'eval_tps': 8.0, 'prompt_tps': 200.0}), ('slow', {'eval_tps': 2.0, 'prompt_tps': 20.0}),
                            # measured while the model was read from disk (mistral-small3.2:24b, 23 Dec 2026)
                            ('crawl', {'eval_tps': 0.031, 'prompt_tps': 0.98})):
            profile._save_stats({**stats, 'load_seconds': 600})
            rt.Profile._plans.clear()
            limits[name] = profile.request(8192, 3000, 4096, 240, 600)
        self.assertGreater(limits['slow']['timeout'], limits['fast']['timeout'])
        self.assertGreater(limits['slow']['deadline'], limits['fast']['deadline'])
        first_token = 2 * 600 + 3 * 3000 / MIN_PROMPT_TOKENS_PER_SECOND + 300
        self.assertEqual(limits['crawl']['timeout'], first_token)
        self.assertEqual(limits['crawl']['deadline'], first_token + 3 * 4096 / MIN_TOKENS_PER_SECOND,
                         'never the 12 hours its measured speed asked for')

    def test_the_catalog_reports_installation_placement_and_memory(self):
        self.shared.models = ['qwen2.5:7b', 'qwen3:8b']
        with patch.object(rt, 'dedicated_enabled', return_value=True), \
                patch.object(rt, 'dedicated_url', return_value=self.dedicated.url):
            rt.Profile._shapes.clear()
            report = ModelSettings(self.root, url=self.shared.url).catalog()
        models = {item['name']: item for item in report['models']}
        self.assertEqual(len(models), 19)  # with the 8 free cloud models
        self.assertEqual(models['groq/openai/gpt-oss-120b']['availability']['mode'], 'cloud')  # nothing loads here
        self.assertEqual(models['qwen2.5:7b']['availability']['mode'], 'shared')
        self.assertEqual(models['qwen3:8b']['server'], 'resumeops')
        self.assertIn(models['qwen3:8b']['availability']['mode'], ('gpu', 'hybrid'))
        self.assertTrue(models['qwen3:8b']['availability']['memory_ok'])
        self.assertFalse(models['phi4:14b']['installed'])
        self.assertNotIn('availability', models['phi4:14b'])
        self.assertTrue(report['dedicated']['running'])


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_the_server_starts_once_under_the_lock(self):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            port = probe.getsockname()[1]
        started = []

        def spawn():
            started.append(1)

            class Version(BaseHTTPRequestHandler):
                def log_message(self, *args):
                    pass

                def do_GET(self):
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b'{"version": "0.40.19"}')

            server = ThreadingHTTPServer(('127.0.0.1', port), Version)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)

        servers = [rt.DedicatedServer(self.root, f'http://127.0.0.1:{port}', spawn=spawn, start_seconds=10)
                   for _ in range(3)]
        threads = [threading.Thread(target=server.ensure) for server in servers]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(started, [1])
        self.assertTrue(servers[0].running())

    def test_a_server_that_does_not_answer_is_reported(self):
        server = rt.DedicatedServer(self.root, 'http://127.0.0.1:9', spawn=lambda: None, start_seconds=1)
        with self.assertRaisesRegex(OllamaUnavailableError, 'did not start'):
            server.ensure()

    def test_the_server_process_never_prunes_and_keeps_one_model(self):
        captured = {}

        class Popen:
            def __init__(self, command, **kwargs):
                captured.update(command=command, **kwargs)

        with patch.dict(os.environ, {'RESUMEOPS_OLLAMA_EXE': r'C:\Ollama\ollama.exe', 'OLLAMA_ORIGINS': '*'}), \
                patch.object(rt.subprocess, 'Popen', Popen):
            rt.DedicatedServer(self.root, 'http://127.0.0.1:11440')._spawn()
        env = captured['env']
        self.assertEqual(captured['command'], [r'C:\Ollama\ollama.exe', 'serve'])
        self.assertEqual((env['OLLAMA_HOST'], env['OLLAMA_NOPRUNE'], env['OLLAMA_MAX_LOADED_MODELS'],
                          env['OLLAMA_NUM_PARALLEL']), ('127.0.0.1:11440', '1', '1', '1'))
        self.assertNotIn('OLLAMA_ORIGINS', env)
        if os.name == 'nt':
            self.assertTrue(captured['creationflags'] & 0x00004000)  # below normal priority
        self.assertTrue((self.root / 'logs').is_dir())



def stopped_port():
    """A port pair nobody listens on, as the two ResumeOps servers are while the default model is in use."""
    while True:
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            port = probe.getsockname()[1]
        with socket.socket() as probe:
            probe.settimeout(0.25)
            if port < 65535 and probe.connect_ex(('127.0.0.1', port + 1)) != 0:
                return port


class ModelListTests(unittest.TestCase):
    """The model list (GET /api/ollama-model) took 7 to 10 s on the laptop, every 30 s while a page showed it: it asked
    the two stopped ResumeOps servers five times, and Windows answers a connection to a stopped local port only after
    about 2 s of retries (December 2026)."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.shared = Fake(self, models=('qwen2.5:7b', 'qwen3:8b'))
        self.port = stopped_port()
        self.enterContext(patch.dict(os.environ, {'OLLAMA_URL': self.shared.url,
                                                  'RESUMEOPS_OLLAMA_PORT': str(self.port),
                                                  'RESUMEOPS_GPU_GATE': str(self.root / 'gpu')}))
        self.enterContext(patch.object(rt, 'dedicated_enabled', return_value=True))
        Machine(self)
        rt.Profile._shapes.clear()
        rt.Profile._plans.clear()

    def test_a_stopped_resumeops_server_is_never_asked(self):
        asked = []
        resident, version = rt.resident, rt._json

        def recording_resident(url, timeout=3):
            asked.append(url)
            return resident(url, timeout)

        def recording_json(url, body=None, timeout=10):
            asked.append(url)
            return version(url, body, timeout)

        with patch.object(rt, 'resident', recording_resident), patch.object(rt, '_json', recording_json):
            settings = ModelSettings(self.root, url=self.shared.url)
            self.assertEqual([item['name'] for item in settings.loaded()], [])
            report = settings.catalog()
        self.assertFalse(report['dedicated']['running'])
        self.assertEqual(sorted({url.rsplit(':', 1)[-1].split('/')[0] for url in asked}),
                         [str(self.shared.server.server_port)])

    def test_the_model_list_answers_at_once_when_the_resumeops_servers_are_stopped(self):
        settings = ModelSettings(self.root, url=self.shared.url)
        started = time.monotonic()
        settings.loaded()
        report = settings.catalog()
        self.assertLess(time.monotonic() - started, 1.5)
        models = {item['name']: item for item in report['models']}
        self.assertTrue(models['qwen3:8b']['installed'])
        self.assertIsNone(models['qwen3:8b']['loaded'])

    def test_a_running_resumeops_server_is_still_read(self):
        dedicated = Fake(self, models=('qwen3:8b',))
        dedicated.loaded = [{'name': 'qwen3:8b', 'size': 6 * LAYER, 'size_vram': 2 * LAYER, 'context_length': 8192,
                             'digest': 'd' * 64}]
        self.assertTrue(rt.accepting(dedicated.url))
        self.assertFalse(rt.accepting(f'http://127.0.0.1:{self.port}'))
        with patch.dict(os.environ, {'RESUMEOPS_OLLAMA_PORT': str(dedicated.server.server_port)}):
            settings = ModelSettings(self.root, url=self.shared.url)
            self.assertEqual([(item['name'], item['server']) for item in settings.loaded()], [('qwen3:8b', 'resumeops')])
            report = settings.catalog()
        self.assertTrue(report['dedicated']['running'])
        self.assertEqual({item['name']: item['loaded'] for item in report['models']}['qwen3:8b'],
                         {'vram_bytes': 2 * LAYER, 'bytes': 6 * LAYER})


class FlashAttentionTests(unittest.TestCase):
    """phi4:14b stops in Ollama 0.40.19's llama-server with flash attention on, on any placement (December 2026)."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.shared = Fake(self)
        self.enterContext(patch.dict(os.environ, {'OLLAMA_URL': self.shared.url, 'RESUMEOPS_OLLAMA_PORT': '12000',
                                                  'RESUMEOPS_GPU_GATE': str(self.root / 'gpu')}))
        Machine(self)
        rt.Profile._shapes.clear()
        rt.Profile._plans.clear()

    def test_phi4_runs_on_its_own_server_without_flash_attention_with_an_f16_cache(self):
        with patch.object(rt, 'dedicated_enabled', return_value=True):
            self.assertEqual(rt.endpoint('qwen3:8b'), 'http://127.0.0.1:12000')
            self.assertEqual(rt.endpoint('phi4:14b'), 'http://127.0.0.1:12001')
            self.assertEqual(rt.endpoint('qwen2.5:7b'), self.shared.url)
        started = []

        class Process:
            pid = 4242

        def popen(command, env=None, **kwargs):
            started.append(env)
            return Process()

        with patch.object(rt, '_executable', return_value='ollama.exe'), patch.object(rt.subprocess, 'Popen', popen):
            rt.DedicatedServer(self.root, flash_attention=False)._spawn()
            rt.DedicatedServer(self.root)._spawn()
        plain, normal = started
        self.assertEqual((plain['OLLAMA_HOST'], plain['OLLAMA_FLASH_ATTENTION'], plain['OLLAMA_KV_CACHE_TYPE']),
                         ('127.0.0.1:12001', '0', 'f16'))
        self.assertEqual((normal['OLLAMA_HOST'], normal['OLLAMA_FLASH_ATTENTION'], normal['OLLAMA_KV_CACHE_TYPE']),
                         ('127.0.0.1:12000', '1', 'q8_0'))
        phi = rt.Profile('phi4:14b', self.root, url='http://127.0.0.1:12001').shape()['kv'][0][1]
        qwen = rt.Profile('qwen3:8b', self.root, url='http://127.0.0.1:12000').shape()['kv'][0][1]
        self.assertAlmostEqual(phi / qwen, rt.KV_BYTES_F16 / rt.KV_BYTES)

    def test_a_model_on_the_other_resumeops_server_is_unloaded_first(self):
        main = Fake(self, models=('qwen3:8b', 'phi4:14b'))
        main.loaded = [{'name': 'qwen3:8b', 'size': 6 * LAYER, 'size_vram': 2 * LAYER, 'context_length': 8192,
                        'digest': 'd' * 64}]
        plain = Fake(self, models=('qwen3:8b', 'phi4:14b'))
        server = rt.DedicatedServer(self.root, plain.url, spawn=lambda: None, start_seconds=1, flash_attention=False)
        with patch.object(rt, 'dedicated_urls', return_value=[main.url, plain.url]):
            profile = rt.Profile('phi4:14b', self.root, url=plain.url, server=server)
            self.assertEqual(Ollama('phi4:14b', profile=profile).generate('Synthetic prompt.'), {'ok': True})
        self.assertEqual(main.bodies, [{'model': 'qwen3:8b', 'keep_alive': 0}])
        self.assertEqual(main.loaded, [])
        self.assertEqual([body['model'] for body in plain.bodies], ['phi4:14b'])


class PageFileTests(unittest.TestCase):
    def test_a_page_file_that_windows_can_grow_counts_as_available_commit(self):
        ram, current = 16 * GiB, 19 * GiB
        # System managed (for every drive, or on C: with 0 0): up to three times the RAM.
        self.assertEqual(rt.pagefile_growth(['?:\\pagefile.sys'], ram, current, free_disk=500 * GiB), 29 * GiB)
        self.assertEqual(rt.pagefile_growth(['C:\\pagefile.sys 0 0'], ram, current, free_disk=500 * GiB), 29 * GiB)
        # A custom size grows to its maximum; a fixed size not at all; never into the last 8 GB of the disk.
        self.assertEqual(rt.pagefile_growth(['C:\\pagefile.sys 49152 65536'], ram, 48 * GiB, free_disk=500 * GiB),
                         16 * GiB)
        self.assertEqual(rt.pagefile_growth(['C:\\pagefile.sys 49152 49152'], ram, 48 * GiB, free_disk=500 * GiB), 0)
        self.assertEqual(rt.pagefile_growth(['?:\\pagefile.sys'], ram, current, free_disk=10 * GiB), 2 * GiB)
        self.assertEqual(rt.pagefile_growth([], ram, current, free_disk=500 * GiB), 0)


if __name__ == '__main__':
    unittest.main()
