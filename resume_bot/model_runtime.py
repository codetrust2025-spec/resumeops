"""Where and how each ResumeOps model runs on this laptop (RTX 4060 Laptop GPU with 8 GB, 16 GB of RAM, Windows).

The default model (qwen2.5:7b) runs exactly as before on the shared Ollama service, which TeleAutomation also uses.
Every other model in the catalog runs on a dedicated ResumeOps Ollama server (127.0.0.1:11440) that reads the same
model files, so nothing is downloaded twice and TeleAutomation's resident model is never evicted. That server keeps
one model loaded at a time (OLLAMA_MAX_LOADED_MODELS=1, one request at a time) and runs below normal priority.

Each request to it carries a placement plan computed from the memory free at that moment:

* num_gpu: as many layers as fit in the VRAM left after a reserve for the shared service's model and a safety
  margin (the layer sizes are the model's own tensor sizes); the other layers run on the CPU. Zero is CPU-only.
* use_mmap: the weights stay memory-mapped from the model file, so a model larger than free RAM is paged from disk
  instead of being committed to private memory. Windows drops those pages under pressure; nothing is truncated.
* num_thread and num_batch: a share of the CPU and a small batch, so the other services keep running.
* think: false for models that report a thinking capability (ResumeOps reads the JSON answer only).
* keep_alive: a short idle period; ResumeOps also unloads the model when a job ends (release()).

Before a load, the memory the runner must commit (context cache and working buffers) is checked against the free
commit charge, and the request is refused with an actionable error instead of exhausting memory. A load that still
fails for lack of GPU memory is retried with fewer GPU layers, down to CPU-only, never with another model. Timeouts
grow with the model's measured speed, and the token cap of every request keeps a generation finite.
"""
import ctypes
import json
import math
import os
import shutil
import sqlite3
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

MiB = 1024 ** 2
GiB = 1024 ** 3
DEFAULT_MODEL = 'qwen2.5:7b'
SHARED_URL = 'http://127.0.0.1:11434'
DEDICATED_PORT = 11440


@dataclass(frozen=True)
class Spec:
    name: str
    label: str
    architecture: str  # 'dense', or 'moe' (mixture of experts: only some weights are read per token)
    download_bytes: int  # the registry manifest's total (model, template, licence, projector layers)
    license: str
    # False: the model runs on a second ResumeOps server without flash attention (and so with an f16 context cache).
    # Ollama 0.40.19's llama-server stops at a fatal error (0xc0000409, ggml-impl.h:337) loading phi4:14b with flash
    # attention on, on the GPU or the CPU alike; without it the model loads and answers (December 2026).
    flash_attention: bool = True


# The ResumeOps model list, in the operator's order. Sizes are the Ollama registry's manifests (December 2026).
CATALOG = (
    Spec('qwen2.5:7b', 'Qwen2.5 7B', 'dense', 4683087332, 'Apache-2.0'),
    Spec('gemma4:26b-a4b-it-qat', 'Gemma 4 26B A4B (QAT)', 'moe', 15634199946, 'Apache-2.0'),
    Spec('qwen3:30b-a3b-instruct-2507-q4_K_M', 'Qwen3 30B A3B Instruct 2507', 'moe', 18556699186, 'Apache-2.0'),
    Spec('gemma4:31b-it-qat', 'Gemma 4 31B (QAT)', 'dense', 18851736234, 'Apache-2.0'),
    Spec('qwen3.6:27b-q4_K_M', 'Qwen3.6 27B', 'dense', 17420432475, 'Apache-2.0'),
    Spec('qwen3:14b', 'Qwen3 14B', 'dense', 9276198565, 'Apache-2.0'),
    Spec('phi4:14b', 'Phi-4 14B', 'dense', 9053116391, 'MIT', flash_attention=False),
    Spec('qwen3:8b', 'Qwen3 8B', 'dense', 5225388164, 'Apache-2.0'),
    Spec('granite4.1:8b', 'Granite 4.1 8B', 'dense', 5347933017, 'Apache-2.0'),
    Spec('qwen3.5:9b', 'Qwen3.5 9B', 'dense', 6550825550, 'Apache-2.0'),
    Spec('mistral-small3.2:24b', 'Mistral Small 3.2 24B', 'dense', 15177384862, 'Apache-2.0'),
)
SPECS = {spec.name: spec for spec in CATALOG}

# Bytes per element of the GGUF tensor types Ollama reports (block size / elements per block).
TENSOR_BYTES = {
    'F64': 8, 'F32': 4, 'F16': 2, 'BF16': 2, 'I64': 8, 'I32': 4, 'I16': 2, 'I8': 1,
    'Q4_0': 18 / 32, 'Q4_1': 20 / 32, 'Q5_0': 22 / 32, 'Q5_1': 24 / 32, 'Q8_0': 34 / 32, 'Q8_1': 36 / 32,
    'Q2_K': 84 / 256, 'Q3_K': 110 / 256, 'Q4_K': 144 / 256, 'Q5_K': 176 / 256, 'Q6_K': 210 / 256,
    'Q8_K': 292 / 256, 'IQ1_S': 50 / 256, 'IQ1_M': 56 / 256, 'IQ2_XXS': 66 / 256, 'IQ2_XS': 74 / 256,
    'IQ2_S': 82 / 256, 'IQ3_XXS': 98 / 256, 'IQ3_S': 110 / 256, 'IQ4_NL': 18 / 32, 'IQ4_XS': 136 / 256,
    'MXFP4': 17 / 32, 'TQ1_0': 54 / 256, 'TQ2_0': 66 / 256,
}
KV_BYTES = 34 / 32  # the dedicated server stores the context cache as q8_0
KV_BYTES_F16 = 2  # the server without flash attention stores it as f16
# VRAM kept free for the shared service's model when it is not resident (qwen2.5:7b at an 8K context used about
# 5.0 GiB of the card, December 2026), and a margin that is never planned for.
SHARED_RESERVE = int(os.environ.get('RESUMEOPS_SHARED_VRAM_RESERVE_MIB') or 5400) * MiB
VRAM_MARGIN = 512 * MiB
CUDA_CONTEXT = 320 * MiB  # the runner's own CUDA context and cuBLAS workspace
COMMIT_MARGIN = 1 * GiB  # free commit charge left for the rest of the machine after a load
# Private memory of a runner beyond its context cache and CPU compute buffers: CUDA host allocations, the vocabulary
# and server state. Measured on the RTX 4060 laptop at 2.4-2.9 GB private for 8B-30B models with 8192 tokens of
# context (December 2026); a vision projector is loaded into private memory as well.
RUNNER_OVERHEAD = 2304 * MiB
VISION_OVERHEAD = 1 * GiB
LOAD_SECONDS = 1800  # a cold load of a large model from disk, before the first token can be expected


def _threads():
    configured = os.environ.get('RESUMEOPS_OLLAMA_THREADS')
    if configured and configured.isdigit():
        return max(1, int(configured))
    return max(2, min(8, (os.cpu_count() or 4) // 3))


def _json(url, body=None, timeout=10):
    request = Request(url, data=None if body is None else json.dumps(body).encode(),
                      headers={'Content-Type': 'application/json'}, method='GET' if body is None else 'POST')
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)


def canonical(name):
    return name if ':' in name.rsplit('/', 1)[-1] else name + ':latest'


def shared_url():
    return (os.environ.get('OLLAMA_URL') or SHARED_URL).rstrip('/')


def dedicated_enabled():
    """The dedicated server is used only against this machine's own Ollama service: never when OLLAMA_URL points
    elsewhere (CI and tests point it at a stand-in or a closed port) or RESUMEOPS_OLLAMA_DEDICATED=0."""
    if os.environ.get('RESUMEOPS_OLLAMA_DEDICATED', '1') == '0':
        return False
    parts = urlsplit(shared_url())
    return parts.hostname in ('127.0.0.1', 'localhost') and (parts.port or 80) == 11434


def dedicated_url(flash_attention=True):
    """The ResumeOps server; the one without flash attention listens on the next port."""
    port = int(os.environ.get('RESUMEOPS_OLLAMA_PORT') or DEDICATED_PORT) + (0 if flash_attention else 1)
    return f'http://127.0.0.1:{port}'


def dedicated_urls():
    return [dedicated_url(True), dedicated_url(False)]


def flash_attention(model):
    spec = SPECS.get(model) or SPECS.get(canonical(model))
    return spec.flash_attention if spec else True


def endpoint(model):
    """The Ollama server a model runs on."""
    if canonical(model) == canonical(DEFAULT_MODEL) or not dedicated_enabled():
        return shared_url()
    return dedicated_url(flash_attention(model))


# ---- machine memory -------------------------------------------------------------------------------------------

def system_memory():
    """{'ram_total', 'ram_available', 'commit_limit', 'commit_available'} in bytes, or None off Windows."""
    if os.name != 'nt':
        return None

    class Status(ctypes.Structure):
        _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong), ('total_phys', ctypes.c_ulonglong),
                    ('avail_phys', ctypes.c_ulonglong), ('total_page', ctypes.c_ulonglong),
                    ('avail_page', ctypes.c_ulonglong), ('total_virtual', ctypes.c_ulonglong),
                    ('avail_virtual', ctypes.c_ulonglong), ('avail_extended', ctypes.c_ulonglong)]

    status = Status()
    status.length = ctypes.sizeof(Status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    memory = {'ram_total': status.total_phys, 'ram_available': status.avail_phys,
              'commit_limit': status.total_page, 'commit_available': status.avail_page}
    memory['commit_growth'] = pagefile_growth(_paging_files(), status.total_phys,
                                              max(0, status.total_page - status.total_phys))
    return memory


def _paging_files():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r'SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management') as key:
            return list(winreg.QueryValueEx(key, 'PagingFiles')[0])
    except (OSError, ImportError):
        return []


def pagefile_growth(entries, ram_total, current, free_disk=None):
    """Bytes the page file can still grow by: Windows extends a system-managed page file (up to three times the RAM)
    or a custom one (up to its maximum) when the commit charge needs it."""
    maximum = 0
    for entry in entries:
        parts = entry.split()
        if not parts:
            continue
        if parts[0].startswith('?') or len(parts) < 3 or parts[1:3] == ['0', '0']:
            maximum += 3 * ram_total
        else:
            try:
                maximum += int(parts[2]) * MiB
            except ValueError:
                continue
    growth = max(0, maximum - current)
    if free_disk is None:
        try:
            free_disk = shutil.disk_usage(os.environ.get('SystemDrive', 'C:') + '\\').free
        except OSError:
            free_disk = 0
    return int(min(growth, max(0, free_disk - 8 * GiB)))


def gpu_memory():
    """(total, used) bytes of the first NVIDIA GPU, or None."""
    executable = shutil.which('nvidia-smi')
    if executable is None:
        return None
    try:
        result = subprocess.run([executable, '--query-gpu=memory.total,memory.used', '--format=csv,noheader,nounits'],
                                timeout=5, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        total, used = map(int, result.stdout.splitlines()[0].split(','))
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None
    return total * MiB, used * MiB


def resident(url, timeout=3):
    """Models loaded on an Ollama server: [{'name', 'size', 'size_vram', 'context_length'}]; [] when unreachable."""
    try:
        models = _json(url + '/api/ps', timeout=timeout).get('models') or []
    except (OSError, ValueError, AttributeError):
        return []
    return [{'name': item.get('name') or item.get('model'), 'size': item.get('size') or 0,
             'size_vram': item.get('size_vram') or 0, 'context_length': item.get('context_length'),
             'digest': item.get('digest') if isinstance(item.get('digest'), str) else None}
            for item in models if isinstance(item, dict)]


# ---- model layout -----------------------------------------------------------------------------------------------

def layout(show, kv_bytes=KV_BYTES):
    """Per-layer weight and context-cache sizes from /api/show (verbose); ``kv_bytes`` per cached element."""
    info = show.get('model_info') or {}
    arch = info.get('general.architecture') or ''
    get = lambda key, default=None: info.get(f'{arch}.{key}', default)
    layers = int(get('block_count') or 0)
    blocks, other, output = [0.0] * layers, 0.0, 0.0
    for tensor in show.get('tensors') or []:
        size = TENSOR_BYTES.get(str(tensor.get('type')).upper())
        shape = tensor.get('shape') or []
        if size is None or not shape:
            continue
        nbytes = size * math.prod(int(n) for n in shape)
        name = str(tensor.get('name'))
        parts = name.split('.')
        if parts[0] == 'blk' and len(parts) > 1 and parts[1].isdigit() and int(parts[1]) < layers:
            blocks[int(parts[1])] += nbytes
            continue
        other += nbytes
        if parts[0] == 'output':
            output += nbytes
    heads = get('attention.head_count') or 1
    heads = max(heads) if isinstance(heads, list) else heads
    kv_heads = get('attention.head_count_kv') or heads
    width = get('embedding_length') or 0
    key = get('attention.key_length') or (width // heads if heads else 0)
    value = get('attention.value_length') or key
    window = get('attention.sliding_window')
    pattern = get('attention.sliding_window_pattern')
    interval = get('full_attention_interval')
    per_token = []
    for index in range(layers):
        heads_kv = kv_heads[index] if isinstance(kv_heads, list) and index < len(kv_heads) else kv_heads
        if isinstance(heads_kv, list):
            heads_kv = max(heads_kv)
        full = True
        if isinstance(interval, int) and interval > 1:
            full = (index + 1) % interval == 0  # hybrid models: the other layers keep a fixed recurrent state
            if not full:
                per_token.append(('state', 0))
                continue
        if isinstance(pattern, list) and index < len(pattern):
            full = not pattern[index]
        per_token.append(('window' if not full and window else 'full', int(heads_kv or 0) * (key + value) * kv_bytes))
    if not any(blocks) and layers:
        # No tensor list: spread the file over the layers (the embeddings and output count as about two more).
        size = float(show.get('_size') or 0)
        blocks = [size / (layers + 2)] * layers
        other = 2 * size / (layers + 2)
        output = size / (layers + 2)
    embedding = next((t.get('shape') for t in show.get('tensors') or [] if t.get('name') == 'token_embd.weight'), None)
    vocab = (int(embedding[-1]) if embedding else 0) or len(info.get('tokenizer.ggml.tokens') or []) or \
        int(get('vocab_size') or 0) or 152064
    return {'layers': layers, 'blocks': blocks, 'other': other, 'output': output, 'kv': per_token,
            'window': int(window or 0), 'vocab': vocab,
            'thinking': 'thinking' in (show.get('capabilities') or []),
            'vision': 'vision' in (show.get('capabilities') or []),
            'parameters': (show.get('details') or {}).get('parameter_size'),
            'quantization': (show.get('details') or {}).get('quantization_level')}


def _kv(entry, num_ctx, window):
    kind, per_token = entry
    if kind == 'state':
        return 4 * MiB
    tokens = min(num_ctx, window) if kind == 'window' and window else num_ctx
    return per_token * tokens


def plan_placement(shape, num_ctx, budget, *, num_batch=256, max_layers=None):
    """GPU layers (counted from the last layer, as llama.cpp offloads them) that fit ``budget`` bytes of VRAM, at
    most ``max_layers``, and the memory the runner must commit on each side."""
    layers = shape['layers']
    compute_gpu = 384 * MiB + shape['vocab'] * num_batch * 4
    kv = [_kv(entry, num_ctx, shape['window']) for entry in shape['kv']]
    gpu_layers, used = 0, CUDA_CONTEXT + compute_gpu
    for index in reversed(range(layers)):
        need = shape['blocks'][index] + kv[index]
        if used + need > budget or (max_layers is not None and gpu_layers >= max_layers):
            break
        used += need
        gpu_layers += 1
    output_on_gpu = (gpu_layers == layers and used + shape['output'] <= budget
                     and (max_layers is None or max_layers > layers))
    if output_on_gpu:
        used += shape['output']
    if gpu_layers == 0:
        used = 0
    cpu_kv = sum(kv[:layers - gpu_layers])
    compute_cpu = 256 * MiB + shape['vocab'] * num_batch * 4
    return {'num_gpu': gpu_layers + (1 if output_on_gpu else 0), 'gpu_layers': gpu_layers, 'layers': layers,
            'vram_bytes': int(used), 'commit_bytes': int(cpu_kv + compute_cpu + RUNNER_OVERHEAD + (VISION_OVERHEAD if shape.get('vision') else 0)),
            'kv_bytes': int(sum(kv)),
            'weight_bytes': int(sum(shape['blocks']) + shape['other']),
            'gpu_weight_bytes': int(sum(shape['blocks'][layers - gpu_layers:]) +
                                    (shape['output'] if output_on_gpu else 0))}


# ---- the dedicated server ---------------------------------------------------------------------------------------

def _executable():
    configured = os.environ.get('RESUMEOPS_OLLAMA_EXE')
    if configured:
        return configured
    found = shutil.which('ollama')
    if found:
        return found
    candidate = Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs' / 'Ollama' / 'ollama.exe'
    return str(candidate) if candidate.is_file() else None


def models_dir():
    return Path(os.environ.get('OLLAMA_MODELS') or Path.home() / '.ollama' / 'models')


class DedicatedServer:
    """Starts the ResumeOps Ollama server on demand (once, under a lock shared by every ResumeOps process)."""

    def __init__(self, root, url=None, spawn=None, start_seconds=90, flash_attention=True):
        self.root = Path(root)
        self.flash_attention = flash_attention
        self.url = (url or dedicated_url(flash_attention)).rstrip('/')
        self.spawn = spawn or self._spawn
        self.start_seconds = start_seconds

    def running(self):
        try:
            return isinstance(_json(self.url + '/api/version', timeout=2).get('version'), str)
        except (OSError, ValueError, AttributeError):
            return False

    def ensure(self):
        from .ollama import OllamaUnavailableError
        if self.running():
            return
        folder = self.root / '.resumeops-ollama'
        folder.mkdir(parents=True, exist_ok=True)
        lock = sqlite3.connect(folder / 'start.sqlite3', timeout=120, isolation_level=None)
        try:
            lock.execute('BEGIN EXCLUSIVE')
            if self.running():
                return
            self.spawn()
            deadline = time.monotonic() + self.start_seconds
            while time.monotonic() < deadline:
                if self.running():
                    return
                time.sleep(0.5)
        finally:
            lock.close()
        raise OllamaUnavailableError(
            f'The ResumeOps Ollama server ({self.url}) did not start. See logs/ollama-dedicated.log, then retry.')

    def _spawn(self):
        from .ollama import OllamaUnavailableError
        executable = _executable()
        if not executable:
            raise OllamaUnavailableError('ollama.exe was not found, so the ResumeOps Ollama server cannot start.')
        port = urlsplit(self.url).port
        env = dict(os.environ, OLLAMA_HOST=f'127.0.0.1:{port}', OLLAMA_MODELS=str(models_dir()),
                   # Never prune: the shared service may be downloading into the same folder.
                   OLLAMA_NOPRUNE='1', OLLAMA_MAX_LOADED_MODELS='1', OLLAMA_NUM_PARALLEL='1',
                   OLLAMA_MAX_QUEUE='8', OLLAMA_KEEP_ALIVE='5m',
                   OLLAMA_FLASH_ATTENTION='1' if self.flash_attention else '0',
                   OLLAMA_KV_CACHE_TYPE='q8_0' if self.flash_attention else 'f16',
                   OLLAMA_CONTEXT_LENGTH='8192', OLLAMA_LOAD_TIMEOUT='30m')
        env.pop('OLLAMA_ORIGINS', None)
        logs = self.root / 'logs'
        logs.mkdir(parents=True, exist_ok=True)
        log_path = logs / 'ollama-dedicated.log'
        if log_path.is_file() and log_path.stat().st_size > 20 * MiB:
            log_path.replace(logs / 'ollama-dedicated.previous.log')
        flags = 0
        if os.name == 'nt':
            # Below normal priority (inherited by its runners), no console, independent of the caller's console.
            flags = 0x00004000 | 0x00000008 | 0x00000200
        with open(log_path, 'ab') as log:
            process = subprocess.Popen([executable, 'serve'], env=env, stdin=subprocess.DEVNULL, stdout=log,
                                       stderr=subprocess.STDOUT, creationflags=flags, close_fds=True)
        try:
            (self.root / '.resumeops-ollama' / f'server-{port}.pid').write_text(str(process.pid), encoding='ascii')
        except (OSError, AttributeError, TypeError):
            pass

    def pid(self):
        try:
            return int((self.root / '.resumeops-ollama' / f'server-{urlsplit(self.url).port}.pid').read_text())
        except (OSError, ValueError):
            return None


# ---- keeping the runner out of the way -------------------------------------------------------------------------

_lowered = set()


def _children(parent):
    """Process ids of the direct children of ``parent`` (Windows), with their executable names."""
    if os.name != 'nt' or not parent:
        return []
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [('size', wintypes.DWORD), ('usage', wintypes.DWORD), ('pid', wintypes.DWORD),
                    ('heap', ctypes.c_size_t), ('module', wintypes.DWORD), ('threads', wintypes.DWORD),
                    ('parent', wintypes.DWORD), ('base', ctypes.c_long), ('flags', wintypes.DWORD),
                    ('exe', ctypes.c_wchar * 260)]

    kernel = ctypes.windll.kernel32
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snapshot = kernel.CreateToolhelp32Snapshot(2, 0)
    if not snapshot or snapshot == wintypes.HANDLE(-1).value:
        return []
    found = []
    try:
        entry = Entry()
        entry.size = ctypes.sizeof(Entry)
        more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            if entry.parent == parent:
                found.append((entry.pid, entry.exe))
            more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    return found


def lower_priority(pid):
    """Low memory priority (its pages, including the model file's, are reclaimed first) and low I/O priority, so a
    large model paged from disk never crowds out the other services. Its CPU priority is already below normal."""
    if os.name != 'nt':
        return False
    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(0x0200 | 0x1000, False, pid)  # PROCESS_SET_INFORMATION | QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    try:
        memory = ctypes.c_ulong(1)  # MEMORY_PRIORITY_VERY_LOW: its pages are the first to be reused
        lowered = bool(kernel.SetProcessInformation(handle, 0, ctypes.byref(memory), ctypes.sizeof(memory)))
        io = ctypes.c_ulong(1)  # IoPriorityLow
        ctypes.windll.ntdll.NtSetInformationProcess(handle, 33, ctypes.byref(io), ctypes.sizeof(io))
        return lowered
    finally:
        kernel.CloseHandle(handle)


def _alive(pid):
    """True while process ``pid`` is running (Windows)."""
    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    try:
        code = ctypes.c_ulong(0)
        return bool(kernel.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == 259  # STILL_ACTIVE
    finally:
        kernel.CloseHandle(handle)


_watching = set()


def lower_runners(server, interval=2.0, children=None, lower=None, alive=None):
    """Lower the priority of every model runner the dedicated server starts, for as long as that server runs: one
    background thread per server process. (A runner of the previous model may still be exiting when the next one
    starts, so the watcher never stops at the first runner it finds.)"""
    parent = server.pid() if server is not None else None
    if os.name != 'nt' or not parent or parent in _watching:
        return None
    children, lower, alive = children or _children, lower or lower_priority, alive or _alive
    _watching.add(parent)

    def watch():
        try:
            while alive(parent):
                for pid, exe in children(parent):
                    if 'ollama' not in exe.lower() and pid not in _lowered and lower(pid):
                        _lowered.add(pid)
                time.sleep(interval)
        finally:
            _watching.discard(parent)

    thread = threading.Thread(target=watch, name='resumeops-runner-priority', daemon=True)
    thread.start()
    return thread


# ---- per-model profile ------------------------------------------------------------------------------------------

class MemoryRefused(Exception):
    pass


class Profile:
    """The runtime plan of one non-default model; shared by every client of that model in this process."""

    _lock = threading.Lock()
    _shapes = {}
    _plans = {}

    def __init__(self, model, root, url=None, server=None):
        self.model = model
        self.root = Path(root)
        self.url = (url or endpoint(model)).rstrip('/')
        self.dedicated = self.url != shared_url()
        self.flash_attention = flash_attention(model)
        self.server = server or (DedicatedServer(self.root, self.url, flash_attention=self.flash_attention)
                                 if self.dedicated else None)
        self.stats_path = self.root / '.resumeops-ollama-runtime.json'
        self.last = None

    # -- facts
    def shape(self):
        with self._lock:
            cached = self._shapes.get(self.model)
        if cached:
            return cached
        show = _json(shared_url() + '/api/show', {'model': self.model, 'verbose': True}, timeout=60)
        tags = _json(shared_url() + '/api/tags', timeout=10).get('models') or []
        size = next((item.get('size') for item in tags
                     if canonical(item.get('name') or item.get('model') or '') == canonical(self.model)), 0)
        show['_size'] = size
        result = layout(show, kv_bytes=KV_BYTES if self.flash_attention else KV_BYTES_F16)
        result['size'] = size
        with self._lock:
            self._shapes[self.model] = result
        return result

    def stats(self):
        try:
            data = json.loads(self.stats_path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}
        return data.get(self.model, {}) if isinstance(data, dict) else {}

    def _save_stats(self, update):
        with self._lock:
            try:
                data = json.loads(self.stats_path.read_text(encoding='utf-8'))
                if not isinstance(data, dict):
                    data = {}
            except (OSError, ValueError):
                data = {}
            data[self.model] = {**data.get(self.model, {}), **update}
            temporary = self.stats_path.with_suffix('.tmp')
            try:
                temporary.write_text(json.dumps(data, indent=1, sort_keys=True), encoding='utf-8')
                temporary.replace(self.stats_path)
            except OSError:
                pass

    # -- planning
    def placement(self, num_ctx, *, cap=None, memory=None, gpu=None, shared_loaded=None, own_loaded=None):
        """The plan for a load now (no side effects). ``cap``: at most this many GPU layers (after a failed load)."""
        shape = self.shape()
        gpu = gpu if gpu is not None else gpu_memory()
        if shared_loaded is None:
            shared_loaded = resident(shared_url())
        if own_loaded is None:
            own_loaded = resident(self.url) if self.dedicated else []
        if gpu is None:
            budget = 0
        else:
            total, used = gpu
            # VRAM of a model the dedicated server will unload for this one is free again after the switch.
            returned = sum(item['size_vram'] for item in own_loaded)
            reserve = max(0, SHARED_RESERVE - sum(item['size_vram'] for item in shared_loaded))
            budget = max(0, total - used + returned - reserve - VRAM_MARGIN)
        plan = plan_placement(shape, num_ctx, budget, max_layers=cap)
        plan['budget_bytes'] = int(budget)
        plan['mode'] = ('gpu' if plan['gpu_layers'] == plan['layers'] else 'hybrid' if plan['gpu_layers'] else 'cpu')
        memory = memory if memory is not None else system_memory()
        plan['memory'] = memory
        plan['memory_ok'] = True
        if memory is not None:
            plan['commit_needed'] = plan['commit_bytes']
            available = memory['commit_available'] + memory.get('commit_growth', 0)
            plan['memory_ok'] = available - plan['commit_bytes'] >= COMMIT_MARGIN
        return plan

    def memory_message(self, plan):
        memory = plan.get('memory') or {}
        need = (plan.get('commit_needed') or plan['commit_bytes']) + COMMIT_MARGIN
        return (f'{self.model} needs about {need / GiB:.1f} GB of free memory to start (its context cache and '
                f'working buffers), but Windows can commit only '
                f'{(memory.get("commit_available", 0) + memory.get("commit_growth", 0)) / GiB:.1f} GB '
                f'now. Close other programs or enlarge the Windows page file, then retry. The job is kept.')

    def request(self, num_ctx, prompt_tokens, num_predict, base_timeout, base_deadline, cap=None):
        """Settings for one request: {'url', 'options', 'think', 'keep_alive', 'timeout', 'deadline', 'plan'}.
        Starts the dedicated server if needed. Raises MemoryRefused when the load could exhaust memory."""
        if self.server is not None:
            self.server.ensure()
            lower_runners(self.server)
        # One model at a time across the ResumeOps servers: a model on the other one is unloaded first, and its
        # memory counts as free for this plan.
        elsewhere = []
        if self.dedicated:
            for url in dedicated_urls():
                if url.rstrip('/') != self.url:
                    for item in resident(url):
                        elsewhere.append(item)
                        try:
                            _json(url + '/api/generate', {'model': item['name'], 'keep_alive': 0}, timeout=30)
                        except (OSError, ValueError):
                            pass
        loaded = resident(self.url) if self.dedicated else []
        mine = next((item for item in loaded if canonical(item['name'] or '') == canonical(self.model)), None)
        key = (self.model, num_ctx)
        with self._lock:
            previous = self._plans.get(key)
        if mine and previous and mine.get('context_length') in (None, num_ctx) and cap is None:
            plan = previous  # the same options keep the loaded runner (different ones would reload it)
        else:
            others = [item for item in loaded if item is not mine]
            plan = self.placement(num_ctx, cap=cap, own_loaded=(loaded if not mine else others) + elsewhere)
            if not plan['memory_ok']:
                raise MemoryRefused(self.memory_message(plan))
        with self._lock:
            self._plans[key] = plan
        self.last = plan
        shape = self.shape()
        options = {'num_gpu': plan['num_gpu'], 'use_mmap': True, 'num_thread': _threads()}
        if plan['mode'] != 'gpu':
            options['num_batch'] = 256
        stats = self.stats()
        prompt_rate = stats.get('prompt_tps') or (300.0 if plan['mode'] == 'gpu' else 4.0)
        gen_rate = stats.get('eval_tps') or (12.0 if plan['mode'] == 'gpu' else 0.25)
        load = stats.get('load_seconds', LOAD_SECONDS) if not mine else 0
        first_token = min(4 * 3600, max(base_timeout, 2 * load + 3 * prompt_tokens / prompt_rate + 300))
        deadline = min(12 * 3600, max(base_deadline, first_token + 3 * num_predict / gen_rate))
        return {'url': self.url, 'options': options, 'think': False if shape['thinking'] else None,
                'keep_alive': '5m' if self.dedicated else None, 'timeout': first_token, 'deadline': deadline,
                'plan': plan}

    def observe(self, final, num_ctx):
        """Learn speeds and the runner's committed memory from a finished request."""
        update = {}
        if final.get('eval_count') and final.get('eval_duration'):
            update['eval_tps'] = round(final['eval_count'] / (final['eval_duration'] / 1e9), 3)
        if final.get('prompt_eval_count') and final.get('prompt_eval_duration') and final['prompt_eval_count'] > 64:
            update['prompt_tps'] = round(final['prompt_eval_count'] / (final['prompt_eval_duration'] / 1e9), 3)
        if (final.get('load_duration') or 0) > 5e9:
            update['load_seconds'] = round(final['load_duration'] / 1e9, 1)
        for item in resident(self.url):
            if canonical(item['name'] or '') == canonical(self.model):
                update['last_vram_bytes'] = int(item['size_vram'])
        if self.last:
            update['last_plan'] = {key: self.last[key] for key in ('num_gpu', 'gpu_layers', 'layers', 'mode')}
        if update:
            update['updated'] = time.time()
            update['load_error'] = None  # it answered: an earlier failed load no longer describes it
            self._save_stats(update)

    def failed(self, message):
        """Remember that the model's runner stopped while loading on this machine (shown in the model list)."""
        self._save_stats({'load_error': str(message)[:300], 'load_error_at': time.time()})

    def release(self):
        """Unload this model from the dedicated server now (end of a job). Never touches the shared service."""
        if not self.dedicated:
            return
        try:
            _json(self.url + '/api/generate', {'model': self.model, 'keep_alive': 0}, timeout=30)
        except (OSError, ValueError):
            pass


def release(ai):
    profile = getattr(ai, 'profile', None)
    if isinstance(profile, Profile):
        profile.release()


def is_memory_error(text):
    text = (text or '').lower()
    return any(marker in text for marker in ('out of memory', 'cudamalloc', 'unable to allocate', 'failed to allocate',
                                             'insufficient memory', 'not enough memory', 'requires more system memory'))


def read_error(exc):
    """Ollama's error text from an HTTPError body, if any."""
    if not isinstance(exc, HTTPError):
        return ''
    try:
        body = exc.read().decode('utf-8', 'replace')
        return str(json.loads(body).get('error') or body)[:500]
    except (OSError, ValueError, AttributeError):
        return ''


def inventory(url=None):
    """Installed models on the shared service (the dedicated server reads the same files)."""
    try:
        return _json((url or shared_url()) + '/api/tags', timeout=5).get('models') or []
    except (OSError, ValueError, AttributeError, URLError):
        return None
