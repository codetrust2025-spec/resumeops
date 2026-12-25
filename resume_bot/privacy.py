"""What a cloud model may see of a candidate.

A job that may send prompts off this laptop (resume_bot.cloud) runs inside ``scope()``. Once the job knows its candidate
(the verified facts, or the application form), ``learn(profile)`` records the candidate's identity: name, email,
phone, location and profile links. Every prompt to a cloud model is then redacted first: those values, and anything
else that looks like contact details, a link, an identity number or a personal-details line ("Date of birth: ..."),
become placeholders such as ``[NAME_1]`` or ``[EMAIL_2]``. The model's answer is restored before ResumeOps reads it,
so the resume is unchanged; an answer that mangles a placeholder is refused, never printed.

Outside a job, or before the candidate is known (an uploaded resume being read), there is no identity to hide by
name: such prompts are not sent to a cloud model at all (``scope_identity()`` is None).

Some cloud models' providers keep or may use what is sent (the OpenRouter models of resume_bot.cloud). They are for
fictional test candidates only: ``Identity.synthetic`` is True only for a candidate that quality_benchmark.py or a
test registered (``register_synthetic``; production never does) and whose email is on a domain reserved for examples
(RFC 2606 and 6761), which no real person has. Every other candidate's facts never go to those models, redacted or not.
"""
import hashlib
import json
import re
from contextlib import contextmanager
from contextvars import ContextVar

_active = ContextVar('candidate_privacy', default=None)

EMAIL = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
# A link: with a scheme or www., or a bare profile on the sites candidates list.
LINK = re.compile(r'(?:https?://|www\.)[^\s"\'<>()\[\]{}]+|'
                  r'\b(?:[a-z0-9-]+\.)?(?:linkedin|github|gitlab|bitbucket|leetcode|hackerrank|codechef|codeforces|'
                  r'geeksforgeeks|kaggle|medium|behance|dribbble|stackoverflow|naukri|indeed|twitter|x|facebook|'
                  r'instagram|wa)\.(?:com|in|me|org|dev|io)/[^\s"\'<>()\[\]{}]+', re.IGNORECASE)
# Ten to fifteen digits in one run, with the separators phone numbers use. Years and metrics have fewer digits.
PHONE = re.compile(r'(?<![\w.])\+?\(?\d(?:[\d \t()-]{7,20})\d(?![\w])')
YEAR = re.compile(r'(?:19[5-9]\d|20\d\d)')
IDENTITY_NUMBERS = re.compile(r'\b(?:[A-Z]{5}\d{4}[A-Z]|[A-PR-WY][1-9]\d{6}|\d{4}[ -]?\d{4}[ -]?\d{4})\b')
# A labelled personal detail in pasted resume text: the label stays, the value is withheld.
PERSONAL_LINE = re.compile(
    r'(?im)^([ \t\-*•]*(?:date\s+of\s+birth|d\.?o\.?b\.?|birth\s*date|age|gender|sex|marital\s+status|nationality|'
    r'religion|caste|father(?:\'s)?\s+name|mother(?:\'s)?\s+name|spouse(?:\'s)?\s+name|husband(?:\'s)?\s+name|'
    r'wife(?:\'s)?\s+name|passport(?:\s+(?:no|number))?\.?|aadhaa?r(?:\s+(?:no|number))?\.?|pan(?:\s+(?:no|number))?\.?|'
    r'(?:permanent|current|residential|home|postal)?\s*address|pin\s*code|zip\s*code|visa(?:\s+status)?)[ \t]*[:\-–][ \t]*)(\S[^\n]*)$')
PLACEHOLDER = re.compile(r'\[(NAME|EMAIL|PHONE|LINK|LOCATION|ID|PERSONAL)_(\d+)\]')
# What is left of a placeholder the model rewrote ("NAME_1", "[Name 1]", "{EMAIL_2}"): never printed.
MANGLED = re.compile(r'\b(?:NAME|EMAIL|PHONE|LINK|LOCATION|ID|PERSONAL)[ _-]?\d+\b', re.IGNORECASE)
PROFILE_LINKS = ('linkedin', 'github', 'portfolio')
RESERVED_EMAIL = re.compile(r'[^@\s]+@(?:[a-z0-9-]+\.)*(?:example\.(?:com|net|org)|[a-z0-9-]+\.(?:example|test|invalid|'
                            r'localhost))', re.IGNORECASE)
_synthetic = set()  # the fictional candidates registered in this process


def _candidate(name, email):
    return hashlib.sha256(f'{_text(name).casefold()}\0{_text(email).casefold()}'.encode()).hexdigest()


def register_synthetic(forms):
    """Mark these fictional application forms as test candidates (quality_benchmark.py and tests only). A form
    whose email is not on a reserved example domain is never registered."""
    for form in forms:
        name, email = _text(form.get('full_name')), _text(form.get('email'))
        if name and RESERVED_EMAIL.fullmatch(email):
            _synthetic.add(_candidate(name, email))


class PrivacyError(ValueError):
    """The answer used a placeholder that stands for nothing: it cannot be restored, so it is not used."""


class Identity:
    """One job's candidate, and what that job's cloud requests may do (resume_bot.cloud keeps its state here)."""

    def __init__(self, job=None):
        self.job = job
        self.values = {}  # value -> (placeholder kind, matched in any letter case), for the values this job knows
        self.state = {}  # the cloud clients' per-job state: a fallback that holds for the rest of the job
        self.people = set()  # (name, email) of each profile learned, to tell a fictional test candidate

    @property
    def known(self):
        return any(kind == 'NAME' for kind, _ in self.values.values())

    @property
    def synthetic(self):
        """True only when every profile this job learned is a registered fictional candidate on a reserved example
        domain."""
        return bool(self.people) and all(RESERVED_EMAIL.fullmatch(email) and _candidate(name, email) in _synthetic
                                         for name, email in self.people)

    def _add(self, value, kind, any_case=True):
        self.values.setdefault(value, (kind, any_case))
        escaped = json.dumps(value)[1:-1]  # as a prompt quoting the facts as JSON spells it ("Jos\u00e9")
        if escaped != value:
            self.values.setdefault(escaped, (kind, any_case))

    def learn(self, profile):
        if not isinstance(profile, dict):
            return
        name = _text(profile.get('full_name'))
        if name or profile.get('email'):
            self.people.add((name, _text(profile.get('email'))))
        if name:
            self._add(name, 'NAME')
            # Each part of the name on its own ("Arjun" in "Arjun led the team"), when it is long enough to be a name
            # rather than an initial: as written only, so "Ram" never hides "RAM" or "ram" in a sentence.
            for part in re.findall(r"[^\W\d_][\w'’-]*", name):
                if len(part) >= 3:
                    self._add(part, 'NAME', any_case=False)
        for field, kind in (('email', 'EMAIL'), ('phone', 'PHONE'), ('location', 'LOCATION'),
                            *((field, 'LINK') for field in PROFILE_LINKS)):
            value = _text(profile.get(field))
            if value and len(value) >= 3:
                self._add(value, kind)
        for item in profile.get('coding_platforms') or []:
            url = _text(item.get('url')) if isinstance(item, dict) else ''
            if url:
                self._add(url, 'LINK')
        identity = profile.get('identity')
        if isinstance(identity, dict):
            self.learn(identity)

    def redact(self, text):
        """``(text with placeholders, {placeholder: original})``."""
        mapping, numbers = {}, {}
        index = {}

        def hold(kind, value):
            key = (kind, value.casefold() if kind == 'NAME' else value)
            if key not in index:
                numbers[kind] = numbers.get(kind, 0) + 1
                index[key] = f'[{kind}_{numbers[kind]}]'
                mapping[index[key]] = value
            return index[key]

        # Known values first, longest first, so a full name is held whole before its parts.
        for value, (kind, any_case) in sorted(self.values.items(), key=lambda item: -len(item[0])):
            flags = re.IGNORECASE if any_case and kind != 'PHONE' else 0
            boundary = r'(?<![\w@./-])' if kind != 'PHONE' else r'(?<!\d)'
            pattern = re.compile(boundary + re.escape(value) + (r'(?![\w@])' if kind != 'PHONE' else r'(?!\d)'),
                                 flags)
            text = pattern.sub(lambda match: hold(kind, match.group(0)), text)
        text = PERSONAL_LINE.sub(lambda match: match.group(1) + hold('PERSONAL', match.group(2)), text)
        text = EMAIL.sub(lambda match: hold('EMAIL', match.group(0)), text)
        text = LINK.sub(lambda match: hold('LINK', match.group(0)), text)
        text = PHONE.sub(lambda match: hold('PHONE', match.group(0)) if _phone(match.group(0)) else match.group(0),
                         text)
        text = IDENTITY_NUMBERS.sub(lambda match: match.group(0) if _years(match.group(0)) else hold('ID', match.group(0)),
                                    text)
        return text, mapping

    @staticmethod
    def restore(answer, mapping):
        """The answer with each placeholder replaced by what it stands for. PrivacyError when a placeholder stands for
        nothing in this prompt (the model made it up or changed its number)."""
        def text(value):
            def put(match):
                if match.group(0) not in mapping:
                    raise PrivacyError(f'The answer used the placeholder {match.group(0)}, which stands for nothing.')
                return '\0' + str(list(mapping).index(match.group(0))) + '\0'
            held = PLACEHOLDER.sub(put, value)
            # Checked before the values go back in, so a candidate's own text ("ID 12") is never mistaken for one.
            if MANGLED.search(held.replace('\0', ' ')):
                raise PrivacyError(f'The answer changed a placeholder ({MANGLED.search(held).group(0)}).')
            return re.sub('\0(\\d+)\0', lambda match: mapping[list(mapping)[int(match.group(1))]], held)

        def walk(value):
            if isinstance(value, str):
                return text(value)
            if isinstance(value, list):
                return [walk(item) for item in value]
            if isinstance(value, dict):
                return {text(key) if isinstance(key, str) else key: walk(item) for key, item in value.items()}
            return value
        return walk(answer)


def _phone(text):
    """Ten to fifteen digits, and not only years ("2019 - 2020 2021")."""
    groups = re.findall(r'\d+', text)
    return 10 <= sum(map(len, groups)) <= 15 and not _years(text)


def _years(text):
    groups = re.findall(r'\d+', text)
    return bool(groups) and all(YEAR.fullmatch(group) for group in groups)


def _text(value):
    return ' '.join(value.split()) if isinstance(value, str) else ''


@contextmanager
def scope(job=None):
    """One job's work: what it learns of its candidate stays with it, and ends with it."""
    token = _active.set(Identity(job))
    try:
        yield _active.get()
    finally:
        _active.reset(token)


def learn(profile):
    """Record this job's candidate (no-op outside a job)."""
    identity = _active.get()
    if identity is not None:
        identity.learn(profile)


def current():
    return _active.get()


def scope_identity():
    """This job's identity when the candidate is known by name; None outside a job or before that."""
    identity = _active.get()
    return identity if identity is not None and identity.known else None
