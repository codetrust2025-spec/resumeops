"""Resume generation standards, checked on every built resume for its selected role.

The report lists each standard with whether this resume meets it and why. A resume is "verified to the standards"
only when every applicable check passes; otherwise the report names exactly what needs the candidate's attention
(for example a certification to confirm, or more skills to tick). Nothing here changes the resume or adds content:
facts the candidate has not confirmed are never added to make a check pass."""
from .facts_quality import weak_lines
from .generate import (SKILL_BREADTH, TITLE_SKILLS, _near_duplicate, _same_task, minimum_lines, role_entry, skill_groups,
                       split_project, technical_job, title_problems, work_skills)
from .language import incoherent_stacks, resume_findings
from .workflow import role_name

SECTIONS = ('Career Objective', 'Technical Skills', 'Professional Work Experience', 'Projects', 'Certifications',
            'Education')
KEYWORD_COVERAGE = 50      # % of the role's search keywords the resume shows
ATS_READY = 70             # ATS readiness out of 100
SPECIFIC_WORDS = 8         # a line shorter than this says too little about the work to count towards the depth


def _examples(items, limit=2):
    return '; '.join(f'"{line[:60]}" ({problem})' if line else f'{where}: {problem}'
                     for where, line, problem in items[:limit])


def _check(checks, key, label, ok, detail, applies=True):
    checks.append({'id': key, 'label': label, 'ok': bool(ok) if applies else None, 'detail': detail})


def standards_report(profile, target, years=None, ats=None, pdf_checks=None):
    """{'met', 'applicable', 'verified', 'checks': [{id, label, ok (None: not applicable), detail}]}."""
    title = role_name(target)
    role = role_entry(target)
    skills = profile.get('skills') or []
    experience = profile.get('experience') or []
    projects = [split_project(p) for p in profile.get('projects') or []]
    fresher = years is not None and years < 1
    checks = []

    present = {'Career Objective': bool(profile.get('summary')), 'Technical Skills': bool(skills),
               'Professional Work Experience': bool(experience), 'Projects': bool(projects),
               'Certifications': bool(profile.get('certifications')), 'Education': bool(profile.get('education'))}
    needed = [s for s in SECTIONS if s != 'Projects'
              and not (s == 'Professional Work Experience' and fresher and not experience)]
    absent = [s for s in needed if not present[s]]
    _check(checks, 'sections', 'Applicable sections in order', not absent,
           'Projects are included when the candidate provides or confirms them.'
           if not absent else 'Missing: ' + ', '.join(absent) + '.')

    problems = title_problems(profile.get('headline'), title, skills)
    _check(checks, 'title', 'Resume title for the selected role', not problems,
           f'"{profile.get("headline", "")}" names {title} first, then up to {TITLE_SKILLS} listed skills.'
           if not problems else problems[0].capitalize() + '.')

    coverage = (ats or {}).get('score')
    _check(checks, 'keywords', 'Job description keyword coverage',
           coverage is not None and coverage >= KEYWORD_COVERAGE,
           f'{coverage}% of the role\'s recruiter search keywords appear in the resume.' if coverage is not None
           else 'No keyword report.', applies=coverage is not None)

    groups = profile.get('skill_groups') or (skill_groups(skills, role) if skills else [])
    other = sum(len(g['items']) for g in groups if g['name'] in ('Other skills', 'Skills'))
    _check(checks, 'skills', 'Technical skills categorized and comprehensive',
           len(groups) >= 3 and other <= len(skills) // 3 and len(skills) >= SKILL_BREADTH,
           f'{len(skills)} skills in {len(groups)} categories.' + (
               f' Tick more of the role\'s skills you have used (at least {SKILL_BREADTH}).'
               if len(skills) < SKILL_BREADTH else ''))

    short, repeated = [], []
    for rank, job in enumerate(experience):
        specific = [line for line in job['bullets'] if len(line.split()) >= SPECIFIC_WORDS]
        if technical_job(job['position']) and len(specific) < minimum_lines(rank, job['position'], years or 0):
            short.append(f"{job['company']} ({len(specific)} of {minimum_lines(rank, job['position'], years or 0)})")
        others = [line for other in experience if other is not job for line in other['bullets']]
        repeated += [line for line in job['bullets'] if _near_duplicate(line, others) or _same_task(line, others)]
        # The same work said twice within one job ("Configured ADF pipelines to automate ingestion ..." and "Built
        # automated ingestion pipelines using ADF ...").
        repeated += [line for index, line in enumerate(job['bullets'])
                     if _near_duplicate(line, job['bullets'][:index]) or _same_task(line, job['bullets'][:index])]
    weak = weak_lines([line for job in experience for line in job['bullets']])
    _check(checks, 'experience', 'Professional experience depth and variety', not short and not repeated and not weak,
           'Every technical job shows enough distinct, specific lines for its level.'
           if not short and not repeated and not weak else
           ' '.join(filter(None, ['Too few specific lines for the level: ' + ', '.join(short) + '.' if short else '',
                                  f'{len(repeated)} line(s) repeat other work.' if repeated else '',
                                  f'{len(weak)} line(s) open weakly or name another job title ("Worked on", '
                                  '"as an ... Engineer").' if weak else ''])),
           applies=bool(experience))

    # Every line read as a recruiter reads it: a complete sentence (never "Developed a reusable." or "Implemented
    # including record counts."), the right verb forms and one tense per job; then wording that says something
    # (no padding, filler, generic endings, the same fact twice). Seen in the V1-V10 resumes (Dec 2026): ten resumes
    # with fragments and repeated facts were all reported as meeting every standard.
    findings = resume_findings(profile)
    _check(checks, 'language', 'Complete, grammatical sentences', not findings['grammar'],
           'Every work line and project point is a complete sentence with correct verb forms and one tense per job.'
           if not findings['grammar'] else
           f"{len(findings['grammar'])} problem(s): " + _examples(findings['grammar']) + '.',
           applies=bool(experience or projects))
    _check(checks, 'wording', 'Specific wording without repetition or filler', not findings['wording'],
           'No weak openings, padding, filler, generic endings or facts stated twice.' if not findings['wording'] else
           f"{len(findings['wording'])} problem(s): " + _examples(findings['wording']) + '.',
           applies=bool(experience or projects))
    clashes = incoherent_stacks(profile)
    _check(checks, 'coherence', 'Technically coherent work and projects', not clashes,
           'No work line or project uses two tools for one purpose.' if not clashes else
           'Two tools for the same purpose: ' + '; '.join(f'{where} ({", ".join(tools)})' for where, tools in clashes[:3])
           + '.', applies=bool(experience or projects))

    work = [line for job in experience for line in job['bullets']]
    thin = [name for name, _, bullets in projects if not bullets]
    echoed = [name for name, _, bullets in projects if any(_near_duplicate(b, work) for b in bullets)]
    _check(checks, 'projects', 'Projects describe verified contributions',
           not thin and not echoed,
           f'{len(projects)} project(s).' + (' Add known details for: ' + ', '.join(thin) + '.' if thin else '')
           + (' Repeats work lines: ' + ', '.join(echoed) + '.' if echoed else ''), applies=bool(projects))

    _check(checks, 'certifications', 'Certifications', bool(profile.get('certifications')),
           f"{len(profile.get('certifications') or [])} listed." if profile.get('certifications')
           else 'None listed. Add a certification only after completing it.')

    incomplete = [e.get('degree') or e.get('institution') or 'An entry' for e in profile.get('education') or []
                  if not (e.get('degree') and e.get('institution') and (e.get('end') or e.get('start')))]
    from .facts_quality import acronym_problems
    # "Jntu Anantapur": an institution or board acronym printed in the wrong case.
    recased = sorted({word for e in profile.get('education') or [] for key in ('institution', 'degree', 'details')
                      for word in acronym_problems(e.get(key, ''))})
    _check(checks, 'education', 'Education: college, degree and years',
           bool(profile.get('education')) and not incomplete and not recased,
           ' '.join(filter(None, [
               'College, degree and duration; CGPA shown only above 8.0.' if not incomplete else
               'Add the college, degree and years for: ' + ', '.join(incomplete) + '.',
               'Write these acronyms in capitals: ' + ', '.join(recased) + '.' if recased else ''])))

    missing = work_skills(profile, target)
    _check(checks, 'consistency', 'Skills, experience and projects consistent', not missing,
           'Every role technology used in the work and projects is listed in Technical Skills.' if not missing
           else 'Used but not listed: ' + ', '.join(missing) + '.')

    readiness = (ats or {}).get('ats_readiness')
    # Readiness alone passed a resume showing 16% of the role's keywords (seen live): both must be met.
    _check(checks, 'ats', 'ATS compatibility', readiness is not None and readiness >= ATS_READY
           and coverage is not None and coverage >= KEYWORD_COVERAGE,
           f'ATS readiness {readiness}/100, keyword coverage {coverage}%.', applies=readiness is not None)

    document = pdf_checks or {}
    _check(checks, 'document', 'PDF, LaTeX and Overleaf output',
           bool(document.get('searchable')) and bool(document.get('pages')),
           f"Searchable PDF, {document.get('pages')} page(s); LaTeX source and Overleaf project built from it.",
           applies=pdf_checks is not None)

    applicable = [c for c in checks if c['ok'] is not None]
    met = sum(1 for c in applicable if c['ok'])
    return {'met': met, 'applicable': len(applicable), 'verified': met == len(applicable), 'checks': checks}
