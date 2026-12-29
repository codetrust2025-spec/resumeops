"""What a resume line claims beyond what the candidate has stated, and what they have to confirm before it is printed.

Every claim on a resume is the candidate's own statement or one they confirmed. Two ways an unsupported one got in
(benchmarks of 25 Dec 2026): a suggested line was ticked although it named a tool the candidate never mentioned
("Developed Jenkins pipelines using Groovy"), because the review never said which part of the line was new; and a line
that only assisted with a task was rewritten as having done it. So a suggestion carries the facts it adds
(``added_facts``), which are confirmed by name, and a rewrite never turns a helping part into the whole (``overstates``).
"""
import re
from functools import lru_cache

LEADERSHIP = 'leading or mentoring others'
WHOLE = 'doing this yourself, not only helping'  # of work the candidate's own line says they helped with
# Capitalised everyday resume words: no product, so nothing to confirm.
PLAIN_NAMES = set('''api apis rest restful ui ux crud json xml http https url urls ci cd ci/cd sdk cli id ids pdf csv qa uat e2e
oop dto dtos dao daos dag dags orm ide it hr otp faq kpi kpis etl elt sla slas slo slos ssl tls erp crm os ml ai gui cpu
i a an the english hindi january february march april may june july august september october november december
monday tuesday wednesday thursday friday saturday sunday'''.split())
CONCEPTS = ('Concepts', 'Testing Practices', 'Test Design', 'Methodologies')
# Ways of working and architectures that are a claim about a job in themselves, though they name no product.
METHODS = {
    'Microservices': r'micro-?services?(?: architecture)?', 'Event-Driven Architecture': r'event[- ]driven',
    'Serverless': r'serverless', 'Domain-Driven Design': r'domain[- ]driven(?: design)?|DDD',
    'Test-Driven Development': r'test[- ]driven(?: development)?|TDD', 'BDD': r'behaviou?r[- ]driven(?: development)?|BDD',
    'MVC': r'MVC|model[- ]view[- ]controller', 'MVVM': r'MVVM|model[- ]view[- ]viewmodel', 'MVP Pattern': r'MVP pattern',
    'Agile': r'agile', 'Scrum': r'scrum', 'Kanban': r'kanban', 'GitOps': r'gitops', 'DevSecOps': r'devsecops',
    'Blue-Green Deployment': r'blue[- /]green', 'Canary Releases': r'canary', 'Machine Learning': r'machine[- ]learning',
    'Deep Learning': r'deep learning', 'Star Schema': r'star schemas?', 'Clean Architecture': r'clean architecture',
    'Load Testing': r'load[- ]test(?:s|ing|ed)?', 'Penetration Testing': r'penetration test(?:s|ing)?'}
METHOD = {name: re.compile(r'(?<![\w-])(?:' + pattern + r')(?!\w)', re.IGNORECASE) for name, pattern in METHODS.items()}
PRACTICE_ENDING = re.compile(r'(?:ing|ion|ions|ment|ments|ity|ure|ance|ence|ics|ies|ness|ism|s)$', re.IGNORECASE)


@lru_cache(maxsize=1)
def vocabulary():
    """Every technology ResumeOps knows by name: the named tools and the role catalog's products (Groovy, AWS Glue),
    without its practices written as plain words (Data Validation), longest first."""
    from .facts_quality import PRODUCTS, skill_vocabulary
    from .generate import named_tools
    from .workflow import ROLES, load_roles
    load_roles()
    concepts = {item.casefold() for role in ROLES.values() for name, items in (role.get('groups') or {}).items()
                if name in CONCEPTS for item in items}

    def product(term):
        parts = re.split(r'[\s/-]+', term)
        if any(re.search(r'[a-z][A-Z]|\d|\.', part) or (len(part) > 1 and part.isupper()) for part in parts):
            return True
        return len(parts) == 1 and not PRACTICE_ENDING.search(parts[0])

    # Related products require independent evidence even when a parent platform is stated.
    terms = {*PRODUCT_PAIRS, *PRODUCTS, *named_tools(),
             *(t for t in skill_vocabulary() if t.casefold() not in concepts and product(t))}
    return tuple(sorted((t for t in terms if t.casefold() not in PLAIN_NAMES), key=lambda t: (-len(t), t)))


# Tools whose name is also an everyday word: one of these counts only as written ("Render", not "render the page").
# Any other tool is found in any case ("groovy scripts").
EVERYDAY = set('''Access Apex Bootstrap Combine Compose Dagger Dart Detox Eclipse Excel Expo Express Fabric Flutter
Foundation Glue Go Helm Hive Lambda Oracle Parcel Poetry Prettier Provider Puppet React Render Retrofit Room Rust Snowflake
Spark Spring Storybook Stripe Swift Teams Vault Word Workbench Yarn Zephyr'''.split())
# A vendor's name before a product that is just as well known without it: "AWS CloudWatch" is stated by "CloudWatch".
VENDORS = r'(?:AWS|Amazon|Apache|HashiCorp|Microsoft|Google|GCP|Azure)\s+'
OWN_NAME = (r'(?:Athena|Airflow|Beam|BigQuery|CloudFormation|CloudFront|CloudTrail|CloudWatch|CodeBuild|CodeDeploy|CodePipeline|'
            r'Databricks|Dataflow|Dataproc|DynamoDB|EC2|ECR|ECS|EKS|EMR|Excel|Fargate|Flink|Glue|Hadoop|Hive|IAM|JMeter|Kafka|'
            r'Kinesis|Lambda|Maven|QuickSight|RDS|Redshift|S3|SageMaker|SNS|Spark|SQS|Synapse|Terraform|Tomcat|Vault)(?!\w)')
VENDOR = re.compile('^' + VENDORS + '(?=' + OWN_NAME + '$)', re.IGNORECASE)
VENDOR_PRODUCT = re.compile(r'(?<![\w.])' + VENDORS + OWN_NAME, re.IGNORECASE)
# Products of their own that are easily written like a plain noun after a tool's name ("Kafka streams").
PRODUCT_PAIRS = ('Kafka Streams', 'Kafka Connect', 'Redis Streams', 'Spark Streaming', 'Spark SQL', 'Selenium Grid',
                 'Selenium IDE', 'Docker Compose', 'Docker Swarm', 'Docker Hub', 'Spring Batch', 'Spring Cloud', 'Jupyter Notebook')
# One product written as its framework and its part, each stated on its own.
COMPOSED = {'ASP.NET Core Web API': ('ASP.NET Core', 'Web API'),
            'Hugging Face Transformers': ('Hugging Face', 'Transformers')}
# A broad keyword can match an edition for search. Confirmation must retain the exact edition.
EDITIONS = {'Entity Framework Core': ('EF Core',), '.NET Core': (),
            'Azure Data Lake Storage': ('ADLS',), 'GitLab CI/CD': ('GitLab CI',)}


def _pattern(term):
    from .workflow import ALIASES, _term_pattern
    return _term_pattern(term, EDITIONS.get(term, tuple(ALIASES.get(term, ()))))[0]


def _known(line):
    """The vocabulary's names in ``line``: [(name, the text that names it)]. The longest text is read first, so "AWS Glue"
    is AWS Glue, not also Amazon Web Services, and "GitLab CI/CD" is not also GitLab."""
    from .generate import CASED_TOOLS
    from .language import BASE_VERBS
    from .workflow import matched_terms
    found, rest = [], line
    literal = lambda term: re.compile(r'(?<![\w.])' + re.escape(term) + r'(?!\w)', re.IGNORECASE)  # noqa: E731
    present = [(term, max((m.group(0) for m in _pattern(term).finditer(line)), key=len, default=''))
               for term in matched_terms(vocabulary(), line)]
    for name in EDITIONS:
        specific = _pattern(name).search(line)
        if specific:
            present.insert(0, (name, specific.group()))
    # "AWS CloudWatch" is one name even where the catalog knows only its short form.
    present += [(name, name) for name in VENDOR_PRODUCT.findall(line) if name.casefold() not in {t.casefold() for _, t in present}]
    for term, text in sorted(present, key=lambda item: (-len(item[1]), item[0] not in EDITIONS,
                                                         not literal(item[0]).search(line), item[0])):
        if term in EVERYDAY and literal(term).search(rest) and not re.search(r'(?<![\w.])' + term + r'(?!\w)', rest):
            continue
        # A line opens with its verb: "Render booking pages" does not name Render.
        first = rest.split()[0] if rest.split() else ''
        if term == first and term.casefold() in BASE_VERBS and rest.count(term) == 1:
            continue
        if _pattern(term).search(rest):
            # The catalog's name, except where the text names a later product or a version: Entity Framework Core, .NET 8.
            more = re.sub(r'(?i)(?<!\w)' + re.escape(term) + r'(?!\w)', '', text)
            found.append((text if more != text and re.search(r'\bCore\b|\d', more) else term, text))
            rest = _pattern(term).sub(' \u00b7 ', rest)
    names = {term for term, _ in found}
    found += [(term, term) for term, pattern in CASED_TOOLS.items() if pattern.search(rest) and term not in names]
    found += [(name, METHOD[name].search(rest).group(0)) for name in METHOD if METHOD[name].search(rest) and name not in names]
    return found


def _stated(name, text):
    """Whether ``text`` (one statement per line) states ``name``. Two statements never make one product together: the
    skills GitLab and CI/CD do not state GitLab CI/CD."""
    from .workflow import matched_terms
    text = ' , '.join(' '.join(item.split()) for item in str(text).splitlines() if item.strip())
    if name in EDITIONS:
        return bool(_pattern(name).search(text))
    if name in METHOD and METHOD[name].search(text):
        return True
    spellings = {name, VENDOR.sub('', name)}
    spellings |= {re.sub(r'(?<=[a-z]{3})s$', '', item) for item in spellings}  # Jupyter Notebooks: Jupyter Notebook
    if any(matched_terms([item], text) or re.search(r'(?<!\w)' + re.escape(item) + r'(?!\w)', text, re.IGNORECASE)
           for item in spellings):
        return True
    return name in COMPOSED and all(matched_terms([part], text) for part in COMPOSED[name])


def _names(line):
    """The technology and product names in ``line``: those ResumeOps knows, then any other capitalised name."""
    from .workflow import matched_terms
    line = ' '.join(str(line).split())
    known = _known(line)
    found = [term for term, _ in known]
    known = {word for pair in known for word in re.findall(r'[a-z0-9]+', ' '.join(pair).casefold())}
    run = []
    for match in re.finditer(r"[A-Za-z0-9][A-Za-z0-9.+#/&'-]*", line):
        word = re.sub(r"'s$", '', match.group(0)).rstrip(".'/-")
        start = not line[:match.start()].strip() or line[:match.start()].rstrip()[-1] in '.:!?'
        named = re.search(r'[A-Z]', word) and (not start or re.search(r'[A-Z]', word[1:]))
        if named and run and line[run[-1][1]:match.start()] == ' ':
            run[-1] = (run[-1][0] + ' ' + word, match.end())
        elif named:
            run.append((word, match.end()))
    plain = lambda word: all(p.casefold() in PLAIN_NAMES for p in re.split(r'[/-]', word) if p)  # noqa: E731
    for name, _ in run:
        parts = [word for word in name.split() if not plain(word)]
        new = set(re.findall(r'[a-z0-9]+', ' '.join(parts).casefold())) - known
        if new and not (len(parts) == 1 and matched_terms(found, name)):
            name = ' '.join(parts) if plain(name.split()[-1]) else name
            # The longer name replaces the known word it starts with ("Docker" in "Docker Compose").
            found = [term for term in found if not re.search(r'(?<!\w)' + re.escape(term) + r'(?!\w)', name)
                     or re.search(r'(?<!\w)' + re.escape(term) + r'(?!\w)', line.replace(name, ' '))]
            found.append(name)
    return list(dict.fromkeys(found))


def _typed_alike(name, line, stated):
    """Whether ``stated`` holds the very words that name ``name`` in ``line``, with the word beside them: "Express APIs for shift
    swaps" is their own wording, also where the longer line makes it plain that Express.js is meant."""
    spelled = {name, re.sub(r'\.js$', '', name), *(text for term, text in _known(line) if term == name)}
    return any(re.search(r'(?<!\w)' + re.escape(match.group(0)) + r'(?!\w)', stated) for word in spelled if word
               for match in re.finditer(r'(?<![\w.])' + re.escape(word) + r'\s+[\w+#-]+', line))


def _without_their_teaching(line, own):
    """``line`` without the people the candidate wrote they taught: "training of new testers" says "Trained new testers", and no more than that."""
    for noun, verb in (('training', 'Trained'), ('onboarding', 'Onboarded'), ('guidance', 'Guided')):
        for taught in re.findall(r'\b' + noun + r'\s+(?:of|to)\s+([^,.;\n]+)', own, re.IGNORECASE):
            line = re.sub(r'^\W*' + verb + r'\s+(?:the\s+)?' + re.escape(taught.strip()) + r'(?=\W*$|\s)', '', line, flags=re.IGNORECASE)
    return line


def added_facts(line, stated, work=None):
    """The facts ``line`` claims that the text ``stated`` never says: technologies and products by name, numbers,
    leading or mentoring other people, and doing the whole of a task the candidate only helped with. A name is stated only
    as a whole: "Docker" does not state Docker Compose. ``work``: the candidate's own lines about that work, when
    ``stated`` also holds their title: being called a Lead does not say they mentored anyone."""
    from .generate import LEADING
    text = str(stated)
    names = _names(line)
    out = [name for name in names if not _stated(name, text) and not _typed_alike(name, line, text)]
    bare = line  # a digit inside a name (Route 53, S3) is not a number the line claims
    for name in names:
        bare = _pattern(name).sub(' ', re.sub(re.escape(name), ' ', bare, flags=re.IGNORECASE))
    # A number is stated only whole and with its unit: "15 files" does not state 5, nor "5 files" 5%.
    number = re.compile(r'(?<![\w.])\d+(?:[.,]\d+)*(?:\s?%)?(?![\w%])')
    given = {n.replace(' ', '') for n in number.findall(text)}
    out += [n for n in number.findall(bare) if n.replace(' ', '') not in given]
    own = text if work is None else '\n'.join(work)
    if LEADING.search(_without_their_teaching(line, own)) and not LEADING.search(own):
        out.append(LEADERSHIP)
    if overstates(own.splitlines(), line, strict=True):
        out.append(WHOLE)
    return list(dict.fromkeys(out))


TOOL_NOUN = (r'(?:\s+(?:scripts?|scripting|templates?|charts?|librar(?:y|ies)|pipelines?|queries|framework|playbooks?))?')


def without_tools(line, names):
    """``line`` without the ``names`` it says the work was done with, or '' when they carry the sentence: "Developed
    Jenkins pipelines using Groovy to automate testing" -> "Developed Jenkins pipelines to automate testing", but
    "Automated DNS updates" is about DNS. What is left must still be a complete line of at least eight words."""
    from .language import line_problems
    full = line
    if 'Microservices' in names:
        line = re.sub(r'\bmicro-?services(?=\s+architecture)', 'service', line)
        line = re.sub(r'\bmicro-?(service)', r'\1', line)  # "deployment of microservices": of services, in any case
    from .workflow import ALIASES
    spelled = lambda all_names: {s for name in all_names for s in (name, *ALIASES.get(name, ()))}  # noqa: E731
    drop = {name.casefold() for name in spelled(names)}
    known = sorted(spelled({*_names(line), *names}), key=len, reverse=True)
    if not drop or not known:
        return ''
    item = r'(?:' + '|'.join(re.escape(name) for name in known) + r')(?!\w)' + TOOL_NOUN
    phrase = re.compile(r'(,?\s+)(using|with|via|through|in)\s+(' + item + r'(?:(?:\s*,\s*(?:and\s+)?|\s+and\s+)' + item
                        + r')*)(?=\s+(?:to|for|that|and|on|from|into|by|across|during|before|after|in|with)\b|\s*[,.]|$)',
                        re.IGNORECASE)

    def left(match):
        items = re.findall(item, match.group(3), flags=re.IGNORECASE)
        kept = [text for text in items if not any(re.match(re.escape(name) + r'(?!\w)', text, re.IGNORECASE) for name in drop)]
        if len(kept) == len(items):
            return match.group(0)
        listed = kept[0] if len(kept) == 1 else ', '.join(kept[:-1]) + ' and ' + kept[-1] if kept else ''
        return match.group(1) + match.group(2) + ' ' + listed if kept else ''

    out = re.sub(r'\s{2,}', ' ', phrase.sub(left, line)).strip()
    if out == full or len(out.split()) < 8 or any(name.casefold() in drop for name in _names(out)) \
            or len(line_problems(out)) > len(line_problems(full)):
        return ''
    return out


# ---------------------------------------------------------------------------------------------------------------
# The review card: suggested lines and the facts each one adds
# ---------------------------------------------------------------------------------------------------------------

LINE_FIELDS = ('bullets', 'project_details')
_same = lambda line: ' '.join(str(line).split()).rstrip('.').casefold()  # noqa: E731


def _place(facts, question):
    """(what the candidate stated about the very job or project ``question`` is for, whether its tools are stated,
    their own lines about the work)."""
    from .ai_sections import split_project
    try:
        if question['field'] == 'project_details':
            name, stack, points = split_project(facts['projects'][question['entry']])
            return '\n'.join([name, *stack, *points]), bool(stack), points
        job = facts['experience'][question['entry']]
        work = job.get('bullets') or []
        return '\n'.join([job.get('position') or '', *work]), False, work
    except (KeyError, IndexError, TypeError):
        return '', False, []


def reviewable(question, facts):
    """A question about work lines or project details as the review card shows it: every AI line is an unticked
    suggestion, with the facts it adds to that job or project beside it (``suggestion_facts``, one list per suggestion).
    ``confirm_facts`` are the added facts the candidate confirms by name before a line stating them is printed: those
    their details never state (for a project with a stated tech stack, those that project's own details never state),
    numbers, and leading or mentoring. A question stored by an earlier version with AI lines already in its box gets
    them moved out of it: leaving a line there never confirms it."""
    if question.get('field') not in LINE_FIELDS or 'suggestion_facts' in question or not isinstance(facts, dict):
        return question
    offered = list(question.get('suggestions') or [])
    value = [line for line in str(question.get('value') or '').splitlines() if line.strip()]
    if question['field'] == 'bullets' and question.get('drafted'):
        own = {_same(line) for line in _place(facts, question)[0].splitlines()}
        offered = list(dict.fromkeys([*(line for line in value if _same(line) not in own), *offered]))
        value = [line for line in value if _same(line) in own]
    if not offered:
        return question
    from .automation import skill_evidence
    here, stated_tools, work = _place(facts, question)
    # A suggestion that tells a task they only helped with as their own (also one saved by an earlier version) is not shown.
    offered = [line for line in offered if not overstates(work, line)]
    anywhere = here if stated_tools else skill_evidence(facts)
    added = [added_facts(line, here, work) for line in offered]
    return {**question, 'value': '\n'.join(value), 'suggestions': offered, 'suggestion_facts': added,
            'confirm_facts': list(dict.fromkeys(fact for facts_ in added for fact in facts_
                                                if fact in (LEADERSHIP, WHOLE) or added_facts('Used ' + fact, anywhere))),
            'suggestions_legend': question.get('suggestions_legend')
            or 'AI-suggested lines (tick only work actually done)'}


def with_added_tools(proposals, facts):
    """Suggested projects for the review card, each with the technologies it uses that the candidate's details never
    name (``added``): shown beside "I built this", which is the only way a suggested project is ever printed."""
    from .automation import skill_evidence
    if not isinstance(facts, dict):
        return proposals
    stated = skill_evidence(facts)
    return [{**item, 'added': [fact for fact in dict.fromkeys(
        fact for text in ['Used ' + ', '.join(item.get('stack') or []), *(item.get('bullets') or [])]
        for fact in added_facts(text, stated + '\n' + str(item.get('name') or ''))) if fact not in (LEADERSHIP, WHOLE)]}
            for item in proposals]


def without_points(project, lines, detailed=None):
    """``project`` without the points that are among ``lines`` (AI suggestions the candidate ticked), and with the points in
    ``detailed`` as the candidate wrote them, before they ticked details for them: what they wrote about it themselves."""
    from .ai_sections import join_project, split_project
    name, stack, points = split_project(project)
    detailed = detailed or {}
    own = [detailed.get(point, point) for point in points if point in detailed or point not in lines]
    return project if own == points else join_project(name, stack, own) if stack or own else name


def line_facts(question, line):
    """The facts a submitted ``line`` adds when it is one of the question's AI suggestions, as offered or lightly
    edited; None for the candidate's own words."""
    from .generate import _near_duplicate
    if any(_same(line) == _same(own) for own in str(question.get('value') or '').splitlines()):
        return None
    offered = list(zip(question.get('suggestions') or [], question.get('suggestion_facts') or []))
    for suggestion, facts in offered:
        if _same(line) == _same(suggestion):
            return facts
    for suggestion, facts in offered:
        if _near_duplicate(line, [suggestion]):
            # An edit can retain a fact under a different spelling or introduce a new one.
            retained = [fact for fact in facts if fact in (LEADERSHIP, WHOLE) or _stated(fact, line)]
            return list(dict.fromkeys([*retained, *added_facts(line, suggestion)]))
    return None


def _corrected(line, sources, lines):
    """The candidate changed their own line on the card ("Helped set up EC2 for training" -> "Set up EC2 for training"):
    it says the rest of that line, and that line is gone. Their own correction is their statement, unlike an AI line."""
    from .ai_sections import unsaid
    kept = {_same(item) for item in lines}
    return any(PARTIAL.search(own) and _same(own) not in kept and not unsaid(own, [line])
               and len(line.split()) <= len(own.split()) + 2 for own in sources)


def confirmed_lines(question, lines, confirmed):
    """The answered ``lines`` of a question with AI suggestions, as they may be printed: (lines, those that came from
    a suggestion, [added facts that were not confirmed]). ``confirmed``: the facts the candidate confirmed by name. A
    ticked line that says the work was done with a tool they did not confirm is kept without that tool
    (``without_tools``); one that cannot be said without it is reported, never printed."""
    named = {str(fact).casefold() for fact in confirmed or [] if isinstance(fact, str)}
    required = {fact.casefold() for fact in question.get('confirm_facts') or []}
    out, from_ai, refused = [], [], []
    for line in lines:
        sources = str(question.get('value') or '').splitlines()
        if overstates(sources, line) and not any(_same(line) == _same(own) for own in sources) \
                and not _corrected(line, sources, lines):
            refused.append('a supporting role presented as independent work')
            continue
        facts = line_facts(question, line)
        if facts is None:
            out.append(line)
            continue
        offered = {fact for group in question.get('suggestion_facts', []) for fact in group}
        missing = [fact for fact in facts if fact not in offered or fact.casefold() in required - named]
        if missing:
            line = without_tools(line, missing) if not {LEADERSHIP, WHOLE} & set(missing) else ''
            if not line:
                refused += [fact for fact in missing if fact not in refused]
                continue
        out.append(line)
        from_ai.append(line)
    return list(dict.fromkeys(out)), from_ai, refused


# ---------------------------------------------------------------------------------------------------------------
# A helping part stays a helping part
# ---------------------------------------------------------------------------------------------------------------

# "Worked on fixing X" says the fixing was done; "worked on X" and "assisted with X" only say a part of it was. A current
# job says it in the present tense ("Assist with server moves to Docker"), which is just as much a part.
_PRESENT_PART = r'(?:help|assist|contribute|participate|collaborate|support(?!\s+(?:desk|tickets?|portal|pages?|chat|tools?)\b))s?'
PARTIAL = re.compile(r'^\W*(?:(?:i\s+)?(?:was\s+)?(?:help(?:ed|ing)|assist(?:ed|ing)|support(?:ed|ing)|contribut(?:ed|ing)|'
                     r'participat(?:ed|ing)|collaborat(?:ed|ing)|involved|shadowed|observed|learned|learnt|part of)|'
                     + _PRESENT_PART + r'|work(?:ed|ing)? with|work(?:ed|ing)? on(?!\s+\w+ing\b))\b', re.IGNORECASE)
STILL_PARTIAL = re.compile(r'(?:^|(?<=[.!?;]\s))\W*' + _PRESENT_PART + r'\b|'
                           r'\b(?:(?:help|assist|support)(?:ed|ing)|contribut\w+|participat\w+|collaborat\w+|involved|shadowed|'
                           r'observed|worked (?:on|with)|part of|alongside|jointly|provided (?:[\w-]+ ){0,3}support)\b|'
                           r'(?:^|(?<=[.!?;]\s))\W*work(?:s|ing)? (?:on|with)\b', re.IGNORECASE | re.MULTILINE)
# The source itself says help, assist or support: only then may its rewrite. The source may be all the lines of a job, so a
# line that opens with "Assist with" counts wherever it stands among them.
HELPED = re.compile(r'(?:^|(?<=[.!?;]\s))\W*(?:i\s+|was\s+)*(?:help|assist|support)|\b(?:help|assist|support)(?:ed|ing)\b',
                    re.IGNORECASE | re.MULTILINE)
# The words that say a part was done, before the work itself.
HELP_OPENING = re.compile(r'^\W*(?:help(?:ed)?|assist(?:ed)?|support(?:ed)?|contributed?)(?:\s+(?:with|in|on|to))?\s+', re.IGNORECASE)
# What goes wrong: nobody "supports" a failure, they help to deal with it.
TROUBLE = re.compile(r'^((?:[\w/&-]+\s+){0,3}?)(failures?|issues?|errors?|defects?|bugs?|incidents?|outages?|tickets?|problems?|complaints?|'
                     r'crashes|escalations?|conflicts?|blockers?)(?=\s+(?:in|on|from|for|during|with|across|at|by|of|to|raised|reported|'
                     r'found)\b|\s*[,.]|\s*$)', re.IGNORECASE)
FIXES = re.compile(r'^(?:[\w/&-]+\s+){0,3}?(?:bug\s?fix|fix|hotfix)(?:es|ing)?\b', re.IGNORECASE)
WORKED_WITH = re.compile(r'^worked\s+((?:closely|directly)\s+)?with\s+(?=(?:(?:the|our|a|an|other|two|three)\s+)?(?:[\w-]+\s+){0,3}?'
                         r'(?:teams?|developers|engineers|designers|testers|analysts|clients?|vendors?|stakeholders|colleagues|managers|'
                         r'users|owners?|leads?)\b)', re.IGNORECASE)


def overstates(sources, rewrite, strict=False):
    """The source line that says the candidate only helped with a task which ``rewrite`` tells as their own work
    ("Assisted with the API documentation" -> "Wrote the API documentation"), or ''. ``strict``: for a line that is new, not
    a rewrite of ``sources``, so words it shares with their other lines count too."""
    if STILL_PARTIAL.search(rewrite):
        return ''
    from .language import _content
    def stems(text):
        # Keep short service names and recognise phrasal verbs also used as nouns.
        text = re.sub(r'\b(set|roll|sign|back)[ -]?(up|out|in)\b', r'\1\2', text, flags=re.I)
        return {word[:5] for word in _content(text)} | {w.lower() for w in re.findall(r'\b[A-Z]\d\b', text)}

    mine = stems(rewrite)
    whole = set() if strict else set().union(*(stems(line) for line in sources if not PARTIAL.search(line)), set())
    for line in sources:
        if PARTIAL.search(line):
            task = stems(STILL_PARTIAL.sub(' ', line)) - whole
            named = {word for word in task if len(word) > 3}  # without EC2, S3, set: what the task was about
            if task and (2 * len(task & mine) >= len(task) or len(named) > 2 and 2 * len(named & mine) >= len(named)):
                return line
    return ''


# Verbs after "helped" that open no resume line of their own.
EVERYDAY_VERBS = {'move', 'answer', 'close', 'open', 'raise', 'follow', 'pull', 'push', 'switch', 'shift', 'start',
                  'finish', 'scan', 'seed', 'chase', 'keep', 'roll'}


def _gerund(verb):
    from .language import DOUBLE
    if verb in DOUBLE or verb in ('set', 'run', 'get', 'cut', 'put'):
        return verb + verb[-1] + 'ing'
    if verb.endswith('e') and not verb.endswith(('ee', 'ye', 'oe')):
        return verb[:-1] + 'ing'
    return verb + 'ing'


def plain_part(line):
    """A helping part in resume wording, never made bigger: "Assisted with the Oracle upgrade" -> "Supported the
    Oracle upgrade", "Helped move components" -> "Contributed to moving components", "Worked on WCF services" ->
    "Contributed to WCF services", "Assisted with load failures" -> "Contributed to handling load failures", "Worked with the
    security team on access reviews" -> "Collaborated with the security team on access reviews". A present-tense line stays
    in the present ("Assist with X" -> "Support X"). A line it cannot reword safely stays as it is."""
    from .language import BASE_VERBS, IRREGULAR
    text = ' '.join(str(line).split())
    current = re.match(r'(?:help|assist)s?\b(?!\s+(?:desk|pages?|cent(?:er|re))\b)', text, re.IGNORECASE)
    if current:
        told = plain_part({'h': 'Helped', 'a': 'Assisted'}[text[0].casefold()] + text[current.end():])
        first = told.split()[0]
        return {'Supported': 'Support', 'Contributed': 'Contribute', 'Collaborated': 'Collaborate'}.get(
            first, text.split()[0]) + (told[len(first):] if first in ('Supported', 'Contributed', 'Collaborated')
                                       else text[len(text.split()[0]):])
    together = WORKED_WITH.match(text)
    if together:
        return 'Collaborated ' + (together.group(1) or '').lower() + 'with ' + text[together.end():]
    # "Helped the team triage failures" -> "Collaborated with the team to triage failures".
    who = re.match(r'(?:helped|assisted)\s+((?:the|our|other|a)\s+(?:[\w-]+\s+){0,2}?(?:teams?|developers|engineers|testers|'
                   r'analysts|colleagues|staff))\s+(?:to\s+|in\s+)?([a-z]+)(?=\s)', text, re.IGNORECASE)
    if who and (who.group(2) in BASE_VERBS or who.group(2) in IRREGULAR or who.group(2) in EVERYDAY_VERBS):
        return f'Collaborated with {who.group(1)} to {who.group(2)}' + text[who.end():]
    # "Helped junior developers with code reviews" -> "Supported junior developers with code reviews".
    whom = re.match(r'(?:helped|assisted)\s+(?=(?:[\w-]+\s+){0,3}?(?:teams?|developers|engineers|testers|analysts|colleagues|staff|'
                    r'users|members|interns|trainees)\s+with\s)', text, re.IGNORECASE)
    if whom:
        return 'Supported ' + text[whom.end():]
    match = re.match(r'(helped|assisted)\s+(with\s+|in\s+|on\s+|to\s+)?(?=\S)', text, re.IGNORECASE)
    if match:
        verb, link, rest = match.group(1).casefold(), (match.group(2) or '').strip().casefold(), text[match.end():]
        word = re.match(r'[A-Za-z]*', rest).group(0)
        after = rest[len(word):].split()
        if link in ('with', 'in', 'on'):
            # "Assisted with moving X into Y" -> "Contributed to moving X into Y"; "with load testing" stays a noun.
            doing = word.endswith('ing') and len(word) > 5 and after and after[0] not in ('and', 'of')
            if not doing and FIXES.match(rest):
                return 'Contributed to ' + rest
            if not doing and TROUBLE.match(rest):
                return 'Contributed to handling ' + rest
            return ('Contributed to ' if doing else 'Supported ') + rest
        if word and word == word.lower() and after \
                and (word in BASE_VERBS or word in IRREGULAR or word in EVERYDAY_VERBS):
            return 'Contributed to ' + _gerund(word) + rest[len(word):]
        if verb == 'assisted' and re.match(r'(?:the|a|an|our|other|senior|two|three)\b', word):
            return 'Supported ' + rest
        return text
    return re.sub(r'^(?:participated in|was involved in|involved in|was part of|worked on(?!\s+\w+ing\b))\s+(?=\S)',
                  'Contributed to ', text, flags=re.IGNORECASE)
