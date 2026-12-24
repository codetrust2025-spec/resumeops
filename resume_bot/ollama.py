"""Ollama's documented /api/generate endpoint, JSON-only responses."""
import json
import os
import shutil
import subprocess
import threading
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from . import cancellation
from .execution import active_stage, ai_retry, total


class OllamaError(RuntimeError):
    pass


class OllamaUnavailableError(OllamaError):
    """The requested model or service could not run the request."""

class OllamaRunnerError(OllamaUnavailableError):
    """The runner stopped and may accept the same request without streaming."""


class OllamaMemoryError(OllamaUnavailableError):
    """The selected model cannot be loaded with the memory free now (never replaced by another model)."""


class _LoadMemoryError(OllamaMemoryError):
    """The runner ran out of memory while loading; fewer GPU layers may fit."""



class OllamaLimitError(OllamaError):
    """The model used its whole token or time budget. An identical request cannot do better."""


class OllamaTooSlowError(OllamaLimitError):
    """The model answers far too slowly on this computer: it does not fit in the free GPU and system memory, so its
    weights are read from disk for every token. The same request on the same model would be as slow. ``rate``: the
    tokens a second it answered at, or None when it sent nothing at all."""

    def __init__(self, message, rate=None):
        super().__init__(message)
        self.rate = rate


class ModelTooSlow(BaseException):
    """OllamaTooSlowError inside a job. A BaseException, as Cancelled is: several AI steps catch Exception and carry
    on with fallback text, which here would only repeat a slow request per step and finish a resume without the AI.
    The job stops once instead, keeps everything it has done, and can continue on another model."""

    def __init__(self, message, rate=None):
        super().__init__(message)
        self.rate = rate


class OllamaBudgetError(OllamaLimitError):
    """The output was cut by the token cap or the context window. When the context fills, Ollama
    silently discards the oldest tokens (the instructions and the source) and keeps generating,
    so the answer is unreliable even though the request "succeeded". A larger budget can help."""


# A runaway JSON generation streams forever: every chunk resets the socket timeout, and once the
# context fills, Ollama shifts it and keeps generating without the instructions. Each request is
# therefore capped in tokens and, while streaming, in wall-clock time, so one request cannot hold
# the single Ollama slot that every other job is queued behind.
MAX_TOKENS = 4096
STREAM_DEADLINE = 600
# A model that does not fit in the free GPU and system memory reads its weights from disk for every token. On the
# 16 GB laptop, with TeleAutomation's model resident on the GPU, the 14-31B models measured 0.026-0.057 tokens a
# second (December 2026) against 7.0-8.5 for the 8-9B models: one resume took 11 hours and another ran all day,
# shown as running the whole time. A request whose answer stays below this speed for SPEED_GRACE seconds after its
# first token is stopped, and so is one on a ResumeOps server that sends nothing for its whole timeout. The floor sits
# well between those and gemma4:26b-a4b-it-qat, which uses 4B of its 26B parameters per token: it answered at 0.93
# tokens a second (24 Dec 2026), about an hour for a resume, and a floor of 1.0 stopped it.
MIN_TOKENS_PER_SECOND = float(os.environ.get('RESUMEOPS_MIN_TOKENS_PER_SECOND') or 0.5)
MIN_PROMPT_TOKENS_PER_SECOND = 5.0  # the slowest prompt reading the first-token timeout allows for
SPEED_GRACE = 120
# Ollama's default window (4096) cannot hold a resume plus its quoted extraction. Every request
# asks for an explicit window; one budget error retries once in a window twice as large.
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
                 num_ctx=None, profile=None):
        self.model = model or os.environ.get('OLLAMA_MODEL','qwen2.5:7b')
        # profile: the model's runtime plan (resume_bot.model_runtime.Profile) for the models that run on the
        # dedicated ResumeOps server; None for the default model, which runs on the shared service as before.
        self.profile = profile
        self.url = (profile.url if profile is not None else
                    (url or os.environ.get('OLLAMA_URL','http://127.0.0.1:11434'))).rstrip('/')
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.deadline = deadline
        self.num_ctx = int(num_ctx or os.environ.get('OLLAMA_NUM_CTX') or NUM_CTX)

    def derive(self, max_tokens=None, deadline=None, num_ctx=None):
        """The same model and runtime with other limits (one step's token cap, deadline or window)."""
        return Ollama(self.model, self.url, self.timeout, max_tokens or self.max_tokens, deadline or self.deadline,
                      num_ctx or self.num_ctx, profile=self.profile)

    def budget(self, prompt):
        """(num_ctx, num_predict) that leave room for the prompt plus the whole answer."""
        prompt_tokens = len(prompt) // CHARS_PER_TOKEN + 64
        num_ctx = self.num_ctx
        while prompt_tokens + self.max_tokens > num_ctx and num_ctx < MAX_NUM_CTX:
            num_ctx = min(MAX_NUM_CTX, num_ctx * 2)
        return num_ctx, min(self.max_tokens, max(256, num_ctx - prompt_tokens))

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
        except OllamaBudgetError:
            if self.num_ctx >= MAX_NUM_CTX:
                raise
            # Recover the incomplete answer once, in a larger window. The cut answer is discarded,
            # never merged, because text generated after a context shift is not grounded.
            ai_retry('The model reached its token or context limit. Retrying with a larger window.')
            larger = self.derive(self.max_tokens * 2, self.deadline, min(MAX_NUM_CTX, self.num_ctx * 2))
            return larger._generate_once(prompt, schema, on_progress)

    def _generate_once(self, prompt, schema=None, on_progress=None):
        if on_progress is None:
            return self._generate(prompt, schema, None)
        try:
            return self._generate(prompt, schema, on_progress)
        except OllamaLimitError:
            raise  # temperature 0: repeating the same request would exhaust the same budget
        except OllamaError as exc:
            if isinstance(exc, OllamaUnavailableError) and not isinstance(exc, OllamaRunnerError):
                raise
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
        from .model_runtime import address
        model['server'] = address(self.url)
        request = {'model': self.model, 'server': model['server'], 'started': execution.clock(),
                   'state': 'unavailable'}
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
                plan = getattr(self.profile, 'last', None)
                if plan:
                    model['plan'] = {key: plan[key] for key in ('mode', 'gpu_layers', 'layers', 'num_gpu')}
                if failed:
                    total(model, 'failed_requests', 1)
                if isinstance(final.get('model'), str):
                    # The model Ollama itself named in its answer: what ran, not what was configured.
                    model['executed'] = final['model']
                    total(model, 'confirmed', 1)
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
        if self.profile is None:
            return self._request(prompt, schema, on_progress, final_counters)
        from .model_runtime import MemoryRefused
        num_ctx, num_predict = self.budget(prompt)
        cap = None
        while True:
            try:
                settings = self.profile.request(num_ctx, len(prompt) // CHARS_PER_TOKEN + 64, num_predict,
                                                self.timeout, self.deadline, cap=cap)
            except MemoryRefused as exc:
                raise OllamaMemoryError(str(exc)) from None
            except (OSError, ValueError, KeyError, TypeError) as exc:
                raise OllamaUnavailableError(f'Could not prepare {self.model} on the ResumeOps Ollama server: '
                                             f'{exc}') from exc
            try:
                return self._request(prompt, schema, on_progress, final_counters, settings)
            except _LoadMemoryError as exc:
                layers = settings['plan']['gpu_layers']
                if layers == 0:
                    raise OllamaMemoryError(f'{self.model} could not load even on the CPU: {exc}. Close other '
                                            'programs or enlarge the Windows page file, then retry.') from None
                cap = layers // 2 if layers > 4 else 0
                ai_retry(f'{self.model} did not fit with {layers} GPU layers; retrying with {cap}.')
            except OllamaUnavailableError as exc:
                if 'terminated' in str(exc) or 'exit status' in str(exc):
                    self.profile.failed(exc)  # the runner itself stopped while loading: shown in the model list
                raise

    def _request(self, *args, **kwargs):
        """One request (see _send). A cancelled job's request raises Cancelled however its connection ended, so it is
        never retried, sent again without streaming, or reported as an Ollama problem."""
        cancellation.check()
        try:
            return self._send(*args, **kwargs)
        except Exception:
            cancellation.check()
            raise

    def _send(self, prompt, schema=None, on_progress=None, final_counters=None, settings=None):
        """Return the model's JSON object.

        With ``on_progress`` the request streams, and the callback receives measured metrics as
        output arrives: ``{'phase': 'waiting'|'generating'|'done', 'chars': int, 'chunks': int,
        'elapsed': float}`` plus Ollama's final counters (eval_count, eval_duration,
        prompt_eval_count, load_duration) when the stream ends. Nothing is estimated here.
        """
        streaming = on_progress is not None
        num_ctx, num_predict = self.budget(prompt)
        payload = {
            'model':self.model,
            'prompt':prompt,
            'format':schema if schema is not None else 'json',
            'stream':streaming,
            'options':{'temperature':0, 'num_ctx':num_ctx, 'num_predict':num_predict},
        }
        url, timeout, deadline = self.url, self.timeout, self.deadline
        if settings is not None:
            url, deadline = settings['url'], settings['deadline']
            # Without streaming nothing arrives before the whole answer, so the socket waits for all of it.
            timeout = settings['timeout'] if streaming else deadline
            payload['options'].update(settings['options'])
            if settings['think'] is not None:
                payload['think'] = settings['think']
            if settings['keep_alive'] is not None:
                payload['keep_alive'] = settings['keep_alive']

        def check_budget(item):
            if item.get('done_reason') == 'length':
                raise OllamaBudgetError(f'Ollama output reached the {num_predict}-token limit')
            # prompt_eval_count omits cached prompt tokens, so never count fewer than a lower bound.
            used = max(int(item.get('prompt_eval_count') or 0), len(prompt) // 4) + int(item.get('eval_count') or 0)
            if used >= num_ctx:
                raise OllamaBudgetError(f'Ollama context window of {num_ctx} tokens overflowed; output discarded')

        def check_model(item):
            if not isinstance(item, dict):
                raise OllamaError('Ollama returned an invalid response.')
            reported = item.get('model')
            canonical = lambda name: name if ':' in name.rsplit('/', 1)[-1] else name + ':latest'
            if reported and (not isinstance(reported, str) or canonical(reported) != canonical(self.model)):
                raise OllamaUnavailableError(f'Ollama returned a different model than {self.model}.')
        req = Request(url + '/api/generate',
                      data=json.dumps(payload).encode('utf8'),
                      headers={'Content-Type':'application/json'},method='POST')
        started = time.monotonic()

        def capture(item):
            if final_counters:
                final_counters({'num_ctx': num_ctx, 'request_seconds': time.monotonic() - started,
                                'model': item.get('model'), **{
                    key: item[key] for key in ('eval_duration', 'prompt_eval_duration', 'load_duration')
                    if isinstance(item.get(key), (int, float)) and item[key] >= 0}})
            if settings is not None:
                try:
                    self.profile.observe(item, num_ctx)
                except (OSError, ValueError, TypeError):
                    pass  # learning speeds is best effort; the answer stands

        try:
            job = cancellation.active()
            with (job.open(req, timeout) if job else urlopen(req, timeout=timeout)) as resp:
                if not streaming:
                    body = json.load(resp)
                    check_model(body)
                    if body.get('error'):
                        raise OllamaRunnerError(f'Ollama could not run {self.model}.')
                    text = body['response']
                    capture(body)
                    check_budget(body)
                else:
                    on_progress({'phase': 'waiting', 'chars': 0, 'chunks': 0, 'elapsed': 0.0})
                    parts, chunks, final = [], 0, {}
                    emitted, fields = 0, _TopLevelJsonFields()
                    first, tokens = None, 0  # Ollama streams one token per line
                    for line in resp:
                        if not line.strip():
                            continue
                        item = json.loads(line)
                        check_model(item)
                        if item.get('error'):
                            raise OllamaRunnerError(f'Ollama could not run {self.model}.')
                        now = time.monotonic()
                        if first is None:
                            first = now
                        elif not item.get('done'):
                            tokens += 1
                            if now - first >= SPEED_GRACE and tokens / (now - first) < MIN_TOKENS_PER_SECOND:
                                rate = tokens / (now - first)
                                self._too_slow(f'answered at {rate:.2f} tokens a second', rate)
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
                        if time.monotonic() - started > deadline:
                            # Leaving the with-block closes the connection, which makes Ollama
                            # abort the generation and free its slot.
                            raise OllamaLimitError(f'Ollama generation exceeded {round(deadline)} seconds')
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
        except (URLError, TimeoutError, OSError) as exc:
            if isinstance(exc, HTTPError) and exc.code == 404:
                raise OllamaUnavailableError(f'Ollama model {self.model} is unavailable on this server.') from exc
            if settings is not None and _timed_out(exc):
                # A ResumeOps server is started for this request and answers on this computer: silence for the
                # whole timeout (which allows for the model's measured speeds) is the model, not the service.
                self._too_slow(f'did not answer within {round(timeout / 60)} minutes')
            from .model_runtime import is_memory_error, read_error
            detail = read_error(exc)
            if settings is not None and is_memory_error(detail):
                raise _LoadMemoryError(detail) from exc
            if detail:
                raise OllamaUnavailableError(f'Ollama could not run {self.model}: {detail}') from exc
            raise OllamaUnavailableError(f'Ollama is unreachable or could not run {self.model}. Check the local Ollama service.') from exc
        except (ValueError,KeyError,TypeError) as exc:
            raise OllamaError(f'Ollama unreachable or invalid response: {exc}') from exc
        try:
            result = json.loads(text)
        except (TypeError,ValueError) as exc:
            raise OllamaError('Model did not return valid JSON') from exc
        if not isinstance(result, dict):
            raise OllamaError('Model JSON must be an object')
        return result

    def _too_slow(self, what, rate=None):
        """Stop this request: the model {what} on this computer, at ``rate`` tokens a second (None: it sent nothing).
        Leaving the stream closes the connection, so Ollama stops generating. Inside a job, ModelTooSlow stops the job,
        which is kept; elsewhere OllamaTooSlowError."""
        plan = getattr(self.profile, 'last', None) or {}
        where = (f' (only {plan["gpu_layers"]} of its {plan["layers"]} layers fit on the GPU; the rest is read from '
                 'disk)' if plan.get('layers') and plan.get('gpu_layers', 0) < plan['layers'] else '')
        need = f', below the {MIN_TOKENS_PER_SECOND:g} tokens a second ResumeOps needs' if rate is not None else ''
        message = f'{self.model} {what} on this computer{where}{need}. It was stopped: choose a smaller model.'
        if cancellation.active() is not None:
            raise ModelTooSlow(message, rate)
        raise OllamaTooSlowError(message, rate)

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
                # A model whose weights stay memory-mapped from its file leaves the part on the CPU out of "size":
                # mistral-small3.2:24b reported 2.3 GB with 1.1 GB on the GPU (49%) while 14 GB was read from disk.
                # The share is of the whole model file when it is known.
                weights = getattr(self.profile, 'weights', None)
                whole = max(size, int((weights() if callable(weights) else 0) or 0))
                return {'model': item.get('name') or self.model, 'size': size, 'size_vram': vram,
                        'gpu_percent': round(100 * vram / whole),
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


def _timed_out(exc):
    return isinstance(exc, TimeoutError) or isinstance(getattr(exc, 'reason', None), TimeoutError)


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
