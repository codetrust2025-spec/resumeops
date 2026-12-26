"""Score quality_benchmark.py runs against the fictional applications they came from, and compare two runs.

    python quality_report.py --before <out folder> --after <out folder> [--markdown report.md]
    python quality_report.py --fixtures it_roles_truth/minimal --before <out> --after <out>   (ground truth)

The checks read the printed resume (pdftotext) and the application only, so they judge the code under test from
outside: skills, numbers and tools the application never states; contribution words the resume lost; fragments and
bullets another bullet already states; an education line whose specialization restates its degree; institution
acronyms printed in lower or title case; vague objective wording. Reference checks come from the code itself: whether the
objective is the old role-wide template (``broad_objective_problems``) or one written for the person that passes
``resume_bot.objective.problems`` (AGENTS.md, from 26 Dec 2026), and whether a project point ties a tool to a task the text
does not (``unlinked_tools``), all from the --reference checkout. From the review the run answered: the boxes offered
(suggested lines, details, facts by name, skills, projects), the readings of short notes used and asked about, and the
answers the simulated candidate gave (``burden``).

With fixtures that have a ground truth (tests/fixtures/it_roles_truth: one fictional person, everything they really
did, and an application that gives only part of it), the printed resume is also judged against the person:
- suggestions offered, and the share the person could truthfully tick (``precision``: no tool they never used, no
  invented number, no leadership they never had);
- truth coverage: the share of the person's real tools the resume shows, and tools it names that they never used;
- depth: jobs with fewer distinct, specific lines than their level needs (resume_bot.standards.minimum_lines);
- language: grammar problems (fragments, cut sentences, wrong verb forms, mixed tenses) and wording problems (weak
  openings, padding, filler, a fact stated twice), from resume_bot.language;
- coherence: a job or project with two tools for the same purpose (Jenkins and GitHub Actions).
The same --reference checkout judges both runs. Time is reported as information only: no quality figure depends
on how long a resume took (the slow-model guard stops a model too slow to finish, as before)."""
import argparse
import json
import re
import sys
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / 'tests' / 'fixtures' / 'it_roles'
HEADINGS = ('Career Objective', 'Professional Summary', 'Summary', 'Technical Skills', 'Skills', 'Professional Experience',
            'Experience', 'Work Experience', 'Professional Work Experience', 'Projects', 'Certifications', 'Achievements', 'Education',
            'Coding Profiles', 'Coding Platforms')
STOP = set('''with from that this into using used their have were been they them then than when what which while
also only each over under such some more most very will would should could about after before during between
other these those where your ours data based'''.split())
IRREGULAR = set('''built wrote ran led set made kept won drove took gave sent held met found began did put read brought
taught thought chose spoke saw got cut taught sold bought rebuilt undertook oversaw split'''.split())
VAGUE = ('all needs', 'meets all', 'creativity', 'innovation thrives', 'dynamic environment', 'cutting-edge',
         'passionate', 'synergy', 'benefits users', 'high-quality code', 'go-getter', 'hard-working', 'results-driven')
ACRONYMS = ('jntu', 'vnit', 'cbit', 'kl', 'srm', 'gitam')
BULLET = '•'


def words(text):
    return re.findall(r'[a-z0-9]+', text.casefold().replace('&', ' and '))


def flat(text):
    return re.sub(r'[^a-z0-9]', '', text.casefold())


def sections(text):
    found, current = {}, 'Header'
    for raw in text.replace('\f', '\n').splitlines():
        line = raw.strip()
        if line in HEADINGS:
            current = line
            continue
        if line:
            found.setdefault(current, []).append(line)
    return found


def bullets(lines):
    """Bullet points, continuation lines joined."""
    points = []
    for line in lines:
        if line.startswith(BULLET):
            points.append(line.lstrip(BULLET).strip())
        elif line.startswith('Work topic:'):  # a document's name the candidate typed, printed as such (resume_bot.latex, #183)
            points.append(line.split(':', 1)[1].strip())
        elif points and not ('|' in line):
            points[-1] += ' ' + line
    return points


def verb_like(word):
    word = word.casefold()
    return word.endswith('ed') or word in IRREGULAR


CONCEPT_GROUPS = ('Concepts', 'Testing Practices', 'Test Design', 'Methodologies')


GENERIC_ENDING = re.compile(r'(?:ing|ion|ions|ment|ments|ity|ure|ance|ence|ics|ies|ness|ism|s)$', re.IGNORECASE)


def product_like(term):
    """A catalog term that names a product rather than a practice: a word with an inner capital (HashiCorp, GitHub),
    an acronym (Argo CD, Power BI), a digit or a dot, or a single word that is not a generic noun (Trivy, but not
    Caching or Profiles). Practices written as plain words (Data Validation, Secrets Management) are not."""
    words = term.replace('/', ' ').replace('-', ' ').split()
    if any(re.search(r'[a-z][A-Z]|\d|\.', word) or (len(word) >= 2 and word.isupper()) for word in words):
        return True
    return len(words) == 1 and not GENERIC_ENDING.search(words[0])


def catalog_tools():
    """Every technology the role catalog names (HashiCorp Vault, Argo CD, Trivy...), without its concepts and practices
    (Data Validation, Infrastructure as Code): what "a tool the person never used" is judged by. The benchmark's own
    reviewer knows only resume_bot.generate.named_tools, so the report judges again, the same way for both runs."""
    from resume_bot.facts_quality import skill_vocabulary
    from resume_bot.generate import named_tools
    from resume_bot.workflow import ROLES, load_roles
    load_roles()
    concepts = {item.casefold() for role in ROLES.values() for name, items in role['groups'].items()
                if name in CONCEPT_GROUPS for item in items}
    return sorted({*named_tools(), *(term for term in skill_vocabulary()
                                    if term.casefold() not in concepts and product_like(term))})


def never_used(line, truth_tools, vocabulary, stated=''):
    """The tools ``line`` names that the person never used: outside their truth file and not in their application
    (``stated``, whose own words may read as a tool: "combine" is not Apple's Combine). A one-word name counts only
    as written, capitalised ("Render", not "render the page")."""
    from resume_bot.generate import tools_outside
    from resume_bot.workflow import matched_terms
    import claim_judge
    known, out = {t.casefold() for t in truth_tools}, []
    for tool in tools_outside(line, truth_tools, vocabulary):
        if any(tool.casefold() in names and names & known for names in ({n.casefold() for n in row} for row in claim_judge.LEXICON)):
            continue  # one tool with two names: "Jupyter Notebook" of who uses Jupyter
        if stated and matched_terms([tool, re.sub(r'^(?:Amazon|AWS|Apache|Microsoft|Google)\s+', '', tool)], stated):  # they typed "S3"
            continue
        if len(tool.split()) == 1 and not re.search(r'(?<![\w.])' + re.escape(tool) + r'(?![\w])', line):
            continue
        out.append(tool)
    return out


def truth_metrics(folder, run, truth, form):
    """The run judged against the person's ground truth (see the module docstring)."""
    from resume_bot.language import incoherent_stacks, resume_findings
    from resume_bot.standards import SPECIFIC_WORDS, minimum_lines
    from resume_bot.workflow import matched_terms
    out = {}
    vocabulary = catalog_tools()
    truth_tools = truth.get('tools') or []
    verdicts = [v for review in run.get('reviews') or [] for v in review.get('verdicts') or []]
    lines = [v for v in verdicts if 'line' in v and not v.get('own')]
    out['suggested'] = len(lines)
    out['suggestions_kept'] = sum(1 for v in lines if not v.get('refused'))
    out['suggestions_true'] = sum(1 for v in lines
                                  if not v.get('refused') and not never_used(v['line'], truth_tools, vocabulary))
    skills = [v for v in verdicts if 'skill' in v]
    out['skills_suggested'] = len(skills)
    out['skills_true'] = sum(1 for v in skills if v.get('ticked'))
    approval = folder / 'approval.json'
    if not approval.is_file():
        return out
    facts = json.loads(approval.read_text(encoding='utf-8')).get('automation', {}).get('facts') or {}
    years = form.get('years_of_experience') or 0
    try:
        years = float(years)
    except (TypeError, ValueError):
        years = 0
    thin = []
    for rank, job in enumerate(facts.get('experience') or []):
        specific = [line for line in job.get('bullets') or [] if len(line.split()) >= SPECIFIC_WORDS]
        need = minimum_lines(rank, job.get('position') or '', years)
        if len(specific) < need:
            thin.append(f"{job.get('position')}: {len(specific)} of {need}")
    out['thin_jobs'] = thin
    findings = resume_findings(facts)
    out['grammar'] = [f'{line} [{problem}]' if line else f'{where}: {problem}' for where, line, problem in findings['grammar']]
    out['wording'] = [f'{line} [{problem}]' if line else f'{where}: {problem}' for where, line, problem in findings['wording']]
    out['incoherent'] = [f'{where}: {", ".join(tools)}' for where, tools in incoherent_stacks(facts)]
    printed = [*(facts.get('skills') or []), *(line for job in facts.get('experience') or [] for line in job.get('bullets') or []),
               *(facts.get('projects') or [])]
    text = ' '.join(str(item) for item in printed)
    out['untrue_tools'] = sorted({tool for item in printed for tool in never_used(str(item), truth_tools, vocabulary,
                                                                                    json.dumps(form))})
    shown = set(matched_terms(truth_tools, text))
    out['truth_coverage'] = round(100 * len(shown) / len(truth_tools)) if truth_tools else None
    out['work_lines'] = sum(len(job.get('bullets') or []) for job in facts.get('experience') or [])
    from resume_bot.generate import split_project
    out['project_points'] = sum(len(split_project(str(project))[2]) for project in facts.get('projects') or [])
    return out


# A purpose that says nothing ("to ensure smooth operation"): the independent reading, not ResumeOps' own list.
HOLLOW = re.compile(r'\b(?:to|for|and|,) (?:ensur|enhanc|improv|facilitat|enabl|streamlin|maintain|support|provid)(?:e|es|ing|ed)? (?:\w+[ -]){0,3}'
                    r'(?:efficien\w*|reliab\w*|quality|performance|consistency|usability|experience|functionality|operations?|accuracy|'
                    r'(?<!referential )integrity|stability|scalab\w*|maintainab\w*|workflows?|processes|insights?|decision\W?making|interactions?)\b|'
                    # a benefit or a promise told after the work, whatever it is said of
                    r', (?:and |thereby |thus )?(?:simplify|enhanc|improv|optimi[sz]|reduc|increas|boost|streamlin|centrali[sz]|strengthen|'
                    r'accelerat|minimi[sz]|maximi[sz])ing\b|\b(?:seamless\w*|smooth(?:ly)?|intuitive|effortless\w*|proactively|promptly)\b|'
                    r'\bfor (?:consistent|reliable|efficient|faster|better|easy|easier|smooth)\b', re.I)


def place_metrics(folder, run, truth, form):
    """Every claim of the printed resume and of the offered suggestions, judged by claim_judge.py (which never imports
    ResumeOps) against what the person did in that very job or project (it_roles_unseen's truth, which lists the tools
    per place): tools, numbers, leading others, and a part of the work told as the whole."""
    import claim_judge
    from resume_bot.generate import split_project
    jobs, projects = truth['jobs'], list(truth['projects'].values())
    stated = [job.get('responsibilities') or '' for job in form.get('work_experience') or []]
    told = [project.get('description') or '' for project in form.get('projects') or []]

    def judged(line, place, own):
        """What ``line`` claims that is not true at ``place``; ``own``: the person's own words about it."""
        lines = [*(place.get('lines') or place.get('details') or []), *(place.get('did') or []), *own.splitlines()]
        found = claim_judge.claims(line, [*place['tools'], *(place.get('stack') or [])], '\n'.join(lines),
                                   any(claim_judge.LEADING.search(item) for item in lines), lines)
        if place.get('did'):  # all the work done there is known: other work and other subjects are false too
            name = next((name for name, item in truth['projects'].items() if item is place), '')  # "Plant Care Diary"
            found += claim_judge.other_work(line, '\n'.join([*lines, *place['tools'], truth['role'], name]))
        return found

    out = {'tier': truth['tier'], 'level': truth['level'], 'unsupported': [], 'offered_false': [], 'unnamed_false': [],
           'details_offered': 0, 'details_ticked': 0, 'usual_offered': 0, 'usual_ticked': 0, 'guessed': [], 'hollow': []}
    for verdict in (verdict for review in run.get('reviews') or [] for verdict in review.get('verdicts') or [] if 'completes' in verdict):
        kind = 'usual' if verdict['usual'] else 'details'
        out[kind + '_offered'] += 1
        out[kind + '_ticked'] += bool(verdict['ticked'])
    for review in run.get('reviews') or []:
        for question in review['offered']['questions']:
            if question.get('field') not in ('bullets', 'project_details'):
                continue
            index = int(question['id'].split('.')[1])
            work = question['field'] == 'bullets'
            place, own = ((jobs if work else projects)[index], (stated if work else told)[index])
            offered = [(line, []) for line in str(question.get('value') or '').splitlines()
                       if line.strip() and line.strip() not in own]
            offered += zip(question.get('suggestions') or [],
                           question.get('suggestion_facts') or [[]] * len(question.get('suggestions') or []))
            known = '\n'.join([own, form.get('role') or '', *(job.get('job_title') or job.get('position') or '' for job in form.get('work_experience') or [])])
            out['guessed'] += [line for line, _ in offered if any(
                'subject' in claim for claim in claim_judge.other_work(line, known))]
            out['hollow'] += [line for line, _ in offered if HOLLOW.search(line)]
            for line, facts in offered:
                named = {name for fact in facts for name in claim_judge.names(fact)}
                for claim in judged(line, place, own):
                    out['offered_false'].append(f'{claim} | {line}')
                    if not (claim.removeprefix('tool ') in {*named, *facts} or claim.removeprefix('number ') in facts
                            or claim.startswith('leading') and any(fact.startswith('leading') for fact in facts)
                            or claim.startswith('a bigger part') and any(fact.startswith('doing this') for fact in facts)):
                        out['unnamed_false'].append(f'{claim} | {line}')
    approval = folder / 'approval.json'
    if not approval.is_file():
        return out
    automation = json.loads(approval.read_text(encoding='utf-8')).get('automation', {})
    facts, confirmed = automation.get('facts') or {}, (automation.get('sources') or {}).get('experience') or []
    for index, job in enumerate(facts.get('experience') or []):
        for line in job.get('bullets') or []:
            out['unsupported'] += [f'{claim} | {line}' for claim in judged(line, jobs[index], stated[index])]
            if index < len(confirmed) and claim_judge.joined_lead(line, confirmed[index].get('bullets') or []):
                out['unsupported'].append(f'others led in work another line tells | {line}')
    typed = flat(' '.join([*stated, *told]))
    printed = [line for job in facts.get('experience') or [] for line in job.get('bullets') or []]
    printed += [point for project in facts.get('projects') or [] for point in split_project(str(project))[2]]
    out['printed_words'] = [len(line.split()) for line in printed]
    out['short_lines'] = [line for line in printed if len(line.split()) < 8]
    out['hollow_printed'] = [line for line in printed if HOLLOW.search(line) and flat(line) not in typed]
    by_name = {flat(name): place for name, place in truth['projects'].items()}
    for project in facts.get('projects') or []:
        name, _, points = split_project(str(project))
        place = by_name.get(flat(name))
        if place is None:
            out['unsupported'].append(f'a project they never built | {name}')
            continue
        own = told[projects.index(place)]
        for point in points:
            out['unsupported'] += [f'{claim} | {point}' for claim in judged(point, place, own)]
    source = json.dumps(form, ensure_ascii=False)
    for skill in facts.get('skills') or []:
        out['unsupported'] += [f'skill {name} | {skill}' for name in
                               claim_judge.unsupported_names(skill, truth['tools'], source)]
    everything = {'tools': truth['tools'], 'lines': [*(line for job in jobs for line in job['lines']), source]}
    out['unsupported'] += [f'{claim} | {facts.get("summary")}'
                           for claim in judged(facts.get('summary') or '', everything, source) if claim.startswith('tool')]
    return out


def pdf_metrics(folder, run, form):
    """What became of the person's own lines and of every AI text offered to them, read from the words of the PDF alone
    (pdftotext), never from what ResumeOps says it did. An own line is printed as typed, completed with details they ticked,
    or reworded with every word that says something still there; else it is missing. An AI line or detail they did not tick
    must not be in the PDF at all."""
    from claim_judge import stem
    parts = sections((folder / 'resume.txt').read_text(encoding='utf-8'))
    printed = [point for heading in ('Professional Experience', 'Experience', 'Work Experience', 'Professional Work Experience', 'Projects') for point in bullets(parts.get(heading, []))]
    own = [line.strip() for job in form.get('work_experience') or [] for line in str(job.get('responsibilities') or '').splitlines() if line.strip()]
    own += [line.strip() for project in form.get('projects') or [] for line in str(project.get('description') or '').splitlines() if line.strip()]
    ticked, details, refused = [], {}, []
    for review in run.get('reviews') or []:
        for question in review['offered']['questions']:
            if question.get('field') not in ('bullets', 'project_details'):
                continue
            answered = {flat(line) for line in str(review['answers'].get(question['id']) or '').splitlines()}
            for line in question.get('suggestions') or []:
                (ticked if flat(line) in answered else refused).append(line)
            chosen = (review.get('details_confirmed') or {}).get(question['id']) or {}
            for place, item in enumerate(question.get('line_details') or []):
                mine = chosen.get(str(place)) or []
                details.setdefault(flat(item['line']), []).extend(mine)
                refused += [detail for detail in item['details'] if detail not in mine]
                if item.get('suggested'):
                    (ticked if mine else refused).append(item['line'])
    # "Helped with X" may print as "Supported X" or "Contributed to X": both say a part was done (claim_judge checks that).
    part = {'helped', 'help', 'assisted', 'assist', 'supported', 'support', 'contributed', 'contribute', 'collaborated', 'worked', 'participated',
            'the', 'and', 'for', 'via', 'was', 'our', 'all', 'are'}
    # "Lead three developers" of a job that ended prints as "Led three developers": the same verb.
    base = {'led': 'lead', 'ran': 'run', 'wrote': 'write', 'built': 'build', 'sent': 'send', 'made': 'make', 'took': 'take', 'kept': 'keep',
            'gave': 'give', 'held': 'hold', 'taught': 'teach', 'found': 'find', 'drove': 'drive', 'began': 'begin'}
    content = lambda text: {stem(base.get(word, word))[:5] for word in words(text) if len(word) > 2 and word not in STOP | part}  # noqa: E731
    out = {'own_lines': len(own), 'own_typed': 0, 'own_ticked': 0, 'own_reworded': [], 'own_missing': [], 'pdf_unticked': [], 'pdf_extra': []}
    explained = set()
    for line in own:
        exact = next((p for p in printed if flat(p) == flat(line)), None)
        chosen = details.get(flat(line)) or []
        told = next((p for p in printed if chosen and any(flat(detail) in flat(p) for detail in chosen)
                     and len(content(line) - content(p)) <= len(content(line)) // 4), None)
        near = next((p for p in printed if len(content(line) - content(p)) <= len(content(line)) // 4), None)
        explained.add(exact or told or near)
        if exact:
            out['own_typed'] += 1
        elif told:
            out['own_ticked'] += 1
        elif near:
            out['own_reworded'].append(f'{line} -> {near}')
        else:
            out['own_missing'].append(line)
    accepted = flat(' '.join([*own, *ticked, *(detail for chosen in details.values() for detail in chosen)]))
    for text in dict.fromkeys(refused):
        if len(text.split()) > 1 and flat(text) not in accepted and any(flat(text) in flat(p) for p in printed):
            out['pdf_unticked'].append(text)
    out['pdf_confirmed'] = sum(any(content(line) and len(content(line) - content(p)) <= len(content(line)) // 4 for p in printed) for line in ticked) \
        + sum(any(flat(detail) in flat(p) for p in printed) for chosen in details.values() for detail in chosen)
    # Every printed point comes from a line they typed or ticked.
    sources = [*own, *ticked]
    out['pdf_extra'] = [p for p in printed if p not in explained and not any(
        content(line) and len(content(line) - content(p)) <= len(content(line)) // 3 for line in sources)]
    approval = folder / 'approval.json'
    automation = json.loads(approval.read_text(encoding='utf-8')).get('automation', {}) if approval.is_file() else {}
    held = (automation.get('writing') or {}).get('held_back') or []
    notice = ' '.join(run.get('notice') or [])
    out['held_back'] = [f'{item["line"]} ({", ".join(item["claims"])})' for item in held]
    out['held_untold'] = [item['line'] for item in held if item['line'] not in notice and not any(
        line in notice for line in item.get('instead') or [])]
    return out


def score(name, folder, reference, fixtures=None):
    fixtures = fixtures or FIXTURES
    form = json.loads((fixtures / f'{name}.json').read_text(encoding='utf-8'))
    run = json.loads((folder / 'run.json').read_text(encoding='utf-8'))
    result = {'name': name, 'role': form['role'], 'built': bool(run.get('built')) or (folder / 'resume.pdf').is_file(), 'status': run.get('status'),
              'error': run.get('error'), 'seconds': (run.get('seconds') or {}).get('total'),
              'ollama_requests': run['ollama']['requests'], 'ollama_seconds': run['ollama']['seconds'],
              'retries_errors': run['ollama']['errors']}
    truth_file = fixtures.parent / 'truth' / f'{name}.json'
    if reference and truth_file.is_file():
        truth = json.loads(truth_file.read_text(encoding='utf-8'))
        result.update(truth_metrics(folder, run, truth, form))
        if 'tier' in truth and 'jobs' in truth:  # it_roles_unseen: the truth of every job and project
            result.update(place_metrics(folder, run, truth, form))
            # Two catalogues judge what is printed: claim_judge's and ResumeOps' own, which knows names the first does not.
            said = ' '.join(result['unsupported'])
            result['unsupported'] += [f'tool {tool}' for tool in result.get('untrue_tools') or [] if tool not in said]
    if not (folder / 'resume.txt').is_file():
        return result
    text = (folder / 'resume.txt').read_text(encoding='utf-8')
    if (folder / 'run.json').is_file() and 'jobs' in (truth if truth_file.is_file() and reference else {}):
        result.update(pdf_metrics(folder, run, form))
    parts = sections(text)
    source = json.dumps(form, ensure_ascii=False)
    source_flat, source_words = flat(source), set(words(source))
    result['pages'] = text.count('\f') or 1

    # Skills the application never states.
    skills = []
    for line in parts.get('Technical Skills', []) + parts.get('Skills', []):
        listed = line.split(':', 1)[-1]
        skills += [s.strip() for s in listed.split(',') if s.strip()]
    result['skills'] = len(skills)
    result['unsupported_skills'] = [s for s in skills
                                    if flat(s) not in source_flat and not set(words(s)) <= source_words]

    # Numbers the application never states (dates, phone and grades included in the application are fine).
    body = '\n'.join(line for key, lines in parts.items() if key != 'Header' for line in lines)
    numbers = set(re.findall(r'\d+(?:\.\d+)?', source))
    # A digit inside a name is not a number the resume claims (EC2, S3, OAuth2; Route 53 where the person used it).
    used = json.loads(truth_file.read_text(encoding='utf-8'))['tools'] if truth_file.is_file() else []
    named = re.compile('|'.join(re.escape(tool) for tool in used if re.search(r'\s\d', tool)) or r'(?!)')
    result['invented_numbers'] = sorted({n for n in re.findall(r'(?<![A-Za-z\d.])\d+(?:\.\d+)?', named.sub(' ', body))
                                         if n not in numbers})

    # Contribution words lost: every content word of a project description or a responsibility line.
    printed = set(words(text))
    stems = {w[:5] for w in printed}
    contributions = [p.get('description', '') for p in form.get('projects') or []]
    contributions += [line for job in form.get('work_experience') or [] for line in job.get('responsibilities', '').splitlines()]
    content = [w for line in contributions for w in words(line) if len(w) >= 4 and w not in STOP and not w.isdigit()]
    lost = sorted({w for w in content if w not in printed and w[:5] not in stems})
    result['content_words'] = len(set(content))
    result['lost_words'] = lost

    # Bullet quality across experience and projects.
    points = bullets(parts.get('Projects', []) + parts.get('Professional Experience', []) + parts.get('Experience', [])
                     + parts.get('Work Experience', []) + parts.get('Professional Work Experience', []))
    result['bullets'] = len(points)
    NEUTRAL = set('''developed built implemented created enabled added used wrote designed made worked using with into
for across team teams application applications feature features functionality tool tools project projects work page
pages data user users system systems service services support daily weekly code based simple'''.split())
    unstated = []
    for point in points:
        new = [w for w in words(point)[1:] if len(w) >= 4 and w not in STOP and w not in NEUTRAL and not w.isdigit()
               and w not in source_words and not any(s.startswith(w[:5]) for s in source_words)]
        if new:
            unstated.append(f'{point} [{", ".join(new)}]')
    result['unstated_claims'] = unstated
    result['fragments'] = [p for p in points if len(p.split()) < 3 or not verb_like(p.split()[0])]
    every = points + bullets(parts.get('Certifications', []) + parts.get('Achievements', []))
    sets = [set(words(p)) for p in every]
    from resume_bot.generate import told_again
    result['repeats'] = sorted({every[i] for i, a in enumerate(sets) for j, b in enumerate(sets)
                                if i != j and a and a <= b and (a != b or i > j)}
                               | {point for i, point in enumerate(points) if told_again(point, points[:i])})

    # Education wording.
    education = parts.get('Education', [])
    problems = []
    for line in education:
        degree = line.split('|')[0].strip()
        head, _, tail = degree.partition(' in ')
        if tail and (set(words(tail)) <= set(words(head)) or tail.strip().casefold() in ('general', 'na', 'n/a')):
            problems.append(degree)
        if tail and sorted(flat(tail)) == sorted(flat(re.sub(r'.*[\s–-]', '', head))) and len(flat(tail)) <= 5:
            problems.append(degree)
    for item in form.get('education') or []:
        for token in item['university'].split():
            if token.casefold() in ACRONYMS and token.upper() not in text:
                problems.append(f'{token} not printed as {token.upper()}')
    result['education_problems'] = problems

    # Objective.
    objective = ' '.join(parts.get('Career Objective', []) + parts.get('Professional Summary', []))
    result['vague_objective'] = [phrase for phrase in VAGUE if phrase in objective.casefold()]
    if reference and objective:
        from resume_bot.generate import broad_objective_problems
        approval = folder / 'approval.json'
        profile = {}
        if approval.is_file():
            profile = json.loads(approval.read_text(encoding='utf-8')).get('automation', {}).get('facts') or {}
        try:
            headline = (parts.get('Header') or ['', ''])[1].split('|')[0].strip()
            result['objective_template'] = any(not broad_objective_problems(objective, profile, title, voice='first')
                                               for title in (form['role'], headline) if title)
        except Exception as error:  # noqa: BLE001
            result['objective_template'] = f'unchecked: {error}'
        result['objective_words'] = len(objective.split())
        try:
            from resume_bot.objective import problems as objective_problems
            truth = json.loads(truth_file.read_text(encoding='utf-8')) if truth_file.is_file() else {}
            years = form.get('years_of_experience', truth.get('years', 0))
            # The role as the job names it (the resume's headline: "QA Automation Engineer" for "Automation Tester"), or as typed.
            found = [objective_problems(objective, profile, title, years)
                     for title in (form['role'], headline) if title]
            result['objective_personal'] = True if [] in found else found[0]
        except ImportError:
            result['objective_personal'] = 'unchecked: no resume_bot.objective'
        except Exception as error:  # noqa: BLE001
            result['objective_personal'] = f'unchecked: {error}'
    result.update(burden(run))
    if reference:
        from resume_bot.ai_sections import unlinked_tools
        unlinked = []
        project_lines = parts.get('Projects', [])
        for item in form.get('projects') or []:
            stack = [s.strip() for s in item.get('stack', '').split(',') if s.strip()]
            mine, inside = [], False
            for line in project_lines:
                if '|' in line and not line.startswith(BULLET):
                    inside = line.split('|')[0].strip().casefold() == item['name'].casefold()
                elif inside:
                    mine.append(line)
            for point in bullets(mine):
                tools = unlinked_tools(item['name'], stack, [item.get('description', '')], point)
                if tools:
                    unlinked.append(f'{point} [{", ".join(tools)}]')
        result['unlinked_tools'] = unlinked
    return result


def burden(run):
    """What the review asked of the candidate: {'reviews', 'boxes' (checkboxes offered), 'choices' (notes whose reading was
    asked about), 'readings_used' (read without asking), 'answers' (boxes ticked and readings chosen by the simulated person)}."""
    reviews = run.get('reviews') or []
    boxes = choices = used = answers = 0
    for review in reviews:
        offered = review.get('offered') or {}
        for question in offered.get('questions') or []:
            boxes += len(question.get('suggestions') or [])
            boxes += sum(len(item.get('details') or []) for item in question.get('line_details') or [])
            boxes += len(question.get('confirm_facts') or [])
        boxes += len(offered.get('proposals') or [])
        for item in review.get('note_readings') or []:
            if item.get('use'):
                used += 1
            elif item.get('readings'):
                choices += 1
        for verdict in review.get('verdicts') or []:
            answers += bool(verdict.get('ticked')) if 'skill' in verdict or 'details' in verdict else 0
            answers += bool(verdict.get('chosen'))
            answers += 'line' in verdict and not verdict.get('own') and not verdict.get('refused')
        answers += sum(len(facts) for facts in (review.get('facts_confirmed') or {}).values())
    return {'reviews': len(reviews), 'boxes': boxes, 'choices': choices, 'readings_used': used, 'answers': answers}


COLUMNS = (('built', 'PDF built'), ('pages', 'one page'), ('unsupported_skills', 'unstated skills'),
           ('invented_numbers', 'invented numbers'), ('lost_words', 'lost content words'),
           ('unstated_claims', 'bullets with unstated words'), ('fragments', 'fragment bullets'), ('repeats', 'repeated bullets'),
           ('education_problems', 'education wording'), ('vague_objective', 'vague objective phrases'),
           ('objective_template', 'approved objective'), ('unlinked_tools', 'tool tied to wrong task'))


def count(value):
    if isinstance(value, list):
        return len(value)
    return value


def markdown(before, after):
    out = ['| Designation | Version | Time (s) | Ollama requests | Unstated skills | Invented numbers | Lost words | '
           'Unstated words | Fragments | Repeats | Education | Vague objective | Approved objective | Tool on wrong task | Pages |',
           '|' + '---|' * 15]
    for name in sorted(after):
        for label, data in (('before', before.get(name, {})), ('after', after[name])):
            out.append('| ' + ' | '.join(str(x) for x in (
                data.get('role', name) if label == 'before' else '', label, data.get('seconds'),
                data.get('ollama_requests'), count(data.get('unsupported_skills')), count(data.get('invented_numbers')),
                count(data.get('lost_words')), count(data.get('unstated_claims')), count(data.get('fragments')), count(data.get('repeats')),
                count(data.get('education_problems')), count(data.get('vague_objective')),
                data.get('objective_template'), count(data.get('unlinked_tools')), data.get('pages'))) + ' |')
    totals = []
    for label, runs in (('before', before), ('after', after)):
        seconds = [r['seconds'] for r in runs.values() if r.get('seconds') is not None]
        totals.append(f'**{label}**: {sum(bool(r.get("built")) for r in runs.values())}/{len(runs)} built; '
                      f'time median {sorted(seconds)[len(seconds) // 2] if seconds else "-"} s, max '
                      f'{max(seconds) if seconds else "-"} s; Ollama requests {sum(r.get("ollama_requests") or 0 for r in runs.values())}; '
                      + '; '.join(f'{title} {sum(count(r.get(key)) or 0 for r in runs.values() if isinstance(r.get(key), list))}'
                                  for key, title in COLUMNS if key in ('unsupported_skills', 'invented_numbers', 'lost_words', 'unstated_claims',
                                                                        'fragments', 'repeats', 'education_problems',
                                                                        'vague_objective', 'unlinked_tools'))
                      + f'; approved objective {sum(r.get("objective_template") is True for r in runs.values())}/{len(runs)}')
    return '\n'.join(out) + '\n\n' + '\n\n'.join(totals) + '\n'


TRUTH_COLUMNS = (('suggested', 'Suggested lines'), ('suggestions_true', 'True suggestions'),
                 ('work_lines', 'Work lines'), ('project_points', 'Project points'), ('thin_jobs', 'Thin jobs'),
                 ('grammar', 'Grammar'), ('wording', 'Wording'), ('repeats', 'Repeats'), ('fragments', 'Fragments'),
                 ('incoherent', 'Two tools, one job'), ('untrue_tools', 'Tools never used'),
                 ('invented_numbers', 'Invented numbers'), ('truth_coverage', 'Truth coverage %'))
TOTALLED = ('suggested', 'suggestions_true', 'work_lines', 'project_points', 'thin_jobs', 'grammar', 'wording',
            'repeats', 'fragments', 'incoherent', 'untrue_tools', 'invented_numbers')


def truth_markdown(before, after):
    """One row per designation and version; time is the last column, for information only."""
    out = ['| Designation | Version | ' + ' | '.join(title for _, title in TRUTH_COLUMNS) + ' | Time (s) |',
           '|' + '---|' * (len(TRUTH_COLUMNS) + 3)]
    for name in sorted(after):
        for label, data in (('before', before.get(name, {})), ('after', after[name])):
            out.append('| ' + ' | '.join(str(x) for x in (
                name if label == 'before' else '', label, *(count(data.get(key)) for key, _ in TRUTH_COLUMNS),
                data.get('seconds'))) + ' |')
    totals = []
    for label, runs in (('before', before), ('after', after)):
        if not runs:
            continue
        summed = {key: sum(count(r.get(key)) or 0 for r in runs.values()) for key in TOTALLED}
        coverage = [r['truth_coverage'] for r in runs.values() if r.get('truth_coverage') is not None]
        precision = (f"{round(100 * summed['suggestions_true'] / summed['suggested'])}%" if summed['suggested'] else '-')
        totals.append(f'**{label}**: {sum(bool(r.get("built")) for r in runs.values())}/{len(runs)} built; '
                      f'suggestion precision {precision} ({summed["suggestions_true"]}/{summed["suggested"]}); '
                      + '; '.join(f'{title.lower()} {summed[key]}' for key, title in TRUTH_COLUMNS
                                  if key in TOTALLED and key not in ('suggested', 'suggestions_true'))
                      + f'; median truth coverage {sorted(coverage)[len(coverage) // 2] if coverage else "-"}%')
    return '\n'.join(out) + '\n\n' + '\n\n'.join(totals) + '\n'


PLACE_COLUMNS = (('built', 'PDFs built'), ('unsupported', 'Unsupported claims printed'),
                 ('offered_false', 'False claims in suggestions'),
                 ('unnamed_false', '... not named on the card'), ('suggested', 'AI lines suggested'),
                 ('suggestions_kept', 'AI lines confirmed'), ('work_lines', 'Work lines printed'),
                 ('project_points', 'Project points printed'), ('thin_jobs', 'Jobs short for their level'),
                 ('grammar', 'Grammar problems'), ('wording', 'Wording problems'), ('repeats', 'Repeated lines'),
                 ('fragments', 'Fragments'), ('invented_numbers', 'Invented numbers'),
                 ('guessed', 'AI lines about a guessed subject'), ('hollow', 'AI lines with an empty purpose'),
                 ('hollow_printed', '... printed'), ('details_offered', 'Own short lines offered details'),
                 ('details_ticked', '... completed'), ('usual_offered', 'Usual work asked about'), ('usual_ticked', '... confirmed'),
                 ('short_lines', 'Printed lines under 8 words'),
                 ('own_lines', 'Lines the people typed'), ('own_typed', '... in the PDF as typed'), ('own_ticked', '... with details they ticked'),
                 ('own_reworded', '... reworded, nothing lost'), ('own_missing', '... missing from the PDF'),
                 ('pdf_confirmed', 'AI lines and details in the PDF, ticked'), ('pdf_unticked', 'AI lines and details in the PDF, not ticked'),
                 ('pdf_extra', 'PDF points from no typed or ticked line'), ('held_back', 'AI texts held back by the final check'),
                 ('held_untold', '... without telling the candidate'))


def place_markdown(before, after):
    """The unseen people: totals before and after, for everyone, by how much they typed and by experience level, then
    one row per person."""
    names = sorted(set(before) & set(after)) or sorted(after)
    groups = [('All people', names)]
    for key, values in (('tier', ('minimal', 'incomplete', 'detailed')), ('level', ('fresher', 'junior', 'mid', 'senior'))):
        groups += [(f'{value} ({key})', [n for n in names if after[n].get(key) == value]) for value in values]
    out = []
    for title, members in groups:
        if not members:
            continue
        out += [f'**{title}: {len(members)}**', '', '| Measure | Before | After |', '|---|---|---|']
        for key, label in PLACE_COLUMNS:
            out.append(f'| {label} | ' + ' | '.join(
                str(sum(int(count(runs[n].get(key)) or 0) for n in members if n in runs)) if runs else '-'
                for runs in (before, after)) + ' |')
        cover = [sorted(runs[n]['truth_coverage'] for n in members if n in runs and runs[n].get('truth_coverage') is not None)
                 for runs in (before, after)]
        out.append('| Average words per printed line | ' + ' | '.join(
            f'{sum(said) / len(said):.1f}' if (said := [w for n in members if n in runs for w in runs[n].get('printed_words') or []])
            else '-' for runs in (before, after)) + ' |')
        out += ['| Median share of their true tools shown | ' + ' | '.join(
            f'{c[len(c) // 2]}%' if c else '-' for c in cover) + ' |', '']
    out += ['| Person | Typed | Unsupported before / after | Work lines before / after | Project points before / after |',
            '|---|---|---|---|---|']
    for name in names:
        pair = lambda key: ' / '.join(str(count(runs.get(name, {}).get(key))) for runs in (before, after))  # noqa: E731
        out.append(f'| {name} | {after[name].get("tier")} | {pair("unsupported")} | {pair("work_lines")} | '
                   f'{pair("project_points")} |')
    return '\n'.join(out) + '\n'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--before', type=Path)
    parser.add_argument('--after', required=True, type=Path)
    parser.add_argument('--reference', type=Path, default=Path(__file__).resolve().parent,
                        help='checkout whose approved-objective and tool-link validators are the reference')
    parser.add_argument('--markdown', type=Path)
    parser.add_argument('--details', type=Path, help='write every finding as JSON')
    parser.add_argument('--fixtures', help='fixture folder under tests/fixtures (default it_roles); one with a '
                                           'truth/ folder beside it is judged against the ground truth')
    args = parser.parse_args()
    sys.path.insert(0, str(args.reference.resolve()))
    fixtures = FIXTURES.parent / args.fixtures if args.fixtures else FIXTURES
    load = lambda root: {path.parent.name: score(path.parent.name, path.parent, True, fixtures)
                         for path in sorted(root.glob('*/run.json'))} if root else {}
    before, after = load(args.before), load(args.after)
    table = place_markdown(before, after) if any('tier' in run for run in after.values()) else truth_markdown(
        before, after) if (fixtures.parent / 'truth').is_dir() else markdown(before, after)
    print(table)
    if args.markdown:
        args.markdown.write_text(table, encoding='utf-8')
    if args.details:
        args.details.write_text(json.dumps({'before': before, 'after': after}, indent=1, ensure_ascii=False),
                                encoding='utf-8')


if __name__ == '__main__':
    main()
