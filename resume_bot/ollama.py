"""Ollama's documented /api/generate endpoint, JSON-only responses."""
import json
import os
import shutil
import subprocess
import threading
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import URLError

from .execution import active_stage, ai_retry, total


class OllamaError(RuntimeError):
    pass


class OllamaLimitError(OllamaError):
    """The model used its whole token or time budget. An identical request cannot do better."""


class OllamaBudgetError(OllamaLimitError):
    """The output was cut by the token cap or the context window. When the context fills, Ollama
    silently discards the oldest tokens (the instructions and the source) and keeps generating,
    so the answer is unreliable even though the request "succeeded". A larger budget can help:
    a larger token cap when the cap cut it, a larger window when the window filled (``window``)."""

    def __init__(self, message, window=False, num_ctx=None, num_predict=None):
        super().__init__(message)
        self.window, self.num_ctx, self.num_predict = window, num_ctx, num_predict


# A runaway JSON generation streams forever: every chunk resets the socket timeout, and once the
# context fills, Ollama shifts it and keeps generating without the instructions. Each request is
# therefore capped in tokens and, while streaming, in wall-clock time, so one request cannot hold
# the single Ollama slot that every other job is queued behind.
MAX_TOKENS = 4096
# One retry after a budget error doubles the token cap, never beyond this (a runaway stays bounded).
MAX_RETRY_TOKENS = 2 * MAX_TOKENS
STREAM_DEADLINE = 600
# Ollama's default window (4096) cannot hold a resume plus its quoted extraction. Every request asks for an explicit
# window, at least NUM_CTX and larger when the prompt and answer need it (up to MAX_NUM_CTX).
#
# Ollama reloads the model whenever num_ctx changes (measured on the RTX 4060: 8.7-12.7 s per change). A request
# therefore keeps the window the loaded model already has whenever its prompt and answer fit there: a long resume's
# extraction used 16384 and every later request 8192, two reloads per job; and another program chatting with the same
# model at Ollama's default window (8192) is not made to reload it at every turn. The window does not change answers:
# measured with qwen2.5:7b at temperature 0, byte-identical answers and the same tokens/s at 8192 and 16384.
NUM_CTX = 8192
MAX_NUM_CTX = 16384
CHARS_PER_TOKEN = 3  # conservative for English and JSON; real prompts tokenize to more chars per token
GPU_SAMPLE_INTERVAL = 2.5
# Let the first inference begin before reading a device utilization window.
GPU_FIRST_SAMPLE_DELAY = 0.5


class _TopLevelJsonFields:
    """Count complete top-level JSON members in streamed output.

    Only top-level member boundaries count: commas inside quoted strings, arrays and
    nested experience objects do not increment progress. This measures emitted JSON,
    not validation or remaining generation time.
    """
    def __init__(self):
        self.depth = 0
        self.quoted = False
        self.escape = False
        self.started = False
        self.saw_member = False
        self.count = 0

    def feed(self, text):
        for char in text:
            if self.quoted:
                if self.escape:
                    self.escape = False
                elif char == '\\':
                    self.escape = True
                elif char == '"':
                    self.quoted = False
                continue
            if not self.started:
                if char == '{':
                    self.started = True
                    self.depth = 1
                continue
            if char == '"':
                self.quoted = True
                if self.depth == 1:
                    self.saw_member = True
            elif char in '{[':
                self.depth += 1
            elif char in '}]':
                self.depth -= 1
                if self.depth == 0:
                    if self.saw_member:
                        self.count += 1
                    self.started = False
            elif char == ',' and self.depth == 1:
                self.count += 1
            elif self.depth == 1 and not char.isspace():
                self.saw_member = True
        return self.count


class Ollama:
    def __init__(self, model=None, url=None, timeout=240, max_tokens=MAX_TOKENS, deadline=STREAM_DEADLINE,
                 num_ctx=None):
        self.model = model or os.environ.get('OLLAMA_MODEL','qwen2.5:7b')
        self.url = (url or os.environ.get('OLLAMA_URL','http://127.0.0.1:11434')).rstrip('/')
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.deadline = deadline
        self.num_ctx = int(num_ctx or os.environ.get('OLLAMA_NUM_CTX') or NUM_CTX)

    def budget(self, prompt, loaded=None):
        """(num_ctx, num_predict) that leave room for the prompt plus the whole answer. ``loaded``: the window the
        model is loaded with now, kept when it is larger than needed (and no larger than MAX_NUM_CTX)."""
        prompt_tokens = len(prompt) // CHARS_PER_TOKEN + 64
        num_ctx = self.num_ctx
        while prompt_tokens + self.max_tokens > num_ctx and num_ctx < MAX_NUM_CTX:
            num_ctx = min(MAX_NUM_CTX, num_ctx * 2)
        if type(loaded) is int and num_ctx < loaded <= MAX_NUM_CTX:
            num_ctx = loaded
        return num_ctx, min(self.max_tokens, max(256, num_ctx - prompt_tokens))

    def loaded_window(self):
        """The context window this model is loaded with right now (/api/ps), or None."""
        try:
            placement = self._placement(timeout=1)
        except (OSError, ValueError):
            return None
        return placement.get('context_length') if placement else None

    def generate(self, prompt, schema=None, on_progress=None):
        from .gpu_gate import gpu_slot

        # One machine-wide GPU slot per generation: waiting here runs no socket timeout or stream deadline.
        active = active_stage()
        if active is None:
            with gpu_slot():
                return self._generate_unlimited(prompt, schema, on_progress)

        execution, row = active
        started = time.monotonic()

        def waiting(_seconds):
            if 'gpu_queue_started' not in row:
                row['gpu_queue_started'] = execution.clock()
                execution.publish()

        with gpu_slot(on_wait=waiting):
            total(row, 'gpu_queue_seconds', time.monotonic() - started)
            row.pop('gpu_queue_started', None)
            return self._generate_unlimited(prompt, schema, on_progress)

    def _generate_unlimited(self, prompt, schema=None, on_progress=None):
        try:
            return self._generate_once(prompt, schema, on_progress)
        except OllamaBudgetError as error:
            # Only a larger budget can do better: a larger window when the window filled, otherwise a larger cap
            # (in a larger window only when the cap needs one).
            cap = max(self.max_tokens, min(self.max_tokens * 2, MAX_RETRY_TOKENS))
            if error.window:
                window = min(MAX_NUM_CTX, 2 * (error.num_ctx or self.num_ctx))
                if window <= (error.num_ctx or self.num_ctx):
                    raise
            else:
                window = self.num_ctx
                grown = Ollama(self.model, self.url, self.timeout, cap, self.deadline, window)
                if grown.budget(prompt, error.num_ctx)[1] <= (error.num_predict or 0):
                    raise
            larger = Ollama(self.model, self.url, self.timeout, cap, self.deadline, window)
            # Recover the incomplete answer once, with the larger budget. The cut answer is discarded,
            # never merged, because text generated after a context shift is not grounded.
            ai_retry('The model reached its token or context limit. Retrying with a larger window.')
            return larger._generate_once(prompt, schema, on_progress)

    def _generate_once(self, prompt, schema=None, on_progress=None):
        if on_progress is None:
            return self._generate(prompt, schema, None)
        try:
            return self._generate(prompt, schema, on_progress)
        except OllamaLimitError:
            raise  # temperature 0: repeating the same request would exhaust the same budget
        except OllamaError as exc:
            if 'unreachable' in str(exc) and 'refused' in str(exc).lower():
                raise  # the service is down; a second request cannot help
            # The streamed request failed part-way. Run it once without streaming (the request
            # format used before live progress) and say so instead of inventing progress.
            ai_retry('The streamed response failed. Retrying without streaming.')
            on_progress({'phase': 'fallback', 'chars': 0, 'chunks': 0, 'elapsed': 0.0,
                         'reason': str(exc)[:200]})
            return self._generate(prompt, schema, None)

    def _generate(self, prompt, schema=None, on_progress=None):
        active = active_stage()
        if active is None:
            return self._response(prompt, schema, on_progress)

        execution, row = active
        row['ai_requests'] += 1
        model = row.setdefault('models', {}).setdefault(self.model, {'requests': 0})
        model['requests'] += 1
        previous = next((event['last_model'] for event in reversed(execution.events) if event.get('last_model')), None)
        switched = previous is not None and previous != self.model
        row['last_model'] = self.model
        if switched:
            total(model, 'switches', 1)
        request = {'model': self.model, 'started': execution.clock(), 'state': 'unavailable'}
        row['ai_request'] = request
        execution.publish()
        final = {}
        stop = threading.Event()
        sampler = threading.Thread(target=self._watch_gpu, args=(execution, row, request, model, stop),
                                   name='ollama-telemetry', daemon=True)
        try:
            sampler.start()
        except RuntimeError:
            pass  # A thread allocation failure leaves telemetry unavailable.
        started = time.monotonic()
        failed = True
        try:
            result = self._response(prompt, schema, on_progress, final_counters=final.update)
            failed = False
            return result
        finally:
            stop.set()
            # Never wait for NVIDIA or /api/ps. A read that finishes after the request is discarded.
            with execution.publish_lock:
                row.pop('ai_request', None)
                if failed:
                    total(model, 'failed_requests', 1)
                total(model, 'request_seconds', final.get('request_seconds', time.monotonic() - started))
                if 'eval_duration' in final and 'prompt_eval_duration' in final:
                    total(model, 'inference_seconds', (final['prompt_eval_duration'] + final['eval_duration']) / 1e9)
                    total(model, 'inference_samples', 1)
                if 'load_duration' in final:
                    total(model, 'load_seconds', final['load_duration'] / 1e9)
                    total(model, 'load_samples', 1)
                    if switched:
                        total(model, 'switch_load_seconds', final['load_duration'] / 1e9)
                execution.publish()

    def _watch_gpu(self, execution, row, request, model, stop):
        if stop.wait(GPU_FIRST_SAMPLE_DELAY):
            return
        while not stop.is_set():
            tick = time.monotonic()
            placement = None
            try:
                placement = self._placement(timeout=1)
                state = ('loading' if placement is None else
                         'gpu' if placement['size_vram'] > 0 else 'cpu')
            except (OSError, ValueError):
                state = 'unavailable'
            checked = execution.clock()
            if stop.is_set():
                return
            devices = _gpu_devices(self.url)
            with execution.publish_lock:
                if stop.is_set() or execution.current is not row:
                    return
                request.update(state=state, checked=checked, device_available=bool(devices))
                if placement is not None:
                    model['placement'] = dict(placement, sampled_at=checked)
                if devices:
                    model['gpu_samples'] = devices
                    model['gpu_sampled_at'] = execution.clock()
                try:
                    execution.publish()
                except Exception:
                    # Telemetry is best effort, including persistence. The main request owns its result.
                    pass
            stop.wait(max(0, GPU_SAMPLE_INTERVAL - (time.monotonic() - tick)))

    def _response(self, prompt, schema=None, on_progress=None, final_counters=None):
        """Return the model's JSON object.

        With ``on_progress`` the request streams, and the callback receives measured metrics as
        output arrives: ``{'phase': 'waiting'|'generating'|'done', 'chars': int, 'chunks': int,
        'elapsed': float}`` plus Ollama's final counters (eval_count, eval_duration,
        prompt_eval_count, load_duration) when the stream ends. Nothing is estimated here.
        """
        streaming = on_progress is not None
        num_ctx, num_predict = self.budget(prompt, self.loaded_window())
        payload = {
            'model':self.model,
            'prompt':prompt,
            'format':schema if schema is not None else 'json',
            'stream':streaming,
            'options':{'temperature':0, 'num_ctx':num_ctx, 'num_predict':num_predict},
        }

        def check_budget(item):
            if item.get('done_reason') == 'length':
                raise OllamaBudgetError(f'Ollama output reached the {num_predict}-token limit',
                                        num_ctx=num_ctx, num_predict=num_predict)
            # prompt_eval_count omits cached prompt tokens, so never count fewer than a lower bound.
            used = max(int(item.get('prompt_eval_count') or 0), len(prompt) // 4) + int(item.get('eval_count') or 0)
            if used >= num_ctx:
                raise OllamaBudgetError(f'Ollama context window of {num_ctx} tokens overflowed; output discarded',
                                        window=True, num_ctx=num_ctx, num_predict=num_predict)
        req = Request(self.url + '/api/generate',
                      data=json.dumps(payload).encode('utf8'),
                      headers={'Content-Type':'application/json'},method='POST')
        started = time.monotonic()

        def capture(item):
            if final_counters:
                final_counters({'num_ctx': num_ctx, 'request_seconds': time.monotonic() - started, **{
                    key: item[key] for key in ('eval_duration', 'prompt_eval_duration', 'load_duration')
                    if isinstance(item.get(key), (int, float)) and item[key] >= 0}})

        try:
            with urlopen(req, timeout=self.timeout) as resp:
                if not streaming:
                    body = json.load(resp)
                    text = body['response']
                    capture(body)
                    check_budget(body)
                else:
                    on_progress({'phase': 'waiting', 'chars': 0, 'chunks': 0, 'elapsed': 0.0})
                    parts, chunks, final = [], 0, {}
                    emitted, fields = 0, _TopLevelJsonFields()
                    for line in resp:
                        if not line.strip():
                            continue
                        item = json.loads(line)
                        if item.get('error'):
                            raise OllamaError('Ollama reported an error during generation')
                        piece = item.get('response', '')
                        if piece:
                            parts.append(piece)
                            chunks += 1
                            emitted += len(piece)
                            fields.feed(piece)
                        if item.get('done'):
                            capture(item)
                            check_budget(item)
                            final = {key: item[key] for key in (
                                'eval_count', 'eval_duration', 'prompt_eval_count', 'load_duration',
                                'total_duration') if key in item}
                            break
                        if time.monotonic() - started > self.deadline:
                            # Leaving the with-block closes the connection, which makes Ollama
                            # abort the generation and free its slot.
                            raise OllamaLimitError(f'Ollama generation exceeded {self.deadline} seconds')
                        on_progress({'phase': 'generating', 'chars': emitted,
                                     'chunks': chunks, 'fields_emitted': fields.count,
                                     'elapsed': time.monotonic() - started})
                    else:
                        raise OllamaError('Ollama stream ended before completion')
                    text = ''.join(parts)
                    on_progress({'phase': 'done', 'chars': len(text), 'chunks': chunks,
                                 'fields_emitted': fields.count,
                                 'elapsed': time.monotonic() - started, **final})
        except OllamaError:
            raise
        except (URLError,TimeoutError,OSError,ValueError,KeyError,TypeError) as exc:
            raise OllamaError(f'Ollama unreachable or invalid response: {exc}') from exc
        try:
            result = json.loads(text)
        except (TypeError,ValueError) as exc:
            raise OllamaError('Model did not return valid JSON') from exc
        if not isinstance(result, dict):
            raise OllamaError('Model JSON must be an object')
        return result

    def runtime(self):
        """What Ollama reports for this model right now (/api/ps): bytes in VRAM vs total.
        Returns None when the model is not loaded or Ollama cannot be reached."""
        try:
            return self._placement(timeout=3)
        except (OSError, ValueError):
            return None

    def _placement(self, timeout):
        with urlopen(self.url + '/api/ps', timeout=timeout) as resp:
            body = json.load(resp)
        models = body.get('models') if isinstance(body, dict) else None
        if not isinstance(models, list) or any(not isinstance(item, dict) for item in models):
            raise ValueError('Invalid Ollama model inventory')
        aliases = (self.model, self.model + ':latest')
        for item in models:
            if item.get('name') in aliases or item.get('model') in aliases:
                size, vram = item.get('size'), item.get('size_vram')
                if type(size) is not int or type(vram) is not int or not 0 <= vram <= size or size == 0:
                    raise ValueError('Invalid Ollama placement counters')
                return {'model': item.get('name') or self.model, 'size': size, 'size_vram': vram,
                        'gpu_percent': round(100 * vram / size),
                        'context_length': item.get('context_length')}
        return None


def _gpu_devices(url):
    # This is a device-wide snapshot while the local request is active, not process attribution.
    from urllib.parse import urlsplit
    if urlsplit(url).hostname not in ('localhost', '127.0.0.1', '::1'):
        return []
    executable = shutil.which('nvidia-smi')
    if executable is None:
        return []
    try:
        result = subprocess.run([executable, '--query-gpu=index,utilization.gpu,memory.used,memory.total',
                                 '--format=csv,noheader,nounits'], timeout=1,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, UnicodeError, subprocess.TimeoutExpired):
        return []
    samples = []
    if result.returncode == 0:
        for line in result.stdout.splitlines():
            try:
                index, utilization, memory, capacity = map(int, line.split(','))
            except ValueError:
                continue
            if 0 <= utilization <= 100 and 0 <= memory <= capacity and capacity > 0:
                samples.append({'index': index, 'utilization': utilization,
                                'memory_mib': memory, 'capacity_mib': capacity})
    return samples


def generate(ai, prompt, schema=None, on_progress=None):
    """Call ``ai.generate`` with streaming metrics when the model client supports them."""
    import inspect
    try:
        accepts = 'on_progress' in inspect.signature(ai.generate).parameters
    except (TypeError, ValueError):
        accepts = False
    if on_progress is not None and accepts:
        return ai.generate(prompt, schema=schema, on_progress=on_progress) if schema is not None else \
            ai.generate(prompt, on_progress=on_progress)
    return ai.generate(prompt, schema=schema) if schema is not None else ai.generate(prompt)
