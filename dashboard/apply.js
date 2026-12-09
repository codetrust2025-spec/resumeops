/* The public application form (/apply). A new visit starts blank. A draft or interrupted submission can be
   reopened explicitly, with its original private key so a retry still identifies the same application. */
'use strict';
const $ = id => document.getElementById(id);
const form = $('ap-form');
const DRAFT = 'resumeops-apply-draft';
const PENDING = 'resumeops-apply-pending';
const APPS = 'resumeops-applications';
const SESSION = 'resumeops-apply-session';
const store = {
  get(key) { try { return JSON.parse(localStorage.getItem(key)); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* private mode */ } },
  drop(key) { try { localStorage.removeItem(key); } catch { /* private mode */ } },
};
function randomKey(bytes = 32) {
  const data = crypto.getRandomValues(new Uint8Array(bytes));
  return btoa(String.fromCharCode(...data)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
const newApplication = () => ({key: randomKey(), session: randomKey(24)});
let application = newApplication();

const PERSONAL = [['full_name', 'Full name', 'text', true], ['email', 'Gmail ID', 'email', true],
  ['phone', 'Phone', 'tel', true], ['location', 'Current location', 'text', true],
  ['linkedin', 'LinkedIn URL', 'url'], ['github', 'GitHub URL', 'url'], ['portfolio', 'Portfolio URL', 'url']];
const LISTS = {
  education: [['degree', 'Degree', 'text', true, 'e.g. B.Tech'], ['university', 'Institution', 'text', true],
    ['graduation_year', 'Year of completion', 'text', true, 'e.g. 2022'],
    ['specialization', 'Specialization', 'text', true, 'e.g. Computer Science'],
    ['cgpa', 'CGPA / percentage', 'text', true, 'e.g. 8.2 or 78%']],
  work_experience: [['company', 'Employer', 'text', true], ['position', 'Job title', 'text', true],
    ['start', 'Start date', 'text', true, 'e.g. Jul 2022'], ['end', 'End date', 'text', true, 'e.g. Present'],
    ['location', 'Location'], ['responsibilities', 'What you did (one point per line, optional)', 'textarea']],
  // Projects are optional; a project that is entered needs its name.
  projects: [['name', 'Project name', 'text', true], ['stack', 'Technologies used (comma separated)', 'text'],
    ['description', 'What you built (one point per line)', 'textarea']],
};
const NAMES = {education: 'Education', work_experience: 'Job', projects: 'Project'};
// For recruiters only (the operator's Candidates page): never part of the resume.
const SALARY_TYPES = ['', 'Fixed', 'Fixed + variable', 'Variable'];
const RECRUITER = [['dob', 'Date of birth', 'date', true], ['preferred_location', 'Preferred location', 'text', true,
  'e.g. Bengaluru, Pune'], ['current_salary', 'Current salary (CTC)', 'text', true, 'e.g. 6.5 LPA'],
  ['salary_type', 'Is the current salary fixed or variable?', 'select', true, SALARY_TYPES]];
const SALARY = ['current_salary', 'salary_type'];  // a fresher has no current salary
// Naukri headline refresh (Daybreak): the login is sealed in this browser to Daybreak's computers; the password is never
// saved here, in the draft or on the ResumeOps server. Only the email and Daybreak's candidate id travel with the form.
const naukri = {opted: false, email: '', profile: '', state: '', saved: false};
const NAUKRI_DONE = ['connected', 'rejected', 'team', 'expired'];
let editing = null;
const PHOTO_EDGE = 480;          // the passport photo is scaled down in the browser before it is sent
const PHOTO_BYTES = 150 * 1024;  // the server accepts up to this (decoded)

function field([name, label, type = 'text', required = false, hint = ''], path = name) {
  const wrap = document.createElement('label');
  wrap.className = 'ap-field' + (type === 'textarea' ? ' ap-wide' : '');
  const text = document.createElement('span');
  text.textContent = label;
  if (required) {
    const star = document.createElement('span');
    star.className = 'ap-req';
    star.textContent = ' *';
    text.append(star);
  }
  const control = document.createElement(type === 'textarea' ? 'textarea' : type === 'select' ? 'select' : 'input');
  if (type === 'textarea') control.rows = 4;
  else if (type === 'select') {
    for (const option of hint) control.append(new Option(option || 'Select', option));
  } else control.type = type;
  control.name = name;
  control.autocomplete = 'off';
  control.dataset.field = path;
  control.required = required;
  if (type !== 'select') control.maxLength = type === 'textarea' ? 3000 : 300;
  if (type === 'date') control.max = new Date().toISOString().slice(0, 10);
  if (hint && !['textarea', 'select'].includes(type)) control.placeholder = hint;
  const error = document.createElement('small');
  error.className = 'ap-field-error';
  wrap.append(text, control, error);
  return wrap;
}

function addRow(list, values = {}) {
  const rows = form.querySelector(`[data-list="${list}"]`);
  if (rows.children.length >= 20) return null;
  const row = document.createElement('fieldset');
  row.className = 'ap-row';
  const legend = document.createElement('legend');
  row.append(legend);
  const grid = document.createElement('div');
  grid.className = 'ap-grid';
  for (const spec of LISTS[list]) grid.append(field(spec, `${list}.?.${spec[0]}`));
  const remove = document.createElement('button');
  remove.type = 'button';
  remove.className = 'ap-remove';
  remove.textContent = 'Remove';
  remove.addEventListener('click', () => { row.remove(); renumber(list); saveDraft(); });
  row.append(grid, remove);
  rows.append(row);
  for (const [key, value] of Object.entries(values)) {
    const control = row.querySelector(`[name="${key}"]`);
    if (control && value) control.value = value;
  }
  renumber(list);
  return row;
}

function renumber(list) {
  [...form.querySelector(`[data-list="${list}"]`).children].forEach((row, index) => {
    row.querySelector('legend').textContent = `${NAMES[list]} ${index + 1}`;
    for (const control of row.querySelectorAll('[data-field]')) {
      control.dataset.field = `${list}.${index}.${control.name}`;
    }
  });
}

function rowsOf(list) {
  return [...form.querySelector(`[data-list="${list}"]`).children].map(row =>
    Object.fromEntries([...row.querySelectorAll('[data-field]')].map(control => [control.name, control.value])))
    .filter(row => Object.values(row).some(value => value.trim()));
}

function value(name) { return form.querySelector(`[data-field="${name}"]`)?.value || ''; }

function collect() {
  const data = {consent: $('ap-consent').checked, fresher: $('ap-fresher').checked, website: form.elements.website.value};
  for (const [name] of PERSONAL) data[name] = value(name);
  for (const name of ['role', 'years_of_experience', 'skills', 'certifications', 'achievements', 'photo']) data[name] = value(name);
  for (const [name] of RECRUITER) data[name] = value(name);
  if (data.fresher) for (const name of SALARY) data[name] = '';
  for (const list of Object.keys(LISTS)) data[list] = rowsOf(list);
  if (data.fresher) data.work_experience = [];
  data.naukri = {opted: $('ap-naukri-on').checked, email: value('naukri_email').trim().toLowerCase(),
    profile: naukri.profile, state: naukri.state, saved: naukri.saved};
  return data;
}

function fill(data, onlyEmpty = false) {
  if (!data) return;
  for (const [name, val] of Object.entries(data)) {
    if (LISTS[name] || typeof val !== 'string') continue;
    const control = form.querySelector(`[data-field="${name}"]`);
    if (control && val && (!onlyEmpty || !control.value.trim())) control.value = val;
  }
  if (typeof data.fresher === 'boolean' && !onlyEmpty) $('ap-fresher').checked = data.fresher;
  if (data.naukri && typeof data.naukri === 'object' && !onlyEmpty) {
    // A saved application's connection (edit mode) has no "opted" flag: it is connected already.
    const saved = data.naukri.opted === undefined;
    Object.assign(naukri, {opted: saved || data.naukri.opted === true, email: String(data.naukri.email || ''),
      profile: String(data.naukri.profile || ''), state: saved ? 'saved' : String(data.naukri.state || ''),
      saved: saved || data.naukri.saved === true});
    $('ap-naukri-on').checked = naukri.opted;
    const email = form.querySelector('[data-field="naukri_email"]');
    if (email) email.value = naukri.email;
    naukriShown();
  }
  photoShown();
  for (const list of Object.keys(LISTS)) {
    const incoming = Array.isArray(data[list]) ? data[list] : [];
    if (!incoming.length) continue;
    if (onlyEmpty) merge(list, incoming);
    else {
      form.querySelector(`[data-list="${list}"]`).replaceChildren();
      for (const row of incoming) addRow(list, row);
    }
    // A blank first row left from the start is replaced by the document's rows.
    const rows = [...form.querySelector(`[data-list="${list}"]`).children];
    if (onlyEmpty && rows.length > 1) {
      for (const row of rows) {
        if ([...row.querySelectorAll('[data-field]')].every(control => !control.value.trim())) row.remove();
      }
      renumber(list);
    }
  }
  fresherChanged();
}

// A later reading of the upload (the AI reading arrives after the quick one, often after the candidate has typed) adds
// the entries the form does not have and only fills the empty fields of those it has: the same employer, the same
// degree or institution, the same project. Whatever the candidate typed meanwhile never makes an entry look new (a
// typed job title once made every job appear twice, and the untitled copies blocked the application).
const SAME_ENTRY = {work_experience: ['company'], education: ['degree', 'university'], projects: ['name']};
const plain = text => String(text || '').normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();

function merge(list, incoming) {
  const rows = [...form.querySelector(`[data-list="${list}"]`).children];
  const have = rows.map(row => Object.fromEntries([...row.querySelectorAll('[data-field]')]
    .map(control => [control.name, plain(control.value)])));
  const pairs = [];
  incoming.forEach((entry, i) => have.forEach((values, j) => {
    const stated = LISTS[list].map(([key]) => key).filter(key => plain(entry[key]));
    const agree = stated.filter(key => plain(entry[key]) === values[key]).length;
    const named = SAME_ENTRY[list].filter(key => plain(entry[key]));
    // An entry that names none of these (a job title alone) is the same only as a row that says everything it says.
    if (named.length ? named.some(key => plain(entry[key]) === values[key]) : agree && agree === stated.length) {
      pairs.push([agree, i, j]);
    }
  }));
  // The closest pairs first, one row per entry: two jobs at one employer stay two jobs.
  pairs.sort((a, b) => b[0] - a[0] || a[1] - b[1] || a[2] - b[2]);
  const matched = new Map();
  const taken = new Set();
  for (const [, i, j] of pairs) {
    if (matched.has(i) || taken.has(j)) continue;
    matched.set(i, rows[j]);
    taken.add(j);
  }
  incoming.forEach((entry, i) => {
    const row = matched.get(i);
    if (!row) { addRow(list, entry); return; }
    for (const [key, value] of Object.entries(entry)) {
      const control = row.querySelector(`[name="${key}"]`);
      if (control && typeof value === 'string' && value.trim() && !control.value.trim()) control.value = value;
    }
  });
}

let saving = 0;
let applied = false;
let draftActive = false;

function savedDraft() {
  const local = store.get(DRAFT);
  if (local?.form && local.key && local.session) return local;
  // Old interrupted submissions are offered only on request, and corrections require their private link.
  const pending = store.get(PENDING);
  if (pending?.candidate) return null;
  const data = pending?.form || local;
  if (!data || typeof data !== 'object' || Array.isArray(data)) return null;
  return {form: data, key: pending?.key, session: store.get(SESSION)};
}

function draftOption() {
  $('ap-resume').hidden = Boolean(editing || applied || draftActive || !savedDraft());
}

function saveNow(data = collect()) {
  if (editing || applied) return;
  if (!Object.entries(data).some(([name, value]) => {
    if (name === 'naukri') return Boolean(value.email);
    if (name === 'website') return false;
    return typeof value === 'string' ? Boolean(value.trim()) : Array.isArray(value) && value.length > 0;
  })) return;
  store.set(DRAFT, {...application, form: data});
}

function saveDraft() {
  if (editing || applied) return;
  draftActive = true;
  draftOption();
  clearTimeout(saving);
  saving = setTimeout(() => { saving = 0; saveNow(); }, 300);
}
// Leaving or reloading the page (or a phone switching apps) saves at once, not after the typing pause.
function flushDraft() {
  if (!saving || applied || form.hidden) return;
  clearTimeout(saving);
  saving = 0;
  saveNow();
}
addEventListener('pagehide', event => {
  flushDraft();
  if (event.persisted) clearApplication();
});
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') flushDraft(); });
addEventListener('pageshow', event => { if (event.persisted) openFromUrl(); });
addEventListener('storage', event => { if (event.key === DRAFT || event.key === PENDING) draftOption(); });

function fresherChanged() {
  const fresher = $('ap-fresher').checked;
  $('ap-work').hidden = fresher;
  form.querySelector('[data-add="work_experience"]').hidden = fresher;
  for (const control of $('ap-work').querySelectorAll('[data-field]')) control.disabled = fresher;
  for (const name of SALARY) {
    const control = form.querySelector(`[data-field="${name}"]`);
    if (!control) continue;
    control.disabled = fresher;
    control.closest('label').hidden = fresher;
  }
}

// The passport photo: scaled to at most PHOTO_EDGE pixels and re-encoded as JPEG in the browser (a phone photo of
// several megabytes becomes a few dozen kilobytes), kept in a hidden field so the saved draft keeps it too.
let photoOnFile = false;
let photoVersion = 0;
function photoShown() {
  const kept = value('photo');
  $('ap-photo-status').textContent = kept ? `Photo added (${Math.round(kept.length * 0.75 / 1024)} KB).`
    : photoOnFile ? 'Your photo is on file. Choose another to replace it.' : '';
}

async function photoPicked(file) {
  const version = ++photoVersion;
  const hidden = form.querySelector('[data-field="photo"]');
  hidden.value = '';
  const status = $('ap-photo-status');
  photoShown();
  saveDraft();
  if (!file) return;
  if (!/^image\/(jpeg|png)$/.test(file.type)) { status.textContent = 'Choose a JPG or PNG photo.'; return; }
  try {
    const image = await createImageBitmap(file);
    if (version !== photoVersion) { image.close(); return; }
    const scale = Math.min(1, PHOTO_EDGE / Math.max(image.width, image.height));
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(image.width * scale);
    canvas.height = Math.round(image.height * scale);
    canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
    image.close();
    let quality = 0.85, data = canvas.toDataURL('image/jpeg', quality);
    while (data.length * 0.75 > PHOTO_BYTES && quality > 0.4) data = canvas.toDataURL('image/jpeg', quality -= 0.15);
    if (data.length * 0.75 > PHOTO_BYTES) { status.textContent = 'This photo is too large. Choose a smaller photo.'; return; }
    hidden.value = data;
    const slot = $('ap-photo').closest('label').querySelector('.ap-field-error');
    if (slot) slot.textContent = '';
    photoShown();
    saveDraft();
  } catch {
    if (version === photoVersion) status.textContent = 'This photo could not be read. Choose a JPG or PNG photo.';
  }
}

function clearErrors() {
  for (const node of form.querySelectorAll('.ap-field-error')) node.textContent = '';
  for (const node of form.querySelectorAll('[aria-invalid]')) node.removeAttribute('aria-invalid');
  $('ap-error').textContent = '';
}

function showError(message, path) {
  let control = path ? form.querySelector(`[data-field="${path}"]`) : null;
  if (path === 'naukri_password') control = $('ap-naukri-password');
  if (path === 'naukri_consent') control = $('ap-naukri-consent');
  if (!control && path && LISTS[path]) {
    control = form.querySelector(`[data-list="${path}"] [data-field]`) || form.querySelector(`[data-add="${path}"]`);
  }
  if (path === 'consent') control = $('ap-consent');
  if (path === 'photo') control = $('ap-photo');
  $('ap-error').textContent = message;
  if (control) {
    const slot = control.closest('label')?.querySelector('.ap-field-error');
    if (slot) slot.textContent = message;
    control.setAttribute('aria-invalid', 'true');
    control.scrollIntoView({block: 'center', behavior: 'smooth'});
    control.focus({preventScroll: true});
  }
}

// Mandatory facts are checked here too, so a candidate sees every gap at once on a phone (the server decides).
function check(data) {
  const need = [['full_name', 'Enter your full name.'], ['email', 'Enter your email address.'],
    ['phone', 'Enter your phone number.'], ['location', 'Enter your city.'], ['role', 'Enter the target role.']];
  need.push(['dob', 'Enter your date of birth.'], ['preferred_location', 'Enter your preferred location.']);
  if (!data.fresher) need.push(['current_salary', 'Enter your current salary.'],
    ['salary_type', 'Choose whether your current salary is fixed or variable.']);
  for (const [name, message] of need) if (!data[name].trim()) return [message, name];
  if (!data.photo && !photoOnFile) return ['Add a passport size photo (JPG or PNG).', 'photo'];
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email.trim())) return ['Enter a valid email address.', 'email'];
  const digits = data.phone.replace(/\D/g, '').length;
  if (digits < 7 || digits > 15) return ['Enter a valid phone number (7 to 15 digits).', 'phone'];
  // Technical skills and projects are optional; a fresher has no employment to enter.
  const lists = [['education', 'Add your education: degree, institution, year, specialization and CGPA / percentage.'],
    ['work_experience', 'Add your employment (or tick "I am a fresher").'], ['projects', null]];
  for (const [list, message] of lists) {
    if (list === 'work_experience' && data.fresher) continue;
    if (!data[list].length && message) return [message, list];
    for (const [index, row] of data[list].entries()) {
      for (const [name, label, , required] of LISTS[list]) {
        if (required && !(row[name] || '').trim()) return [`${NAMES[list]} ${index + 1}: enter ${label.toLowerCase()}.`, `${list}.${index}.${name}`];
      }
    }
  }
  if (data.naukri.opted && !naukri.hidden) {
    const verified = data.naukri.profile && data.naukri.email === naukri.email && !['rejected', 'expired', ''].includes(naukri.state);
    if (!verified) return ['Verify your Naukri login, or untick the Naukri option.', 'naukri_email'];
  }
  if (!data.consent) return ['Confirm the details and agree to the processing.', 'consent'];
  return null;
}

// Naukri headline refresh --------------------------------------------------------------------------------------------

const NAUKRI_TEXT = {saved: 'Your Naukri account is connected to Daybreak. Verify again only to change the login.',
  delivering: 'Sent to Daybreak. Waiting for its computers…', signing_in: 'Signing in to Naukri (read-only)…'};

function naukriShown(message) {
  $('ap-naukri-fields').hidden = !$('ap-naukri-on').checked;
  if (message !== undefined) $('ap-naukri-status').textContent = message;
  else if (NAUKRI_TEXT[naukri.state]) $('ap-naukri-status').textContent = NAUKRI_TEXT[naukri.state];
  $('ap-naukri-status').dataset.state = naukri.state;
}

const bytes64 = buffer => btoa(String.fromCharCode(...new Uint8Array(buffer)));

// Byte-compatible with Daybreak's sealCredential (companion/credential-envelope.mjs): AES-256-GCM over {"password"}
// with the delivery's details as additional data, the AES key wrapped with the computer's RSA-OAEP-3072 key.
async function sealFor(slot, password) {
  const meta = {version: 1, candidateId: slot.candidateId, workerId: slot.workerId, enrollmentId: slot.id,
    keyId: slot.keyId, email: slot.email, expiresAt: slot.expiresAt};
  const encoder = new TextEncoder();
  const target = await crypto.subtle.importKey('jwk', slot.publicKey, {name: 'RSA-OAEP', hash: 'SHA-256'}, false, ['encrypt']);
  const key = await crypto.subtle.generateKey({name: 'AES-GCM', length: 256}, true, ['encrypt']);
  const raw = new Uint8Array(await crypto.subtle.exportKey('raw', key));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const plain = encoder.encode(JSON.stringify({password}));
  try {
    const ciphertext = await crypto.subtle.encrypt({name: 'AES-GCM', iv, additionalData: encoder.encode(JSON.stringify(meta))}, key, plain);
    const wrappedKey = await crypto.subtle.encrypt({name: 'RSA-OAEP'}, target, raw);
    return {...meta, iv: bytes64(iv), wrappedKey: bytes64(wrappedKey), ciphertext: bytes64(ciphertext)};
  } finally { raw.fill(0); plain.fill(0); }
}

async function naukriPost(session, body, headers = {}) {
  const response = await fetch('/apply/api/naukri', {method: 'POST', credentials: 'same-origin', cache: 'no-store',
    headers: {'Content-Type': 'application/json', ...headers}, body: JSON.stringify({session, ...body})});
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw Object.assign(new Error(result.error || 'Naukri could not be verified right now. Try again.'),
    {field: result.field, human: result.human_check});
  return result;
}

let naukriBusy = false;
async function naukriVerify() {
  if (naukriBusy) return;
  const scope = application;
  clearErrors();
  const email = value('naukri_email').trim().toLowerCase();
  const password = $('ap-naukri-password');
  if (!value('full_name').trim()) return showError('Enter your full name above first.', 'full_name');
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return showError('Enter the email you sign in to Naukri with.', 'naukri_email');
  if (!password.value) return showError('Enter your Naukri password.', 'naukri_password');
  if (!$('ap-naukri-consent').checked) return showError('Allow ResumeOps to update your Naukri headline first.', 'naukri_consent');
  naukriBusy = true;
  $('ap-naukri-verify').disabled = true;
  naukri.state = '';
  naukriShown('Preparing a secure connection…');
  try {
    const auth = editing ? {'X-Candidate-Id': editing.candidate, 'X-Candidate-Key': editing.key} : {};
    let prepared;
    for (let attempt = 1; ; attempt++) {
      try {
        const proof = await humanHeaders();
        if (scope !== application) return;
        prepared = await naukriPost(scope.session, {action: 'prepare', name: value('full_name'), email},
          {...auth, ...proof});
        break;
      } catch (error) {
        if (scope !== application) return;
        if (!error.human || attempt >= 3) throw error;
        resetHuman();
      }
    }
    if (scope !== application) return;
    let envelopes;
    try {
      envelopes = await Promise.all(prepared.deliveries.map(slot => sealFor(slot, password.value)));
    } finally {
      if (scope === application) password.value = '';
    }
    if (scope !== application) return;
    const sent = await naukriPost(scope.session, {action: 'commit', profile: prepared.candidate.id, envelopes});
    if (scope !== application) return;
    Object.assign(naukri, {opted: true, email, profile: prepared.candidate.id, state: sent.state, saved: false});
    naukriShown(sent.message);
    saveDraft();
    naukriFollow();
  } catch (error) {
    if (scope !== application) return;
    naukriShown('');
    showError(error.message, error.field === 'full_name' ? 'full_name' : 'naukri_email');
  } finally {
    if (scope === application) {
      naukriBusy = false;
      $('ap-naukri-verify').disabled = false;
    }
  }
}

let following = 0;
async function naukriFollow() {
  const mine = ++following;
  const {session} = application;
  const started = Date.now();
  while (mine === following && naukri.profile && !naukri.saved && !NAUKRI_DONE.includes(naukri.state)
         && Date.now() - started < 20 * 60 * 1000) {
    await pause(5000);
    if (mine !== following) return;
    try {
      const response = await fetch('/apply/api/naukri?' + new URLSearchParams({session, profile: naukri.profile}),
        {credentials: 'same-origin', cache: 'no-store'});
      const result = await response.json();
      if (mine !== following) return;
      if (!response.ok || !result.state || result.state === 'none') continue;
      naukri.state = result.state;
      naukriShown(result.message);
      saveDraft();
    } catch { /* keep following */ }
  }
}

const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
// The human check (Cloudflare Turnstile) runs only when the operator turned it on. It runs once; the server's signed
// pass then covers this browser's uploads and applications for an hour, so a retried application needs no new check.
const PASS = 'resumeops-apply-pass';
const human = {siteKey: null, widget: null, waiters: []};
let humanReady = Promise.resolve();

function validPass() {
  const saved = store.get(PASS);
  return saved && saved.pass && saved.expires * 1000 > Date.now() + 60000 ? saved.pass : null;
}

function humanStatus(text) { $('ap-human-status').textContent = text; }

async function humanSetup() {
  try {
    const response = await fetch('/apply/api/config', {credentials: 'same-origin', cache: 'no-store'});
    const config = await response.json();
    human.siteKey = config.turnstile || null;
    naukri.hidden = !config.naukri;
    $('ap-naukri').hidden = naukri.hidden;  // offered once the operator approved Daybreak's computers
  } catch { human.siteKey = null; }
  if (!human.siteKey) return;
  $('ap-human').hidden = false;
  if (validPass()) humanStatus('Check complete.');
  try {
    await new Promise((resolve, reject) => {
      const script = Object.assign(document.createElement('script'), {
        src: 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit', async: true,
        onload: resolve, onerror: reject});
      document.head.append(script);
    });
  } catch {
    humanStatus('Check unavailable. Check your connection and reload; your form is saved.');
    return;
  }
  human.widget = window.turnstile.render('#ap-human-box', {
    sitekey: human.siteKey, action: 'apply',
    callback: token => redeem(token),
    'expired-callback': () => { if (!validPass()) humanStatus('The check expired. It runs again by itself.'); },
    'error-callback': () => { humanStatus('Check failed. Reload; your form is saved.'); },
  });
}

async function redeem(token) {
  for (let attempt = 1; attempt <= 5; attempt++) {
    try {
      const response = await fetch('/apply/api/verify', {method: 'POST', credentials: 'same-origin', cache: 'no-store',
        headers: {'Content-Type': 'application/json'}, body: JSON.stringify({token})});
      const result = await response.json();
      if (response.ok && result.pass) {
        store.set(PASS, result);
        humanStatus('Check complete.');
        human.waiters.splice(0).forEach(resolve => resolve());
        return;
      }
      if (!result.retry) { humanStatus(result.error || 'The check did not pass. It runs again.'); resetHuman(); return; }
    } catch { /* network: try again */ }
    await pause(1500 * attempt);
  }
  humanStatus('Check unconfirmed. Reload; your form is saved.');
}

function resetHuman() {
  store.drop(PASS);
  if (window.turnstile && human.widget !== null) window.turnstile.reset(human.widget);
}

// Headers proving the check for an upload or a new application ({} when the check is off).
async function humanHeaders() {
  await humanReady;
  if (!human.siteKey) return {};
  let pass = validPass();
  if (!pass) {
    humanStatus('Complete this check to send your details. Your form is kept.');
    $('ap-human').scrollIntoView({block: 'center'});
    await new Promise(resolve => human.waiters.push(resolve));
    pass = validPass();
  }
  return pass ? {'X-Apply-Pass': pass} : {};
}

let sending = false;

async function send(pending) {
  if (sending) return;
  const scope = application;
  sending = true;
  $('ap-submit').disabled = true;
  try {
    for (let attempt = 1; scope === application; attempt++) {
      $('ap-sending').textContent = attempt === 1 ? 'Sending your application…' : `Busy right now: sending again (attempt ${attempt})…`;
      let response;
      try {
        const proof = pending.candidate ? {} : await humanHeaders();  // corrections are proven by the private key
        if (scope !== application) return;
        response = await fetch('/apply/api/submit', {method: 'POST', credentials: 'same-origin', cache: 'no-store',
          headers: {'Content-Type': 'application/json', ...proof}, signal: AbortSignal.timeout(60000),
          body: JSON.stringify({form: pending.form, key: pending.key, candidate: pending.candidate || undefined,
            prefill_session: scope.session})});
      } catch {
        await pause(Math.min(30000, 1500 * attempt) + Math.random() * 1500);
        continue;
      }
      let result = {};
      try { result = await response.json(); } catch { /* an HTML error page from the network */ }
      if (response.ok) { done(pending, result, scope); return; }
      if (scope !== application) return;
      if (result.human_check) { resetHuman(); continue; }  // the next attempt waits for a completed check
      if (result.retry || [408, 429, 500, 502, 503, 504, 520, 522, 524].includes(response.status)) {
        await pause(Math.min(30000, 1500 * attempt) + Math.random() * 1500);
        continue;
      }
      $('ap-sending').textContent = '';
      showError(result.error || 'The application could not be saved.', result.field);
      return;
    }
  } finally {
    if (scope === application) {
      sending = false;
      $('ap-submit').disabled = false;
    }
  }
}

function link(candidate, key) {
  return `${location.origin}/apply/status#c=${encodeURIComponent(candidate)}&k=${encodeURIComponent(key)}`;
}

function done(pending, result, scope) {
  const apps = (store.get(APPS) || []).filter(item => item.c !== result.candidate);
  apps.unshift({c: result.candidate, k: pending.key, at: Date.now()});
  store.set(APPS, apps.slice(0, 10));
  if (store.get(PENDING)?.key === pending.key) store.drop(PENDING);
  if (!pending.candidate && store.get(DRAFT)?.key === pending.key) store.drop(DRAFT);
  if (scope !== application) { draftOption(); return; }
  applied = true;
  clearTimeout(saving);
  saving = 0;
  $('ap-sending').textContent = '';
  form.hidden = true;
  $('ap-upload').hidden = true;
  const url = link(result.candidate, pending.key);
  $('ap-done-id').textContent = `Application ID: ${result.candidate}` + (pending.candidate ? ' (corrected details saved)' : '');
  $('ap-done-link').value = url;
  $('ap-open').href = url;
  $('ap-done').hidden = false;
  $('ap-done').scrollIntoView({block: 'start'});
  draftOption();
}

// Upload: the quick reading fills the form at once; the AI reading fills anything still empty when it is ready.
let uploadVersion = 0;
async function prefill(file) {
  const version = ++uploadVersion;
  const {session} = application;
  const current = () => version === uploadVersion && !applied;
  const status = $('ap-prefill');
  const extension = (file.name.match(/\.(pdf|docx)$/i) || [])[1]?.toLowerCase();
  if (!extension || !file.size || file.size > 6 * 1024 * 1024) {
    status.textContent = 'Choose a PDF or DOCX file of up to 6 MB.';
    return;
  }
  status.textContent = 'Reading your resume…';
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = '';
  for (let offset = 0; offset < bytes.length; offset += 8192) binary += String.fromCharCode(...bytes.subarray(offset, offset + 8192));
  let result;
  for (let attempt = 1; current(); attempt++) {
    try {
      const proof = await humanHeaders();
      if (!current()) return;
      const response = await fetch('/apply/api/prefill', {method: 'POST', credentials: 'same-origin',
        headers: {'Content-Type': 'application/json', ...proof}, signal: AbortSignal.timeout(60000),
        body: JSON.stringify({extension, document: btoa(binary), session})});
      result = await response.json();
      if (!current()) return;
      if (result.human_check && attempt < 6) { resetHuman(); status.textContent = 'Complete the quick check at the top to read your file.'; continue; }
      if ((response.status === 503 || response.status === 429) && attempt < 6) { await pause(2000 * attempt); continue; }
      if (!response.ok) { status.textContent = result.error || 'Could not read this file. Fill in the form instead.'; return; }
      break;
    } catch {
      if (!current()) return;
      if (attempt >= 4) { status.textContent = 'Could not upload the file. Fill in the form instead.'; return; }
      await pause(1500 * attempt);
    }
  }
  if (!current()) return;
  fill(result.candidate, true);
  saveDraft();
  if (!result.ai) { status.textContent = 'Details imported. Review and complete the fields.'; return; }
  status.textContent = 'Details imported. AI is reading; you can keep editing.';
  const started = Date.now();
  while (current() && Date.now() - started < 15 * 60 * 1000) {
    await pause(3000);
    if (!current()) return;
    let data;
    try {
      const response = await fetch('/apply/api/prefill?' + new URLSearchParams({session, id: result.ai.id}),
        {credentials: 'same-origin', cache: 'no-store'});
      if (!response.ok) break;
      data = await response.json();
    } catch { continue; }
    if (!current()) return;
    if (data.status === 'complete') {
      fill(data.candidate, true);
      saveDraft();
      status.textContent = 'Import complete. Review before submitting.';
      return;
    }
    if (data.status === 'error') break;
    status.textContent = 'AI reading (' + (data.stage || 'queued') + '). You can keep editing.';
  }
  if (current()) status.textContent = 'Details imported. Review and complete the fields.';
}

async function loadRoles() {
  try {
    const response = await fetch('/apply/api/catalog?visible=1', {credentials: 'same-origin'});
    const data = await response.json();
    $('ap-roles').replaceChildren(...data.roles.map(role => Object.assign(document.createElement('option'), {value: role.name})));
  } catch { /* free text still works */ }
}

function clearApplication() {
  application = newApplication();
  editing = null;
  clearTimeout(saving);
  saving = 0;
  applied = draftActive = sending = false;
  ++photoVersion;
  ++uploadVersion;
  ++following;
  photoOnFile = naukriBusy = false;
  Object.assign(naukri, {opted: false, email: '', profile: '', state: '', saved: false});
  form.reset();
  // Hidden values (including the encoded photo) can become their own default value.
  for (const control of form.querySelectorAll('[data-field]')) control.value = '';
  $('ap-file').value = '';
  for (const list of Object.keys(LISTS)) {
    form.querySelector(`[data-list="${list}"]`).replaceChildren();
    addRow(list);
  }
  for (const id of ['ap-prefill', 'ap-sending', 'ap-naukri-status', 'ap-done-id', 'ap-draft-status']) {
    $(id).textContent = '';
  }
  $('ap-done-link').value = '';
  $('ap-open').href = '/apply/status';
  $('ap-copy').textContent = 'Copy link';
  $('ap-done').hidden = true;
  $('ap-upload').hidden = form.hidden = false;
  $('ap-title').textContent = 'Apply with your details';
  $('ap-submit').textContent = 'Submit application';
  $('ap-submit').disabled = $('ap-naukri-verify').disabled = false;
  clearErrors();
  fresherChanged();
  photoShown();
  naukriShown('');
  draftOption();
}

async function openFromUrl() {
  flushDraft();
  clearApplication();
  const params = new URLSearchParams(location.hash.slice(1));
  if (!params.has('edit')) return;
  const scope = application;
  const candidate = params.get('c'), key = params.get('k');
  editing = {candidate, key};
  draftOption();
  $('ap-title').textContent = 'Correct your details';
  $('ap-submit').textContent = 'Save corrections';
  $('ap-submit').disabled = true;
  try {
    if (!candidate || !key) throw new Error();
    const response = await fetch('/apply/api/form', {credentials: 'same-origin', cache: 'no-store',
      headers: {'X-Candidate-Id': candidate, 'X-Candidate-Key': key}});
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (scope !== application) return;
    photoOnFile = Boolean(data.form?.has_photo);  // kept on the server unless a new photo is chosen
    fill(data.form || {});
    $('ap-consent').checked = false;
    editing.authorized = true;
    $('ap-submit').disabled = false;
  } catch {
    if (scope !== application) return;
    $('ap-error').textContent = 'This private link is not valid. Open it again from your application.';
  }
}

function resumeDraft() {
  if (editing || applied || draftActive) return;
  const draft = savedDraft();
  if (!draft) { draftOption(); return; }
  clearApplication();
  if (draft.key) application.key = draft.key;
  if (draft.session) application.session = draft.session;
  fill(draft.form);
  draftActive = true;
  saveNow();
  draftOption();
  $('ap-draft-status').textContent = 'Draft resumed. Review your details before submitting.';
  if (naukri.profile && !naukri.saved) naukriFollow();
}

async function init() {
  humanReady = humanSetup();
  for (const spec of PERSONAL) $('ap-personal').append(field(spec));
  $('ap-role-fields').append(field(['role', 'Target role', 'text', true, 'e.g. Java Backend Developer']));
  $('ap-role-fields').querySelector('input').setAttribute('list', 'ap-roles');
  $('ap-years').append(field(['years_of_experience', 'Total experience in years (optional)', 'number']));
  $('ap-skills').append(field(['skills', 'Skills (comma separated)', 'textarea']));
  const photo = field(['photo_file', 'Passport size photo (JPG or PNG)', 'file', true]);
  const picker = photo.querySelector('input');
  picker.id = 'ap-photo';
  picker.accept = 'image/jpeg,image/png';
  delete picker.dataset.field;  // the scaled photo travels in the hidden field below
  const kept = Object.assign(document.createElement('input'), {type: 'hidden', name: 'photo'});
  kept.dataset.field = 'photo';
  const note = Object.assign(document.createElement('small'), {id: 'ap-photo-status', className: 'ap-status'});
  note.setAttribute('role', 'status');
  photo.append(kept, note);
  $('ap-recruiter').append(photo, ...RECRUITER.map(spec => field(spec)));
  picker.addEventListener('change', () => photoPicked(picker.files[0]));
  $('ap-naukri-grid').append(field(['naukri_email', 'Naukri login email', 'email', true]));
  const secret = field(['naukri_password', 'Naukri password', 'password', true]);
  const box = secret.querySelector('input');
  delete box.dataset.field;  // never collected, never in the draft: sealed in this browser and cleared
  box.removeAttribute('name');
  Object.assign(box, {id: 'ap-naukri-password', autocomplete: 'new-password', maxLength: 1024});
  $('ap-naukri-grid').append(secret);
  $('ap-naukri-on').addEventListener('change', () => { naukriShown(); saveDraft(); });
  $('ap-naukri-verify').addEventListener('click', naukriVerify);
  $('ap-more').append(field(['certifications', 'Certifications you have completed (one per line)', 'textarea']),
    field(['achievements', 'Achievements (one per line)', 'textarea']));
  for (const button of form.querySelectorAll('[data-add]')) {
    button.addEventListener('click', () => { addRow(button.dataset.add)?.querySelector('input, textarea').focus(); saveDraft(); });
  }
  $('ap-fresher').addEventListener('change', () => { fresherChanged(); saveDraft(); });
  form.addEventListener('input', event => {
    const slot = event.target.closest('label')?.querySelector('.ap-field-error');
    if (slot) slot.textContent = '';
    event.target.removeAttribute('aria-invalid');
    saveDraft();
  });
  $('ap-file').addEventListener('change', () => { if ($('ap-file').files[0]) prefill($('ap-file').files[0]); });
  $('ap-resume').addEventListener('click', resumeDraft);
  $('ap-new').addEventListener('click', () => {
    if (location.hash) history.pushState(null, '', '/apply');
    openFromUrl();
    $('ap-draft-status').textContent = 'New application started.';
  });
  addEventListener('hashchange', openFromUrl);
  $('ap-copy').addEventListener('click', async () => {
    try { await navigator.clipboard.writeText($('ap-done-link').value); $('ap-copy').textContent = 'Copied'; }
    catch { $('ap-done-link').select(); }
  });
  loadRoles();
  form.addEventListener('submit', event => {
    event.preventDefault();
    if (sending || applied || (editing && !editing.authorized)) return;
    clearErrors();
    const data = collect();
    const problem = check(data);
    if (problem) { showError(...problem); return; }
    const pending = {form: data, key: editing ? editing.key : application.key,
      candidate: editing ? editing.candidate : undefined};
    clearTimeout(saving);
    saving = 0;
    saveNow(data);  // the draft also carries the idempotency key for an interrupted submission
    send(pending);
  });
  openFromUrl();
}

init();
