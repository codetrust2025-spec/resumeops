"""Score quality_benchmark.py runs against the fictional applications they came from, and compare two runs.

    python quality_report.py --before <out folder> --after <out folder> [--markdown report.md]

The checks read the printed resume (pdftotext) and the application only, so they judge the code under test from
outside: skills, numbers and tools the application never states; contribution words the resume lost; fragments and
bullets another bullet already states; an education line whose specialization restates its degree; institution
acronyms printed in lower or title case; vague objective wording. One reference check comes from the code itself: the
objective must be the approved role-wide template (AGENTS.md, ``broad_objective_problems``), and a project point must
not tie a tool to a task the text does not (``unlinked_tools``), both from the --reference checkout."""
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
taught thought chose spoke saw got cut taught sold bought rebuilt undertook oversaw'''.split())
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
        elif points and not ('|' in line):
            points[-1] += ' ' + line
    return points


def verb_like(word):
    word = word.casefold()
    return word.endswith('ed') or word in IRREGULAR


def score(name, folder, reference):
    form = json.loads((FIXTURES / f'{name}.json').read_text(encoding='utf-8'))
    run = json.loads((folder / 'run.json').read_text(encoding='utf-8'))
    result = {'name': name, 'role': form['role'], 'built': bool(run.get('built')) or (folder / 'resume.pdf').is_file(), 'status': run.get('status'),
              'error': run.get('error'), 'seconds': (run.get('seconds') or {}).get('total'),
              'ollama_requests': run['ollama']['requests'], 'ollama_seconds': run['ollama']['seconds'],
              'retries_errors': run['ollama']['errors']}
    if not (folder / 'resume.txt').is_file():
        return result
    text = (folder / 'resume.txt').read_text(encoding='utf-8')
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
    result['invented_numbers'] = sorted({n for n in re.findall(r'\d+(?:\.\d+)?', body) if n not in numbers})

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
    result['repeats'] = sorted({every[i] for i, a in enumerate(sets) for j, b in enumerate(sets)
                                if i != j and a and a <= b and (a != b or i > j)})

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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--before', type=Path)
    parser.add_argument('--after', required=True, type=Path)
    parser.add_argument('--reference', type=Path, default=Path(__file__).resolve().parent,
                        help='checkout whose approved-objective and tool-link validators are the reference')
    parser.add_argument('--markdown', type=Path)
    parser.add_argument('--details', type=Path, help='write every finding as JSON')
    args = parser.parse_args()
    sys.path.insert(0, str(args.reference.resolve()))
    load = lambda root: {path.parent.name: score(path.parent.name, path.parent, True)
                         for path in sorted(root.glob('*/run.json'))} if root else {}
    before, after = load(args.before), load(args.after)
    table = markdown(before, after)
    print(table)
    if args.markdown:
        args.markdown.write_text(table, encoding='utf-8')
    if args.details:
        args.details.write_text(json.dumps({'before': before, 'after': after}, indent=1, ensure_ascii=False),
                                encoding='utf-8')


if __name__ == '__main__':
    main()
