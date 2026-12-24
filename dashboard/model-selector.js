'use strict';

// The operator's AI model dropdown (Create Resume and Candidates). One persisted choice for the workspace: a resume
// submitted now is pinned to the model selected now and keeps it through every AI step and retry. The list shows
// each model's size, whether it is installed and where it runs on this laptop; the details panel (an overlay, so the
// page never moves) shows its memory layout, measured speed and what to expect. The free cloud models (Groq,
// Cloudflare Workers AI) run off this laptop: their panel shows the free limits, the usage per day, what is left and
// where requests go past them. The OpenRouter models are listed for the fictional test candidates only, never chosen.
(function () {
  const instances = [...document.querySelectorAll('[data-model-selector]')].filter(node => !node.hidden);
  let state = null;
  let saving = Promise.resolve();
  let timer = null;

  window.ResumeModelSelector = {settled: () => saving.catch(() => {}), current: () => state && state.current};
  if (!instances.length) return;

  const gb = bytes => Number.isFinite(bytes) && bytes > 0
    ? `${(bytes / 1e9).toLocaleString(undefined, {maximumFractionDigits: bytes >= 1e10 ? 0 : 1})} GB` : '';
  const make = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  // Weights that fit neither the GPU share nor the free memory are read from disk while the model writes.
  const fromDisk = model => {
    const a = model.availability || {};
    return model.installed && model.server !== 'shared' && a.weight_bytes && a.ram_available &&
      a.weight_bytes - (a.gpu_weight_bytes || 0) > a.ram_available;
  };

  const isCloud = model => (model.availability || {}).mode === 'cloud';
  const cloudPlace = {groq: 'Groq cloud · free plan', cloudflare: 'Cloudflare Workers AI · free allocation',
                      openrouter: 'OpenRouter · free models'};

  function placement(model) {
    const a = model.availability || {};
    if (isCloud(model)) {
      const cloud = model.cloud || {};
      if (cloud.synthetic_only) return {key: 'blocked', text: 'Fictional test candidates only'};
      if (!model.installed) return {key: 'missing', text: `No ${cloud.provider || 'API'} key`};
      if (a.memory_ok === false) return {key: 'blocked', text: 'Not a free plan: not used'};
      return {key: 'gpu', text: cloudPlace[model.server] || 'Cloud · free plan'};
    }
    if (model.installed === false) return {key: 'missing', text: 'Not installed'};
    if (model.installed === null || model.installed === undefined) {
      return {key: 'unknown', text: 'Status unavailable'};
    }
    if (model.load_error) return {key: 'blocked', text: 'Did not load on this laptop'};
    if (a.memory_ok === false) return {key: 'blocked', text: 'Needs more free memory'};
    if (a.mode === 'shared') return {key: 'gpu', text: 'GPU · shared Ollama'};
    if (a.mode === 'gpu') return {key: 'gpu', text: 'GPU'};
    if (a.mode === 'hybrid') {
      return {key: 'hybrid',
              text: `GPU + CPU · ${a.gpu_layers}/${a.layers} layers on GPU`};
    }
    if (a.mode === 'cpu') return {key: 'cpu', text: 'CPU only'};
    return {key: 'unknown', text: 'Layout unavailable'};
  }

  const sizeBytes = model => model.size || model.download_bytes || 0;
  const shortNames = {
    'gemma4:26b-a4b-it-qat': 'Gemma 4 26B',
    'gemma4:31b-it-qat': 'Gemma 4 31B',
    'qwen3:30b-a3b-instruct-2507-q4_K_M': 'Qwen3 30B',
    'mistral-small3.2:24b': 'Mistral 3.2 24B',
  };
  const shortName = model => shortNames[model.name] || model.short || model.label || model.name;

  function optionText(model) {
    const name = shortName(model);
    if (isCloud(model)) {
      const cloud = model.cloud || {};
      return [name, cloud.synthetic_only ? 'fictional tests only' : model.installed ? '' : 'no API key']
        .filter(Boolean).join(' · ');
    }
    return [name, gb(sizeBytes(model))].filter(Boolean).join(' · ');
  }
  const unselectable = model => model.installed === false || Boolean(model.cloud && model.cloud.synthetic_only);

  const count = value => Number.isFinite(value) ? value.toLocaleString() : '?';
  const clock = seconds => Number.isFinite(seconds)
    ? new Date(seconds * 1000).toLocaleString(undefined, {dateStyle: 'medium', timeStyle: 'short'}) : '';

  const plural = (value, word) => `${count(value)} ${word}${value === 1 ? '' : 's'}`;
  const byName = name => (state.catalog ? state.catalog.models : []).find(item => item.name === name);

  function limitText(model, limits, cloud) {
    if (model.server === 'cloudflare') {
      return `${count(limits.neurons_per_day)} neurons a day, reset at 00:00 UTC (ResumeOps stops at ` +
        `${count(cloud.cap)})`;
    }
    if (model.server === 'openrouter') {
      return `${count(limits.requests_per_minute)} requests a minute and ${count(limits.requests_per_day)} a day`;
    }
    return `${count(limits.requests_per_minute)} requests and ${count(limits.tokens_per_minute)} tokens a minute; ` +
      `${count(limits.requests_per_day)} requests and ${count(limits.tokens_per_day)} tokens a day`;
  }

  function leftText(model, left, need) {
    const resumes = `about ${plural(left.resumes, 'resume')}`;
    if (model.server === 'cloudflare') {
      return `about ${count(Math.round(left.neurons))} neurons · ${resumes} (about ${count(Math.round(need.neurons))} ` +
        'neurons each)';
    }
    if (model.server === 'openrouter') {
      return `${count(left.requests)} requests · ${resumes} (about ${count(need.requests)} requests each)`;
    }
    return `${count(left.requests)} requests · about ${count(left.tokens)} tokens · ${resumes} (about ` +
      `${count(need.requests)} requests and ${count(need.tokens)} tokens each)`;
  }

  // A free cloud model: its limits (and who shares them), the checks that keep it free, today's use, what is left,
  // and where requests go past them.
  function cloudFacts(model, add) {
    const cloud = model.cloud || {};
    const usage = cloud.usage;
    add('Runs on', `${cloud.provider || 'Cloud'} (${model.address}), free plan only` +
      (cloud.preview ? ' · a preview model, which the provider may withdraw at short notice' : ''));
    add('Free limits', limitText(model, cloud.limits || {}, cloud) + ((cloud.shared_with || []).length
      ? '; shared with ' + cloud.shared_with.map(name => shortName(byName(name) || {name})).join(', ') : ''));
    if (cloud.plan) {
      add('Free plan', cloud.plan.free ? `Confirmed ${clock(cloud.plan.checked)}, and checked before every request`
        : `Not free (${cloud.plan.reason || count(cloud.plan.limit_requests) + ' requests a day'}): not used`);
    } else if (cloud.key) {
      add('Free plan', 'Checked before every request');
    }
    if (usage) {
      const today = (usage.history || []).find(day => day.day === usage.today) ||
        {requests: 0, tokens: 0, neurons: 0, resumes: 0, fallback_requests: 0, fallback_resumes: 0};
      add('Today', `${count(today.requests)} requests · ${count(today.tokens)} tokens · ` +
        (model.server === 'cloudflare' ? `${count(Math.round(today.neurons || 0))} neurons · ` : '') +
        plural(today.resumes, 'resume') + (today.fallback_resumes ? ` · ${count(today.fallback_resumes)} moved on` : ''));
      add('Left now', leftText(model, usage.left || {}, usage.per_resume || {}));
      const reported = usage.reported;
      if (model.server === 'groq' && reported && Number.isFinite(reported.reset_requests) &&
          reported.remaining_requests < reported.limit_requests) {
        add('Daily requests full again', clock(reported.at + reported.reset_requests) + ' (as Groq reported)');
      }
      if (usage.blocked_until) add('Free limit reached', `Until ${clock(usage.blocked_until.until)}`);
      const past = (usage.history || []).filter(day => day.day !== usage.today);
      if (past.length) {
        add('Earlier days', past.map(day => `${day.day}: ${count(day.requests)} requests, ${count(day.tokens)} ` +
          `tokens, ${count(day.resumes)} resumes`).join('; '));
      }
    }
    const next = (cloud.chain || []).map(name => {
      const other = byName(name);
      const left = other && other.cloud && other.cloud.usage && other.installed
        ? ` (about ${plural(other.cloud.usage.left.resumes, 'resume')} left)` : other && !other.installed ? ' (no key)' : '';
      return shortName(other || {name}) + left;
    });
    add('Past the limits', 'Requests move to ' + [...next, model.fallback].join(', then ') +
      ', and the resume says which model wrote what');
    add('Privacy', cloud.synthetic_only
      ? 'For the fictional test candidates only: its provider keeps or may use what is sent, so real candidates’ ' +
        'facts never go to it, not even with personal details withheld'
      : 'Name, contact details, links and ID numbers are withheld; uploaded resumes are read on this laptop');
  }

  const badge = (text, kind) => make('span', `rm-badge rm-badge-${kind}`, text);

  function detail(model) {
    const box = make('div', 'rm-model-card');
    const head = make('div', 'rm-model-card-head');
    head.append(make('strong', '', model.label || model.name), make('code', '', model.name));
    box.append(head);
    const badges = make('div', 'rm-badges');
    const where = placement(model);
    const cloud = isCloud(model);
    badges.append(badge(cloud ? (model.installed ? 'API key set' : 'No API key')
                        : model.installed ? 'Installed' : model.installed === false ? 'Not installed' : 'Unknown',
                        model.installed ? 'ok' : 'warn'));
    if (model.installed) {
      badges.append(badge(where.text, where.key === 'gpu' ? 'ok' : where.key === 'blocked' ? 'bad' : 'info'));
    }
    if (model.loaded) {
      badges.append(badge(`Loaded now${model.loaded.vram_bytes ? ' · ' + gb(model.loaded.vram_bytes) + ' VRAM' : ''}`, 'ok'));
    }
    if (model.default) badges.append(badge('Default', 'info'));
    box.append(badges);
    const facts = make('dl', 'rm-facts');
    const add = (term, value) => { if (value) facts.append(make('dt', '', term), make('dd', '', value)); };
    add('Size', gb(model.size) || (model.download_bytes ? `${gb(model.download_bytes)} download` : ''));
    add('Parameters', [model.parameters, model.architecture === 'moe' ? 'mixture of experts' : 'dense']
      .filter(Boolean).join(', '));
    add('Quantization', model.quantization);
    const at = model.address ? ` (${model.address})` : '';
    if (cloud) cloudFacts(model, add);
    else add('Runs on', (model.server === 'shared' ? 'Shared Ollama service' : 'ResumeOps Ollama server') + at);
    // Two Ollama servers run on this laptop, and "ollama ps" lists only the shared one: name both.
    if (!cloud && Array.isArray(state.loaded)) {
      add('In memory now', state.loaded.map(item => `${item.name} on ${item.address}` +
        (item.server === 'resumeops' ? '' : ' (shared with other programs)')).join('; ') || 'No model');
    }
    const a = model.availability || {};
    if (a.layers && model.server !== 'shared') {
      add('GPU share', `${a.gpu_layers} of ${a.layers} layers` +
        (a.gpu_weight_bytes ? ` (${gb(a.gpu_weight_bytes)} of ${gb(a.weight_bytes)})` : ''));
    }
    if (model.measured) {
      add('Measured speed', `${model.measured.tokens_per_second.toLocaleString(undefined, {maximumFractionDigits: 1})}` +
        ' tokens/s' + (model.measured.load_seconds ? ` · load ${Math.round(model.measured.load_seconds)} s` : ''));
    } else if (model.installed && model.server !== 'shared' && !cloud) {
      add('Measured speed', 'Not measured yet');
    }
    add('Licence', model.license);
    box.append(facts);
    const notes = [];
    if (model.installed === false && !cloud) notes.push(`Install it on the RTX laptop with: ollama pull ${model.name}`);
    if (model.load_error) {
      notes.push(`Its last load stopped on this laptop: ${model.load_error} A resume with it fails; it is never ` +
                 'switched to another model. It may work after an Ollama update.');
    }
    if (a.message) notes.push(a.message);
    if (fromDisk(model)) {
      notes.push('Most weights are read from disk while it writes: a resume can take hours. The job keeps its progress.');
    } else if (model.installed && (a.mode === 'hybrid' || a.mode === 'cpu')) {
      notes.push('Part of this model runs on the CPU, so resumes take longer than with the default model.');
    }
    for (const note of notes) box.append(make('p', 'rm-note', note));
    return box;
  }

  function idleText() {
    if (state.selection_error) return state.selection_error;
    if (!state.catalog) return 'Model status is unavailable: Ollama did not answer.';
    if (state.catalog.installed_inventory === false) return 'Ollama did not answer, so installation status is unknown.';
    return `New resumes use ${state.current}.`;
  }

  function render() {
    if (!state) return;
    const models = [...(state.catalog ? state.catalog.models : [])]
      .sort((a, b) => (sizeBytes(a) || Infinity) - (sizeBytes(b) || Infinity));
    const model = models.find(item => item.name === state.current);
    for (const root of instances) {
      const select = root.querySelector('select');
      const choices = models.map(item => {
        const option = new Option(optionText(item), item.name);
        option.disabled = unselectable(item);
        return option;
      });
      if (state.current && !model) {
        const unknown = new Option(`${state.current} (not in the list)`, state.current);
        unknown.disabled = true;
        choices.unshift(unknown);
      }
      // Rebuilt only when something changed: an open list is never closed under the operator.
      const signature = choices.map(option => `${option.value}|${option.text}|${option.disabled}`).join('\n');
      if (select.dataset.signature !== signature) {
        select.replaceChildren(...choices);
        select.dataset.signature = signature;
      }
      select.value = state.current || '';
      select.disabled = !models.length;
      select.title = model ? optionText(model) : '';
      root.querySelector('.rm-model-detail').replaceChildren(...(model ? [detail(model)] : []));
      root.querySelector('.rm-model-current').textContent = idleText();
      const status = root.querySelector('.rm-model-status');
      if (!status.dataset.show) status.textContent = idleText();
    }
  }

  // A message about the operator's own action floats under the control for a moment (an error stays until the next
  // action); the status element always holds the latest message for screen readers.
  function say(text, {error = false, sticky = false} = {}) {
    for (const root of instances) {
      const status = root.querySelector('.rm-model-status');
      clearTimeout(status.hideTimer);
      status.textContent = text;
      status.dataset.show = '1';
      status.classList.toggle('rm-model-status-error', error);
      if (!error && !sticky) {
        status.hideTimer = setTimeout(() => {
          delete status.dataset.show;
          status.classList.remove('rm-model-status-error');
          if (state) status.textContent = idleText();
        }, 4000);
      }
    }
  }

  async function load(quiet) {
    try {
      const response = await ResumeAuth.call('/api/ollama-model');
      if (response.status === 403) { instances.forEach(root => root.remove()); return; }
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Could not load the model list.');
      result.current = result.selected || result.default;
      state = result;
      render();
      if (!quiet && result.selection_error) say(result.selection_error, {error: true});
    } catch (error) {
      if (!quiet) say(error.message, {error: true});
    }
  }

  async function choose(model) {
    const previous = state.current;
    say('Saving…', {sticky: true});
    for (const root of instances) root.querySelector('select').disabled = true;
    saving = (async () => {
      try {
        const response = await ResumeAuth.call('/api/ollama-model', {method: 'POST',
          headers: {'Content-Type': 'application/json'}, body: JSON.stringify({model})});
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || 'Could not save the model.');
        state.selected = result.selected;
        state.current = result.selected || state.default;
        state.selection_error = null;
        render();
        say(`Saved. New resumes use ${state.current}.`);
      } catch (error) {
        state.current = previous;
        render();
        say(error.message, {error: true});
        throw error;
      }
    })();
    await saving.catch(() => {});
  }

  function setOpen(root, open) {
    const button = root.querySelector('.rm-model-info');
    const panel = root.querySelector('.rm-model-panel');
    button.setAttribute('aria-expanded', String(open));
    panel.hidden = !open;
    panel.style.transform = '';
    if (open) {
      // Kept inside the window on every screen size.
      const box = panel.getBoundingClientRect();
      const shift = box.left < 8 ? 8 - box.left : box.right > innerWidth - 8 ? innerWidth - 8 - box.right : 0;
      if (shift) panel.style.transform = `translateX(${shift}px)`;
    }
  }

  for (const [index, root] of instances.entries()) {
    const id = `rm-model-${index}`;
    root.classList.add('rm-model');
    const field = make('div', 'rm-model-field');
    const label = make('label', 'rm-model-label', 'AI model');
    label.htmlFor = id;
    const select = make('select', 'rm-model-select');
    select.id = id;
    select.disabled = true;
    select.append(new Option('Loading models…', ''));
    field.append(label, select);
    const info = make('button', 'rm-model-info');
    info.type = 'button';
    info.setAttribute('aria-label', 'Model information');
    info.setAttribute('aria-expanded', 'false');
    info.setAttribute('aria-controls', `${id}-panel`);
    info.title = 'Model information';
    info.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="9"/>' +
      '<path d="M12 11v6M12 7.5v.01"/></svg>';
    const panel = make('div', 'rm-model-panel');
    panel.id = `${id}-panel`;
    panel.hidden = true;
    panel.setAttribute('role', 'region');
    panel.setAttribute('aria-label', 'Selected model details');
    const detailBox = make('div', 'rm-model-detail');
    const foot = make('div', 'rm-model-foot');
    const current = make('p', 'rm-model-current', 'Loading models…');
    const refresh = make('button', 'rm-model-refresh', 'Refresh');
    refresh.type = 'button';
    refresh.title = 'Read installation, memory and loaded status again';
    foot.append(current, refresh);
    panel.append(detailBox, foot);
    const status = make('p', 'rm-model-status', 'Loading models…');
    status.id = `${id}-status`;
    status.setAttribute('role', 'status');
    select.setAttribute('aria-describedby', status.id);
    root.append(field, info, panel, status);
    select.addEventListener('change', () => choose(select.value));
    info.addEventListener('click', () => setOpen(root, panel.hidden));
    refresh.addEventListener('click', () => load(false));
    root.addEventListener('keydown', event => {
      if (event.key === 'Escape' && !panel.hidden) { setOpen(root, false); info.focus(); }
    });
  }
  document.addEventListener('click', event => {
    for (const root of instances) {
      if (!root.contains(event.target) && !root.querySelector('.rm-model-panel').hidden) setOpen(root, false);
    }
  });
  load(false);
  const poll = () => {
    clearInterval(timer);
    timer = document.visibilityState === 'visible' ? setInterval(() => load(true), 30000) : null;
  };
  document.addEventListener('visibilitychange', poll);
  poll();
})();
