"""Download names for resume PDFs: ``Candidate_Name_Designation_vN.pdf``.

The server names every resume PDF it serves (My Resumes, History, Candidates, the Overleaf PDF and the candidate's own
status page all download through /api/artifact or /apply/api/artifact), and the pages save the file under the name the
server sends, so one rule names a resume everywhere. The candidate's name and the target designation come from the
published revision (result.json and profile.json); the version is the revision's place among the same account's
resumes for the same candidate and designation, oldest first, which is how AI Edit counts a resume's versions.

Names are safe on Windows: no ``<>:"/\\|?*``, control or formatting characters, no trailing dots or spaces, no reserved
device names (CON, NUL, COM1...), and a bounded length. Content-Disposition carries the name as UTF-8 (``filename*``)
with an ASCII fallback (``filename``) for clients that do not read the UTF-8 form.
"""
import unicodedata
from urllib.parse import quote

FORBIDDEN = set('<>:"/\\|?*')
RESERVED = {'CON', 'PRN', 'AUX', 'NUL', 'CONIN$', 'CONOUT$',
            *(prefix + digit for prefix in ('COM', 'LPT') for digit in '0123456789¹²³')}
NAME_LIMIT = 60
DESIGNATION_LIMIT = 50
STEM_LIMIT = 120


def filename_part(text, limit=STEM_LIMIT, ascii_only=False):
    """``text`` as words joined by "_", with every character Windows refuses (or that could disguise a name, such as
    a right-to-left override) dropped; cut to ``limit`` characters at a word boundary when one is near."""
    text = unicodedata.normalize('NFKD' if ascii_only else 'NFC', str(text or ''))
    if ascii_only:
        text = text.encode('ascii', 'ignore').decode('ascii')
    text = ''.join(' ' if char in FORBIDDEN or char == '_' or unicodedata.category(char)[0] in 'CZ' else char
                   for char in text)
    joined = '_'.join(word for word in text.split() if word.strip('.'))  # ".NET" stays; a lone "." goes
    if len(joined) > limit:
        cut = joined[:limit]
        boundary = cut.rfind('_')
        joined = cut[:boundary] if boundary >= limit // 2 else cut
    return joined.strip('_')


def safe_filename(stem, extension='.pdf', ascii_only=False):
    """A Windows-safe file name: ``stem`` cleaned by filename_part (``Resume`` when nothing is left), not a reserved
    device name, then ``extension``."""
    stem = filename_part(stem, STEM_LIMIT, ascii_only).strip('._') or 'Resume'  # Windows drops a trailing dot
    if stem.split('.')[0].upper() in RESERVED:
        stem = '_' + stem
    return stem + extension


def resume_filename(candidate, designation, version, extension='.pdf', ascii_only=False):
    """``Candidate_Name_Designation_vN.pdf``; ``Candidate`` or ``Resume`` stands in for a part that is empty."""
    name = filename_part(candidate, NAME_LIMIT, ascii_only).rstrip('._') or 'Candidate'
    role = filename_part(designation, DESIGNATION_LIMIT, ascii_only).rstrip('._') or 'Resume'
    return safe_filename(f'{name}_{role}_v{max(1, int(version))}', extension, ascii_only)


def content_disposition(candidate, designation, version, extension='.pdf', disposition='attachment'):
    """The Content-Disposition value naming a resume: an ASCII ``filename`` and the UTF-8 ``filename*``."""
    name = resume_filename(candidate, designation, version, extension)
    fallback = resume_filename(candidate, designation, version, extension, ascii_only=True)
    return f"{disposition}; filename=\"{fallback}\"; filename*=UTF-8''{quote(name, safe='')}"


def designation(result, profile):
    """The target designation of a published revision: its ATS role (the catalog name, or the custom title), else
    the profile's headline when it is short enough to be a title, else empty."""
    ats = result.get('ats') if isinstance(result, dict) else None
    if isinstance(ats, dict) and ats.get('role'):
        role = str(ats['role'])
        if role == 'custom' or ats.get('role_title'):
            return str(ats.get('role_title') or '')
        from resume_bot.workflow import ROLES, load_roles
        load_roles()
        return str(ROLES.get(role, {}).get('name') or role.replace('_', ' ').replace('-', ' '))
    headline = ' '.join(str((profile or {}).get('headline') or '').split()) if isinstance(profile, dict) else ''
    return headline if len(headline) <= DESIGNATION_LIMIT else ''
