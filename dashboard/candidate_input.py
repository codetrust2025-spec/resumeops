"""Candidate input: the details a candidate submitted through the public form, exactly as submitted, for the
operator's Preview Input and Download Input on the Candidates page.

The document is built only from the form the intake stored at submission (IntakeDesk.submitted_input): the personal
details and passport photo, the recruiter details and target role, skills and work experience, education, projects,
certifications and achievements. Nothing comes from the extracted facts, the AI drafts, the resume or its profile, so
the original input and the generated resume stay separate. Every value is shown as typed (text only, line breaks and
spacing kept); a field the form did not know when this was written is still shown under "Other details", so nothing
submitted is left out.

Preview Input serves the document as a page; Download Input prints the same document to PDF with the Chromium that
Playwright installs (the worker already uses it for Overleaf), JavaScript off and every network request refused, and
names it ``Candidate_Name_Designation_Input.pdf`` with the Windows-safe rules of download_names.
"""
import base64
import datetime
import html
import json
import threading
from urllib.parse import quote

from download_names import DESIGNATION_LIMIT, NAME_LIMIT, filename_part, safe_filename
from intake import photo_bytes

# Each list's fields in the form's own order and words (apply.js LISTS); a field not listed is shown after these.
LIST_FIELDS = {
    'work_experience': (('position', 'Job title'), ('company', 'Employer'), ('start', 'Start date'),
                        ('end', 'End date'), ('location', 'Location'), ('responsibilities', 'What they did')),
    'education': (('degree', 'Degree'), ('specialization', 'Specialization'), ('university', 'Institution'),
                  ('graduation_year', 'Year of completion'), ('cgpa', 'CGPA / percentage')),
    'projects': (('name', 'Project name'), ('stack', 'Technologies used'), ('description', 'What they built')),
    'coding_platforms': (('platform', 'Platform'), ('url', 'Profile URL')),
}
PERSONAL = (('full_name', 'Full name'), ('email', 'Gmail ID'), ('phone', 'Phone'), ('location', 'Current location'),
            ('linkedin', 'LinkedIn URL'), ('github', 'GitHub URL'), ('portfolio', 'Portfolio URL'),
            ('current_company', 'Current company'))
RECRUITER = (('dob', 'Date of birth'), ('preferred_location', 'Preferred location'),
             ('current_salary', 'Current salary (CTC)'), ('salary_type', 'Salary type'))
NAUKRI = (('email', 'Naukri login email'), ('profile', 'Daybreak candidate ID'))
TARGET = (('role', 'Target role'), ('years_of_experience', 'Total experience (years)'), ('fresher', 'Fresher'))
# Shown in their own sections, or not part of what the candidate entered: the form's consent box is the declaration
# at the end; "website" is a field people never see (only robots fill it, and such forms are refused).
SHOWN = {key for key, _ in PERSONAL + RECRUITER + TARGET} | set(LIST_FIELDS) | {
    'photo', 'naukri', 'skills', 'certifications', 'achievements', 'consent', 'website'}
# At most two PDFs are printed at once; more wait their turn (a print takes a few seconds).
PRINTS = threading.BoundedSemaphore(2)


class InputPdfError(Exception):
    """The PDF could not be printed (Chromium missing, busy or failed); the preview still works."""


def filled(value):
    return value is not None and value != '' and value != [] and value != {} and not (
        isinstance(value, str) and not value.strip())


def shown(value):
    """A submitted value as text, unchanged: strings as typed, Yes/No for a tick box, other values as JSON."""
    if isinstance(value, bool):
        return 'Yes' if value else 'No'
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(value, ensure_ascii=False, indent=1)


def label(key):
    text = str(key).replace('_', ' ').strip()
    return text[:1].upper() + text[1:] if text else 'Field'


def input_filename(form, ascii_only=False):
    """``Candidate_Name_Designation_Input.pdf`` from the name and target role the candidate typed."""
    form = form if isinstance(form, dict) else {}
    name = filename_part(shown(form.get('full_name') or ''), NAME_LIMIT, ascii_only).rstrip('._') or 'Candidate'
    role = filename_part(shown(form.get('role') or ''), DESIGNATION_LIMIT, ascii_only).rstrip('._') or 'Application'
    return safe_filename(f'{name}_{role}_Input', '.pdf', ascii_only)


def input_disposition(form, disposition='attachment'):
    """Content-Disposition for the input PDF: an ASCII ``filename`` and the UTF-8 ``filename*``."""
    return (f'{disposition}; filename="{input_filename(form, ascii_only=True)}"; '
            f"filename*=UTF-8''{quote(input_filename(form), safe='')}")


def submitted_on(seconds):
    try:
        return datetime.datetime.fromtimestamp(float(seconds)).strftime('%d %b %Y, %H:%M')
    except (TypeError, ValueError, OverflowError, OSError):
        return ''


def _pairs(form, fields, known=None):
    """(label, value) for each filled field, in the form's order, then any other filled field of ``form``."""
    out = [(text, form.get(key)) for key, text in fields if filled(form.get(key))]
    if known is not None:
        out += [(label(key), value) for key, value in form.items() if key not in known and filled(value)]
    return out


def _table(pairs):
    rows = ''.join(f'<tr><th>{html.escape(text)}</th><td>{html.escape(shown(value))}</td></tr>'
                   for text, value in pairs)
    return f'<table class="kv">{rows}</table>' if rows else ''


def _section(title, body):
    body = body or '<p class="none">Not provided.</p>'
    return f'<section><h2>{html.escape(title)}</h2>{body}</section>'


def _entries(form, key, singular):
    rows = form.get(key)
    if not filled(rows):
        return ''
    if not isinstance(rows, list):
        return _table([(label(key), rows)])
    fields = LIST_FIELDS[key]
    known = {name for name, _ in fields}
    parts = []
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            parts.append(f'<div class="entry"><h3>{html.escape(singular)} {index}</h3>'
                         f'{_table([("Entry", row)])}</div>')
            continue
        pairs = _pairs(row, fields, known)
        if pairs:
            parts.append(f'<div class="entry"><h3>{html.escape(singular)} {index}</h3>{_table(pairs)}</div>')
    return ''.join(parts)


def _text_block(form, key):
    value = form.get(key)
    return f'<p class="text">{html.escape(shown(value))}</p>' if filled(value) else ''


def document(record):
    """The candidate's input as one HTML page (A4 when printed). ``record`` is IntakeDesk.submitted_input's."""
    form = record['form']
    candidate = str(record.get('candidate') or '')
    name = shown(form.get('full_name') or '') or 'Candidate'
    role = shown(form.get('role') or '')
    photo = photo_bytes(form.get('photo'))
    picture = (f'<img class="photo" alt="Passport photo" src="data:{photo[0]};base64,'
               f'{base64.b64encode(photo[1]).decode("ascii")}">' if photo
               else '<div class="photo none-photo">No photo</div>')
    naukri = form.get('naukri')
    recruiter = _pairs(form, RECRUITER)
    if isinstance(naukri, dict):
        recruiter += _pairs(naukri, NAUKRI, {key for key, _ in NAUKRI})
    elif filled(naukri):
        recruiter.append(('Naukri', naukri))
    work = _entries(form, 'work_experience', 'Job')
    if not work and form.get('fresher') is True:
        work = '<p class="none">Fresher: no employment entered.</p>'
    other = [(label(key), value) for key, value in form.items() if key not in SHOWN and filled(value)]
    sections = [
        _section('Personal details', _table(_pairs(form, PERSONAL))),
        _section('Recruiter details', _table(recruiter)),
        _section('Target role', _table(_pairs(form, TARGET))),
        _section('Skills', _text_block(form, 'skills')),
        _section('Work experience', work),
        _section('Education', _entries(form, 'education', 'Education')),
        _section('Projects', _entries(form, 'projects', 'Project')),
        _section('Certifications', _text_block(form, 'certifications')),
        _section('Achievements', _text_block(form, 'achievements')),
    ]
    if filled(form.get('coding_platforms')):
        sections.append(_section('Coding platforms', _entries(form, 'coding_platforms', 'Platform')))
    if other:
        sections.append(_section('Other details', _table(other)))
    declaration = ('The candidate confirmed that the details are accurate and agreed to their processing.'
                   if form.get('consent') is True else '')
    when = submitted_on(record.get('created'))
    meta = ' · '.join(html.escape(part) for part in (
        f'Candidate ID {candidate}' if candidate else '', f'Received {when}' if when else '') if part)
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Candidate input - {html.escape(name)}</title>
<style>{STYLE}</style></head>
<body><main class="sheet">
<header class="top">
  <div class="who">
    <p class="kind">Candidate input</p>
    <h1>{html.escape(name)}</h1>
    {f'<p class="role">{html.escape(role)}</p>' if role else ''}
    <p class="meta">{meta}</p>
  </div>
  {picture}
</header>
<p class="notice">Original details exactly as the candidate submitted them through the ResumeOps application form.
This document contains no AI-generated or AI-modified content and is separate from the generated resume.</p>
{''.join(sections)}
{f'<p class="declaration">{html.escape(declaration)}</p>' if declaration else ''}
</main></body></html>'''


STYLE = '''
@page { size: A4; margin: 16mm 15mm 18mm; }
* { box-sizing: border-box; }
html { background: #e9eef6; }
body { margin: 0; color: #0f1f3d; font: 10.5pt/1.45 "Segoe UI", "Noto Sans", "DejaVu Sans", Arial, sans-serif; }
.sheet { max-width: 210mm; margin: 0 auto; padding: 18mm 15mm; background: #fff; }
.top { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px;
  border-bottom: 2.5px solid #1f55b5; padding-bottom: 10px; }
.kind { margin: 0; color: #1f55b5; font-size: 8.5pt; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
h1 { margin: 2px 0 0; font-size: 20pt; line-height: 1.15; }
.role { margin: 3px 0 0; font-size: 12pt; font-weight: 600; color: #33415c; }
.meta { margin: 6px 0 0; color: #5b6880; font-size: 9pt; }
.photo { width: 32mm; height: 40mm; object-fit: cover; border: 1px solid #cdd6e3; border-radius: 3px; flex: none; }
.none-photo { display: grid; place-items: center; color: #8390a5; font-size: 9pt; background: #f5f7fb; }
.notice { margin: 10px 0 4px; padding: 7px 10px; border-left: 3px solid #1f55b5; background: #eef3fc; font-size: 9pt;
  color: #33415c; }
section { margin-top: 12px; break-inside: auto; }
h2 { margin: 0 0 5px; padding-bottom: 3px; border-bottom: 1px solid #dfe6f0; font-size: 11.5pt; color: #0a2352;
  break-after: avoid; }
h3 { margin: 0 0 3px; font-size: 10pt; color: #1f55b5; break-after: avoid; }
.entry { margin: 6px 0 8px; padding: 6px 10px; border: 1px solid #dfe6f0; border-radius: 4px; break-inside: avoid; }
table.kv { width: 100%; border-collapse: collapse; }
table.kv th { width: 34%; padding: 2.5px 10px 2.5px 0; text-align: left; vertical-align: top; font-weight: 600;
  color: #5b6880; }
table.kv td { padding: 2.5px 0; vertical-align: top; white-space: pre-wrap; overflow-wrap: anywhere; }
table.kv tr { break-inside: avoid; }
.text { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; }
.none { margin: 0; color: #8390a5; font-style: italic; }
.declaration { margin-top: 16px; padding-top: 6px; border-top: 1px solid #dfe6f0; color: #5b6880; font-size: 9pt; }
@media print {
  html { background: #fff; }
  .sheet { max-width: none; margin: 0; padding: 0; }
}
'''


def footer(candidate):
    """The printed page footer: the document, the candidate ID and the page count."""
    return ('<div style="font: 7.5pt Segoe UI, DejaVu Sans, Arial, sans-serif; color: #5b6880; width: 100%; '
            'padding: 0 15mm; display: flex; justify-content: space-between;">'
            f'<span>ResumeOps · Candidate input · {html.escape(str(candidate or ""))} · As submitted, no AI content</span>'
            '<span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span></div>')


def input_pdf(record, timeout=60):
    """The candidate's input as an A4 PDF (bytes), printed from document(record) by headless Chromium with JavaScript
    off and every request refused (the photo is inline). InputPdfError when it cannot be printed."""
    if not PRINTS.acquire(timeout=timeout):
        raise InputPdfError('Other input PDFs are being prepared. Try again in a moment.')
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(timeout=30000)
            try:
                page = browser.new_page(java_script_enabled=False, offline=True)
                page.route('**/*', lambda route: route.abort())
                page.set_content(document(record), wait_until='load', timeout=30000)
                return page.pdf(format='A4', print_background=True, display_header_footer=True,
                                header_template='<span></span>', footer_template=footer(record.get('candidate')),
                                margin={'top': '16mm', 'bottom': '18mm', 'left': '15mm', 'right': '15mm'})
            finally:
                browser.close()
    except InputPdfError:
        raise
    except Exception as error:  # noqa: BLE001 - Playwright missing, Chromium missing or failing: one clear answer
        raise InputPdfError(f'The input PDF could not be prepared ({type(error).__name__}).') from error
    finally:
        PRINTS.release()
