'use strict';

const byId = id => document.getElementById(id);
const form = byId('ai-form');
const fileControl = byId('auto-file');
const role = form.elements.role;
const customRole = byId('auto-custom-role');
const CUSTOM = 'Custom Role';
const required = [['full_name','Full name'], ['phone','Phone','tel']];
const PLACEHOLDERS = {full_name: 'Enter full name', phone: 'Enter phone number'};
const optional = [['email','Email (optional)','email'],
  ['years_of_experience','Years of experience (optional)','number'],
  ['location','Location'], ['current_company','Current company'],
  ['linkedin','LinkedIn','url'], ['github','GitHub','url'], ['portfolio','Portfolio','url'],
  ['certifications','Certifications (one per line)','textarea'], ['achievements','Achievements (one per line)','textarea']];
const skillsField = ['skills','Technical skills (comma separated)','textarea'];
const collections = [
  ['work_experience','Work experience',[['company','Employer'],['position','Job title'],['start','Start date'],['end','End date'],['location','Location'],
    ['responsibilities','Responsibilities (one per line)','textarea']]],
  ['education','Education',[['university','Institution'],['degree','Degree'],['specialization','Specialization'],['graduation_year','Graduation year'],['cgpa','CGPA']]],
  ['projects','Completed projects',[['name','Project name'],['stack','Tech stack (comma separated)'],
    ['description','What you built (one point per line)','textarea']]],
  ['coding_platforms','Coding platforms',[['platform','Platform'],['url','Profile URL','url']]]
];
let catalogNames = [];
let requestRunning = false;
let preparing = false;
let pending = null;
let tracked = null;
let nextSend = 0;
let sendDelay = 2000;
let observedPercent = 0;

function element(tag, text) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  return node;
}

// Icons come from the page's SVG sprite (<symbol id="i-…">); they are decorative, so screen readers skip them.
function icon(name, extra = '') {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', extra ? 'ic ' + extra : 'ic');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('focusable', 'false');
  const use = document.createElementNS('http://www.w3.org/2000/svg', 'use');
  use.setAttribute('href', '#i-' + name);
  svg.append(use);
  return svg;
}

// A button or link with an icon and a visible text label (in a span, so the label can change).
function iconControl(tag, name, text, className) {
  const node = element(tag);
  if (tag === 'button') node.type = 'button';
  node.className = className;
  node.append(icon(name), element('span', text));
  return node;
}

function input([key, label, type = 'text'], mandatory = false) {
  const node = element('label');
  const text = element('span', label);
  text.className = 'auto-lbl';
  if (mandatory) {
    const mark = element('span', '*');  // shown, not read: the field itself is marked required
    mark.className = 'auto-req';
    mark.setAttribute('aria-hidden', 'true');
    text.append(mark);
  }
  node.append(text);
  const field = element(type === 'textarea' ? 'textarea' : 'input');
  field.name = key;
  if (type === 'textarea') { field.rows = 3; field.maxLength = 3000; node.classList.add('auto-wide'); }
  else { field.type = type; field.maxLength = 250; }
  field.required = mandatory;
  if (PLACEHOLDERS[key]) field.placeholder = PLACEHOLDERS[key];
  if (mandatory) field.setAttribute('aria-label', label);  // the name without the visual '*'
  if (type === 'number') { field.min = '0'; field.max = '60'; field.step = '0.5'; }
  node.append(field);
  return node;
}

// Searchable role picker: the catalog roles plus "Custom Role". Any other title is a custom role.
async function loadRoles() {
  try {
    const response = await ResumeAuth.call('/api/catalog?visible=1');
    if (!response.ok) return;
    const {roles} = await response.json();
    catalogNames = roles.map(item => item.name);
    byId('auto-role-options').replaceChildren(...[...catalogNames, CUSTOM].map(name => {
      const option = element('option');
      option.value = name;
      return option;
    }));
  } catch (error) { /* the field still accepts any valid title */ }
}

function roleChanged() {
  const custom = role.value.trim().toLowerCase() === CUSTOM.toLowerCase();
  byId('auto-custom-wrap').hidden = !custom;
  customRole.required = custom;
  const known = catalogNames.some(name => name.toLowerCase() === role.value.trim().toLowerCase());
  byId('auto-role-hint').textContent = custom || !role.value.trim() || known ? '' :
    'Custom role';
}

function selectedRole() {
  return role.value.trim().toLowerCase() === CUSTOM.toLowerCase() ? customRole.value.trim() : role.value.trim();
}

const SECTION_ICONS = {work_experience: 'briefcase', education: 'cap', projects: 'code', coding_platforms: 'github'};

function addSection([key, title, fields]) {
  const details = element('details');
  const summary = element('summary');
  const heading = element('span', title);
  heading.className = 'auto-sum';
  summary.append(icon('chevron-right', 'auto-chev'), icon(SECTION_ICONS[key] || 'doc'), heading);
  const rows = element('div');
  rows.dataset.entries = key;
  const add = element('button', 'Add entry');
  add.type = 'button';
  add.className = 'secondary';
  add.addEventListener('click', () => {
    if (rows.children.length >= 40) return;
    const row = element('div');
    row.className = 'auto-row auto-grid';
    const remove = element('button', 'Remove entry');
    remove.type = 'button';
    remove.className = 'secondary';
    remove.addEventListener('click', () => { row.remove(); update(); });
    row.append(...fields.map(field => input(field)), remove);
    rows.append(row);
    update();
    row.querySelector('input, textarea').focus();
  });
  function update() { heading.textContent = title + ' (' + rows.children.length + ')'; }
  details.append(summary, rows, add);
  byId('auto-lists').append(details);
}

// Upload Files shows only the files, Target Role and consent: the documents are the evidence. The typed fields
// belong to Enter Manually, and what was typed there stays in place when switching back and forth.
function mode() {
  const manual = form.elements.method.value === 'manual';
  const fields = byId('auto-manual');
  fields.hidden = !manual;
  fields.disabled = !manual;
  for (const field of byId('auto-basics').querySelectorAll('input')) field.required = manual;
  byId('auto-upload').hidden = manual;
  fileControl.disabled = manual;
  return manual;
}

function candidate() {
  const info = Object.fromEntries([...required, ...optional, skillsField].map(([key]) => [key, form.elements[key].value]));
  info.years_of_experience = info.years_of_experience.trim() === '' ? null : Number(info.years_of_experience);
  info.background = byId('auto-background').value;
  for (const [key] of collections) {
    const rows = form.querySelector('[data-entries="' + key + '"]').children;
    info[key] = [...rows].map(row =>
      Object.fromEntries([...row.querySelectorAll('input, textarea')].map(item => [item.name, item.value])));
  }
  return info;
}

async function body() {
  if (role.value.trim().toLowerCase() === CUSTOM.toLowerCase() && !customRole.value.trim()) {
    const error = new Error('Enter the custom role title.');
    error.control = customRole;
    throw error;
  }
  const data = {role: selectedRole(), consent: 'resumeops-auto-1'};
  if (mode()) return {...data, candidate: candidate()};
  const files = Array.from(fileControl.files);
  if (!files.length || files.length > 10 || files.reduce((sum, file) => sum + file.size, 0) > 12 * 1024 * 1024) {
    throw new Error('Choose up to 10 candidate documents, up to 12 MB total.');
  }
  const documents = [];
  for (const file of files) {
    const extension = file.name.match(/\.(pdf|docx|txt|jpg|jpeg|png)$/i)?.[1]?.toLowerCase();
    if (!extension || !file.size) throw new Error('Choose readable PDF, DOCX, TXT, JPG or PNG documents.');
    const bytes = new Uint8Array(await file.arrayBuffer());
    let binary = '';
    for (let offset = 0; offset < bytes.length; offset += 8192) {
      binary += String.fromCharCode(...bytes.subarray(offset, offset + 8192));
    }
    documents.push({extension, document: btoa(binary)});
  }
  return {...data, documents};
}

// The banner above the list appears only for a problem on this page (a refused submission, a lost connection, a
// download that failed): a resume's live progress and its messages are shown in that resume's card only.
function progress(stage, value, error = '', banner = Boolean(error)) {
  // A null value means the job has stopped: no percentage that could suggest it is still running.
  if (value !== null) observedPercent = value;
  byId('auto-status').hidden = !banner;
  byId('auto-stage').textContent = stage;
  byId('auto-progress').value = value ?? 0;
  byId('auto-percent').textContent = value === null ? '' : value + '%';
  byId('auto-error').textContent = error;
}

async function send() {
  if (requestRunning || !pending) return;
  requestRunning = true;
  const submit = byId('auto-submit');
  submit.disabled = true;
  progress('Submitting candidate evidence', 0);
  // A model change that is still being saved applies to this resume (it is pinned to the model saved at submission).
  await window.ResumeModelSelector?.settled();
  nextSend = Date.now() + sendDelay;
  sendDelay = Math.min(sendDelay * 2, 60000);
  try {
    const response = await ResumeAuth.call('/api/automation', {method:'POST',
      headers:{'Content-Type':'application/json'}, body:JSON.stringify(pending)});
    const result = await response.json();
    if (!response.ok) {
      if (response.status === 400 || response.status === 413) {
        await ResumeRecovery.remove('automation-pending');
        pending = null;
      }
      throw new Error(result.error || 'Unable to save the submission.');
    }
    tracked = result.id;
    sendDelay = 2000;
    // Show the new submission: first page, no search or filters hiding it.
    page = 0;
    byId('auto-search').value = '';
    byId('auto-filter-role').value = '';
    byId('auto-filter-status').value = '';
    await ResumeRecovery.remove('automation-pending');
    pending = null;
    form.reset();
    for (const rows of form.querySelectorAll('[data-entries]')) {
      rows.replaceChildren();
      const heading = rows.previousElementSibling.querySelector('.auto-sum');
      heading.textContent = heading.textContent.replace(/\(\d+\)$/, '(0)');
    }
    mode();
    await refresh();
  } catch (error) {
    if (!tracked) byId('auto-status').hidden = true;
    fieldError(controlFor(error.message), error.message);
  } finally {
    submit.disabled = false;
    requestRunning = false;
  }
}

// Validation messages appear once, directly under the field they concern, and clear on edit.
function clearFieldErrors(scope) {
  for (const note of scope.querySelectorAll('.field-error')) note.remove();
  for (const control of scope.querySelectorAll('[aria-invalid="true"]')) control.removeAttribute('aria-invalid');
}

function fieldError(control, message) {
  const group = control.closest('details.auto-optional');
  if (group) group.open = true;
  const host = control.closest('label') || control.closest('details') || control;
  host.parentElement.querySelectorAll(':scope > .field-error').forEach(note => {
    if (note.previousElementSibling === host) note.remove();
  });
  const note = element('p', message);
  note.className = 'field-error';
  note.setAttribute('role', 'alert');
  host.after(note);
  control.setAttribute('aria-invalid', 'true');
  const clear = () => { note.remove(); control.removeAttribute('aria-invalid'); };
  for (const type of ['input', 'change']) control.addEventListener(type, clear, {once: true});
  if (control.focus) control.focus();
}

function controlFor(message) {
  const rules = [
    [/full name/i, () => form.elements.full_name],
    [/custom role/i, () => customRole],
    [/target role/i, () => role],
    [/consent|confirm the facts/i, () => byId('auto-consent')],
    [/pdf|docx|candidate documents|uploaded file|resume file|word document|12 mb/i, () => fileControl],
    [/email/i, () => form.elements.email],
    [/experience must be|years/i, () => form.elements.years_of_experience],
    [/work entries|employer and position|work_experience/i, () => form.querySelector('[data-entries="work_experience"]')],
    [/education entries|degree and university|education/i, () => form.querySelector('[data-entries="education"]')],
  ];
  for (const [pattern, find] of rules) {
    const control = pattern.test(message) ? find() : null;
    if (control && !control.disabled && !control.closest('[hidden]')) return control;
  }
  return byId('auto-submit');
}

// A download link with the short visible text of the design and a full accessible name ("Download LaTeX").
// A failed download is reported in the My Resumes banner, or by `failed` (History).
function downloadLink(job, text, label, filename, iconName, className, failed = message => progress(job.stage, 100, message)) {
  const link = iconControl('a', iconName, text, className);
  link.setAttribute('aria-label', label);
  link.href = '/api/artifact?' + new URLSearchParams({key: job.revision, name: filename, download: '1'});
  link.addEventListener('click', async event => {
    event.preventDefault();
    closeMenus();
    try {
      const action = {url: link.getAttribute('href'), name: filename};
      await ResumeRecovery.put('automation-download', action);
      await ResumeRecovery.download(action, 'automation-download');
    } catch (error) { failed(error.message); }
  });
  return link;
}

// The resume's Overleaf project, when the watcher published one (only an overleaf.com project address is linked).
function overleafLink(url) {
  if (!/^https:\/\/www\.overleaf\.com\/project\/[A-Za-z0-9_-]+$/.test(url || '')) return null;
  const link = iconControl('a', 'external', 'Open Overleaf', '');
  link.setAttribute('aria-label', 'Open Overleaf project');
  link.href = url;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.addEventListener('click', () => setTimeout(closeMenus));
  return link;
}

// The card's visible actions: Download PDF and Preview (Details is added by the card when it has details).
function primaryActions(job) {
  const box = element('div');
  box.className = 'auto-actions';
  const preview = iconControl('a', 'eye', 'Preview', 'auto-btn');
  preview.setAttribute('aria-label', 'Preview PDF');
  preview.href = '/api/artifact?' + new URLSearchParams({key: job.revision, name: 'resume.pdf'});
  preview.target = '_blank';
  preview.rel = 'noopener';
  const aiEdit = iconControl('button', 'sparkles', 'AI Edit', 'auto-btn');
  aiEdit.setAttribute('aria-label', 'AI Edit ' + meta(job));
  aiEdit.addEventListener('click', () => openEdit(job));
  box.append(downloadLink(job, 'Download PDF', 'Download PDF', 'resume.pdf', 'download', 'auto-btn auto-primary'), preview, aiEdit);
  return box;
}

// AI Edit: corrections through chat and tailoring to a job description. The server proposes the changes; only the
// ticked ones are applied, as a new version built by the normal pipeline (the original stays).
const editing = {id: null, preview: null, fixed: false};

function versionText(item) {
  const when = item.updated ? new Date(item.updated * 1000).toLocaleString([], {dateStyle: 'medium', timeStyle: 'short'}) : '';
  return (when ? ' · version of ' + when : '') + (item.versions > 1 ? ' (' + item.versions + ' versions)' : '');
}

// Per-resume AI Edit (job given): that exact resume, never a candidate choice. Global AI Edit (no job): the server
// finds the candidate and resume from the request and asks only when it is ambiguous.
function openEdit(job) {
  editing.fixed = Boolean(job);
  editing.id = job ? job.id : null;
  editing.preview = null;
  for (const id of ['auto-edit-message', 'auto-edit-jd', 'auto-edit-jd-file']) byId(id).value = '';
  byId('auto-edit-for').textContent = job ? 'Editing ' + (job.candidate || 'this resume') + ' · ' + (job.role || '')
    : 'Name the candidate in your request; without a name you choose the resume after Preview.';
  byId('auto-edit-choose').hidden = true;
  byId('auto-edit-changes').hidden = true;
  byId('auto-edit-apply').hidden = true;
  byId('auto-edit-error').textContent = '';
  byId('auto-edit-dialog').showModal();
}

// Original vs edited: what an AI Edit version changed, beside the resume it came from (both stay available).
async function openCompare(job) {
  const dialog = byId('auto-compare-dialog');
  const body = byId('auto-compare-body');
  body.replaceChildren();
  byId('auto-compare-summary').textContent = 'Loading…';
  byId('auto-compare-error').textContent = '';
  dialog.showModal();
  try {
    const response = await ResumeAuth.call('/api/automation/compare', {method: 'POST',
      headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: job.id})});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || 'Could not compare the versions.');
    const when = seconds => new Date(seconds * 1000).toLocaleString([], {dateStyle: 'medium', timeStyle: 'short'});
    const ats = value => (value === null || value === undefined) ? '–' : String(value);
    byId('auto-compare-summary').textContent = 'Original: ' + result.original.role + ', ' + when(result.original.updated)
      + ', ATS ' + ats(result.original.ats) + ' → Edited: ' + result.edited.role + ', ' + when(result.edited.updated)
      + ', ATS ' + ats(result.edited.ats) + '.';
    const table = element('table');
    const head = element('tr');
    head.append(element('th', 'Field'), element('th', 'Original'), element('th', 'Edited'));
    table.append(head);
    if (result.original.role !== result.edited.role) {
      const row = element('tr');
      row.append(element('td', 'Target role'), element('td', result.original.role), element('td', result.edited.role));
      table.append(row);
    }
    for (const change of result.changes) {
      const row = element('tr');
      row.append(element('td', change.field), element('td', change.original), element('td', change.edited));
      table.append(row);
    }
    body.append(table.children.length > 1 ? table : element('p', 'The facts are the same; the version was rebuilt (for example tailored keywords).'));
    for (const note of result.notes) body.append(element('p', note));
  } catch (problem) {
    byId('auto-compare-summary').textContent = '';
    byId('auto-compare-error').textContent = problem.message;
  }
}

async function editDocument() {
  const file = byId('auto-edit-jd-file').files[0];
  if (!file) return null;
  const extension = file.name.match(/\.(pdf|docx|txt|jpg|jpeg|png)$/i)?.[1]?.toLowerCase();
  if (!extension || file.size > 4 * 1024 * 1024) throw new Error('Upload the job description as PDF, DOCX, TXT, JPG or PNG, up to 4 MB.');
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = '';
  for (let offset = 0; offset < bytes.length; offset += 8192) binary += String.fromCharCode(...bytes.subarray(offset, offset + 8192));
  return {extension, document: btoa(binary)};
}

function changeText(change) {
  if (change.kind === 'order') return 'Reordered';
  if (!change.old) return 'Add: ' + change.new;
  if (!change.new) return 'Remove: ' + change.old;
  return change.old + ' → ' + change.new;
}

function showEditPreview(result) {
  editing.preview = result;
  editing.id = result.id;
  byId('auto-edit-for').textContent = 'Editing ' + result.candidate + ' · ' + result.role + versionText(result);
  // Original vs edited, before approval: each proposed change beside the current value, with its own tick box.
  const box = byId('auto-edit-changes');
  box.replaceChildren(element('strong', 'Original vs edited: untick any change you do not want'));
  if (result.ai_model) box.append(element('p', 'Model: ' + result.ai_model));
  const table = element('table');
  table.className = 'auto-compare-table';
  const head = element('tr');
  head.append(element('th', 'Apply'), element('th', 'Change'), element('th', 'Original'), element('th', 'Edited'));
  table.append(head);
  const shown = value => Array.isArray(value) ? value.slice(0, 4).join(', ') + (value.length > 4 ? ', …' : '') : (value || '—');
  result.edits.forEach((change, index) => {
    const row = element('tr');
    const tick = element('input');
    tick.type = 'checkbox'; tick.checked = true; tick.dataset.index = String(index);
    tick.setAttribute('aria-label', 'Apply ' + change.label + ': ' + changeText(change));
    const cell = element('td'); cell.append(tick);
    row.append(cell, element('td', change.label), element('td', shown(change.old)),
      element('td', change.kind === 'order' ? 'Reordered: ' + shown(change.new) : shown(change.new)));
    table.append(row);
  });
  box.append(table);
  if (result.keywords.length) box.append(element('p', 'Job keywords your verified facts show (they lead the resume and its ATS keywords): ' + result.keywords.join(', ')));
  if (result.gaps.length) box.append(element('p', 'Skill gaps (not in the verified facts, so not added): ' + result.gaps.join(', ')));
  if ((result.strengths || []).length >= 2) box.append(element('p', 'Career Objective priorities from the job description: ' + result.strengths.slice(0, 2).join(' and ')));
  box.hidden = false;
  byId('auto-edit-apply').hidden = false;
}

async function previewEdit(event) {
  event?.preventDefault();
  const error = byId('auto-edit-error');
  error.textContent = '';
  try {
    const body = {message: byId('auto-edit-message').value, jd: byId('auto-edit-jd').value};
    const document_ = await editDocument();
    if (document_) body.jd_document = document_;
    if (editing.id) body.id = editing.id;
    body.async = true;
    let response = await ResumeAuth.call('/api/automation/edit-preview', {method: 'POST',
      headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    let result = await response.json();
    // A large model can take minutes: the server prepares the preview in the background and is asked for it.
    while (response.status === 202 && result.operation) {
      const seconds = result.elapsed || 0;
      error.textContent = 'Preparing the changes with ' + (result.model || 'the selected model') + '… ' +
        (seconds >= 60 ? Math.floor(seconds / 60) + ' min ' : '') + (seconds % 60) + ' s';
      await new Promise(resolve => setTimeout(resolve, 2000));
      response = await ResumeAuth.call('/api/automation/edit-preview', {method: 'POST',
        headers: {'Content-Type': 'application/json'}, body: JSON.stringify({operation: result.operation})});
      result = await response.json();
    }
    error.textContent = '';
    if (!response.ok) throw new Error(result.error || 'Could not prepare the changes.');
    if (result.choose) {
      const box = byId('auto-edit-choose');
      box.replaceChildren(element('strong', 'Which resume?'));
      for (const item of result.choose) {
        const pick = element('button', item.candidate + ' · ' + item.role + versionText(item));
        pick.type = 'button';
        pick.addEventListener('click', () => { editing.id = item.id; box.hidden = true; previewEdit(); });
        box.append(pick);
      }
      box.hidden = false;
      return;
    }
    showEditPreview(result);
  } catch (problem) { error.textContent = problem.message; }
}

async function applyEdit() {
  const error = byId('auto-edit-error');
  const result = editing.preview;
  if (!result) return;
  const ticked = [...byId('auto-edit-changes').querySelectorAll('input[type=checkbox]:checked')]
    .map(tick => result.edits[Number(tick.dataset.index)]);
  const apply = byId('auto-edit-apply');
  apply.disabled = true;
  try {
    const response = await ResumeAuth.call('/api/automation/edit-apply', {method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({id: result.id, edits: ticked, keywords: result.keywords, strengths: result.strengths || []})});
    const answer = await response.json();
    if (!response.ok) throw new Error(answer.error || 'Could not apply the changes.');
    byId('auto-edit-dialog').close();
    byId('auto-delete-status').textContent = 'AI Edit approved: building the new version of ' + result.candidate + '. The original is kept.';
    await refresh();
  } catch (problem) { error.textContent = problem.message; }
  finally { apply.disabled = false; }
}

// Three-dot menu: LaTeX, Overleaf PDF, Open Overleaf, Regenerate and Delete. It opens under its button,
// right-aligned (upward when there is no room below), above the page, and closes on a choice, a click
// elsewhere, Escape, scrolling or resizing. Arrow keys move between its items.
const POPOVER = typeof HTMLElement === 'function' && Object.prototype.hasOwnProperty.call(HTMLElement.prototype, 'popover');
let menuCount = 0;

function menuOpen(panel) {
  return POPOVER ? panel.matches(':popover-open') : panel.classList.contains('is-open');
}

function hideMenu(panel) {
  if (!menuOpen(panel)) return;
  if (POPOVER) panel.hidePopover();
  else {
    panel.classList.remove('is-open');
    panel.previousElementSibling.setAttribute('aria-expanded', 'false');
  }
}

function closeMenus() {
  for (const panel of document.querySelectorAll('.auto-menu')) hideMenu(panel);
}

function followMenus() {
  if (!POPOVER) return;  // the fallback menu sits in the card and moves with it
  for (const panel of document.querySelectorAll('.auto-menu')) {
    if (!menuOpen(panel)) continue;
    const button = panel.previousElementSibling;
    const box = button.getBoundingClientRect();
    const list = byId('auto-history').getBoundingClientRect();
    const top = Math.max(0, list.top);
    const bottom = Math.min(document.documentElement.clientHeight, list.bottom);
    if (!button.isConnected || box.bottom <= top || box.top >= bottom) hideMenu(panel);
    else placeMenu(button, panel);
  }
}

function placeMenu(button, panel) {
  if (!POPOVER) return;  // the fallback menu is positioned by CSS under its button
  let height = panel.offsetHeight, width = panel.offsetWidth;
  if (!height) {  // not shown yet: measure it invisibly
    panel.classList.add('auto-measure');
    height = panel.offsetHeight;
    width = panel.offsetWidth;
    panel.classList.remove('auto-measure');
  }
  const box = button.getBoundingClientRect();
  const view = document.documentElement;
  const below = view.clientHeight - box.bottom;
  const upward = below < height + 14 && box.top > below;
  panel.style.top = Math.max(8, upward ? box.top - 6 - height : box.bottom + 6) + 'px';
  // Use viewport coordinates directly: fixed popovers can include the scrollbar gutter in their right inset.
  panel.style.left = Math.max(8, Math.min(box.right - width, view.clientWidth - width - 8)) + 'px';
  panel.style.right = 'auto';
}

function moreMenu(job, items) {
  const button = element('button');
  button.type = 'button';
  button.className = 'auto-btn auto-kebab';
  button.setAttribute('aria-label', 'More actions for ' + (job.candidate || 'this resume'));
  button.setAttribute('aria-expanded', 'false');
  button.append(icon('more'));
  const panel = element('div');
  panel.className = 'auto-menu';
  panel.id = 'auto-menu-' + (++menuCount);
  button.setAttribute('aria-controls', panel.id);
  panel.append(...items);
  if (POPOVER) {
    panel.popover = 'auto';
    button.popoverTargetElement = panel;
    panel.addEventListener('beforetoggle', event => {
      const open = event.newState === 'open';
      button.setAttribute('aria-expanded', String(open));
      if (open) placeMenu(button, panel);
    });
    panel.addEventListener('toggle', event => {
      if (event.newState !== 'open') return;
      placeMenu(button, panel);
      panel.querySelector('a, button')?.focus();
    });
  } else {
    button.addEventListener('click', () => {
      const open = !menuOpen(panel);
      closeMenus();
      if (!open) return;
      panel.classList.add('is-open');
      button.setAttribute('aria-expanded', 'true');
      panel.querySelector('a, button')?.focus();
    });
  }
  panel.addEventListener('keydown', event => {
    const choices = [...panel.querySelectorAll('a, button')];
    const at = choices.indexOf(document.activeElement);
    const to = {ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: choices.length - 1}[event.key];
    if (to !== undefined) {
      event.preventDefault();
      choices[(to + choices.length) % choices.length].focus();
    } else if (event.key === 'Escape' && !POPOVER) {
      hideMenu(panel);
      button.focus();
    }
  });
  return [button, panel];
}

function menuItems(job, regenerate, remove) {
  const items = [];
  if (job.status === 'complete') {
    items.push(downloadLink(job, 'LaTeX', 'Download LaTeX', 'main.tex', 'latex', ''),
      downloadLink(job, 'Overleaf PDF', 'Download Overleaf PDF', 'overleaf.pdf', 'file-down', ''));
    const overleaf = overleafLink(job.overleaf);
    if (overleaf) items.push(overleaf);
    if (regenerate) items.push(regenerate);
    if (job.edited_from) {
      const compare = iconControl('button', 'layers', 'Compare with original', '');
      compare.setAttribute('aria-label', 'Compare with original ' + meta(job));
      compare.addEventListener('click', () => { closeMenus(); openCompare(job); });
      items.push(compare);
    }
  }
  if (remove) items.push(...(items.length ? [element('hr')] : []), remove);
  return items;
}

// Explainable ATS readiness: category points, what lost points, and suggested (not added) keywords.
function atsDetails(ats) {
  const box = element('details');
  box.className = 'auto-ats';
  box.append(element('summary', 'ATS readiness ' + ats.ats_readiness + '/100'));
  if (ats.categories) {
    const table = element('table');
    for (const category of ats.categories) {
      const row = element('tr');
      row.append(element('th', category.label), element('td', category.max ?
        category.points + ' / ' + category.max : 'Not applicable'));
      table.append(row);
    }
    box.append(table);
  }
  // The resume generation standards for the role: each one met, or what needs the candidate's attention.
  const standards = ats.standards;
  if (standards && (standards.checks || []).length) {
    box.append(element('h4', 'Resume standards: ' + standards.met + ' of ' + standards.applicable + ' met'));
    const list = element('ul');
    list.className = 'auto-standards';
    for (const check of standards.checks) {
      if (check.ok === null) continue;
      const item = element('li');
      item.className = check.ok ? 'auto-standard-ok' : 'auto-standard-todo';
      item.append(icon(check.ok ? 'check' : 'alert'), element('strong', check.label + ': '), check.detail);
      list.append(item);
    }
    box.append(list);
  }
  const lists = [['Recommendations', ats.recommendations || ats.suggestions || []],
    ['Your skills that match the role', ats.role_relevant_skills || ats.matched || []],
    ['Suggested keywords (add only if you have used them)', ats.suggested_skills || ats.missing || []],
    ['Recommended certifications (list one only after completing it)', ats.recommended_certifications || []]];
  for (const [title, values] of lists) {
    if (!values.length) continue;
    box.append(element('h4', title));
    const list = element('ul');
    list.append(...values.slice(0, 15).map(value => element('li', value)));
    box.append(list);
  }
  return box;
}

// Certifications worth earning for the role: unticked, because a certification is printed only once completed.
// The candidate ticks the ones they have, or types others; nothing else is added.
function certificationChoices(job) {
  if (!(job.certifications || []).length) return null;
  const box = element('fieldset');
  box.className = 'auto-certs';
  box.append(element('legend', 'Completed certifications (optional)'));
  for (const name of job.certifications) {
    const option = element('label'); const box_ = element('input');
    box_.type = 'checkbox'; box_.value = name; box_.name = 'certification';
    option.append(box_, ' ' + name); box.append(option);
    // A course's title changes with each edition ("... 2025 Edition"): a ticked course is printed with the title
    // exactly as on the candidate's certificate, which they confirm or correct here.
    const course = /^Udemy: (.+)$/.exec(name);
    if (course) {
      const title = element('input'); title.name = 'certification_title'; title.maxLength = 110; title.value = course[1];
      title.setAttribute('aria-label', 'Course title exactly as on your certificate');
      const titleLabel = element('label', 'Title exactly as on your Udemy certificate');
      titleLabel.className = 'auto-cert-title'; titleLabel.hidden = true; titleLabel.append(title);
      box_.titleField = title;
      box_.addEventListener('change', () => { titleLabel.hidden = !box_.checked; if (box_.checked) title.select(); });
      box.append(titleLabel);
    }
  }
  const other = element('textarea'); other.name = 'other_certifications'; other.rows = 2; other.maxLength = 900;
  const otherLabel = element('label', 'Other certifications (one per line)'); otherLabel.append(other);
  box.append(otherLabel);
  return box;
}

// The candidate's short notes as resume lines (resume_bot.readings), in one optional group. A reading used without asking
// is preselected, with "Keep my words" beside it; a note that can mean different work starts on "Keep my words", and the
// candidate picks the reading that says what they did. Each reading is the note with its verb and nothing more.
function noteReadings(job) {
  const items = (job.note_readings || []).filter(item => (item.readings || []).length);
  if (!items.length) return null;
  const box = element('fieldset');
  box.className = 'auto-readings';
  box.append(element('legend', 'Your short notes as resume lines (optional)'));
  const hint = element('span', 'Each reading keeps every word of your note and adds only a verb. Pick the one that says '
    + 'what you did, or keep your own words.');
  hint.className = 'field-hint';
  box.append(hint);
  items.forEach((item, index) => {
    const group = element('div');
    group.className = 'auto-reading';
    group.dataset.note = item.note;
    group.dataset.use = item.use || '';
    group.append(element('strong', item.note + (item.place ? ' (' + item.place + ')' : '')));
    for (const [value, text] of [...item.readings.map(reading => [reading, reading]), ['', 'Keep my words']]) {
      const option = element('label'); const radio = element('input');
      radio.type = 'radio'; radio.name = 'reading-' + index; radio.value = value;
      radio.checked = value === (item.use || '');
      option.append(radio, ' ' + text); group.append(option);
    }
    box.append(group);
  });
  return box;
}

// {note: chosen reading, or '' to keep the note}: only where the choice differs from what prints without one.
function chosenReadings(form) {
  const out = {};
  for (const group of form.querySelectorAll('.auto-reading')) {
    const picked = group.querySelector('input[type=radio]:checked');
    const value = picked ? picked.value : (group.dataset.use || '');
    if (value !== (group.dataset.use || '')) out[group.dataset.note] = value;
  }
  return out;
}

// AI skill suggestions for the role: unticked, so a skill reaches the resume only when the candidate ticks a tool
// they have used (pre-filled suggestions were confirmed with one click). Ticked ones join the skills box on confirm.
// A skills question without suggestions still gets the box's confirmation, for skills typed beyond the candidate's own.
function skillSuggestions(question, field) {
  const offered = (question.suggestions || []).length;
  if (!['skills', 'bullets', 'project_details'].includes(question.field)
    || (!offered && question.field !== 'skills')) return null;
  const box = element('fieldset');
  box.className = 'auto-picks';
  // Suggested work lines and project details: unticked, added to the job or project only when ticked.
  box.lines = question.field === 'bullets' || question.field === 'project_details';
  box.target = field;
  box.original = new Set(String(question.value || '').split(',').map(item => item.trim().toLowerCase()).filter(Boolean));
  if (offered) {
    box.append(element('legend', question.suggestions_legend
      || (box.lines ? 'AI suggestions using role tools you have not listed (tick only work you did)'
        : 'AI suggestions (tick only tools you have used)')));
  } else {
    box.classList.add('auto-picks-confirm-only');
  }
  const confirmation = box.lines ? null : pickControls(box, Boolean(offered));
  const pick = name => {
    const option = element('label'); const tick = element('input');
    tick.type = 'checkbox'; tick.value = name; tick.name = box.lines ? 'line_suggestion' : 'skill_suggestion';
    option.append(tick, ' ' + name);
    return option;
  };
  // Grouped by the role's Technical Skills categories when the server sends them (Frontend Technologies, Testing...).
  const groups = (question.suggestion_groups || []).filter(group => (group.items || []).length);
  if (groups.length) {
    for (const group of groups) {
      const part = element('div');
      part.className = 'auto-pick-group';
      part.append(element('span', group.name), ...group.items.map(pick));
      box.append(part);
    }
  } else if (box.lines) {
    // Beside each suggested line, what it says beyond the candidate's own details of that job or project.
    (question.suggestions || []).forEach((line, index) => {
      const option = pick(line);
      const added = (question.suggestion_facts || [])[index] || [];
      box.append(option);
      if (!added.length) return;
      const note = element('span', 'Adds: ' + added.join(', '));
      note.className = 'auto-pick-adds';
      note.id = 'adds-' + (++pickNotes);
      option.querySelector('input').setAttribute('aria-describedby', note.id);
      box.append(note);
    });
    box.append(factConfirmation(box, question));
  } else {
    box.append(...(question.suggestions || []).map(pick));
  }
  if (confirmation) {
    box.append(confirmation);
    box.updatePicks();
    field.addEventListener('input', () => box.updatePicks());
  }
  return box;
}

let pickNotes = 0;

// Details for a line the candidate wrote themselves ("Cached lot details in Redis."): their line stays word for word, and
// each detail has its own unticked box. Only ticked ones are added, and the line is shown exactly as it will read. The
// server composes the same sentence (resume_bot/detail.py), so nothing else can get in.
// Ordinary work with the candidate's own tools (``suggested``) looks the same, in a group of its own: such a line is added
// only when something is ticked for it.
function lineDetails(question, suggested) {
  const offered = (question.line_details || []).map((item, position) => [item, position]).filter(([item]) => !!item.suggested === suggested);
  if (!offered.length) return null;
  const box = element('fieldset');
  box.className = 'auto-details';
  box.question = question.id;
  box.append(element('legend', suggested ? 'Usual work with these tools (tick what was really done; a line is added only when something is ticked)'
    : 'Add details to what is already written (tick only what is true)'));
  offered.forEach(([item, position]) => {
    const part = element('div');
    part.className = 'auto-own-line';
    part.setAttribute('role', 'group');
    part.dataset.position = position;
    const own = element('p', item.line);
    own.className = 'auto-own-text';
    own.id = 'detail-' + (++pickNotes);
    part.setAttribute('aria-labelledby', own.id);
    const options = element('div');
    options.className = 'auto-pick-fact-list';
    for (const detail of item.details || []) {
      const option = element('label'); const tick = element('input');
      tick.type = 'checkbox'; tick.name = 'line_detail'; tick.value = detail;
      option.append(tick, ' ' + detail);
      options.append(option);
    }
    part.addEventListener('change', () => {
      const ticked = [...options.querySelectorAll('input:checked')].map(tick => tick.value);
      const listed = ticked.length > 1 ? ticked.slice(0, -1).join(', ') + ' and ' + ticked[ticked.length - 1] : ticked[0];
      own.textContent = ticked.length ? item.line.trim().replace(/[. ]+$/, '') + ', ' + item.lead + ' ' + listed + '.' : item.line;
    });
    part.append(own, options);
    box.append(part);
  });
  return box;
}

// {question id: {position of the line: [details ticked for it]}}, sent with the answers.
function confirmedDetails(form) {
  const details = {};
  for (const box of form.querySelectorAll('.auto-details')) {
    for (const part of box.querySelectorAll('.auto-own-line')) {
      const ticked = [...part.querySelectorAll('input[name=line_detail]:checked')].map(item => item.value);
      if (ticked.length) (details[box.question] ||= {})[part.dataset.position] = ticked;
    }
  }
  return details;
}

// The facts the ticked lines state that the candidate's details never do (a tool, a number, leading others), each with
// its own unticked box. A line is printed without a tool left unconfirmed; the server refuses a line that cannot be
// said without it. A fact whose line is unticked again is no longer asked, and is confirmed again if it comes back.
function factConfirmation(box, question) {
  const area = element('div');
  area.className = 'auto-pick-facts';
  area.setAttribute('role', 'group');
  const needed = new Set(question.confirm_facts || []);
  const title = element('p', 'Not in the candidate\u2019s details. Tick only what they actually used or did in this work; '
    + 'a tool left unticked is left out of the line:');
  title.className = 'field-hint';
  title.id = 'facts-' + (++pickNotes);
  area.setAttribute('aria-labelledby', title.id);
  const list = element('div');
  list.className = 'auto-pick-fact-list';
  area.append(title, list);
  const asked = new Map();
  box.updateFacts = () => {
    const facts = new Set();
    box.querySelectorAll('input[name=line_suggestion]').forEach((tick, index) => {
      if (tick.checked) for (const fact of (question.suggestion_facts || [])[index] || []) if (needed.has(fact)) facts.add(fact);
    });
    for (const [fact, option] of asked) if (!facts.has(fact)) { option.remove(); asked.delete(fact); }
    for (const fact of facts) {
      if (asked.has(fact)) continue;
      const option = element('label'); const tick = element('input');
      tick.type = 'checkbox'; tick.name = 'fact_confirmation'; tick.value = fact;
      option.append(tick, ' ' + fact);
      asked.set(fact, option);
      list.append(option);
    }
    area.hidden = !facts.size;
  };
  box.addEventListener('change', event => { if (event.target.name === 'line_suggestion') box.updateFacts(); });
  box.updateFacts();
  return area;
}

// {question id: [facts confirmed by name]} for the ticked lines, sent with the answers.
function confirmedFacts(form) {
  const facts = {};
  for (const box of form.querySelectorAll('.auto-picks')) {
    const ticked = [...box.querySelectorAll('input[name=fact_confirmation]:checked')].map(item => item.value);
    if (ticked.length) facts[box.target.name] = ticked;
  }
  return facts;
}

// Skills typed into the box beyond the candidate's own (the value the question arrived with).
function typedAdditions(box) {
  if (!box.target || !box.original) return [];
  return box.target.value.split(',').map(item => item.trim()).filter(item => item && !box.original.has(item.toLowerCase()));
}

// Select all / Deselect all act on every skill category of the box, in view or scrolled away, and each checkbox can
// still be changed one by one. Ticking (one by one or all at once) is never taken as proof: the ticked skills, and any
// skill typed beyond the candidate's own, join the resume only after an explicit confirmation that the candidate has
// actually used every one of them, which is cleared whenever the selection grows. The server records them as
// candidate-confirmed, apart from the skills verified from the candidate's own details. Returns that confirmation,
// for the end of the box. ``bar``: false for a question without suggestions (the confirmation alone).
function pickControls(box, bar = true) {
  const controls = element('div');
  controls.className = 'auto-pick-bar';
  const all = element('button', 'Select all');
  const none = element('button', 'Deselect all');
  all.type = none.type = 'button';
  const count = element('span');
  count.className = 'auto-pick-count';
  count.setAttribute('aria-live', 'polite');
  controls.append(all, none, count);
  if (bar) box.append(controls);
  const confirmation = element('label');
  confirmation.className = 'auto-pick-confirm';
  const confirmed = element('input');
  confirmed.type = 'checkbox';
  confirmed.className = 'auto-pick-confirmed';
  confirmation.append(confirmed, ' The candidate has actually used every selected or added technology');
  box.confirmed = confirmed;
  const ticks = () => [...box.querySelectorAll('input[name=skill_suggestion]')];
  let shown = 0;
  box.updatePicks = () => {
    const total = ticks().length;
    const chosen = ticks().filter(item => item.checked).length;
    const added = chosen + typedAdditions(box).length;
    count.textContent = chosen + ' of ' + total + ' selected';
    if (added > shown || !added) confirmed.checked = false;  // a larger selection is confirmed again
    shown = added;
    confirmation.hidden = !added;
    all.disabled = chosen === total;
    none.disabled = !chosen;
  };
  const tickAll = value => () => {
    for (const item of ticks()) item.checked = value;
    box.updatePicks();
  };
  all.addEventListener('click', tickAll(true));
  none.addEventListener('click', tickAll(false));
  box.addEventListener('change', event => { if (event.target.name === 'skill_suggestion') box.updatePicks(); });
  return confirmation;
}

// The first skills box with ticked suggestions or added skills that the candidate has not confirmed using, if any.
function unconfirmedSkills(form) {
  return [...form.querySelectorAll('.auto-picks')].find(box => box.confirmed && !box.confirmed.checked
    && (box.querySelector('input[name=skill_suggestion]:checked') || typedAdditions(box).length));
}

// The explicit confirmation of use, sent with the answers: the server accepts added skills only with it.
function skillsConfirmed(form) {
  return [...form.querySelectorAll('.auto-picks')].some(box => box.confirmed && box.confirmed.checked
    && !box.confirmed.closest('label').hidden);
}

// The ticked suggestions join their field's answer. The boxes themselves stay as typed, so after a refused answer a
// line can still be unticked.
function tickedAnswers(form) {
  const answers = {};
  for (const box of form.querySelectorAll('.auto-picks')) {
    if (box.lines) {
      const ticked = [...box.querySelectorAll('input[name=line_suggestion]:checked')].map(item => item.value);
      const kept = box.target.value.split('\n').map(line => line.trim()).filter(Boolean);
      const fresh = ticked.filter(line => !kept.includes(line));
      if (fresh.length) answers[box.target.name] = [...kept, ...fresh].join('\n');
      continue;
    }
    const typed = box.target.value.split(',').map(item => item.trim()).filter(Boolean);
    const have = new Set(typed.map(item => item.toLowerCase()));
    const ticked = [...box.querySelectorAll('input[name=skill_suggestion]:checked')].map(item => item.value)
      .filter(item => !have.has(item.toLowerCase()));
    if (ticked.length) answers[box.target.name] = [...typed, ...ticked].join(', ');
  }
  return answers;
}

function chosenCertifications(form) {
  const box = form.querySelector('.auto-certs');
  if (!box) return undefined;
  const ticked = [...box.querySelectorAll('input[type=checkbox]:checked')].map(item => {
    if (!item.titleField) return item.value;
    const title = item.titleField.value.trim().replace(/^Udemy:\s*/i, '');
    if (!title) {
      const error = new Error('Enter the printed course title or untick the course.');
      error.control = item.titleField;
      throw error;
    }
    return 'Udemy: ' + title;
  });
  const typed = box.querySelector('[name=other_certifications]').value.split('\n').map(line => line.trim()).filter(Boolean);
  return [...new Set([...ticked, ...typed])];
}

// Suggested projects: never resume content until the candidate confirms the card. Each starts undecided: the
// candidate chooses "I built this" (and may edit it) or Skip, then confirms once.
// The background (problem, architecture, features) stays folded so the card is short on a phone.
function proposalCards(job) {
  return job.proposals.map((proposal, index) => {
    const card = element('fieldset');
    card.className = 'auto-proposal';
    card.dataset.index = index;
    card.append(element('legend', 'Suggested project ' + (index + 1) + ' (unconfirmed AI draft)'));
    const name = element('input'); name.name = 'name'; name.value = proposal.name; name.maxLength = 70;
    const nameLabel = element('label', 'Project name'); nameLabel.append(name);
    const facts = element('dl');
    for (const [term, value] of [['Problem', proposal.problem], ['Architecture', proposal.architecture],
      ['Key features', (proposal.features || []).join('; ')], ['Responsibilities', proposal.responsibilities]]) {
      if (value) facts.append(element('dt', term), element('dd', value));
    }
    const about = element('details');
    about.className = 'auto-about';
    about.append(element('summary', 'About this project'), facts);
    const stack = element('input'); stack.name = 'stack'; stack.value = proposal.stack.join(', '); stack.maxLength = 300;
    const stackLabel = element('label', 'Tech stack (comma separated)'); stackLabel.append(stack);
    const bullets = element('textarea'); bullets.name = 'bullets'; bullets.rows = 4; bullets.maxLength = 1500;
    bullets.value = proposal.bullets.join('\n');
    const bulletsLabel = element('label', 'Bullets (one per line)'); bulletsLabel.append(bullets);
    const hint = element('p', 'Include this project only if you built it. Verify the name, stack and every bullet.');
    hint.className = 'field-hint';
    const added = element('p', 'Uses tools that are not in the candidate\u2019s details: ' + (proposal.added || []).join(', ') + '.');
    added.className = 'auto-pick-adds';
    const choice = element('div');
    choice.className = 'auto-choice';
    for (const [value, text] of [['include', 'I built this: include it'], ['skip', 'Skip']]) {
      const option = element('label'); const radio = element('input');
      radio.type = 'radio'; radio.name = 'decision-' + index; radio.value = value;
      radio.checked = false;  // no default: each suggested project is included only by an explicit choice
      option.append(radio, ' ' + text); choice.append(option);
    }
    card.append(nameLabel, stackLabel, bulletsLabel, hint, ...((proposal.added || []).length ? [added] : []), choice, ...(facts.children.length ? [about] : []));
    return card;
  });
}

// The decisions on the project cards, or null after marking the first one left undecided.
function projectDecisions(cards) {
  const undecided = cards.find(card => !card.querySelector('input[type=radio]:checked'));
  if (undecided) { fieldError(undecided.querySelector('input[type=radio]'), 'Choose include or skip.'); return null; }
  return cards.map(card => {
    const include = card.querySelector('input[type=radio]:checked').value === 'include';
    return include ? {include, name: card.querySelector('[name=name]').value, stack: card.querySelector('[name=stack]').value,
      bullets: card.querySelector('[name=bullets]').value} : {include};
  });
}

function proposalsForm(job) {
  const box = element('form');
  box.className = 'auto-answer auto-proposals';
  box.noValidate = true;
  box.append(element('p', job.error || 'Review suggested projects.'), ...proposalCards(job));
  const certs = certificationChoices(job);
  if (certs) box.append(certs);
  const submit = element('button', 'Save project choices');
  submit.type = 'submit';
  submit.className = 'primary';
  box.append(submit);
  box.addEventListener('submit', async event => {
    event.preventDefault();
    clearFieldErrors(box);
    const cards = [...box.querySelectorAll('.auto-proposal')];
    const decisions = projectDecisions(cards);
    if (!decisions) return;
    submit.disabled = true;
    try {
      const certifications = chosenCertifications(box);
      const response = await ResumeAuth.call('/api/automation/projects', {method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({id: job.id, decisions, ...(certifications ? {certifications} : {})})});
      const result = await response.json();
      if (!response.ok) {
        const card = /^project\.(\d+)$/.exec(result.field || '');
        const certField = result.field === 'certifications' ? box.querySelector('[name=other_certifications]') : null;
        fieldError(card ? cards[Number(card[1])].querySelector('[name=bullets]') : certField || submit,
          result.error || 'Could not save.');
        return;
      }
      tracked = job.id;
      await refresh();
    } catch (error) { fieldError(error.control || submit, error.message); }
    finally { submit.disabled = false; }
  });
  return box;
}

function regenerateForm(job) {
  const box = element('form');
  box.className = 'auto-regenerate';
  const label = element('label', 'Regenerate for another role');
  const field = element('input');
  field.name = 'role'; field.setAttribute('list', 'auto-role-options'); field.maxLength = 100;
  field.placeholder = 'Search roles';
  label.append(field);
  const submit = element('button', 'Regenerate');
  submit.type = 'submit'; submit.className = 'secondary';
  box.append(label, submit);
  box.addEventListener('submit', async event => {
    event.preventDefault();
    clearFieldErrors(box);
    if (!field.value.trim() || field.value.trim().toLowerCase() === CUSTOM.toLowerCase()) {
      fieldError(field, 'Choose a role or type a role title.'); return;
    }
    submit.disabled = true;
    try {
      const response = await ResumeAuth.call('/api/automation/regenerate', {method: 'POST',
        headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: job.id, role: field.value.trim()})});
      const result = await response.json();
      if (!response.ok) { fieldError(field, result.error || 'Could not regenerate.'); return; }
      tracked = result.id;
      await refresh();
    } catch (error) { fieldError(field, error.message); }
    finally { submit.disabled = false; }
  });
  return box;
}

// "Nov 20, 2026, 2:42:51 PM"
function createdAt(job) {
  return job.created ? new Date(job.created * 1000).toLocaleString('en-US', {month: 'short', day: 'numeric',
    year: 'numeric', hour: 'numeric', minute: '2-digit', second: '2-digit'}) : '';
}

function meta(job) {
  return [job.candidate || 'Candidate', job.role, createdAt(job)].filter(Boolean).join(' · ');
}

// Avatar initials: first and last name, ignoring notes in brackets ("Ravi Example (fictional)" -> "RE").
function initials(name) {
  const words = (name || '').replace(/\([^)]*\)/g, ' ').split(/\s+/)
    .map(word => word.replace(/[^\p{L}\p{N}]/gu, '')).filter(Boolean);
  return (words.length > 1 ? [words[0], words[words.length - 1]] : words).map(word => word[0].toUpperCase()).join('') || 'CV';
}

const ACTIVE = new Set(['queued', 'processing', 'handed_off', 'retrying']);
const FIELD_WORDS = {company: 'employer', position: 'job title', start: 'start date', end: 'end date',
  bullets: 'work activity', source_text: 'work or education information',
  institution: 'institution', degree: 'degree', full_name: 'full name', email: 'email address'};

function retryText(job) {
  const at = job.next_retry ? new Date(job.next_retry * 1000).toLocaleTimeString() : 'shortly';
  return (job.error ? job.error + ' ' : '') + 'Retrying automatically at ' + at + '.';
}

// Raw validation text from submissions made before editable questions existed.
function explain(error) {
  const raw = /^(experience|education)\[(\d+)\]\.(\w+): missing required information$/.exec(error || '');
  if (!raw) return error || 'This submission stopped.';
  return (raw[1] === 'experience' ? 'Work entry ' : 'Education entry ') + (Number(raw[2]) + 1) + ' has no ' +
    (FIELD_WORDS[raw[3]] || raw[3]) + '. This upload stopped before ResumeOps could ask you for it; ' +
    'upload the document again to answer it.';
}

// The panel follows only the submission made on this page, or one still running after a reload.
// Finished and stopped jobs are reported once, in My Resumes, so a fresh form never shows an old error.
function showCurrent(jobs) {
  if (!tracked) tracked = jobs.find(job => ACTIVE.has(job.status))?.id || null;
  const job = jobs.find(item => item.id === tracked);
  if (!job || pending) { if (!pending && !requestRunning) byId('auto-status').hidden = true; return; }
  // Tracked for the page's state only (no banner): the resume's card shows the same stage, progress and message.
  if (job.status === 'needs_input') progress('Needs your input', null,
    (job.questions || []).some(question => question.drafted) ? 'Review the drafts in My Resumes.'
      : (job.questions || []).length || (job.note_readings || []).length ? 'Answer the questions in My Resumes.'
        : 'Review the suggested projects in My Resumes.', false);
  else if (job.status === 'blocked') progress('Stopped', null, 'See My Resumes for the reason.', false);
  else if (job.status === 'cancelled') progress('Cancelled', null, cancelledText(job), false);
  else progress(stageText(job), job.percent, job.status === 'retrying' ? retryText(job) : '', false);
}

// A waiting job says how many are ahead of it (shared GPU queue), and when nothing is being prepared: the resume
// builder is offline, or the operator has paused processing.
function stageText(job) {
  if (job.queue_ahead === undefined) return job.stage;
  const ahead = job.queue_ahead > 0 ? job.queue_ahead + ' ahead in the queue' : 'next in the queue';
  const held = job.builder_offline ? 'resume builder offline, ' : job.queue_paused ? 'processing paused, ' : '';
  return job.stage + ' · ' + held + ahead;
}

// Work lines and skills arrive with AI suggestions for the selected role: each unticked, and the box optional.
const DRAFTED = new Set(['bullets', 'skills', 'project_details']);

// Long forms show one short review per subject. Only an explicit tick can add an offered fact.
// Keep the original controls in the form, including the server's line positions and fact checks.
function reviewGroup(title, content) {
  const group = element('details');
  group.className = 'auto-optional';
  const summary = element('summary');
  const refresh = () => {
    const count = content.querySelectorAll('input[name=line_detail]:checked, input[name=line_suggestion]:checked, input[name=skill_suggestion]:checked').length;
    summary.textContent = title + (count ? ' (' + count + ' selected)' : ' (optional)');
  };
  group.append(summary, content);
  content.addEventListener('change', refresh);
  content.addEventListener('click', () => queueMicrotask(refresh));
  refresh();
  return group;
}

function answerForm(job) {
  const box = element('form');
  box.className = 'auto-answer';
  box.noValidate = true;
  box.append(element('p', job.error || 'Confirm the missing details.'));
  const optionCount = (job.questions || []).reduce((total, q) =>
    total + (q.suggestions || []).length + (q.line_details || []).reduce((n, line) => n + line.details.length, 0), 0);
  const compact = optionCount > 8;
  for (const question of job.questions || []) {
    const label = element('label', question.label);
    if (question.drafted) label.classList.add('auto-drafted');
    const multiline = question.field === 'source_text' || DRAFTED.has(question.field);
    const field = element(multiline ? 'textarea' : 'input');
    field.name = question.id;
    if (field.tagName === 'INPUT') field.type = question.field === 'email' ? 'email' : 'text';
    // Drafted work lines show whole (no scrolling inside the box on a phone), up to eight rows.
    else field.rows = question.field === 'bullets' ? Math.min(8, Math.max(3, (question.value || '').split('\n').length))
      : question.field === 'skills' ? 2 : 3;
    field.maxLength = {source_text: 7500, bullets: 2400, skills: 3000, project_details: 1920}[question.field] || 250;
    field.required = !DRAFTED.has(question.field);
    field.value = question.value || '';
    const hint = element('span', question.explanation);
    hint.className = 'field-hint';
    label.append(field, hint);
    box.append(label);
    for (const suggested of [false, true]) {
      const details = lineDetails(question, suggested);
      if (details) box.append(compact ? reviewGroup(suggested ? 'Other tasks' : 'How did you do this work?', details) : details);
    }
    const picks = skillSuggestions(question, field);
    if (picks) box.append(compact && question.suggestions?.length
      ? reviewGroup(picks.lines ? 'Additional work' : 'Additional skills', picks) : picks);
  }
  const readings = noteReadings(job);
  if (readings) box.append(readings);
  const cards = (job.proposals || []).length ? proposalCards(job) : [];
  box.append(...cards);
  const certs = certificationChoices(job);
  if (certs) box.append(certs);
  const submit = element('button', cards.length || (job.questions || []).some(q => q.drafted) ? 'Confirm and continue' : 'Continue');
  submit.type = 'submit';
  submit.className = 'primary';
  box.append(submit);
  box.addEventListener('submit', async event => {
    event.preventDefault();
    clearFieldErrors(box);
    const fields = [...box.querySelectorAll('input, textarea')]
      .filter(field => !field.closest('.auto-proposal') && !field.closest('.auto-certs') && !field.closest('.auto-picks')
        && !field.closest('.auto-details') && !field.closest('.auto-readings'));
    const unconfirmed = unconfirmedSkills(box);
    if (unconfirmed) {
      fieldError(unconfirmed.confirmed, 'Confirm that the candidate has actually used every selected or added '
        + 'technology, or remove the ones they have not used.');
      return;
    }
    const confirmedSkills = skillsConfirmed(box);
    const ticked = tickedAnswers(box);
    const facts = confirmedFacts(box);
    const details = confirmedDetails(box);
    const read = chosenReadings(box);
    const empty = fields.find(field => field.required && !field.value.trim());
    if (empty) { fieldError(empty, 'Enter this detail to continue.'); return; }
    const decisions = cards.length ? projectDecisions(cards) : undefined;
    if (cards.length && !decisions) return;
    let certifications;
    try { certifications = chosenCertifications(box); }
    catch (error) { fieldError(error.control || submit, error.message); return; }
    submit.disabled = true;
    try {
      const response = await ResumeAuth.call('/api/automation/answer', {method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({id: job.id, answers: {...Object.fromEntries(fields.map(field => [field.name, field.value])),
          ...ticked},
          ...(decisions ? {decisions} : {}), ...(certifications ? {certifications} : {}),
          ...(confirmedSkills ? {skills_confirmed: true} : {}),
          ...(Object.keys(facts).length ? {facts_confirmed: facts} : {}),
          ...(Object.keys(details).length ? {details_confirmed: details} : {}),
          ...(Object.keys(read).length ? {readings_chosen: read} : {})})});
      const result = await response.json();
      if (!response.ok) {
        const card = /^project\.(\d+)$/.exec(result.field || '');
        const target = card ? cards[Number(card[1])]?.querySelector('[name=bullets]')
          : result.field === 'certifications' ? box.querySelector('[name=other_certifications]')
          : result.field === 'readings' ? box.querySelector('.auto-readings input')
          : result.field && fields.find(field => field.name === result.field);
        fieldError(target || submit, result.error || 'Could not save your answers.');
        return;
      }
      tracked = job.id;
      await refresh();
    } catch (error) {
      fieldError(submit, error.message);
    } finally {
      submit.disabled = false;
    }
  });
  return box;
}

// One compact row per resume: "candidate · role · date" and the ATS score, then the real status and the
// actions. Questions and project choices stay open on the row; the ATS breakdown and Regenerate open
// under Details. A row keeps exactly one <strong>: its status.
// Permanent deletion. The server checks the same confirmation phrases and deletes only this account's
// resumes; a failure deletes nothing, and its message says so.
function deletedText({deleted = 0, kept = []}) {
  let text = deleted ? 'Permanently deleted ' + deleted + (deleted === 1 ? ' resume.' : ' resumes.') : 'Nothing was deleted.';
  const busy = kept.filter(item => item.reason === 'in_progress').length;
  const locked = kept.length - busy;
  if (busy) text += ' ' + busy + (busy === 1 ? ' resume being prepared was kept; delete it' : ' resumes being prepared were kept; delete them') + ' when finished.';
  if (locked) text += ' ' + locked + (locked === 1 ? ' protected record was' : ' protected records were') + ' kept.';
  return text;
}

async function deleteResumes(button, job, phrase) {
  button.disabled = true;
  const status = byId('auto-delete-status');
  status.textContent = '';
  try {
    const response = await ResumeAuth.call('/api/automation/delete', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(job ? {id: job.id, confirm: 'DELETE'} : {all: true, confirm: phrase}),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.error || 'Could not delete. Nothing was deleted; try again.');
    try { await refresh(); } catch { /* the deletion itself succeeded; the next poll refreshes the list */ }
    status.textContent = deletedText(result);
    return '';
  } catch (error) {
    status.textContent = error.message;
    return error.message;
  } finally {
    button.disabled = false;
  }
}

function deleteOne(button, job) {
  if (!window.confirm('Permanently delete ' + meta(job) + '? Its PDF, LaTeX and generated files are deleted. '
      + 'This cannot be undone.')) return;
  deleteResumes(button, job);
}

function openDeleteAll() {
  const dialog = byId('auto-delete-dialog');
  byId('auto-delete-phrase').value = '';
  byId('auto-delete-error').textContent = '';
  byId('auto-delete-confirm').disabled = true;
  byId('auto-delete-copied').textContent = '';
  dialog.showModal();
  byId('auto-delete-phrase').focus();
}

// Copies the confirmation phrase only. The field stays empty, so the exact-phrase check still guards the delete.
let copiedTimer = 0;
async function copyDeletePhrase() {
  const note = byId('auto-delete-copied');
  let copied = false;
  try {
    await navigator.clipboard.writeText('DELETE ALL');
    copied = true;
  } catch {
    const scratch = element('textarea');
    scratch.value = 'DELETE ALL';
    scratch.setAttribute('readonly', '');
    scratch.className = 'auto-copy-scratch';
    byId('auto-delete-form').append(scratch);  // inside the modal dialog, so it can take the selection
    scratch.select();
    try { copied = document.execCommand('copy'); } catch { copied = false; }
    scratch.remove();
  }
  note.textContent = copied ? 'Copied!' : 'Copy failed. Type DELETE ALL instead.';
  note.classList.toggle('auto-copied-failed', !copied);
  clearTimeout(copiedTimer);
  copiedTimer = setTimeout(() => { note.textContent = ''; }, 2000);
  byId('auto-delete-phrase').focus();
}

async function confirmDeleteAll(event) {
  event.preventDefault();
  const phrase = byId('auto-delete-phrase').value;
  if (phrase !== 'DELETE ALL') return;
  const problem = await deleteResumes(byId('auto-delete-confirm'), null, phrase);
  if (problem) byId('auto-delete-error').textContent = problem;
  else byId('auto-delete-dialog').close();
}

// Cancel job: stops one job that is waiting, being prepared or waiting for its review. Nothing is deleted. The server
// checks the same confirmation, and refuses once the resume builder has the job.
function cancelledText(job) {
  return 'Cancelled before it finished. Nothing was deleted. ' + againText(job);
}

function againText(job) {
  return job.application ? 'It cannot be continued: to make this resume later, choose Process again on the Candidates page.'
    : 'It cannot be continued: to make this resume later, start a new one.';
}

let cancelling = null;

function openCancel(job) {
  cancelling = job;
  byId('auto-cancel-job').textContent = [job.candidate || 'Candidate', job.role].filter(Boolean).join(' · ');
  byId('auto-cancel-after').textContent = againText(job);
  byId('auto-cancel-error').textContent = '';
  byId('auto-cancel-confirm').disabled = false;
  byId('auto-cancel-dialog').showModal();
  byId('auto-cancel-keep').focus();  // the safe choice; Escape keeps the job too
}

async function confirmCancel(event) {
  event.preventDefault();
  const job = cancelling;
  const button = byId('auto-cancel-confirm');
  if (!job || button.disabled) return;
  button.disabled = true;
  byId('auto-cancel-error').textContent = '';
  byId('auto-delete-status').textContent = '';
  try {
    const response = await ResumeAuth.call('/api/automation/cancel', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: job.id, confirm: 'CANCEL'}),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.error || 'Could not cancel the job. Try again.');
    byId('auto-cancel-dialog').close();
    byId('auto-delete-status').textContent = 'Cancelled ' + meta(job) + '. Nothing was deleted.';
    try { await refresh(); } catch { /* the job is cancelled; the next poll refreshes the list */ }
  } catch (error) {
    byId('auto-cancel-error').textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

async function continueJob(job, button) {
  if (button.disabled) return;
  button.disabled = true;
  byId('auto-delete-status').textContent = '';
  try {
    const response = await ResumeAuth.call('/api/automation/continue', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: job.id}),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.error || 'Could not continue the job. Try again.');
    byId('auto-delete-status').textContent = meta(job) + ' continues on ' + result.model +
      ' from where it stopped. Nothing was deleted.';
    try { await refresh(); } catch { /* it is queued; the next poll refreshes the list */ }
  } catch (error) {
    byId('auto-delete-status').textContent = error.message;
    button.disabled = false;
  }
}

// One card per resume, as in the design: initials, name, role and date; the real status and (when complete) the
// ATS score; Download PDF, Preview and Details; and the three-dot menu for everything else. Questions and project
// choices stay open on the card; the ATS breakdown and Regenerate open under Details. A card keeps exactly one
// <strong>: its status.
const STATUS_ICONS = {complete: 'check', needs_input: 'alert', blocked: 'stop', cancelled: 'x'};


const executionLabels = {
  submission: 'Submission validation', files: 'File extraction', facts: 'Candidate fact extraction and validation',
  role: 'Target role analysis', draft: 'AI content drafting', confirmation: 'Candidate confirmation',
  ranking: 'Evidence ranking', summary: 'Role summary draft', experience: 'Professional Work Experience',
  projects: 'Projects', skills: 'Technical Skills', education: 'Education', objective: 'Career Objective',
  language: 'Language check',
  certifications: 'Certification evidence check', ai_verify: 'AI content verification',
  handoff: 'Queue verified build', packet: 'Validate approved build input', build_claims: 'Verify candidate claims',
  ats: 'ATS validation', latex: 'LaTeX generation', pdf: 'Local PDF compilation and checks',
  ats_standards: 'ATS standards review', publish: 'Save build artifacts', overleaf: 'Overleaf upload and compilation',
  remote_verify: 'Verify Overleaf PDF', verify: 'Final output verification', delivery: 'Resume ready for download',
  verify_cached: 'Verify cached build'
};
const executionStatuses = {
  completed: 'Completed', processing: 'Processing', pending: 'Pending', skipped: 'Skipped',
  retrying: 'Retrying', awaiting_confirmation: 'Awaiting confirmation', needs_input: 'Needs confirmation',
  failed: 'Failed', interrupted: 'Interrupted', cancelled: 'Cancelled'
};
const executionClock = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata', day: '2-digit', month: 'short', year: 'numeric',
  hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false
});
const unavailable = 'Unavailable';
const timeInIST = seconds => Number.isFinite(seconds) ? executionClock.format(seconds * 1000) + ' IST' : unavailable;
const duration = seconds => {
  if (!Number.isFinite(seconds)) return unavailable;
  if (seconds < 60) return seconds.toFixed(seconds < 1 ? 2 : 1) + ' s';
  const whole = Math.floor(seconds);
  return Math.floor(whole / 60) + ' min ' + whole % 60 + ' s';
};

function executionMetric(list, label, value, since) {
  const metric = element('div');
  const data = element('dd', value);
  if (Number.isFinite(since)) data.dataset.since = since;
  metric.append(element('dt', label), data);
  list.append(metric);
}

function refreshExecutionClocks() {
  for (const clock of byId('auto-job-list').querySelectorAll('details[open] [data-since]')) {
    const format = clock.closest('.auto-flow-strip') ? clockDuration : duration;
    clock.textContent = format(Math.max(0, Date.now() / 1000 - Number(clock.dataset.since)));
  }
}

const milestones = [
  ['Submission', ['submission']],
  ['Extraction', ['files', 'facts', 'certifications']],
  ['AI Drafting', ['role', 'draft', 'ranking', 'summary', 'experience', 'projects', 'skills', 'education', 'objective',
    'language']],
  ['Verification', ['ai_verify', 'handoff', 'packet', 'build_claims', 'ats', 'verify_cached']],
  ['PDF / Overleaf', ['latex', 'pdf', 'ats_standards', 'publish', 'overleaf', 'remote_verify']],
  ['Final Output', ['verify', 'delivery']]
];
const milestoneLabels = {
  completed: 'Completed', processing: 'In progress', pending: 'Pending', skipped: 'Skipped',
  awaiting_confirmation: 'Needs confirmation', retrying: 'Retrying', failed: 'Failed',
  interrupted: 'Interrupted', cancelled: 'Cancelled', unknown: 'Unavailable'
};

function milestoneTrace(rows) {
  let previousGroup = 0;
  return rows.map(row => {
    const known = milestones.findIndex(([, keys]) => keys.includes(row.key));
    // Review can pause extraction or drafting. Keep it at the work that asked for input.
    const group = row.key === 'confirmation' ? Math.max(1, Math.min(previousGroup, 2)) : known;
    if (group !== -1 && row.status !== 'skipped') previousGroup = group;
    return {row, group};
  });
}

function milestoneState(trace, index, latest, status) {
  // A retry can restart earlier work. Subsequent milestones must await the new attempt.
  if (status !== 'complete' && latest && index > latest.group) return 'pending';
  const records = trace.filter(entry => entry.group === index).map(entry => entry.row);
  const worked = records.filter(row => row.status !== 'skipped');
  if (latest?.group === index) {
    if (status === 'needs_input') return 'awaiting_confirmation';
    if (status === 'retrying') return 'retrying';
    const state = latest.row.status;
    if (state === 'processing' && status === 'processing') return state;
    if (state === 'failed' || state === 'interrupted' || status === 'cancelled' && state === 'cancelled') return state;
    if (['needs_input', 'awaiting_confirmation', 'retrying'].includes(state) && status !== 'complete') return 'pending';
  }
  if (worked.some(row => row.status === 'completed')) return 'completed';
  if (records.length && !worked.length) return 'skipped';
  return status === 'complete' || latest?.group > index && !records.length ? 'unknown' : 'pending';
}

function clockDuration(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return unavailable;
  const whole = Math.floor(seconds);
  const minutes = String(Math.floor(whole / 60)).padStart(2, '0');
  return minutes + ':' + String(whole % 60).padStart(2, '0');
}

function deviceReading(devices) {
  return devices?.map(gpu => {
    const used = gpu.memory_mib + (Number.isFinite(gpu.capacity_mib) ? '/' + gpu.capacity_mib : '') + ' MiB';
    return 'Device GPU ' + gpu.index + ' · ' + gpu.utilization + '% utilization · ' + used + ' VRAM';
  }).join(', ');
}

// What ran, not what was chosen: the model Ollama named in its own answers, and the server that answered.
function executedModels(rows) {
  const used = (rows || []).flatMap(row => Object.values(row.models || {}));
  const sum = key => used.reduce((count, model) => count + (model[key] || 0), 0);
  const unique = key => [...new Set(used.map(model => model[key]).filter(Boolean))];
  return {names: unique('executed'), servers: unique('server'), confirmed: sum('confirmed'), requests: sum('requests')};
}

// The free cloud models run off this laptop; past a model's free limits its requests move to the next free model and
// then to the default model, and the card says why.
const cloudModel = name => typeof name === 'string' && /^(groq|cloudflare|openrouter)\//.test(name);

function modelFallback(rows) {
  return [...(rows || [])].reverse().find(row => row.model_fallback)?.model_fallback || null;
}

function serviceName(name, model) {
  return model?.provider || (cloudModel(name) ? 'Cloud provider' : 'Ollama');
}

function modelLabel(job) {
  const ran = executedModels(job.execution);
  if (ran.names.length) {
    const other = job.ai_model && ran.names.some(name => name !== job.ai_model);
    const moved = modelFallback(job.execution);
    const service = ran.names.some(cloudModel) ? 'the cloud provider or Ollama' : 'Ollama';
    return {text: 'Ran on ' + ran.names.join(', ') + (other ? ' (selected: ' + job.ai_model + ')' : ''),
      title: 'Named by ' + service + ' in ' + ran.confirmed + ' of ' + ran.requests + ' AI requests · ' +
        ran.servers.join(', ') + (moved ? ' · Moved to ' + moved.to + ': ' + moved.reason : '')};
  }
  if (!job.ai_model) return null;
  return {text: 'Selected model: ' + job.ai_model,
    title: ran.requests ? 'Ollama has not confirmed the model for this resume' : 'No AI request has run yet'};
}

function executionStrip(job, rows, latest) {
  const strip = element('dl');
  strip.className = 'auto-flow-strip';
  const trackedStart = rows.find(row => row.key === 'submission' && Number.isFinite(row.started))?.started;
  const started = trackedStart ?? job.created;
  const ended = [...rows].reverse().find(row => Number.isFinite(row.ended))?.ended;
  const ongoing = ['queued', 'processing', 'retrying', 'needs_input'].includes(job.status);
  const elapsed = ongoing ? Date.now() / 1000 - started : ended - started;
  const readings = rows.flatMap(row => Object.values(row.models || {}));
  const inference = readings.map(model => model.inference_seconds).filter(Number.isFinite);
  const observedModel = [...rows].reverse().find(row => row.last_model && row.models?.[row.last_model]);
  const activeRow = rows.at(-1);
  const request = job.status === 'processing' && activeRow?.status === 'processing' ? activeRow.ai_request : null;
  const name = request?.model || observedModel?.last_model;
  const server = request?.server || observedModel?.models[observedModel.last_model].server;
  const now = Date.now() / 1000;
  const fresh = request && Number.isFinite(request.checked) && now - request.checked <= 8;
  // A cloud request has no GPU on this laptop to sample: its state is set when it starts and holds until it ends.
  const cloudState = ['cloud', 'limit'].includes(request?.state);
  const gpuState = request ? fresh || cloudState ? request.state : 'unavailable' : 'idle';
  const provider = request?.provider || 'Groq';
  const stateLabel = {loading: 'Model loading', gpu: 'GPU processing', cpu: 'CPU processing',
    unavailable: 'Telemetry unavailable', idle: 'Idle', cloud: provider + ' cloud',
    limit: 'Waiting for ' + provider + '’s per-minute free limit'};
  const measuredPlacements = readings.map(model => model.placement)
    .filter(placement => Number.isFinite(placement?.gpu_percent));
  const placement = measuredPlacements.reduce((last, measured) =>
    !last || (measured.sampled_at ?? 0) >= (last.sampled_at ?? 0) ? measured : last, null);
  const device = readings.filter(model => model.gpu_samples?.length)
    .reduce((last, model) => !last || (model.gpu_sampled_at ?? 0) >= (last.gpu_sampled_at ?? 0) ? model : last, null);
  const activePlacement = fresh && ['gpu', 'cpu'].includes(gpuState);
  const placementText = placement ? (activePlacement ? '' : 'Last offload: ') +
    (placement.model && placement.model !== name ? placement.model + ' · ' : '') +
    placement.gpu_percent + '% of model in VRAM' +
    (Number.isFinite(placement.sampled_at) ? ' · ' + timeInIST(placement.sampled_at) : '') : '';
  const deviceText = device ? (fresh && request.device_available ? '' : 'Last reading: ') +
    deviceReading(device.gpu_samples) +
    (Number.isFinite(device.gpu_sampled_at) ? ' · ' + timeInIST(device.gpu_sampled_at) : '') : '';
  const stage = job.status === 'needs_input' ? 'Candidate confirmation'
    : job.stage || executionLabels[latest?.row.key] || unavailable;
  const ring = element('span');
  ring.className = 'auto-flow-ring';
  ring.style.setProperty('--flow-percent', Number.isFinite(job.percent) ? job.percent + '%' : '0%');
  ring.setAttribute('aria-hidden', 'true');
  for (const [label, value, graphic] of [
    ['Current stage', stage, icon('layers')],
    ['Progress', Number.isFinite(job.percent) ? job.percent + '%' : unavailable, ring],
    ['Elapsed', clockDuration(elapsed), icon('stopwatch')],
    ['AI request', request ? clockDuration(Math.max(0, now - request.started)) : 'Idle', icon('sparkles')],
    ['Model / GPU', name ? name + ' · ' + stateLabel[gpuState] : stateLabel[gpuState], icon('chip')]
  ]) {
    const metric = element('div');
    metric.append(graphic, element('dt', label), element('dd', value));
    if (label === 'Elapsed' && ongoing && Number.isFinite(started)) metric.lastChild.dataset.since = started;
    if (label === 'AI request') {
      const data = metric.lastChild;
      const liveClock = element('span', value);
      if (request) liveClock.dataset.since = request.started;
      const measured = inference.length ? duration(inference.reduce((a, b) => a + b, 0))
        : request ? 'Pending final Ollama counters' : unavailable;
      data.replaceChildren(liveClock, element('small', 'Measured inference · ' + measured));
    }
    if (label === 'Model / GPU') {
      const data = metric.lastChild;
      if (server) data.append(element('small', 'Ollama server ' + server));
      if (placementText) data.append(element('small', placementText));
      if (deviceText) data.append(element('small', deviceText));
      if (request && !(fresh && request.device_available)) data.append(element('small', 'Device readings unavailable'));
    }
    strip.append(metric);
  }
  const attention = {needs_input: 'Needs your input', retrying: 'Retrying', blocked: 'Needs attention',
    cancelled: 'Cancelled'}[job.status];
  if (attention) {
    const state = element('div');
    state.className = 'auto-flow-attention';
    state.dataset.state = job.status;
    const term = element('dt', 'Status');
    term.className = 'auto-sr';
    const value = element('dd');
    value.append(icon({blocked: 'stop', cancelled: 'x'}[job.status] || 'alert'), attention);
    state.append(term, value);
    strip.append(state);
  }
  return strip;
}

function executionNextAction(job, confirmation) {
  const next = element('div');
  next.className = 'auto-flow-next';
  const message = job.status === 'needs_input' ? 'Waiting for confirmation to continue.'
    : job.status === 'retrying' ? retryText(job)
      : job.status === 'blocked' ? explain(job.error)
        : job.status === 'cancelled' ? againText(job)
        : job.status === 'complete' ? 'Your verified resume is ready to download.'
          : stageText(job);
  if (!message) return null;
  const sentence = element('span');
  sentence.append(element('strong', 'Next action'), ' ' + message);
  next.append(icon('info'), sentence);
  if (confirmation) {
    const button = element('button', 'Review and confirm');
    button.type = 'button';
    button.setAttribute('aria-controls', confirmation.id);
    button.setAttribute('aria-expanded', String(!confirmation.hidden));
    button.addEventListener('click', () => {
      confirmation.hidden = false;
      button.setAttribute('aria-expanded', 'true');
      const first = confirmation.querySelector('textarea, input, button');
      (first || confirmation).focus();
    });
    next.append(button);
  }
  return next;
}

function executionFlow(job, expanded, confirmation) {
  const panel = element('details');
  panel.className = 'auto-execution';
  panel.open = expanded?.flow ?? (job.status === 'needs_input' && Boolean(job.execution?.length));
  panel.append(element('summary', 'Live Execution Flow'));
  if (!job.execution?.length) {
    panel.append(element('p', 'Execution metrics unavailable for this resume.'));
    return panel;
  }
  const rows = job.execution;
  const trace = milestoneTrace(rows);
  const latest = [...trace].reverse().find(({row, group}) => group !== -1 && row.status !== 'skipped');
  panel.append(executionStrip(job, rows, latest));
  const workflow = element('ol');
  workflow.className = 'auto-milestones';
  workflow.setAttribute('aria-label', 'Execution milestones');
  milestones.forEach(([label], index) => {
    const state = milestoneState(trace, index, latest, job.status);
    const item = element('li');
    item.className = 'auto-milestone';
    item.dataset.state = state;
    if (latest?.group === index && !['complete', 'blocked', 'cancelled'].includes(job.status)) item.setAttribute('aria-current', 'step');
    const marker = element('span');
    marker.className = 'auto-milestone-marker';
    marker.setAttribute('aria-hidden', 'true');
    if (state === 'completed') marker.append(icon('check'));
    if (state === 'awaiting_confirmation') marker.append(icon('alert'));
    if (state === 'failed' || state === 'interrupted') marker.append(icon('stop'));
    if (state === 'cancelled') marker.append(icon('x'));
    const chip = element('span', milestoneLabels[state]);
    chip.className = 'auto-milestone-chip';
    item.append(marker, element('strong', label), chip);
    workflow.append(item);
  });
  panel.append(workflow);
  const next = executionNextAction(job, confirmation);
  if (next) panel.append(next);

  const advanced = element('details');
  advanced.className = 'auto-execution-advanced';
  advanced.open = Boolean(expanded?.advanced);
  advanced.append(element('summary', 'Advanced Details'));
  const review = rows.filter(row => row.key === 'confirmation' && Number.isFinite(row.seconds));
  const summary = element('dl');
  summary.className = 'auto-execution-metrics';
  executionMetric(summary, 'Time awaiting confirmation', duration(review.length ?
    review.reduce((sum, row) => sum + row.seconds, 0) : null));
  const modelStats = rows.flatMap(row => Object.values(row.models || {}));
  for (const [label, values] of [
    ['AI inference time', modelStats.map(model => model.inference_seconds)],
    ['Ollama model load time', modelStats.map(model => model.load_seconds)],
    ['GPU slot wait', rows.map(row => row.gpu_queue_seconds)]
  ]) {
    const recorded = values.filter(Number.isFinite);
    if (recorded.length) executionMetric(summary, label, duration(recorded.reduce((a, b) => a + b, 0)));
  }
  const measured = [...rows].filter(row => Number.isFinite(row.seconds) && row.key !== 'confirmation')
    .sort((a, b) => b.seconds - a.seconds).slice(0, 3);
  if (measured.length) {
    executionMetric(summary, 'Slowest recorded stages',
      measured.map(row => executionLabels[row.key] + ' (' + duration(row.seconds) + ')').join(', '));
  }
  advanced.append(summary);

  const timeline = element('ol');
  timeline.className = 'auto-execution-log';
  for (const row of rows) {
    const item = element('li');
    const active = ['processing', 'awaiting_confirmation'].includes(row.status);
    const heading = element('div');
    heading.className = 'auto-execution-heading';
    const status = element('span', executionStatuses[row.status]);
    status.dataset.stageStatus = row.status;
    heading.append(element('strong', executionLabels[row.key]), status);
    item.append(heading);
    const metrics = element('dl');
    metrics.className = 'auto-execution-metrics';
    executionMetric(metrics, 'Started', timeInIST(row.started));
    executionMetric(metrics, row.status === 'completed' ? 'Completed' : 'Ended', timeInIST(row.ended));
    if (row.interruption_detected) {
      executionMetric(metrics, 'Interruption detected', timeInIST(row.interruption_detected));
    }
    executionMetric(metrics, 'Elapsed', duration(row.seconds), active ? row.started : null);
    executionMetric(metrics, 'AI requests', row.ai_requests ?? unavailable);
    executionMetric(metrics, 'Stage retries', row.retries ?? unavailable);
    if (Number.isFinite(row.ai_retries)) executionMetric(metrics, 'AI retries', row.ai_retries);
    if (Number.isFinite(row.compile_seconds)) {
      executionMetric(metrics, 'pdfLaTeX (' + row.compile_runs + ' runs)', duration(row.compile_seconds));
    }
    if (Number.isFinite(row.overleaf_compile_seconds)) {
      executionMetric(metrics, 'Overleaf compile and download', duration(row.overleaf_compile_seconds));
    }
    if (Number.isFinite(row.gpu_queue_seconds) || row.gpu_queue_started) {
      executionMetric(metrics, 'GPU slot wait', duration(row.gpu_queue_seconds));
      if (row.gpu_queue_started) executionMetric(metrics, 'Waiting for GPU slot', duration(null), row.gpu_queue_started);
    }
    const models = Object.entries(row.models || {});
    if (!models.length && row.ai_requests !== 0) executionMetric(metrics, 'Ollama model', unavailable);
    for (const [name, model] of models) {
      const service = serviceName(name, model);
      executionMetric(metrics, service + ' model', name + ' · ' + model.requests + ' requests');
      executionMetric(metrics, 'Confirmed by ' + service, model.executed ? model.executed + ' · ' + model.confirmed +
        ' of ' + model.requests + ' requests' + (model.server ? ' · ' + model.server : '') : unavailable);
      executionMetric(metrics, service + ' request time', duration(model.request_seconds));
      executionMetric(metrics, 'AI inference time', duration(model.inference_seconds) +
        coverageLabel(model.inference_samples, model.requests));
      if (cloudModel(name)) {
        if (Number.isFinite(model.prompt_tokens)) {
          executionMetric(metrics, service + ' tokens', model.prompt_tokens.toLocaleString() + ' in · ' +
            (model.completion_tokens || 0).toLocaleString() + ' out' +
            (Number.isFinite(model.neurons) ? ' · ' + Math.round(model.neurons).toLocaleString() + ' neurons' : ''));
        }
        continue;  // nothing of it runs on this laptop's GPU
      }
      executionMetric(metrics, 'Ollama load time', duration(model.load_seconds) +
        coverageLabel(model.load_samples, model.requests));
      if (model.switches) {
        executionMetric(metrics, 'Model switches', model.switches);
        executionMetric(metrics, 'Load time on switches', duration(model.switch_load_seconds));
      }
      executionMetric(metrics, 'Model in VRAM', model.placement ? model.placement.gpu_percent + '%' +
        (Number.isFinite(model.placement.sampled_at) ? ' · ' + timeInIST(model.placement.sampled_at) : '') : unavailable);
      executionMetric(metrics, 'GPU utilization and VRAM (device-wide)', model.gpu_samples?.length ?
        deviceReading(model.gpu_samples) +
        (Number.isFinite(model.gpu_sampled_at) ? ' · ' + timeInIST(model.gpu_sampled_at) : '') : unavailable);
    }
    if (row.model_fallback) {
      executionMetric(metrics, 'Moved to ' + row.model_fallback.to, (row.fallback_requests || 0) + ' requests · ' +
        row.model_fallback.reason);
      // Along the chain: each model that could not take a request, and why.
      for (const move of (row.model_fallbacks || []).slice(1)) {
        executionMetric(metrics, 'Then ' + move.from + ' → ' + move.to, move.reason);
      }
    }
    if (row.ai_retry_reason) executionMetric(metrics, 'Last AI retry', row.ai_retry_reason);
    if (row.reason) executionMetric(metrics, 'Reason', row.reason);
    item.append(metrics);
    timeline.append(item);
  }
  advanced.append(timeline);
  if (job.pending_stages?.length) {
    const pending = element('p', 'Pending · ' + job.pending_stages.map(key => executionLabels[key]).join(', '));
    advanced.append(pending);
  }
  panel.append(advanced);
  return panel;
}

function coverageLabel(samples, requests) {
  return samples && samples < requests ? ' (' + samples + ' of ' + requests + ' requests reported)' : '';
}

function resumeIdentity(candidate, details) {
  const identity = element('div');
  identity.className = 'auto-identity';
  const avatar = element('span', initials(candidate));
  avatar.className = 'auto-avatar';
  avatar.setAttribute('aria-hidden', 'true');
  identity.append(avatar, details);
  return identity;
}

function jobItem(job, expanded) {
  const item = element('li');
  item.dataset.status = job.status;
  item.dataset.id = job.id;
  const main = element('div');
  main.className = 'auto-main';
  const who = element('div');
  who.className = 'auto-meta';
  const name = element('span', job.candidate || 'Candidate');
  name.className = 'auto-name';
  name.title = job.candidate || '';
  who.append(name);
  if (job.role) {
    const role = element('span', job.role);
    role.className = 'auto-role';
    role.title = job.role;
    who.append(role);
  }
  const ran = modelLabel(job);
  if (ran) {
    const model = element('span', ran.text);
    model.className = 'auto-role';
    model.title = ran.title;
    who.append(model);
  }
  if (job.created) {
    const date = element('span');
    date.className = 'auto-date';
    const time = element('time', createdAt(job));
    time.dateTime = new Date(job.created * 1000).toISOString();
    date.append(icon('calendar'), time);
    who.append(date);
  }
  if (job.application) {
    // Started from a candidate's application: the link opens that application on the Candidates page.
    const from = element('a', 'Application ' + job.application);
    from.className = 'auto-application';
    from.href = '/candidates#' + encodeURIComponent(job.application);
    from.title = 'Open the details this candidate submitted';
    who.append(from);
  }
  const state = element('div');
  state.className = 'auto-state';
  const detail = element('div');
  detail.className = 'auto-detail';
  const body = element('div');
  body.className = 'auto-body';
  body.id = 'auto-body-' + job.id.slice(0, 16);
  const pill = text => {
    const node = element('strong');
    node.append(icon(STATUS_ICONS[job.status] || 'clock'), text);
    return node;
  };
  const hasReview = job.status === 'needs_input' && Boolean(job.execution?.length);
  if (job.status === 'needs_input') {
    body.hidden = hasReview && !expanded?.review;
    if (hasReview) {
      const review = iconControl('button', 'alert', 'Needs your input', 'auto-review-trigger');
      review.setAttribute('aria-controls', body.id);
      review.addEventListener('click', () => item.querySelector('.auto-flow-next button')?.click());
      state.append(review);
    } else {
      state.append(pill('Needs your input'));
    }
    body.append((job.questions || []).length || (job.note_readings || []).length ? answerForm(job) : proposalsForm(job));  // drafts and projects: one card
  } else if (job.status === 'blocked') {
    state.append(pill('Needs attention'));
    if (job.stage === 'Waiting for Overleaf sign-in') {
      detail.append(element('span', job.stage + ' · ' + job.percent + '%'));
    }
    detail.append(element('span', explain(job.error)));
  } else if (job.status === 'cancelled') {
    state.append(pill('Cancelled'));
    detail.append(element('span', cancelledText(job)));
  } else if (job.status === 'complete') {
    state.append(pill('Complete'));
    if (job.ats) {
      const score = element('span', 'ATS ' + job.ats.ats_readiness);
      score.className = 'auto-score';
      score.title = 'ATS readiness out of 100';
      state.append(score);
      const standards = job.ats.standards;
      if (standards && standards.applicable) {
        const met = element('span', 'Standards ' + standards.met + '/' + standards.applicable);
        met.className = 'auto-score' + (standards.verified ? '' : ' auto-score-todo');
        met.title = standards.verified ? 'Meets every resume standard for the role'
          : 'Some resume standards need your attention (see Details)';
        state.append(met);
      }
    }
  } else {
    state.append(pill(job.status === 'retrying' ? 'Retrying' : job.status === 'queued' ? 'Queued' : 'In progress'));
  }
  if (['queued', 'processing', 'retrying', 'needs_input'].includes(job.status) && Number.isFinite(job.percent)) {
    const row = element('div');
    row.className = 'auto-card-progress';
    const bar = element('progress');
    bar.max = 100;
    bar.value = job.percent;
    bar.setAttribute('aria-label', 'Progress ' + job.percent + '%');
    row.append(bar, element('strong', job.percent + '%'));
    detail.append(row);
    if (job.status !== 'needs_input') {
      const caption = element('span', stageText(job) + ' · ' + job.percent + '%');
      caption.className = 'auto-flow-caption';
      detail.append(caption);
    }
    if (job.status === 'retrying') detail.append(element('span', retryText(job)));
  }
  main.append(resumeIdentity(job.candidate, who), state);
  // Delete: stopped, waiting for answers, queued or complete. One being prepared right now is kept.
  let remove = null;
  if (job.status !== 'processing') {
    remove = iconControl('button', 'trash', 'Delete', 'auto-menu-danger');
    remove.setAttribute('aria-label', 'Delete ' + meta(job));
    remove.addEventListener('click', () => { closeMenus(); deleteOne(remove, job); });
  }
  // The AI verification notes (what was confirmed, left out or kept) fold into one expandable line.
  // What the fact check kept off the resume is never folded away: the candidate reads it without looking for it.
  const heldBack = text => /^(?:Not printed|Printed as confirmed) \(/.test(text);
  const held = (job.notice || []).filter(heldBack);
  if (held.length) {
    const box = element('section');
    box.className = 'auto-held';
    box.append(element('strong', 'Left off because you did not confirm it'), ...held.map(text => element('span', text)));
    body.append(box);
  }
  const notices = (job.notice || []).filter(text => !heldBack(text));
  if (notices.length) {
    const log = element('details');
    log.className = 'auto-log';
    log.append(element('summary', 'AI verification details (' + notices.length + ')'), ...notices.map(text => element('span', text)));
    body.append(log);
  }
  let again = null;
  let actions = null;
  if (job.status === 'complete') {
    if (job.ats) body.append(atsDetails(job.ats));
    const regenerate = job.regenerable ? regenerateForm(job) : null;
    if (regenerate) body.append(regenerate);
    actions = primaryActions(job);
    const details = iconControl('button', 'info', 'Details', 'auto-btn');
    const open = show => {
      body.hidden = !show;
      details.setAttribute('aria-expanded', String(show));
      details.lastChild.textContent = show ? 'Hide details' : 'Details';
    };
    details.setAttribute('aria-controls', body.id);
    details.addEventListener('click', () => open(body.hidden));
    if (regenerate) {
      again = iconControl('button', 'refresh', 'Regenerate', '');
      again.setAttribute('aria-controls', body.id);
      again.addEventListener('click', () => { closeMenus(); open(true); regenerate.querySelector('input').focus(); });
    }
    if (body.children.length) actions.append(details);
    open(Boolean(expanded?.details) && Boolean(body.children.length));
  }
  const items = menuItems(job, again, remove);
  if (job.cancellable) {
    actions = element('div');
    actions.className = 'auto-actions auto-actions-menu';
    const cancel = iconControl('button', 'x', 'Cancel job', 'auto-btn auto-cancel');
    cancel.setAttribute('aria-label', 'Cancel job ' + meta(job));
    cancel.addEventListener('click', () => openCancel(job));
    actions.append(cancel);
  }
  if (job.continue_model) {
    // A stopped job that keeps its preparation (its model was too slow here, or Ollama needs attention): the same
    // job goes on from where it stopped, on the default model.
    if (!actions) {
      actions = element('div');
      actions.className = 'auto-actions auto-actions-menu';
    }
    const label = 'Continue on ' + job.continue_model;
    const resume = iconControl('button', 'refresh', label, 'auto-btn auto-continue');
    resume.setAttribute('aria-label', label + ': ' + meta(job));
    resume.addEventListener('click', () => continueJob(job, resume));
    actions.append(resume);
  }
  if (items.length) {
    if (!actions) {
      actions = element('div');
      actions.className = 'auto-actions auto-actions-menu';
    }
    actions.append(...moreMenu(job, items));
  }
  if (actions) main.append(actions);
  item.append(main);
  if (detail.children.length) item.append(detail);
  item.append(executionFlow(job, expanded, hasReview ? body : null));
  if (body.children.length) item.append(body);
  return item;
}

// History: search, role and status filters, rows needing input first, then pages. On a desktop a page holds as
// many collapsed cards as fit in the panel (3 to 12), so the list does not scroll; on a phone it holds 6.
// Each job's element (and anything typed into it) is kept until that job itself changes. When only its live state
// changed (progress, stage, the execution flow and GPU reading, queue position), the card is updated in place;
// otherwise the new card takes over the old one's open sections, typed text, ticks and focus (live-update.js).
const PHONE_PAGE_SIZE = 6;
const LIVE_FIELDS = new Set(['percent', 'stage', 'execution', 'queue_ahead', 'builder_offline', 'queue_paused',
  'updated', 'notice', 'attempts', 'next_retry']);
const settledPart = job => JSON.stringify(job, (key, value) => LIVE_FIELDS.has(key) ? undefined : value);
// An open menu's state and place belong to the page, not to the refreshed card.
const menuState = (node, name) => (node.classList?.contains('auto-menu') && ['id', 'class', 'style'].includes(name)) ||
  (node.classList?.contains('auto-kebab') && ['aria-expanded', 'aria-controls'].includes(name));
const rendered = new Map();
let allJobs = [];
let page = 0;
let pageSize = PHONE_PAGE_SIZE;

// The height of one collapsed, complete card at the list's current width, measured on a hidden reference card
// (so every page holds the same number, whichever cards it shows). Re-measured only when the size changes.
let reference = {key: '', row: 84};

function cardHeight() {
  const list = byId('auto-job-list');
  const key = list.clientWidth + 'x' + innerHeight;
  if (reference.key === key) return reference.row;
  const probe = jobItem({id: 'reference'.padEnd(64, '0'), candidate: 'Reference Candidate', role: 'Reference role',
    created: 1, status: 'complete', stage: '', percent: 100, revision: 'reference/0', overleaf: '', regenerable: true,
    notice: [], ats: {ats_readiness: 99, standards: {applicable: 6, met: 6, verified: true}}});
  probe.style.visibility = 'hidden';
  probe.style.position = 'absolute';
  probe.style.width = list.clientWidth + 'px';
  list.append(probe);
  const row = probe.offsetHeight || 84;
  probe.remove();
  reference = {key, row};
  return row;
}

let fitted = {key: '', size: 0};

// Cards per page on a computer, from the panel's height. Computed once per window size: a strip or message that
// appears later never changes how many cards a page holds (seen in CI: 4 cards on page 1, then 3 on page 2).
// On a touch screen (a tablet wide enough for this layout) the browser's address bar shows and hides while the
// reader scrolls, changing the height by up to about 120px: that alone never refits the page.
const TOOLBAR_HEIGHT = 120;
function fittedPageSize() {
  if (!matchMedia('(min-width: 901px)').matches) return PHONE_PAGE_SIZE;
  if (byId('auto-jobs').hidden) return pageSize;  // History is shown in its place: nothing to measure until it returns
  const list = byId('auto-job-list');
  const key = list.clientWidth + 'x' + innerHeight;
  if (fitted.key === key) return fitted.size;
  const [width, height] = fitted.key.split('x').map(Number);
  if (fitted.key && matchMedia('(pointer: coarse)').matches && width === list.clientWidth &&
      Math.abs(height - innerHeight) <= TOOLBAR_HEIGHT) return fitted.size;
  const row = cardHeight();
  const gap = parseFloat(getComputedStyle(list).rowGap) || 12;
  const space = byId('auto-history').clientHeight - 8;
  // On taller desktops keep room in the page for completed resumes alongside the three live-status cards.
  const minimum = innerHeight >= 840 ? 4 : 3;
  const size = Math.max(minimum, Math.min(12, Math.floor((space + gap) / (row + gap))));
  if (list.clientWidth && space > row) fitted = {key, size};  // only once the panel is laid out
  return size;
}

function setText(node, text) {
  if (node.textContent !== text) node.textContent = text;
}

// The summary: Total Resumes, Completed and In Progress (everything not finished or stopped). Each resume card
// carries its own live progress, so the summary has no progress bar of its own.
const SETTLED = new Set(['complete', 'blocked', 'cancelled', 'failed', 'stopped']);
function renderStats(jobs) {
  setText(byId('auto-count'), String(jobs.length));
  setText(byId('auto-done'), String(jobs.filter(job => job.status === 'complete').length));
  setText(byId('auto-active'), String(jobs.filter(job => !SETTLED.has(job.status)).length));
}

// Page numbers (at most five, around the current page); hidden when everything fits on one page.
function renderPager(pages) {
  byId('auto-pager').hidden = pages <= 1;
  byId('auto-prev').disabled = page === 0;
  byId('auto-next').disabled = page >= pages - 1;
  const holder = byId('auto-pages');
  const key = pages + ':' + page;
  if (holder.dataset.key === key) return;
  const refocus = holder.contains(document.activeElement);
  holder.dataset.key = key;
  const start = Math.max(0, Math.min(page - 2, pages - 5));
  const numbers = [];
  for (let index = start; index < Math.min(pages, start + 5); index++) {
    const button = element('button', String(index + 1));
    button.type = 'button';
    button.setAttribute('aria-label', 'Page ' + (index + 1));
    if (index === page) button.setAttribute('aria-current', 'page');
    button.addEventListener('click', () => turnPage(index - page));
    numbers.push(button);
  }
  holder.replaceChildren(...numbers);
  if (refocus) holder.querySelector('[aria-current]')?.focus();
}

function matches(job) {
  const query = byId('auto-search').value.trim().toLowerCase();
  const roleFilter = byId('auto-filter-role').value;
  const statusFilter = byId('auto-filter-status').value;
  if (query && !((job.candidate || '') + ' ' + (job.role || '')).toLowerCase().includes(query)) return false;
  if (roleFilter && (job.role || '') !== roleFilter) return false;
  if (statusFilter === 'active') return ACTIVE.has(job.status);
  return !statusFilter || job.status === statusFilter;
}

function roleOptions(jobs) {
  const select = byId('auto-filter-role');
  const roles = [...new Set(jobs.map(job => job.role).filter(Boolean))].sort((a, b) => a.localeCompare(b));
  const current = [...select.options].slice(1).map(option => option.value);
  if (roles.join('\n') === current.join('\n')) return;
  const chosen = select.value;
  select.replaceChildren(select.options[0], ...roles.map(name => { const o = element('option', name); o.value = name; return o; }));
  select.value = roles.includes(chosen) ? chosen : '';
}

function renderJobs(jobs) {
  allJobs = jobs;
  const present = new Set(jobs.map(job => job.id));
  for (const id of rendered.keys()) if (!present.has(id)) rendered.delete(id);  // a deleted resume leaves no row
  roleOptions(jobs);
  const fitted = fittedPageSize();
  if (fitted !== pageSize) {
    page = Math.floor(page * pageSize / fitted);  // keep the first card of the page in view
    pageSize = fitted;
  }
  const ordered = [...jobs.filter(job => job.status === 'needs_input'), ...jobs.filter(job => job.status !== 'needs_input')];
  const shown = ordered.filter(matches);
  const pages = Math.max(1, Math.ceil(shown.length / pageSize));
  page = Math.min(page, pages - 1);
  const list = byId('auto-job-list');
  const refocus = [];
  const items = shown.slice(page * pageSize, (page + 1) * pageSize).map(job => {
    const json = JSON.stringify(job);
    const settled = settledPart(job);
    const known = rendered.get(job.id);
    if (known && known.json === json) return known.item;
    const saved = known?.item;
    const item = jobItem(job, saved ? {
      flow: saved.querySelector('.auto-execution')?.open,
      advanced: saved.querySelector('.auto-execution-advanced')?.open,
      review: saved.dataset.status === 'needs_input' && !saved.querySelector('.auto-body')?.hidden,
      details: saved.dataset.status === 'complete' && !saved.querySelector('.auto-body')?.hidden
    } : null);
    // Only its live state changed: the card on screen is updated in place (nothing is rebuilt or loses focus).
    if (saved && known.settled === settled && LiveUpdate.patch(saved, item, menuState)) {
      rendered.set(job.id, {json, settled, item: saved});
      return saved;
    }
    if (saved) refocus.push(LiveUpdate.carry(saved, item));
    rendered.set(job.id, {json, settled, item});
    return item;
  });
  LiveUpdate.place(list, items);
  refocus.forEach(restore => restore());
  byId('auto-empty').hidden = jobs.length > 0;
  byId('auto-delete-all').hidden = jobs.length === 0;
  byId('auto-ai-edit').hidden = !jobs.some(job => job.status === 'complete');
  renderStats(jobs);
  refreshExecutionClocks();
  // Which cards this page holds, e.g. "Showing 1 – 6 of 15 resumes".
  const first = page * pageSize + 1;
  const last = Math.min(shown.length, (page + 1) * pageSize);
  setText(byId('auto-page'), !jobs.length ? '' : shown.length ?
    'Showing ' + first + ' – ' + last + ' of ' + shown.length + (shown.length === 1 ? ' resume' : ' resumes')
    : 'No resumes match the search or filters');
  renderPager(pages);
}

function turnPage(step) {
  closeMenus();
  page += step;
  renderJobs(allJobs);
  byId('auto-history').scrollTop = 0;
}

// /#resume-<id> (from "Review in My Resumes" on the Candidates page) opens that resume's card wherever it is in the
// list: filters are cleared, its page is shown and the card is scrolled into view and marked for a few seconds.
let focusing = (location.hash.match(/^#resume-([0-9a-f]{64})$/) || [])[1] || null;

function focusResume(jobs) {
  if (!focusing || !jobs.some(job => job.id === focusing)) return;
  const id = focusing;
  focusing = null;
  for (const field of ['auto-search', 'auto-filter-role', 'auto-filter-status']) byId(field).value = '';
  const ordered = [...jobs.filter(job => job.status === 'needs_input'), ...jobs.filter(job => job.status !== 'needs_input')];
  page = Math.floor(ordered.findIndex(job => job.id === id) / pageSize);
  renderJobs(jobs);
  const item = byId('auto-job-list').querySelector(`li[data-id="${id}"]`);
  if (!item) return;
  item.classList.add('auto-focus');
  item.scrollIntoView({block: 'center'});
  setTimeout(() => item.classList.remove('auto-focus'), 4000);
  history.replaceState(null, '', location.pathname + '#auto-jobs');
}

async function refresh() {
  const response = await ResumeAuth.call('/api/automation');
  if (!response.ok) throw new Error('Could not refresh your resumes.');
  const {jobs} = await response.json();
  // A background refresh: the card the reader is looking at stays where it is on screen (live-update.js).
  LiveUpdate.keepPlace('#auto-job-list > li', () => {
    showCurrent(jobs);
    renderJobs(jobs);
  });
  focusResume(jobs);
}

// History (operators only): every resume the shared watcher published (output\<candidate>\<revision>), including the
// versions recovered after the December 2026 reset; it replaced the classic builder's Generation history. Each card is
// My Resumes' card, read-only: download, preview, LaTeX, the Overleaf PDF and project, and the ATS details when the
// watcher saved them. Nothing here changes or deletes a shared resume.
let operator = false;
let revisions = [];
let revisionsSeen = '';
let historyCards = 0;
const historyExecutionOpen = new Map();

function revisionItem(revision) {
  const files = new Set(revision.files || []);
  const job = {revision: revision.key, candidate: revision.candidate};
  const failed = message => setText(byId('history-count'), message);
  const item = element('li');
  item.dataset.status = 'complete';
  item.dataset.key = revision.key;
  const main = element('div');
  main.className = 'auto-main';
  const who = element('div');
  who.className = 'auto-meta';
  const name = element('span', revision.candidate || 'Candidate');
  name.className = 'auto-name';
  name.title = revision.candidate || '';
  who.append(name);
  if (revision.modified) {
    const date = element('span');
    date.className = 'auto-date';
    const time = element('time', createdAt({created: revision.modified}));
    time.dateTime = new Date(revision.modified * 1000).toISOString();
    date.append(icon('calendar'), time);
    who.append(date);
  }
  const state = element('div');
  state.className = 'auto-state';
  const done = element('strong');
  done.append(icon('check'), 'Complete');
  state.append(done);
  // Older revisions saved the ATS categories as "breakdown".
  const ats = revision.ats && typeof revision.ats.ats_readiness === 'number'
    ? {...revision.ats, categories: revision.ats.categories || revision.ats.breakdown} : null;
  if (ats) {
    const score = element('span', 'ATS ' + ats.ats_readiness);
    score.className = 'auto-score';
    score.title = 'ATS readiness out of 100';
    state.append(score);
  }
  main.append(resumeIdentity(revision.candidate, who), state);
  const actions = element('div');
  actions.className = 'auto-actions';
  if (files.has('resume.pdf')) {
    const preview = iconControl('a', 'eye', 'Preview', 'auto-btn');
    preview.setAttribute('aria-label', 'Preview PDF');
    preview.href = '/api/artifact?' + new URLSearchParams({key: revision.key, name: 'resume.pdf'});
    preview.target = '_blank';
    preview.rel = 'noopener';
    actions.append(downloadLink(job, 'Download PDF', 'Download PDF', 'resume.pdf', 'download', 'auto-btn auto-primary',
      failed), preview);
  }
  let body = null;
  if (ats) {
    body = element('div');
    body.className = 'auto-body';
    body.id = 'history-body-' + (++historyCards);
    body.hidden = true;
    body.append(atsDetails(ats));
    const details = iconControl('button', 'info', 'Details', 'auto-btn');
    details.setAttribute('aria-controls', body.id);
    details.setAttribute('aria-expanded', 'false');
    details.addEventListener('click', () => {
      body.hidden = !body.hidden;
      details.setAttribute('aria-expanded', String(!body.hidden));
      details.lastChild.textContent = body.hidden ? 'Details' : 'Hide details';
    });
    actions.append(details);
  }
  const items = [];
  if (files.has('main.tex')) items.push(downloadLink(job, 'LaTeX', 'Download LaTeX', 'main.tex', 'latex', '', failed));
  if (files.has('overleaf.pdf')) {
    items.push(downloadLink(job, 'Overleaf PDF', 'Download Overleaf PDF', 'overleaf.pdf', 'file-down', '', failed));
  }
  const overleaf = overleafLink(revision.url);
  if (overleaf) items.push(overleaf);
  if (items.length) actions.append(...moreMenu(job, items));
  if (actions.children.length) main.append(actions);
  item.append(main);
  const execution = executionFlow({execution: revision.execution, status: 'complete'},
    historyExecutionOpen.get(revision.key));
  for (const disclosure of [execution, execution.querySelector('.auto-execution-advanced')]) {
    disclosure?.addEventListener('toggle', () => historyExecutionOpen.set(revision.key, {
      flow: execution.open,
      advanced: execution.querySelector('.auto-execution-advanced')?.open
    }));
  }
  item.append(execution);
  if (body) item.append(body);
  return item;
}

function renderHistory() {
  const query = byId('history-search').value.trim().toLowerCase();
  const shown = revisions.filter(item => (item.candidate || '').toLowerCase().includes(query));
  closeMenus();
  byId('history-list').replaceChildren(...shown.map(revisionItem));
  byId('history-empty').hidden = revisions.length > 0;
  setText(byId('history-count'), !revisions.length ? '' : !shown.length ? 'No resumes match the search'
    : shown.length + (query ? ' of ' + revisions.length : '') + (revisions.length === 1 ? ' resume' : ' resumes'));
}

async function loadHistory() {
  const response = await ResumeAuth.call('/api/status');
  if (!response.ok) throw new Error('Could not load the history. Retrying.');
  const list = (await response.json()).revisions || [];
  const seen = JSON.stringify(list);
  if (seen === revisionsSeen) return;
  revisionsSeen = seen;
  revisions = list;
  renderHistory();
}

// My Resumes and History share the right-hand panel. #history (also /workflow#history, the classic builder's address,
// which redirects here) shows History to an operator; any other address shows My Resumes.
function showView() {
  const showHistory = operator && location.hash === '#history';
  const changed = byId('history').hidden === showHistory;
  byId('auto-jobs').hidden = showHistory;
  byId('history').hidden = !showHistory;
  for (const [link, current] of [[byId('auto-jobs-link'), !showHistory], [byId('auto-history-link'), showHistory]]) {
    link.classList.toggle('auto-navlink-other', !current);
    if (current) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  if (changed) closeMenus();
  if (showHistory) {
    loadHistory().catch(error => { revisionsSeen = ''; setText(byId('history-count'), error.message); });
  } else if (changed) {
    renderJobs(allJobs);  // refit My Resumes to its panel
  }
  // On a phone the panels are stacked: bring the one just shown into view (a desktop page does not scroll).
  if (changed) byId(showHistory ? 'history' : 'auto-jobs').scrollIntoView({block: 'start'});
}

// The operator's tabs: Candidates, with the number of applications waiting to be started, and History. The server
// decides (operator accounts only, and it serves neither to anyone else); the page only shows or hides the links.
function setOperator(value) {
  operator = value;
  byId('auto-candidates-link').hidden = !value;
  byId('auto-history-link').hidden = !value;
  showView();
}

// The signed-in account, in the header: an Access sign-in with another address (which sees only its own resumes) is
// visible at a glance. The session says whether this account is an operator, so the tabs appear with the page.
function showAccount(session) {
  if (!session) return;
  const account = byId('auto-account');
  if (session.account) {
    account.textContent = 'Signed in as ' + session.account;
    account.title = 'Signed in as ' + session.account;
    account.hidden = false;
  }
  if (typeof session.operator === 'boolean') setOperator(session.operator);
}

// The summary answers 404 only to an account that is not an operator: that alone hides the tabs. Any other failure (a
// dashboard restart, the tunnel, a timeout) keeps them as they are until the next refresh, so a passing error never
// hides an operator's tabs.
async function candidatesTab() {
  const response = await ResumeAuth.call('/api/intake/summary');
  if (response.status === 404) { setOperator(false); return; }
  if (!response.ok) return;
  if (!operator) setOperator(true);
  const waiting = (await response.json()).not_started || 0;
  const badge = byId('auto-candidates-badge');
  badge.hidden = !waiting;
  badge.textContent = waiting > 99 ? '99+' : String(waiting);
  byId('auto-candidates-link').setAttribute('aria-label', waiting ? `Candidates, ${waiting} not started` : 'Candidates');
}

async function init() {
  byId('auto-delete-all').addEventListener('click', openDeleteAll);
  byId('auto-ai-edit').addEventListener('click', () => openEdit(null));
  byId('auto-edit-form').addEventListener('submit', previewEdit);
  byId('auto-edit-apply').addEventListener('click', applyEdit);
  byId('auto-edit-cancel').addEventListener('click', () => byId('auto-edit-dialog').close());
  byId('auto-delete-phrase').addEventListener('input', event => {
    byId('auto-delete-confirm').disabled = event.target.value !== 'DELETE ALL';
  });
  byId('auto-delete-copy').addEventListener('click', copyDeletePhrase);
  byId('auto-delete-cancel').addEventListener('click', () => byId('auto-delete-dialog').close());
  byId('auto-delete-form').addEventListener('submit', confirmDeleteAll);
  byId('auto-cancel-keep').addEventListener('click', () => byId('auto-cancel-dialog').close());
  byId('auto-cancel-form').addEventListener('submit', confirmCancel);
  byId('auto-basics').append(...required.map(field => input(field, true)));
  byId('auto-optional').append(input(skillsField));
  byId('auto-optional').append(...optional.map(field => input(field)));
  collections.forEach(addSection);
  byId('auto-search').addEventListener('input', () => { page = 0; renderJobs(allJobs); });
  for (const id of ['auto-filter-role', 'auto-filter-status']) {
    byId(id).addEventListener('change', () => { page = 0; renderJobs(allJobs); });
  }
  byId('auto-prev').addEventListener('click', () => turnPage(-1));
  byId('auto-next').addEventListener('click', () => turnPage(1));
  byId('history-search').addEventListener('input', renderHistory);
  addEventListener('hashchange', showView);
  // An open menu stays with its button while the page or list scrolls (or the window resizes, as phone toolbars do),
  // and closes once the button leaves the visible part of the list. Resizing also refits the page.
  document.addEventListener('scroll', followMenus, {capture: true, passive: true});
  let resizing = 0;
  addEventListener('resize', () => {
    followMenus();
    clearTimeout(resizing);
    resizing = setTimeout(() => LiveUpdate.keepPlace('#auto-job-list > li', () => renderJobs(allJobs)), 120);
  });
  if (!POPOVER) {
    document.addEventListener('click', event => { if (!event.target.closest('.auto-menu, .auto-kebab')) closeMenus(); });
    document.addEventListener('keydown', event => { if (event.key === 'Escape') closeMenus(); });
  }
  form.addEventListener('change', event => { if (event.target.name === 'method') mode(); });
  // The upload area names the chosen files (centred, as in the approved mockup).
  const chosen = () => {
    const files = [...fileControl.files];
    byId('auto-file-name').textContent = !files.length ? 'No file chosen'
      : files.length === 1 ? files[0].name : files.length + ' files: ' + files.map(file => file.name).join(', ');
  };
  fileControl.addEventListener('change', chosen);
  form.addEventListener('reset', () => setTimeout(chosen));
  role.addEventListener('input', roleChanged);
  role.addEventListener('change', roleChanged);
  form.addEventListener('invalid', event => {
    // Open every closed section around the field, and on phones "More details" too, which shows the lists.
    for (let details = event.target.closest('details'); details; details = details.parentElement.closest('details')) {
      details.open = true;
    }
    if (event.target.closest('#auto-lists')) {
      const more = event.target.closest('.auto-accordions')?.querySelector(':scope > details');
      if (more) more.open = true;
    }
    event.target.getBoundingClientRect();
  },true);
  mode();
  showAccount(await ResumeAuth.ready());
  // Operators see the public-form candidates page (the request answers only for operator accounts); the badge counts
  // applications not started yet and is refreshed every 30 seconds.
  candidatesTab().catch(() => {});
  setInterval(() => candidatesTab().catch(() => {}), 30000);
  await loadRoles();
  pending = await ResumeRecovery.read('automation-pending');
  form.addEventListener('reset', () => clearFieldErrors(form));
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (requestRunning || preparing) return;
    clearFieldErrors(form);
    if (pending) { await send(); return; }
    preparing = true;
    try {
      pending = await body();
      await ResumeRecovery.put('automation-pending', pending);
      await send();
    } catch (error) {
      pending = null;
      fieldError(error.control || controlFor(error.message), error.message);
    } finally { preparing = false; }
  });
  if (pending) await send();
  const download = await ResumeRecovery.read('automation-download');
  if (download) {
    await ResumeRecovery.download(download, 'automation-download')
      .catch(error => progress('Download needs attention', observedPercent, error.message));
  }
  while (true) {
    if (pending && Date.now() >= nextSend) await send();
    await refresh().catch(error => progress('Connection interrupted', observedPercent, error.message));
    await new Promise(resolve => setTimeout(resolve, 1300));
  }
}
init().catch(error => progress('Builder unavailable', 0, error.message));
