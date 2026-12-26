"""The one fact check of a resume: which claims in it the candidate has neither stated nor confirmed. No AI is involved.

Every model, the fallback texts and every later repair go through the same rules (``unconfirmed``): the technologies,
numbers, leading of others and helping-or-doing rules of ``resume_bot.claims``, and the wording rules of
``resume_bot.ai_sections``. They were applied where a line was offered or rewritten; what a later step made of the line was not
judged against what the candidate had confirmed ("leads incident follow-up" was offered without a question, and a tense repair
printed "led incident follow-up": a benchmark of 25 Dec 2026).

* ``confirmed_only``: before anything is rewritten, AI lines whose claims were never confirmed are held back.
* ``settle``: after the last repair, a line that says more than was confirmed is replaced by the candidate's own line.
* ``seal``: the final check, right before the PDF. Only what it returns can be built (``passed``).

The candidate's own words are never judged and never dropped: they print as typed. The check fails closed: when it cannot be
completed for a job or a project, that place is told in the candidate's own words only. Whatever is held back is returned with
the reason, so the candidate is told (``told``).
"""
import copy
import hashlib
import json
import re
import time

from .claims import LEADERSHIP, WHOLE, added_facts, overstates

VERSION = 1
SECONDS = 30  # for one resume; the rules take well under a second
NEVER_TICKED = 'an AI suggestion that was not ticked'
NOT_CHECKED = 'the fact check could not be completed'
LISTS = ('certifications', 'achievements', 'coding_platforms', 'competencies')
IDENTITY = ('full_name', 'email', 'phone', 'location', 'linkedin', 'github', 'portfolio')


def _same(line):
    """One line whatever its spacing, commas and capitals: a space that was missing after a comma changes no word."""
    return ''.join(re.findall(r'[\w+#]+', str(line).casefold()))


class Unconfirmed(ValueError):
    """The resume claims something that the candidate neither stated nor confirmed; no PDF is made from it."""


def unconfirmed(line, said, *, own=None, text='', context='', confirmed=(), wording=None, new=False):
    """Every claim ``line`` makes that is not confirmed, in words a candidate understands; [] when there is none.

    ``said``: the confirmed lines of the same job or project. ``own``: those the candidate wrote (default: all of ``said``).
    ``text``: everything else the candidate stated (skills, titles, other jobs). ``confirmed``: the facts confirmed by name.
    ``new``: a suggested line, judged only by the facts it adds; any other line must also say nothing its sources do not
    (``wording``: that rule for a project point; default: the rule for a job line, with ``context``)."""
    from .ai_sections import additions, lead_joined, tied
    if any(_same(line) == _same(item) for item in (said if own is None else own)):
        return []
    work = said if own is None else own
    named = {str(fact).casefold() for fact in confirmed or ()}
    out = []
    if not new and not any(_same(line) == _same(item) for item in said):
        reason = wording(line) if wording else additions('\n'.join(said), line, '\n'.join([context, *said]))
        if reason:
            out.append(reason)
        if overstates(said, line):
            out.append(f'"{line[:50]}" claims work the candidate only helped with')
        joined = lead_joined(said, line)
        if joined:
            out.append(f'"{line[:50]}" says others were led in what another line tells ("{joined}")')
        else:
            joined = tied(said, line)
            if joined:
                out.append(f'"{line[:50]}" ties "{joined}" to work another line does not connect it with')
    stated = '\n'.join([text, context, *work])
    for fact in added_facts(line, stated, work):
        if fact == WHOLE and not new or fact.casefold() in named:
            continue  # a rewording is judged on helping or doing above, against the line it was made from
        out.append(fact if fact in (LEADERSHIP, WHOLE) else f'mentions {fact}')
    return out


# ---------------------------------------------------------------------------------------------------------------
# What the candidate stated and confirmed
# ---------------------------------------------------------------------------------------------------------------

def record_of(facts, origin, text, skills=(), built=(), read=None):
    """What the candidate stated and what they confirmed, kept with the approval. ``facts``: their stored facts. ``origin``:
    the lines they wrote (``bullets``), the AI lines they ticked (``confirmed_lines``) with the facts confirmed by name
    (``confirmed_facts``), their lines with ticked details (``detailed``) and what was offered but not ticked (``unticked``).
    ``skills``: skills confirmed as used. ``built``: the suggested projects they said they built. ``read``: {a reading of
    one of their notes: {'note', 'chosen' (by them, else used without asking), 'role'}} (``resume_bot.readings``)."""
    from .claims import without_points
    origin = origin or {}
    wrote = {_same(line) for line in origin.get('bullets') or []}
    ticked = list(origin.get('confirmed_lines') or [])
    detailed = dict(origin.get('detailed') or {})
    ai = {_same(line) for line in ticked}
    known = origin.get('confirmed_facts') or {}
    jobs = []
    for job in facts.get('experience') or []:
        jobs.append([detailed.get(line, line) for line in job.get('bullets') or []
                     if detailed.get(line) or _same(line) in wrote and _same(line) not in ai])
    added = {skill.casefold() for skill in skills}
    return {'v': VERSION, 'jobs': jobs,
            'projects': [without_points(project, set(ticked), detailed) for project in facts.get('projects') or []
                         if project not in built],
            'built': list(built), 'ticked': {line: list(known.get(line) or []) for line in ticked}, 'detailed': detailed,
            'unticked': list(origin.get('unticked') or []), 'text': text, 'skills': list(skills),
            'own_skills': [skill for skill in facts.get('skills') or [] if skill.casefold() not in added],
            **({'read': {reading: dict(entry) for reading, entry in read.items()}} if read else {})}


def own_record(profile):
    """The record of a resume the candidate wrote or approved word by word: all of it is their own."""
    from .automation import skill_evidence
    return {'v': VERSION, 'jobs': [list(job.get('bullets') or []) for job in profile.get('experience') or []],
            'projects': list(profile.get('projects') or []), 'built': [], 'ticked': {}, 'detailed': {}, 'unticked': [],
            'text': skill_evidence(profile) + '\n' + str(profile.get('summary') or ''), 'skills': [],
            'own_skills': list(profile.get('skills') or [])}


def confirmations(questions, ticked, facts_confirmed, details_confirmed):
    """({ticked line: [the facts it adds that were confirmed by name, and those in the details ticked for it]}, [the lines and
    details that were offered and not ticked]) of one submitted review."""
    from .claims import line_facts
    named, unticked = {}, []
    chosen = lambda given, key: given.get(key) if isinstance(given, dict) else None  # noqa: E731
    for question in questions:
        lines = ticked.get(question['id'], [])
        confirmed = {fact.casefold() for fact in chosen(facts_confirmed, question['id']) or [] if isinstance(fact, str)}
        by_place = chosen(details_confirmed, question['id'])
        details = [detail for place in (by_place.values() if isinstance(by_place, dict) else ()) if isinstance(place, list)
                   for detail in place if isinstance(detail, str)]
        for line in lines:
            # Also a suggestion they edited ("using JUnit and Mockito" without Mockito): what they confirmed by name for this
            # job or project, and the line still says.
            facts = [fact for fact in [*(line_facts(question, line) or []), *added_facts(line, '')] if fact.casefold() in confirmed]
            facts += [fact for detail in details if detail in line for fact in added_facts(detail, '')
                      if fact not in (LEADERSHIP, WHOLE)]
            named[line] = list(dict.fromkeys(facts))
        told = {_same(line) for line in lines}
        unticked += [line for line in question.get('suggestions') or []
                     if question.get('field') in ('bullets', 'project_details') and _same(line) not in told]
        for place, item in enumerate(question.get('line_details') or []):
            mine = by_place.get(str(place), by_place.get(place)) if isinstance(by_place, dict) else None
            unticked += [detail for detail in item.get('details') or [] if detail not in (mine or [])]
            if item.get('suggested') and not mine:
                unticked.append(item['line'])
    return named, list(dict.fromkeys(unticked))


class _Place:
    """One job or project: what was said about it, by whom, and the rule for its lines."""

    def __init__(self, record, own, context='', wording=None, built=False, clock=None):
        self.record, self.own, self.context, self.wording, self.built = record, own, context, wording, built
        self.clock = clock or _Clock()
        self.ticked = {_same(line): facts for line, facts in record['ticked'].items()}
        self.detailed = {_same(line): source for line, source in record['detailed'].items()}
        self.wrote = {_same(line) for line in own}
        # A reading of one of their own notes stands for the note it reads, only while it is that note with its verb.
        self.read = {_same(line): entry for line, entry in (record.get('read') or {}).items()
                     if _same(entry.get('note')) in self.wrote}

    def reading(self, line):
        """The note ``line`` reads, when it is a faithful reading of it (``resume_bot.readings.faithful``), else None."""
        from .readings import faithful
        entry = self.read.get(_same(line))
        if entry and not faithful(entry['note'], line, plain_only=not entry.get('chosen'), role_title=entry.get('role') or ''):
            return entry['note']
        return None

    def names(self, lines):
        return [fact for line in lines for fact in self.ticked.get(_same(line), [])]

    def source(self, line):
        """Claims of a line as it was confirmed (before any rewording)."""
        self.clock.check()
        key = _same(line)
        if key in self.wrote:
            return []
        if key in self.read:
            return [] if self.reading(line) else [f'"{line[:50]}" says more or other than the note "{self.read[key]["note"]}"']
        if key not in self.ticked and not self.built and key in {_same(item) for item in self.record['unticked']}:
            return [NEVER_TICKED]
        own = [*self.own, *([self.detailed[key]] if self.detailed.get(key) else [])]
        confirmed = [*self.ticked.get(key, []), *(self._elsewhere(line) if self.built else [])]
        return unconfirmed(line, [], own=own, text=self.record['text'], context=self.context, confirmed=confirmed, new=True)

    def _elsewhere(self, line):
        """A suggested project was confirmed as built with its technologies listed by name; leading others never was."""
        return [fact for fact in added_facts(line, '') if fact not in (LEADERSHIP, WHOLE)]

    def printed(self, line, said):
        """Claims of a line as it will print, against the confirmed lines ``said``."""
        self.clock.check()
        if _same(line) in self.wrote:
            return []
        if any(_same(line) == _same(item) for item in said):
            return self.source(line)
        out = unconfirmed(line, said, own=[*self.own, *(self.detailed[_same(item)] for item in said
                                                        if self.detailed.get(_same(item))),
                                           *(item for item in said if self.reading(item))],
                          text='\n'.join([self.record['text'], *said]) if self.built else self.record['text'],
                          context=self.context, wording=self.wording, confirmed=self.names(said))
        known = ' '.join(' '.join([*said, *self.own]).casefold().split())
        told = ' '.join(line.casefold().split())
        if any(phrase in told and phrase not in known for phrase in
               (' '.join(item.casefold().split()).rstrip('.') for item in self.record['unticked']) if phrase):
            out.append(NEVER_TICKED)
        return out


class _Clock:
    def __init__(self, seconds=SECONDS):
        self.end = time.monotonic() + seconds

    def check(self):
        if time.monotonic() > self.end:
            raise TimeoutError('the fact check took too long')


def _job(record, index, job, clock):
    return _Place(record, record['jobs'][index], '\n'.join([job.get('company') or '', job.get('position') or '']), clock=clock)


def _project(record, project, clock):
    from .ai_sections import project_point_problem, split_project
    name, stack, points = split_project(project)
    of_name = lambda items: next((item for item in items if split_project(item)[0] == name), None)  # noqa: E731
    built = of_name(record['built'])
    own = of_name(record['projects'])
    context = '\n'.join([name, ', '.join(stack)])
    return _Place(record, split_project(own)[2] if own else [], context,
                  lambda line: project_point_problem(name, stack, points, line), built=built is not None and own is None,
                  clock=clock)


# ---------------------------------------------------------------------------------------------------------------
# Before the rewriting, after it, and right before the PDF
# ---------------------------------------------------------------------------------------------------------------

def _held(where, line, claims, instead=None):
    return {'where': where, 'line': line, 'claims': list(dict.fromkeys(claims)), **({'instead': instead} if instead else {})}


def _own_only(place, lines):
    """``lines`` without a word of AI: the candidate's own lines, and for a line with ticked details the line they wrote."""
    out = []
    for line in lines:
        key = _same(line)
        own = line if key in place.wrote or place.reading(line) else place.detailed.get(key) or (
            place.read[key]['note'] if key in place.read else None)
        if own and own not in out:
            out.append(own)
    return out


def _where(job):
    return ' at '.join(part for part in (job.get('position'), job.get('company')) if part)


def _each(profile, record, clock):
    """(where, place, lines, put) for every job and project of ``profile``; ``put`` writes the lines back."""
    from .ai_sections import join_project, split_project

    def write_job(job):
        return lambda lines: job.update(bullets=lines)

    def write_project(index, name, stack):
        return lambda lines: profile['projects'].__setitem__(index, join_project(name, stack, lines) if stack or lines else name)

    for index, job in enumerate(profile.get('experience') or []):
        yield _where(job), (lambda index=index, job=job: _job(record, index, job, clock)), list(job.get('bullets') or []), write_job(job)
    for index, project in enumerate(profile.get('projects') or []):
        name, stack, points = split_project(project)
        yield name, (lambda project=project: _project(record, project, clock)), points, write_project(index, name, stack)


def _bare(record, where, index):
    """A place that judges nothing, to find the candidate's own lines when the check itself fails."""
    from .ai_sections import split_project
    if index < len(record['jobs']):
        return _Place(record, record['jobs'][index])
    own = next((item for item in record['projects'] if split_project(item)[0] == where), None)
    return _Place(record, split_project(own)[2] if own else [])


def confirmed_only(profile, record):
    """(``profile`` without the AI lines and skills whose claims were not confirmed, [what was held back and why])."""
    out, held, clock = copy.deepcopy(profile), [], _Clock()
    for index, (where, place, lines, put) in enumerate(_each(out, record, clock)):
        try:
            judge = place()
            claims = [judge.source(line) for line in lines]
            # Their own line, completed with ticked details, stands as they wrote it when the completed line does not pass.
            own = [(judge.detailed.get(_same(line)) or (judge.read[_same(line)]['note'] if _same(line) in judge.read else None))
                   if found else None for line, found in zip(lines, claims)]
            kept = [mine or line for line, found, mine in zip(lines, claims, own) if mine or not found]
            held += [_held(where, line, found, [mine] if mine else None) for line, found, mine in zip(lines, claims, own) if found]
        except Exception:  # fail closed: nothing of the AI's prints where its claims could not be judged
            kept = _own_only(_bare(record, where, index), lines)
            held += [_held(where, line, [NOT_CHECKED]) for line in lines if line not in kept]
        if kept != lines:
            put(kept)
    skills, refused = _skills(out, record)
    if refused:
        out['skills'] = skills
        held += [_held('Technical Skills', skill, ['a skill the candidate did not state or confirm']) for skill in refused]
        if out.get('skill_groups'):
            out['skill_groups'] = [{**group, 'items': [item for item in group['items'] if item in skills]}
                                   for group in out['skill_groups'] if any(item in skills for item in group['items'])]
    return out, held


def _skills(profile, record):
    """(the skills the candidate stated or confirmed, or that a line of this resume names, [the others])."""
    from .ai_sections import _skill_key
    known = {_skill_key(skill) for skill in [*record['own_skills'], *record['skills']]}
    kept, refused = [], []
    for skill in profile.get('skills') or []:
        if _skill_key(skill) not in known:
            try:
                from .automation import skill_evidence, unsupported_skills
                stated = record['text'] + '\n' + skill_evidence({k: profile.get(k) for k in ('experience', 'projects')})
                missing = bool(unsupported_skills([skill], stated))
            except Exception:
                missing = True
            if missing:
                refused.append(skill)
                continue
        kept.append(skill)
    return kept, refused


def settle(profile, sources, record, title=''):
    """(``profile`` with every line that says more than was confirmed told in the confirmed words of ``sources`` instead, the
    ``sources`` it now stands on, [what was put back or held back and why]). ``sources``: what ``confirmed_only`` returned."""
    from .ai_sections import join_project, keep_as_written, split_project, stated_in, told_whole
    from .language import opened
    out, sources, held, clock = copy.deepcopy(profile), copy.deepcopy(sources), [], _Clock()
    said_in = [*(list(job.get('bullets') or []) for job in sources.get('experience') or []),
               *(split_project(project)[2] for project in sources.get('projects') or [])]
    in_projects = [point for project in out.get('projects') or [] for point in split_project(project)[2]]
    for index, (where, place, lines, put) in enumerate(_each(out, record, clock)):
        said = said_in[index]
        is_job = index < len(sources.get('experience') or [])
        try:
            judge = place()
            claims = {line: judge.printed(line, said) for line in lines}
            bad = [line for line in lines if claims[line]]
            need = [line for line in said if not stated_in(line, in_projects)]  # told by a project: not told twice
            # A confirmed line whose words are only scattered over the others is lost, however true those are.
            gone = [line for line in need if is_job and not told_whole(line, lines)]
            if bad or gone:
                good = [line for line in lines if not claims[line]]
                kept = keep_as_written(need, good) if is_job else list(said)
                if is_job and not all(told_whole(line, kept) for line in need) or any(judge.printed(line, said) for line in kept):
                    kept = list(said)
                kept = [opened(line) for line in kept]
                back = [line for line in kept if line not in lines]
                held += [_held(where, line, claims[line], back[:3]) for line in bad]
                if not bad:
                    held.append(_held(where, back[0] if back else gone[0], ['a rewording had left part of it out'], back[:3] or gone[:3]))
                put(kept)
        except Exception:
            kept = _own_only(_bare(record, where, index), said)
            held += [_held(where, line, [NOT_CHECKED], kept[:3] or None) for line in lines if line not in kept]
            put(kept)
            if is_job:  # what the resume now stands on: the candidate's own lines alone
                sources['experience'][index]['bullets'] = list(kept)
            else:
                place_in = index - len(sources.get('experience') or [])
                name, stack, _ = split_project(sources['projects'][place_in])
                sources['projects'][place_in] = join_project(name, stack, kept) if stack or kept else name
    stated = _stated(profile, sources, record, title)
    for key in ('headline', 'summary'):
        try:
            found = _free_text(out, sources, key, stated)
        except Exception:
            found = [NOT_CHECKED]
        if found:
            held.append(_held(key.capitalize(), out[key], found, [sources[key]] if sources.get(key) else None))
            out[key] = sources.get(key) or ''
    return out, sources, held


def _stated(profile, sources, record, title):
    # Their education is theirs to state too: "I hold a B.Tech in Information Technology" in a Career Objective.
    education = [' '.join(str(entry.get(key) or '') for key in ('degree', 'details')) for entry in sources.get('education') or []]
    # So are the years of experience they gave: "with 5 years of experience".
    try:
        count = float(record.get('years') or 0)
    except (TypeError, ValueError):
        count = 0
    years = [f'{int(count) if count.is_integer() else count} years'] if count > 0 else []
    return '\n'.join([record['text'], title, *(profile.get('skills') or []), str(sources.get('summary') or ''),
                      str(sources.get('headline') or ''), *education, *years])


def _free_text(profile, sources, key, stated):
    """The claims of the headline or the Career Objective that are stated nowhere."""
    line = str(profile.get(key) or '')
    if not line or line == str(sources.get(key) or ''):
        return []
    return [fact if fact == LEADERSHIP else 'mentions ' + fact for fact in added_facts(line, stated) if fact != WHOLE]


def own_words(profile, sources, record):
    """(``profile``, ``sources``) with every job and project in the candidate's own words alone: what prints when the AI's text
    did not pass. Skills are those the candidate stated or confirmed."""
    from .ai_sections import _skill_key, join_project, split_project
    out, base = copy.deepcopy(profile), copy.deepcopy(sources)
    jobs = [_own_only(_bare(record, '', index), job['bullets']) for index, job in enumerate(base.get('experience') or [])]
    projects = []
    for project in base.get('projects') or []:
        name, stack, points = split_project(project)
        kept = _own_only(_bare(record, name, len(record['jobs'])), points)
        projects.append(join_project(name, stack, kept) if stack or kept else name)
    known = {_skill_key(skill) for skill in [*record['own_skills'], *record['skills']]}
    for holder in (out, base):
        for job, lines in zip(holder.get('experience') or [], jobs):
            job['bullets'] = list(lines)
        if holder.get('projects'):
            holder['projects'] = list(projects)
        holder['skills'] = [skill for skill in holder.get('skills') or [] if _skill_key(skill) in known]
        if holder.get('skill_groups'):
            groups = [{**group, 'items': [item for item in group['items'] if item in holder['skills']]} for group in holder['skill_groups']]
            holder['skill_groups'] = [group for group in groups if group['items']]
    return out, base


class CheckedResume:
    """A resume that passed the final fact check. Made only by ``seal``; the PDF builder takes nothing else."""
    __slots__ = ('_profile', '_digest', '_mark')

    def __init__(self, profile, mark=None):
        if mark is not _MARK:
            raise TypeError('A resume is checked with factcheck.seal, never marked as checked.')
        self._profile, self._digest, self._mark = copy.deepcopy(profile), _digest(profile), mark


_MARK = object()


def _digest(profile):
    return hashlib.sha256(json.dumps(profile, sort_keys=True, ensure_ascii=False).encode('utf8')).hexdigest()


def passed(checked):
    """The profile of a ``CheckedResume``, unchanged since it was checked; anything else is refused."""
    if type(checked) is not CheckedResume or getattr(checked, '_mark', None) is not _MARK or _digest(checked._profile) != checked._digest:
        raise Unconfirmed('This text has not passed the final fact check, so no PDF is made from it.')
    return copy.deepcopy(checked._profile)


def claims_left(profile, sources, record, title=''):
    """Every unconfirmed claim in the complete text of ``profile``, as [{'where', 'line', 'claims'}]."""
    out, clock = [], _Clock()
    if not isinstance(record, dict) or record.get('v') != VERSION:
        return [_held('resume', '', ['the record of what the candidate confirmed is missing'])]
    if [_where(job) for job in profile['experience']] != [_where(job) for job in sources['experience']] or \
            len(record['jobs']) != len(profile['experience']):
        return [_held('Experience', '', ['a job, title or employer that was not stated'])]
    from .ai_sections import _same_words, split_project
    before = {split_project(project)[0]: split_project(project) for project in sources.get('projects') or []}
    said_in = [list(job.get('bullets') or []) for job in sources['experience']]
    for project in profile.get('projects') or []:
        name, stack, _ = split_project(project)
        if name not in before or [s for s in stack if s not in before[name][1]]:
            return [_held('Projects', project[:80], ['a project or its tools that were not stated'])]
        said_in.append(before[name][2])
    for (where, place, lines, _), said in zip(_each(copy.deepcopy(profile), record, clock), said_in):
        judge = place()
        # Each confirmed line that a printed line may be written from is itself judged: a claim cannot come in through it.
        said = [line for line in said if not judge.source(line)]
        for line in lines:
            found = judge.printed(line, said)
            if found:
                out.append(_held(where, line, found))
    out += [_held('Technical Skills', skill, ['a skill the candidate did not state or confirm'])
            for skill in _skills(profile, record)[1]]
    for index, (old, new) in enumerate(zip(sources.get('education') or [], profile.get('education') or [])):
        for key in ('institution', 'degree', 'details', 'start', 'end'):
            if not _same_words(old.get(key, ''), new.get(key, '')):
                out.append(_held('Education', str(new.get(key, '')), [f'{key} was not stated like this']))
    if len(sources.get('education') or []) != len(profile.get('education') or []):
        out.append(_held('Education', '', ['an entry was added or left out']))
    for key in LISTS:
        out += [_held(key, item, ['not stated by the candidate']) for item in profile.get(key) or [] if item not in (sources.get(key) or [])]
    for key in IDENTITY:
        if (profile.get(key) or '') != (sources.get(key) or ''):
            out.append(_held(key, str(profile.get(key) or ''), ['not what the candidate stated']))
    stated = _stated(profile, sources, record, title)
    for key in ('headline', 'summary'):
        found = _free_text(profile, sources, key, stated)
        if found:
            out.append(_held(key.capitalize(), profile[key], found))
    return out


def seal(profile, sources, record, title=''):
    """The final check, right before the PDF: a ``CheckedResume`` of ``profile``, or ``Unconfirmed`` with every claim that the
    candidate neither stated nor confirmed. A check that cannot be completed is a failed check."""
    try:
        left = claims_left(profile, sources, record, title)
    except Exception as error:
        raise Unconfirmed('The final fact check could not be completed, so no PDF was made.') from error
    if left:
        raise Unconfirmed('Not confirmed by the candidate: ' + '; '.join(
            f'{item["where"]}: "{item["line"][:80]}" ({", ".join(item["claims"])})' for item in left[:5]) + '.')
    return CheckedResume(profile, _MARK)


def told(held):
    """What was held back, for the candidate, in plain words."""
    out = []
    for item in held:
        why = '; '.join(reason + (', which you did not confirm' if reason.startswith('mentions ') or reason in (LEADERSHIP, WHOLE) else '')
                        for reason in item['claims'])
        if item.get('instead'):
            out.append(f'Printed as confirmed ({item["where"]}): ' + ' '.join(f'"{line}"' for line in item['instead'])
                       + f' An AI rewording was not used: {why}.')
        else:
            out.append(f'Not printed ({item["where"]}): "{item["line"]}" ({why}).')
    return list(dict.fromkeys(out))
