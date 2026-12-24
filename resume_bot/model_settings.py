"""Workspace-wide Ollama preference shared by the dashboard and watcher.

The operator chooses one model from the ResumeOps list (resume_bot.model_runtime.CATALOG). Every job records the
model selected when it was submitted and keeps it through extraction, drafting, AI edits and retries; a model that
cannot run is reported, never replaced by another one. The one exception is GPT-OSS 120B on Groq's free plan
(resume_bot.groq), which runs off this laptop: past its free limits, or when Groq cannot answer, a request runs on the
default model instead, and the job's record says so.
"""
import json
import os
from pathlib import Path
from urllib.request import urlopen

from . import groq
from . import model_runtime as runtime
from .ollama import Ollama, OllamaUnavailableError
from .storage import write_json


class ModelSettings:
    def __init__(self, root, default=None, url=None):
        self.root = Path(root)
        self.path = self.root / '.resumeops-ollama.json'
        self.default = default or os.getenv('OLLAMA_MODEL') or runtime.DEFAULT_MODEL
        self.url = (url or os.getenv('OLLAMA_URL') or runtime.SHARED_URL).rstrip('/')

    def selected(self):
        try:
            stored = json.loads(self.path.read_text(encoding='utf-8'))
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as exc:
            raise OllamaUnavailableError('Cannot read the saved model preference. Re-select a model or restore the service default.') from exc
        if isinstance(stored, dict) and 'model' in stored:
            model = stored['model']
            if model is None or isinstance(model, str) and 0 < len(model) <= 512 and model.strip() == model:
                return model
        raise OllamaUnavailableError('Saved model preference is invalid. Re-select a model or restore the service default.')

    def current(self):
        return self.selected() or self.default

    def client(self, model=None):
        """A client for ``model`` (or the current selection). The default model runs on the shared service exactly
        as before; any other model runs on the dedicated ResumeOps server with its runtime plan."""
        name = model if model is not None else self.current()
        if groq.is_groq(name):
            return groq.GroqModel(self.root, self.fallback_client)
        profile = None
        if runtime.canonical(name) != runtime.canonical(runtime.DEFAULT_MODEL) and runtime.dedicated_enabled():
            profile = runtime.Profile(name, self.root)
        return Ollama(name, self.url, profile=profile)

    def fallback_client(self, max_tokens=None, deadline=None, num_ctx=None):
        """The default model on the shared service, with one request's limits: where Groq's requests go instead."""
        name = self.default if not groq.is_groq(self.default) else runtime.DEFAULT_MODEL
        client = Ollama(name, self.url)
        return client.derive(max_tokens, deadline, num_ctx)

    def installed(self):
        return self.inventory('/api/tags')

    def loaded(self):
        records = [{**item, 'address': runtime.address(self.url)} for item in self.inventory('/api/ps')]
        if runtime.dedicated_enabled():
            for url in runtime.running_dedicated_urls():
                for item in runtime.resident(url):
                    records.append({'name': item['name'], 'digest': item['digest'], 'size': item['size'],
                                    'size_vram': item['size_vram'], 'server': 'resumeops',
                                    'address': runtime.address(url)})
        return records

    def inventory(self, endpoint):
        try:
            with urlopen(self.url + endpoint, timeout=3) as response:
                models = json.load(response)['models']
            if not isinstance(models, list):
                raise ValueError('Expected a model list.')
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise OllamaUnavailableError('Could not read the Ollama model inventory.') from exc
        records = {}
        for item in models:
            if not isinstance(item, dict) or item.get('remote_host') or item.get('remote_model'):
                continue
            name = item.get('name') or item.get('model')
            if isinstance(name, str) and name.strip() == name and 0 < len(name) <= 512 and not name.endswith(':cloud'):
                digest = item.get('digest')
                record = {'name': name, 'digest': digest if isinstance(digest, str) else None}
                for field in ('size', 'size_vram') if endpoint == '/api/ps' else ('size',):
                    value = item.get(field)
                    record[field] = value if type(value) is int and value >= 0 else None
                details = item.get('details') if isinstance(item.get('details'), dict) else {}
                if endpoint == '/api/tags':
                    record['parameters'] = details.get('parameter_size')
                    record['quantization'] = details.get('quantization_level')
                records.setdefault(name, record)
        return sorted(records.values(), key=lambda record: (record['name'].casefold(), record['name']))

    def allowed(self):
        """The models the operator may select: the ResumeOps list, plus the configured default."""
        names = [spec.name for spec in runtime.CATALOG] + [groq.MODEL]
        return names if self.default in names else [self.default, *names]

    def update(self, model):
        if model is not None and (not isinstance(model, str) or not model or len(model) > 512):
            raise ValueError('Choose an installed Ollama model.')
        if model is not None and model not in self.allowed():
            raise ValueError('That model is not in the ResumeOps model list.')
        if groq.is_groq(model):
            if groq.api_key() is None:
                raise ValueError(f'Set the {groq.KEY_VARIABLE} environment variable on the RTX laptop first.')
            ledger = groq.Ledger(self.root)
            plan = ledger.plan(groq.fingerprint(groq.api_key())) if ledger.path.exists() else None
            if plan is not None and not plan['free']:
                raise ValueError('That Groq key belongs to a paid plan; ResumeOps uses only the free plan.')
        elif model is not None and not any(item['name'] == model for item in self.installed()):
            raise ValueError('That model is not installed on this Ollama server.')
        write_json(self.path, {'model': model})

    def cloud_entry(self):
        """GPT-OSS 120B on Groq: "installed" when a key is set; its free-plan limits and the usage per day."""
        cloud = groq.status(self.root)
        plan = cloud['plan']
        if not cloud['key']:
            message = f'Set the {groq.KEY_VARIABLE} environment variable on the RTX laptop to use it.'
        elif plan is not None and not plan['free']:
            message = 'This Groq key belongs to a paid plan: ResumeOps will not use it.'
        else:
            message = None
        return {'name': groq.MODEL, 'label': groq.LABEL, 'architecture': 'moe', 'license': groq.LICENSE,
                'download_bytes': None, 'default': groq.MODEL == self.default, 'installed': cloud['key'],
                'size': None, 'digest': None, 'parameters': '117B (5.1B active)', 'quantization': None,
                'server': 'groq', 'address': groq.HOST, 'loaded': None, 'cloud': cloud,
                'fallback': self.default if not groq.is_groq(self.default) else runtime.DEFAULT_MODEL,
                'availability': {'mode': 'cloud', 'memory_ok': plan is None or bool(plan['free']), 'message': message}}

    def catalog(self, num_ctx=8192):
        """Each listed model with its installation, where it runs and whether it can load with the memory free now.
        Nothing is loaded or started here."""
        try:
            installed = {runtime.canonical(item['name']): item for item in self.installed()}
        except OllamaUnavailableError:
            installed = None
        dedicated = runtime.dedicated_enabled()
        shared_loaded = runtime.resident(self.url)
        running = runtime.running_dedicated_urls() if dedicated else []
        own_loaded = [item for url in running for item in runtime.resident(url)]
        gpu = runtime.gpu_memory()
        memory = runtime.system_memory()
        entries = []
        specs = list(runtime.CATALOG)
        if self.default not in runtime.SPECS:
            specs.insert(0, runtime.Spec(self.default, self.default, 'dense', 0, ''))
        for spec in specs:
            item = (installed or {}).get(runtime.canonical(spec.name))
            on_shared = runtime.canonical(spec.name) == runtime.canonical(runtime.DEFAULT_MODEL) or not dedicated
            loaded = next((x for x in (shared_loaded if on_shared else own_loaded)
                           if runtime.canonical(x['name'] or '') == runtime.canonical(spec.name)), None)
            entry = {'name': spec.name, 'label': spec.label, 'architecture': spec.architecture,
                     'license': spec.license, 'download_bytes': spec.download_bytes or None,
                     'default': spec.name == self.default, 'installed': None if installed is None else item is not None,
                     'size': item.get('size') if item else None, 'digest': item.get('digest') if item else None,
                     'parameters': item.get('parameters') if item else None,
                     'quantization': item.get('quantization') if item else None,
                     'server': 'shared' if on_shared else 'resumeops',
                     'loaded': None if not loaded else {'vram_bytes': loaded['size_vram'], 'bytes': loaded['size']}}
            profile = runtime.Profile(spec.name, self.root, url=self.url if on_shared else
                                      runtime.dedicated_url(spec.flash_attention))
            entry['address'] = runtime.address(profile.url)
            stats = profile.stats()
            if stats.get('load_error'):
                entry['load_error'] = stats['load_error']
            if stats.get('eval_tps'):
                entry['measured'] = {'tokens_per_second': stats['eval_tps'], 'prompt_tokens_per_second':
                                     stats.get('prompt_tps'), 'load_seconds': stats.get('load_seconds'),
                                     'last_plan': stats.get('last_plan')}
            if item and not on_shared:
                try:
                    plan = profile.placement(num_ctx, memory=memory, gpu=gpu, shared_loaded=shared_loaded,
                                             own_loaded=own_loaded)
                    entry['availability'] = {
                        'mode': plan['mode'], 'gpu_layers': plan['gpu_layers'], 'layers': plan['layers'],
                        'memory_ok': plan['memory_ok'], 'commit_needed': plan.get('commit_needed'),
                        'weight_bytes': plan['weight_bytes'], 'gpu_weight_bytes': plan['gpu_weight_bytes'],
                        'ram_available': (memory or {}).get('ram_available'),
                        'message': None if plan['memory_ok'] else profile.memory_message(plan)}
                except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError):
                    entry['availability'] = {'mode': 'unknown', 'memory_ok': None,
                                             'message': 'Could not read this model’s layout from Ollama.'}
            elif item:
                entry['availability'] = {'mode': 'shared', 'memory_ok': True, 'message': None}
            entries.append(entry)
        entries.append(self.cloud_entry())
        return {'models': entries, 'installed_inventory': installed is not None,
                'dedicated': {'enabled': dedicated, 'url': runtime.dedicated_url() if dedicated else None,
                              'running': (runtime.dedicated_url() in running
                                          and runtime.DedicatedServer(self.root).running())},
                'memory': memory, 'gpu': None if gpu is None else {'total': gpu[0], 'used': gpu[1]}}
