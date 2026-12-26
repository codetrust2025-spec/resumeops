"""Language checks and repairs for every printed resume line: complete sentences, the right verb forms, one tense per
job, no repeated facts, no padding and no filler. Model-agnostic: the same checks judge Ollama, cloud and candidate text.

Seen in the V1-V10 resumes of 22-25 Dec 2026 (one candidate, ten models), every one scored 10 or 11 of 11 standards:

* a description split at its commas into points that are not sentences: "Developed a reusable.", "Implemented including
  record counts.", "Implemented primary keys.", "Included record counts primary keys duplicates ...";
* padding to reach a point count: "Completed rebuilding data workflows.", "Implemented duplicates functionality.";
* the same fact in two points of one project ("Generated discrepancy reports" twice);
* wrong verb forms ("troubleshooted") and two tenses in one coordination ("Validated ... and troubleshooting ...");
* work lines cut where the PDF wrapped them ("..., ingesting data from relational databases," and a bullet that starts
  "delivering fixes that ..."); present-tense lines beside past-tense ones in the same job;
* a trailing list of tools the sentence already names ("Migrated X pipelines to Y using X and Y.").

``line_problems`` and ``section_problems`` find these; ``repair_line`` and ``repair_lines`` fix what can be fixed without
changing what a line says (verb forms, tense, spacing, a doubled word, product casing, a redundant tool tail, a gerund
after "Completed"); anything else is reported, so the pipeline can keep the candidate's own sentence instead.
Nothing here adds a fact: every repair keeps the same words, or drops words another part of the line already says."""
import re

# ---------------------------------------------------------------------------------------------------------------
# Verbs
# ---------------------------------------------------------------------------------------------------------------

# Past tense of irregular verbs a resume uses; the regular ones follow the rules in ``past``.
IRREGULAR = {
    'build': 'built', 'rebuild': 'rebuilt', 'write': 'wrote', 'rewrite': 'rewrote', 'lead': 'led', 'run': 'ran',
    'set': 'set', 'let': 'let', 'reset': 'reset', 'make': 'made', 'keep': 'kept', 'hold': 'held', 'uphold': 'upheld',
    'take': 'took', 'undertake': 'undertook', 'give': 'gave', 'drive': 'drove', 'troubleshoot': 'troubleshot',
    'oversee': 'oversaw', 'find': 'found', 'begin': 'began', 'choose': 'chose', 'teach': 'taught', 'get': 'got',
    'put': 'put', 'read': 'read', 'cut': 'cut', 'spin': 'spun', 'split': 'split', 'feed': 'fed', 'fit': 'fit',
    'shut': 'shut', 'spend': 'spent', 'sell': 'sold', 'buy': 'bought', 'understand': 'understood', 'meet': 'met',
    'send': 'sent', 'deal': 'dealt', 'win': 'won', 'bring': 'brought', 'think': 'thought', 'seek': 'sought',
    'grow': 'grew', 'break': 'broke', 'pay': 'paid', 'hang': 'hung', 'draw': 'drew', 'show': 'showed', 'speak': 'spoke', 'stand': 'stood', 'do': 'did',
    'see': 'saw', 'go': 'went', 'know': 'knew', 'learn': 'learned', 'sped': 'sped', 'speed': 'sped',
    'outline': 'outlined', 'setup': 'set up', 'broadcast': 'broadcast', 'forecast': 'forecast', 'input': 'input', 'output': 'output',
    'upset': 'upset', 'withdraw': 'withdrew', 'redo': 'redid', 'overwrite': 'overwrote', 'override': 'overrode',
}
PAST_IRREGULAR = set(IRREGULAR.values())
# Forms a model or a candidate writes that are not English past tenses.
WRONG_PAST = {
    'troubleshooted': 'troubleshot', 'builded': 'built', 'rebuilded': 'rebuilt', 'writed': 'wrote',
    'rewrited': 'rewrote', 'runned': 'ran', 'setted': 'set', 'maked': 'made', 'teached': 'taught', 'leaded': 'led',
    'splitted': 'split', 'spinned': 'spun', 'sended': 'sent', 'holded': 'held', 'taked': 'took', 'gived': 'gave',
    'drived': 'drove', 'choosed': 'chose', 'finded': 'found', 'getted': 'got', 'putted': 'put', 'cutted': 'cut',
    'overseed': 'oversaw', 'undertaked': 'undertook', 'bringed': 'brought', 'thinked': 'thought', 'buyed': 'bought',
    'selled': 'sold', 'meeted': 'met', 'dealed': 'dealt', 'feeded': 'fed', 'spended': 'spent', 'shutted': 'shut',
    'readed': 'read', 'seeked': 'sought', 'growed': 'grew', 'drawed': 'drew', 'standed': 'stood', 'speeded': 'sped',
}
# Regular verbs whose final consonant doubles ("planned", "debugged", "committed").
DOUBLE = {'plan', 'map', 'ship', 'debug', 'log', 'scrap', 'drop', 'stop', 'step', 'tag', 'chat', 'scan', 'prep',
          'flag', 'wrap', 'zip', 'commit', 'submit', 'permit', 'refer', 'transfer', 'control', 'patrol', 'prefer',
          'equip', 'admit', 'omit', 'emit', 'compel', 'propel', 'regret', 'occur', 'recur', 'swap', 'skim', 'trim',
          'slim', 'plot', 'format', 'embed', 'bootstrap', 'program', 'crop', 'pop', 'tap', 'cap', 'pin', 'grab', 'snap', 'strip', 'dim', 'audit'} - {'audit'}
# Action verbs a resume line opens with, in their base form. A line opening with one of these (or its third person)
# is in the present tense; with its past form, in the past tense.
BASE_VERBS = set('''
accelerate access accommodate achieve acquire adapt add address adjust administer adopt advise aggregate align
allocate analyse analyze annotate apply architect arrange assemble assess assist audit author authenticate automate
backfill balance benchmark bootstrap brainstorm build calculate calibrate capture catalog catalogue centralize
certify champion change check clarify classify clean cleanse code collaborate collect combine commit communicate
compare compile complete compose compute conceive conduct configure connect consolidate construct consult
containerize contribute control convert coordinate correct create curate customize debug decommission decouple
define delegate deliver demonstrate deploy design detect determine develop devise diagnose digitize direct discover
document draft drive edit educate eliminate embed enable encrypt engineer enhance ensure establish estimate evaluate
examine execute expand expedite experiment explain explore export expose extend extract facilitate finalize fix
forecast formulate gather generate govern guide handle harden help identify implement import improve incorporate
index initiate innovate inspect install instrument integrate interpret interview introduce investigate isolate
iterate join label launch lead learn leverage load localize log maintain manage map market measure mentor merge
migrate mitigate mock model moderate modernize modify modularize monitor navigate normalize onboard operate
optimise optimize orchestrate organize outline own package paginate parameterize parse partition partner patch
perform persist pilot plan plot port prepare present prioritize process produce profile program promote propose
prototype provide provision publish query rank re-architect rebuild receive recommend reconcile record recover
redesign reduce refactor refine register release remediate render reorganize repair replace replicate report
reproduce research resolve restore restructure retrain retrieve review revise rewrite route run sanitize scale
schedule scope score script secure segment select serve set setup simplify simulate size solve sort source
specify spearhead split stabilize standardize streamline strengthen structure style submit summarize supervise
support sync synchronize tag teach test track train transform translate triage troubleshoot tune unify update
upgrade upload use utilize validate verify version visualize wire write
'''.split())
# The nouns a regular base form could be confused with when it opens a line ("Report generation ...").
NOT_VERBS_AT_START = {'report', 'model', 'record', 'process', 'profile', 'index', 'map', 'log', 'tag', 'plan',
                      'design', 'test', 'release', 'review', 'change', 'export', 'import', 'support', 'query', 'score'}


def past(verb):
    """The past tense of a base-form verb ("design" -> "designed", "build" -> "built", "apply" -> "applied"),
    keeping the capital of the first letter."""
    word = verb.casefold()
    if word in IRREGULAR:
        out = IRREGULAR[word]
    elif word.endswith('e'):
        out = word + 'd'
    elif word.endswith('y') and len(word) > 2 and word[-2] not in 'aeiou':
        out = word[:-1] + 'ied'
    elif word in DOUBLE:
        out = word + word[-1] + 'ed'
    else:
        out = word + 'ed'
    return out[:1].upper() + out[1:] if verb[:1].isupper() else out


def base_of(word):
    """The base form when ``word`` is a known action verb in its base, third-person or -ing form; else None."""
    w = word.casefold()
    if w in BASE_VERBS:
        return w
    for cut, add in (('ies', 'y'), ('es', ''), ('s', ''), ('ing', ''), ('ing', 'e')):
        if w.endswith(cut) and len(w) > len(cut) + 2:
            stem = w[:-len(cut)] + add
            if stem in BASE_VERBS:
                return stem
            if cut == 'ing' and len(stem) > 3 and stem[-1] == stem[-2] and stem[:-1] in BASE_VERBS:
                return stem[:-1]  # "mapping" -> "map"
    return None


def is_past(word):
    w = word.casefold()
    return w in PAST_IRREGULAR or (w.endswith('ed') and w not in ('need', 'speed', 'feed', 'seed', 'embed', 'shed'))


def verb_form(word):
    """'past', 'present' (base or third person, "Design", "Designs") or None for a word that is not an action verb."""
    if is_past(word):
        return 'past'
    w = word.casefold()
    if w.endswith('ing'):
        return None
    if base_of(w):
        return 'present'
    return None


# ---------------------------------------------------------------------------------------------------------------
# Line checks
# ---------------------------------------------------------------------------------------------------------------

WORD = re.compile(r"[A-Za-z][A-Za-z0-9'+#./-]*")
# The first word of a two-word verb ("Lazy loaded", "Smoke tested", "Load tested", "Hot fixed").
VERB_MODIFIERS = {'lazy', 'auto', 'hot', 'cross', 'unit', 'load', 'stress', 'smoke', 'batch', 'bulk', 'hand', 'dry',
                  'soft', 'hard', 'double', 'peer', 'fine', 'spot', 'deep', 'reverse', 'self', 'co', 'pre', 'cherry',
                  'back', 'live', 'regression', 'performance', 'penetration', 'end-to-end', 'blue-green'}
# Words a sentence never ends on: articles, determiners, prepositions and conjunctions.
DANGLING = {'a', 'an', 'the', 'this', 'that', 'these', 'those', 'its', 'their', 'our', 'my', 'of', 'for', 'to',
            'with', 'in', 'on', 'by', 'from', 'into', 'via', 'using', 'including', 'include', 'such', 'as', 'and',
            'or', 'but', 'nor', 'like', 'through', 'across', 'between', 'within', 'without', 'than', 'both', 'either',
            'each', 'every', 'any', 'some', 'which', 'where', 'while', 'when', 'whose', 'per', 'at', 'over', 'under'}
# A two-word verb that may close a sentence ("... when a habit is checked in", "... before a shift is taken over").
PHRASAL_END = re.compile(r'^(?:(?:checked|signed|logged|clocked|opted|dialled|dialed|typed|filled|plugged|phased|turned|'
                         r'handed|sent|locked) in|(?:switched|turned|signed|logged|carried|moved|passed|kept|left|rolled|'
                         r'handed) on|(?:taken|handed|carried|switched|failed|rolled|left) over|(?:handed|turned|cut|taken) '
                         r'over|(?:followed|passed|dropped|stopped|stood) by)$')
# An adjective a sentence cannot end on after an article ("Developed a reusable.").
ADJECTIVE_END = re.compile(r"(?:able|ible|ful|ive|ous|ical|driven|based|level|oriented|specific|ready|friendly|"
                           r"facing|wide|centric|aware|free|enabled|powered)$", re.IGNORECASE)
ARTICLES = {'a', 'an', 'the', 'this', 'these', 'its', 'their'}
# Opening a point with an empty verb, or with a verb that only says something exists or was finished.
WEAK_OPENER = re.compile(r'^\s*(?:worked (?:on|in|with|as)|responsible for|was responsible|involved in|handled|helped(?: with)?|'
                         r'assisted(?: with| in)?|participated in|was part of|part of|did|doing|included|includes|'
                         r'completed\s+\w+ing|performed\s+(?:the\s+)?\w+ing\b(?!\s+(?:tests?|suites?|cases?|plans?|'
                         r'scripts?|frameworks?))|done)\b', re.IGNORECASE)
# A point that opens with a verb and then lists ("Implemented including record counts.", "Validated such as ...").
VERB_THEN_LIST = re.compile(r'^\s*[A-Za-z]+(?:ed)?\s+(?:including|such as|like|e\.g\.)\b', re.IGNORECASE)
# "Implemented duplicates functionality." / "Enabled booking functionality.": a feature named only as functionality.
FUNCTIONALITY = re.compile(r'^\s*(?:implemented|enabled|added|completed|provided|built|developed|created)\s+'
                           r'(?:the\s+|a\s+)?(?:[\w/-]+\s+){1,3}(?:functionality|functionalities|feature)\s*\.?\s*$',
                           re.IGNORECASE)
# Wording that states nothing concrete about the work.
FILLER = re.compile(r'\b(?:efficient(?:ly)?|effective(?:ly)?|successfully|seamless(?:ly)?|smoothly|robust|'
                    r'cutting[- ]edge|state[- ]of[- ]the[- ]art|world[- ]class|best[- ]in[- ]class|synergy|'
                    r'various|variety of|etc\.?|and more|as needed|different tasks|multiple tasks|day[- ]to[- ]day tasks|'
                    r'to ensure smooth operations?|leverag(?:e|ed|es|ing)|utiliz(?:e|ed|es|ing)|go-getter|'
                    r'results[- ]driven|team player|hard[- ]working|passionate|dynamic environment)\b', re.IGNORECASE)
# A closing clause that states no concrete purpose ("..., ensuring code quality and reliability.").
GENERIC_TAIL = re.compile(r',\s*(?:ensuring|enhancing|improving|boosting|streamlining|facilitating|providing|'
                          r'allowing|enabling|resulting in)\s+(?:the\s+)?(?:overall\s+)?(?:code quality|quality|'
                          r'reliability|performance|efficiency|scalability|maintainability|user experience|'
                          r'smooth \w+|seamless \w+|better \w+|high \w+)(?:\s+and\s+\w+)?\.?$', re.IGNORECASE)
# The same, as a purpose clause at the end ("... to ensure code reliability.", "... and prevent common errors."):
# seen in the first local drafts of project details (Dec 2026).
_GENERIC_NOUN = (r'(?:(?:code|data|app|application|system|software)(?:\'s)?\s+)?(?:quality|reliability|robustness|integrity|'
                 r'performance|efficiency|functionality|maintainability|stability|user experience|usability|accuracy|'
                 r'correctness|consistency|security|scalability|availability|common errors|errors|issues|bugs)')
GENERIC_PURPOSE = re.compile(r'\b(?:to|and)\s+(?:ensure|maintain|guarantee|improve|enhance|increase|boost|prevent|'
                             r'avoid|reduce)\s+(?:the\s+)?(?:overall\s+)?' + _GENERIC_NOUN +
                             r'(?:\s+and\s+' + _GENERIC_NOUN + r')?\s*\.?$', re.IGNORECASE)
# Objects that name no particular part of the work.
VAGUE_OBJECT = re.compile(r'\b(?:key|core|main|important|essential|various|several|all)\s+'
                          r'(?:functionalit(?:y|ies)|features|components|modules|parts|areas|aspects)\b|'
                          r'\bmodern,?\s+(?:and\s+)?(?:responsive\s+|intuitive\s+|clean\s+)?'
                          r'(?:ui|user interface|interface|look|design)\b', re.IGNORECASE)
FIRST_PERSON = re.compile(r'\b(?:I|me|my|mine|myself|we|our|us)\b')
DOUBLED = re.compile(r'\b([A-Za-z]{2,})\s+\1\b', re.IGNORECASE)
SPACING = re.compile(r'\s{2,}|\s[,.;:](?!\w)|[,;](?=[A-Za-z])')
TRAILING = re.compile(r'\s(?:using|with|via|through|in)\s+([^.]+?)\.?$', re.IGNORECASE)
STOP = {'a', 'an', 'the', 'and', 'or', 'for', 'to', 'of', 'in', 'on', 'with', 'using', 'by', 'from', 'into', 'as',
        'at', 'via', 'its', 'their', 'that', 'this', 'these', 'which', 'across', 'through', 'over', 'per'}


def words(text):
    return WORD.findall(str(text or ''))


def _bare(word):
    return word.strip(".,;:!?()[]'\"").casefold()


def _tools_in(text, tools=None):
    """The technologies ``text`` names: every name the catalog knows (skills, tools and their aliases)."""
    from .facts_quality import skill_vocabulary
    from .workflow import matched_terms
    return matched_terms(tools or skill_vocabulary(), text)


# "-ing" forms that open a clause and never stand before a noun as its name ("ensuring", unlike "reporting pages").
CLAUSE_ONLY = ('ensuring|maintaining|providing|improving|reducing|enabling|creating|implementing|resolving|validating|'
               'optimi[sz]ing|identifying|preventing|increasing')


def _second_verb(text, start, end):
    """Whether the "-ing" word at ``text[start:end]``, after "and", is surely a verb in the wrong tense ("Validated the
    loads and troubleshooting the failed batches"). Most are not: "login and reporting pages", "subnets and routing
    tables", "building and testing the app" are correct English, and changing them would break the line. A verb takes an
    object with an article, another determiner or a participle of its own."""
    before, rest = text[:start].rstrip(), text[end:]
    before = re.sub(r'\band$', '', before, flags=re.IGNORECASE).rstrip()
    if any(base_of(word) for word in re.findall(r'\b[a-z]+ing\b', before)) or re.search(
            r'\b(?:for|by|of|in|on|from|through|while|before|after|when|without|including)\s+[a-z]+ing\b', before, re.IGNORECASE):
        return False  # "building and testing the app", "for storing the events and ensuring their order"
    if re.match(r'\s+(?:the|a|an|its|their|our|this|these|those|all|each|every|any)\s+\w', rest, re.IGNORECASE):
        return True
    if re.match(r'\s+[a-z]+ed\s+[a-z]', rest):
        return True  # "troubleshooting failed imports"
    return bool(re.fullmatch(CLAUSE_ONLY, text[start:end], re.IGNORECASE)) and bool(re.match(r'\s+[a-z]', rest)) \
        and not re.match(r'\s+(?:with|in|on|for|by|from|to|using|of|at|and|or|as)\b', rest, re.IGNORECASE)


# Verbs that are not also everyday nouns or adjectives: after a comma or "and" they can only be a second action
# ("Analyze sales data, create charts and deliver insights"). "Access controls", "test cases", "report pages" stay.
LATER_VERBS = set('''
achieve adapt adopt aggregate allocate analyse analyze annotate apply assemble assess assist automate calculate
classify collaborate collect combine communicate compare compile configure conduct connect consolidate construct
containerize contribute coordinate create customize define delegate deliver deploy determine develop diagnose enable
encrypt enhance ensure establish evaluate examine execute expand explore extract facilitate finalize formulate gather
generate handle identify implement improve incorporate integrate investigate maintain manage migrate mitigate modernize
modify monitor normalize operate optimise optimize orchestrate organize participate perform prepare prioritize provide provision
publish recommend reconcile redesign reduce refactor refine remediate resolve retrieve standardize streamline strengthen
summarize supervise synchronize transform translate troubleshoot unify utilize validate verify visualize write
'''.split())
# Words after which a base-form verb is right ("to extract, transform and load", "lets users create, edit and share").
KEEPS_BASE = re.compile(r'\b(?:let|lets|letting|help|helps|helped|helping|make|makes|made|can|could|will|would|must|should|'
                        r'that|which|who|where|when|while|so|users|customers|to\s+(?!(?:the|a|an|its|their|our|this|these|all)\b)'
                        r'[a-z]+)\b')


def _later_verbs(text, form):
    """Spans of the actions after the opening one that stand in ``form`` ('present' or 'past'): "Analyze sales data, create
    charts and deliver insights" -> create, deliver. Only words that are surely verbs count: a verb that is no everyday noun,
    one before an article ("test the login page"), or a pair of verbs ("schedule and monitor workflows")."""
    spans = []
    for match in re.finditer(r'(?:,\s*(?:and\s+)?|\band\s+)([a-z]+)(?:\s+and\s+([a-z]+))?(?=\s+[\w.])', text):
        first, second = match.groups()
        if form == 'past':
            spans += [match.span(1)] if is_past(first) and (next(
                (b for b, p in IRREGULAR.items() if p == first), None) or _regular_base(first)) in LATER_VERBS else []
            continue
        if KEEPS_BASE.search(text[:match.start(1)]):
            break
        if second and first in BASE_VERBS and second in BASE_VERBS and {first, second} & LATER_VERBS:
            spans += [match.span(1), match.span(2)]
        elif first in LATER_VERBS or (first in BASE_VERBS and re.match(
                r'\s+(?:the|a|an|its|their|this|these|those|all|each|every|any|who|what|which|how|where|when)\s', text[match.end(1):])) or (
                first == 'present' and re.match(r'\s+(?:findings|results|insights|reports)\b', text[match.end(1):])):
            spans.append(match.span(1))
    if form == 'present':
        # Where one item of the list is surely an action, or two can only be read as one, its other items are actions too:
        # "Analyze sales data, build interactive dashboards, train models, and share insights" was left half in the present.
        from .phrasing import names_a_thing
        items = []
        for match in re.finditer(r',\s*(?:and\s+)?([a-z]+)(?:\s+and\s+([a-z]+))?(?=\s+[\w.])', text):
            if KEEPS_BASE.search(text[:match.start(1)]):
                break
            item = text[match.start(1):]
            if match.group(1) in BASE_VERBS | LISTED_VERBS and match.group(1) != 'set' \
                    and not NOUN_OPENING.match(item) and not names_a_thing(item):
                items.append(match)
        # After "with", "using" or "including" the items are things unless one can only be an action: "with public and private
        # subnets, route tables, address translation and security rules" names four things, "with Power BI, build reports,
        # and share insights" three actions.
        things = items and re.search(r'\b(?:with|using|including|covering|through|via|such as)\s+[^,]*$', text[:items[0].start()], re.IGNORECASE) \
            and not any(m.group(1) in LISTED_VERBS | {'build', 'train', 'teach', 'lead', 'run'} for m in items)
        if spans or not things and len([m for m in items if m.group(1) not in NOT_VERBS_AT_START]) >= 2:
            for match in items:
                spans += [match.span(1)] + ([match.span(2)] if match.group(2) in BASE_VERBS else [])
        spans = sorted(set(spans))
    return spans


# Verbs too rare to open a line, seen in lists of actions ("..., preprocess the images, and share insights").
LISTED_VERBS = {'share', 'preprocess', 'engineer', 'send', 'fetch', 'parse', 'store', 'display', 'prepare', 'pull', 'push', 'raise'}


# A noun phrase whose first word could be read as a verb: "Report generation in Power BI", "Test cases for login".
NOUN_OPENING = re.compile(
    r'^\W*(?:report\s+(?:generation|automation|creation|design|development|preparation)|test\s+(?:automation|cases?|plans?|planning|'
    r'execution|data|scripts?|suites?|coverage)|process\s+(?:improvement|automation|optimi[sz]ation|documentation|mapping)|'
    r'model\s+(?:training|evaluation|deployment|tuning|development|building|selection)|support\s+tickets?|design\s+(?:documents?|'
    r'documentation|reviews?|patterns?)|log\s+(?:analysis|monitoring|management|files?)|(?:index|query)\s+(?:tuning|optimi[sz]ation|'
    r'performance)|release\s+(?:management|notes?|planning)|change\s+(?:management|requests?)|code\s+(?:reviews?|quality|coverage)|'
    r'record\s+keeping|map\s+integration|schedule\s+management|audit\s+(?:logs?|reports?)|access\s+(?:controls?|management|reviews?)|'
    r'track\s+record|help\s?desk|build\s+(?:automation|pipelines?|scripts?)\s+(?:for|in|with)|research\s+(?:paper|project)s?)\b', re.IGNORECASE)


def opening_form(text):
    """verb_form of the word ``text`` opens with, None when that word belongs to a noun phrase."""
    from .phrasing import names_a_thing
    tokens = words(text)
    return None if not tokens or NOUN_OPENING.match(text) or names_a_thing(text) else verb_form(tokens[0])


def _parallel_participles(text, position):
    """True when an "-ing" verb at ``position`` continues a list of participles opened earlier in the line
    ("Migrated X, rebuilding Y, ..., and troubleshooting Z"), which is correct English."""
    return bool(re.search(r',\s+[a-z]+ing\b', text[:position]))


def line_problems(line, *, tense=None, kind='work', tools=None):
    """Why ``line`` is not a complete, well-formed resume point ([] when it is). ``tense``: 'past' for a job that ended
    (every line opens in the past tense), else None. ``kind``: 'work', 'project' or 'text' (certifications, education:
    only the spelling and spacing checks)."""
    text = ' '.join(str(line or '').split())
    problems = []
    if not text:
        return ['empty line']
    tokens = words(text)
    bare = [_bare(w) for w in tokens]
    wrong = sorted({w for w in bare if w in WRONG_PAST})
    if wrong:
        problems.append('wrong verb form: ' + ', '.join(f'"{w}" (write "{WRONG_PAST[w]}")' for w in wrong))
    if DOUBLED.search(text) and not re.search(r'\b(that that|had had)\b', text, re.IGNORECASE):
        problems.append(f'doubled word "{DOUBLED.search(text).group(1)}"')
    if SPACING.search(re.sub(r'\d,\d', '', text)):
        problems.append('spacing around punctuation')
    if text.count('(') != text.count(')') or text.count('[') != text.count(']') or text.count('"') % 2:
        problems.append('unbalanced brackets or quotes')
    if kind == 'text':
        return problems
    if not tokens:
        return problems + ['no words']
    end = text.rstrip()
    if end[-1:] in (',', ';', ':', '-', '&', '/'):
        problems.append('incomplete sentence: ends with "' + end[-1] + '"')
    last = bare[-1] if bare else ''
    if last in DANGLING and re.search(re.escape(last) + r'\W*$', text, re.IGNORECASE) and not (len(bare) > 3 and PHRASAL_END.search(' '.join(bare[-2:]))):
        problems.append(f'incomplete sentence: ends with "{last}"')
    elif len(bare) >= 2 and bare[-2] in ARTICLES and ADJECTIVE_END.search(last):
        problems.append(f'incomplete sentence: "{bare[-2]} {last}" names no thing')
    first = tokens[0]
    form = opening_form(text)
    if form is None and len(tokens) > 1 and _bare(first) in VERB_MODIFIERS:
        # A two-word verb: "Lazy loaded the widget code", "Smoke tested each build", "Cross compiled ...".
        first = tokens[1]
        form = verb_form(first)
    if form is None:
        problems.append('fragment: start with an action verb that says what was done')
    elif tense == 'past' and form != 'past':
        problems.append(f'tense: "{first}" in a job that ended (write "{past(base_of(first) or first)}")')
    if WEAK_OPENER.search(text):
        problems.append('weak opening: say the work itself, not that it was done or included')
    if VERB_THEN_LIST.search(text):
        problems.append('incomplete sentence: the verb has no object before the list')
    if FUNCTIONALITY.search(text):
        problems.append('padding: a feature named only as "functionality"; say what it does')
    if len(bare) < 4:
        problems.append('too short to say what was done, with what and for what')
    # Two verbs joined by "and" in different forms ("Validated ... and troubleshooting ...").
    for match in re.finditer(r'\band\s+([a-z]+ing)\b', text):
        before = text[:match.start()].split()
        # "Defined the glossary with finance and marketing.": a team, named last; a verb would have an object.
        if re.search(r'\bwith\b', ' '.join(before[-4:]), re.I) and re.match(r'\s*(?:[.,;]|$)', text[match.end():]):
            continue
        if form == 'past' and base_of(match.group(1)) and len(before) >= 2 and _second_verb(text, match.start(1), match.end(1)) \
                and not _parallel_participles(text, match.start()) and not re.search(
                r'\b(?:for|by|of|in|on|to|while|before|after|when|without|including)\b', ' '.join(before[-4:]), re.I):
            problems.append(f'mixed tenses: "{match.group(1)}" after a past-tense verb')
            break
    if FIRST_PERSON.search(text):
        problems.append('first person in a bullet')
    if FILLER.search(text):
        problems.append(f'filler wording "{FILLER.search(text).group(0)}"')
    if GENERIC_TAIL.search(text) or GENERIC_PURPOSE.search(text):
        problems.append('generic ending: end with what the work was for')
    if VAGUE_OBJECT.search(text):
        problems.append(f'vague wording "{VAGUE_OBJECT.search(text).group(0)}": name the part of the work')
    if redundant_tail(text, tools) != text:
        problems.append('repeats the tools the sentence already names')
    return problems


def redundant_tail(line, tools=None):
    """``line`` without a trailing "using/with ... X and Y" whose tools the sentence already names before it
    ("Migrated ADF pipelines to Microsoft Fabric using Azure Data Factory and Microsoft Fabric."); else ``line``."""
    from .workflow import matched_terms
    match = TRAILING.search(line)
    if not match:
        return line
    head, tail = line[:match.start()], match.group(1)
    named = _tools_in(tail, tools)
    leftover = re.sub(r'\b(?:and|or|the|a|an|both)\b|[,&/]', ' ', tail)
    for term in named:
        leftover = re.sub(re.escape(term), ' ', leftover, flags=re.IGNORECASE)
    from .workflow import ALIASES
    for term in named:
        for alias in ALIASES.get(term, []):
            leftover = re.sub(r'\b' + re.escape(alias) + r'\b', ' ', leftover, flags=re.IGNORECASE)
    if not named or leftover.strip() or len(head.split()) < 4:
        return line
    if all(matched_terms([term], head) for term in named):
        return head.rstrip(' ,') + '.'
    return line


# ---------------------------------------------------------------------------------------------------------------
# Section checks
# ---------------------------------------------------------------------------------------------------------------

def _content(line):
    return [w for w in (_bare(w) for w in words(line)) if w not in STOP and len(w) > 2]


def _stem(word):
    for ending in ('ations', 'ation', 'ings', 'ing', 'ies', 'es', 'ed', 's'):
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            return word[:-len(ending)]
    return word


def repeated_facts(lines):
    """[(i, j, phrase)]: two lines of one job or project that state the same fact: the same opening verb and the same
    two content words in a row ("Generated discrepancy reports ..." twice) or the same tool for the same purpose, or
    the same four content words in a row whatever the verbs. Technology names are ignored (several lines may use one tool), and so is a shared phrase
    under different verbs ("Built data pipelines" beside "Monitored data pipelines" are two facts)."""
    from .generate import named_tools
    from .workflow import matched_terms
    catalog = named_tools()
    tools = {t.casefold() for t in catalog}
    pairs = []
    keyed = []
    for line in lines:
        named = matched_terms(catalog, line)
        # Every word of a tool's name is the tool, not content ("Spring Boot" is one tool, never a shared phrase).
        tool_words = tools | {_bare(w) for term in named for w in words(term)}
        content = [_stem(w) for w in _content(line)[1:] if w not in tool_words]
        first = words(line)[0] if words(line) else ''
        verb = base_of(first) or _regular_base(first) or _bare(first)
        keyed.append((verb, {(a, b) for a, b in zip(content, content[1:]) if a != b},
                      set(zip(content, content[1:], content[2:])), {w[:5] for w in content if len(w) >= 4},
                      {t.casefold() for t in named}, set(zip(content, content[1:], content[2:], content[3:]))))
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            (verb_i, two_i, three_i, stems_i, used_i, four_i) = keyed[i]
            (verb_j, two_j, three_j, stems_j, used_j, four_j) = keyed[j]
            # Under different verbs, four words in a row: "REST APIs for prescription refill orders" and "REST APIs
            # for prescription status updates" are two pieces of work.
            shared = four_i & four_j or ((three_i & three_j or two_i & two_j) if verb_i == verb_j else set())
            if shared:
                pairs.append((i, j, ' '.join(sorted(shared)[0])))
            elif verb_i == verb_j and used_i & used_j and stems_i & stems_j:
                # The same verb on the same tool for the same purpose, in other words ("Implemented the Room database
                # to store habits locally." and "Implemented Room for local data storage."): seen in the first local
                # project suggestions (Dec 2026).
                pairs.append((i, j, f'{verb_i} {sorted(used_i & used_j)[0]} {sorted(stems_i & stems_j)[0]}'))
    return pairs


def section_problems(lines, *, kind='work', tense=None):
    """Problems of a job's lines or a project's points taken together: the same fact twice, near-duplicate lines,
    the same opening verb used for most lines, and two tenses in one job."""
    from .generate import _near_duplicate
    problems = []
    for i, j, phrase in repeated_facts(lines):
        problems.append(f'lines {i + 1} and {j + 1} repeat "{phrase}"')
    for index, line in enumerate(lines):
        if _near_duplicate(line, lines[:index]):
            problems.append(f'line {index + 1} restates an earlier line')
    openers = [_bare(words(line)[0]) for line in lines if words(line)]
    if len(openers) >= 4:
        top = max(set(openers), key=openers.count)
        if openers.count(top) * 2 > len(openers):
            problems.append(f'{openers.count(top)} of {len(openers)} lines open with "{top}"')
    forms = {opening_form(line) for line in lines if words(line)} - {None}
    if kind == 'work' and len(forms) > 1:
        problems.append('mixed tenses within one job')
    return problems


# ---------------------------------------------------------------------------------------------------------------
# Repairs
# ---------------------------------------------------------------------------------------------------------------

# "Adds and issues units by blood group", "Creates, edits and deletes notes" / "Adds units and issues them": what an application does.
IT_DOES = re.compile(r'^\W*([A-Za-z]+s(?:,\s+[a-z]+s)*,?\s+and\s+[a-z]+s)\s+(?!(?:in|on|for|with|to|from|by|of|at|using|and|or)\b)\w')
IT_ALSO_DOES = re.compile(r'^\W*([A-Za-z]+s)\s+(?!(?:in|on|for|with|to|from|by|of|at|and|or)\b)[^,.;]*?\band\s+'
                          r'((?:shows|displays|sends|lets|gives|tells|finds|keeps|saves|calculates|creates|generates|suggests|sorts|adds|removes|deletes|updates|converts)'
                          r'(?=\s+(?!(?:in|on|for|with|to|from|by|of|at|and|or)\b)[\w.])|'
                          r'[a-z]+s(?=\s+(?:them|it|the|an?|their|its|each|every|all|who|what|which|how|where|when)\b))')


def _does(word):
    """The base of a verb in the third person ("issues", "deletes"), also of one that opens no resume line; else None."""
    from .phrasing import DOING
    w = word.casefold()
    return next((base for cut, add in (('ies', 'y'), ('es', ''), ('s', '')) if w.endswith(cut) and not w.endswith('ss')
                 for base in [w[:-len(cut)] + add] if base in BASE_VERBS or base in DOING), None)


def _told_of_an_application(text):
    """A line that lists what an application does, with all of its verbs in the past; as it is when one of them is not known ("Added
    and issues units" is no English); None when it is no such line."""
    match = IT_DOES.match(text) or IT_ALSO_DOES.match(text)
    if not match or verb_form(words(text)[0]) != 'present':
        return None
    spans = [(match.start(1) + verb.start(), match.start(1) + verb.end()) for verb in re.finditer(r'[A-Za-z]+', match.group(1)) if verb.group(0) != 'and']
    spans += [match.span(2)] if match.re is IT_ALSO_DOES else []
    if not all(_does(text[start:end]) for start, end in spans):
        return text
    for start, end in reversed(spans):
        told = past(_does(text[start:end]))
        text = text[:start] + (told[:1].upper() + told[1:] if text[start].isupper() else told) + text[end:]
    return text


SURE_OBJECT = re.compile(r'\s+(?!(?:and|or|in|with|using|on|for|from|to|via|through|of|at|by|is|are|was|were)\b)[A-Za-z]')


def _opening_verbs(text):
    """Spans of the coordinated verbs a line opens with ("Design, develop, and maintain ...")."""
    from .openings import SURE, does
    from .phrasing import names_a_thing
    spans = []
    if NOUN_OPENING.match(text) or names_a_thing(text):
        return spans
    for match in re.finditer(r"[A-Za-z][A-Za-z-]*", text):
        word = match.group(0)
        if spans and word.casefold() in ('and', 'or'):
            continue  # part of the gap between two coordinated verbs
        gap = text[spans[-1][1]:match.start()] if spans else text[:match.start()]
        if spans and not re.fullmatch(r'\s*(?:,\s*(?:and\s+|or\s+)?|\s+and\s+|\s+or\s+|/)\s*', gap):
            break
        if (spans or not gap.strip()) and (verb_form(word) or (spans and is_past(word))
                                           or spans and word.islower() and does(word) and SURE_OBJECT.match(text[match.end():])):
            spans.append((match.start(), match.end()))  # "Process and store invoices": an everyday verb behind the first one is told too
        elif spans and re.search(r'\b(?:and|or)\s*$', gap) and verb_form(text[slice(*spans[-1])]) == 'present' and word.islower() \
                and not SURE.match(text[match.start():]) and SURE_OBJECT.match(text[match.end():]) and not word.endswith(('ing', 's')):
            return []  # "Create, edit and archive orders" with a verb that is not known: half a list is never told in the past
        else:
            break
    return spans


def set_tense(line, tense):
    """``line`` with the verbs it opens with in ``tense`` ('past' or 'present'): "Design, develop, and maintain X" ->
    "Designed, developed, and maintained X", with a later action of the line in the same tense ("..., and write Y")."""
    spans = _opening_verbs(line)
    if not spans:
        return line
    listed = _told_of_an_application(line) if tense == 'past' else None
    if listed is not None:
        return listed
    # Only a line that opens in the present is a list of present-tense actions; "Defined clear build, test, and deploy
    # sequences" is not.
    opening = line[slice(*spans[0])]
    if tense == 'past' and (verb_form(opening) == 'present' or opening.casefold() == 'set'):
        # "Set" may be the past already, so there only a listed action counts ("Set up Grafana, configure alerts").
        spans += [span for span in _later_verbs(line, 'present') if span[0] > spans[-1][1] and (
            opening.casefold() != 'set' or re.search(r',\s*(?:and\s+)?$', line[:span[0]]))]
    out, position = [], 0
    for start, end in spans:
        word = line[start:end]
        base = base_of(word) if verb_form(word) == 'present' else word if word in LISTED_VERBS or not verb_form(word) and not is_past(word) else None
        if tense == 'past' and base:
            new = past(base)
            new = new[:1].upper() + new[1:] if word[:1].isupper() else new
        elif tense == 'present' and is_past(word):
            new = next((b for b, p in IRREGULAR.items() if p == word.casefold()), None) or _regular_base(word)
            new = (new[:1].upper() + new[1:]) if word[:1].isupper() and new else new
            new = new or word
        else:
            new = word
        out += [line[position:start], new]
        position = end
    return ''.join(out) + line[position:]


def _regular_base(word):
    w = word.casefold()
    if not w.endswith('ed'):
        return None
    for candidate in (w[:-1], w[:-2], w[:-3] + 'y' if w.endswith('ied') else None, w[:-3] if len(w) > 4 and w[-3] == w[-4] else None):
        if candidate and candidate in BASE_VERBS:
            return candidate
    return None


def _gerund_to_past(match):
    """"Completed testing of the login page" -> "Tested the login page", "Completed fixing the build" -> "Fixed the build". A
    noun stays: "Completed training sessions for new staff", "Performed debugging and testing of the app"."""
    base, rest = base_of(match.group(1)), match.string[match.end():]
    of = re.match(r'\s+of\s+(?=\w)', rest)
    if not base or not (of or re.match(r'\s+(?:the|a|an|its|their|this|these|those|all|each|every|any)\s+\w|\s+[a-z]+ed\s+[a-z]', rest)):
        return match.group(0)
    return past(base).capitalize() + ('\0' if of else '')


# "Reviewed pull requests and provides feedback": the later verb is the same person's. Only verbs that are no everyday noun.
THIRD_PERSON = re.compile(r'(?<=\band\s)(provides|ensures|manages|handles|maintains|creates|develops|configures|implements|integrates|'
                          r'defines|writes|sends|performs|validates|generates|delivers|collaborates|prepares|conducts|analyzes|'
                          r'optimizes|automates|documents(?=\s+(?:the|all|each)\b)|verifies|enables|supplies)\b(?=\s+\w)')


def _same_subject(text, match):
    """The verb of ``match`` as the words before it need it: the opening's past, or the plural of "classes that map"."""
    before, verb = text[:match.start()], match.group(1)
    base = base_of(verb) or next((form for form in (verb[:-1], verb[:-2], verb[:-3] + 'y') if form in BASE_VERBS), '')
    clause = re.search(r'\b(?:that|which|who|where|when|how|if|so|what)\s+(\w+)(?!.*\b(?:that|which|who|where|when|how|if|so|what)\s)', before)
    if not base:
        return verb
    if clause:
        return base if clause.group(1) in BASE_VERBS else verb  # "a page that loads X and sends Y" agrees already
    return past(base)


def repair_line(line, *, tense=None, vocabulary=None, tools=None):
    """``line`` with what can be fixed without changing what it says: wrong verb forms, the tense of its opening verbs
    (``tense``), spacing, a doubled word, technology names in their proper case, a trailing tool list the sentence
    already states, "Completed <doing>" -> "<Did>", a helping part in resume wording ("Assisted with X" -> "Supported
    X", never "Built X"), a line that names the work or says what users do told as the work (resume_bot.phrasing), a capital
    first letter and a final period."""
    from .claims import plain_part
    from .facts_quality import canonical_case, typed_small
    from .phrasing import as_work
    text = ' '.join(str(line or '').split())
    if not text:
        return text
    text = listed_note(text)
    text = re.sub(r'\s+([,;:]|\.(?=\s|$))', r'\1', text)  # never "using .NET" -> "using.NET"
    text = re.sub(r'(?<=[a-z\)])([,;])(?=[A-Za-z])', r'\1 ', text)
    text = re.sub(r'\b([A-Za-z]{2,})\s+\1\b', r'\1', text, flags=re.IGNORECASE) \
        if not re.search(r'\b(that that|had had)\b', text, re.IGNORECASE) else text
    text = re.sub(r'\b[A-Za-z]+\b', lambda m: (WRONG_PAST[m.group(0).casefold()].capitalize()
                                                if m.group(0)[0].isupper() else WRONG_PAST[m.group(0).casefold()])
                  if m.group(0).casefold() in WRONG_PAST else m.group(0), text)
    text = re.sub(r'^(?:Completed|Performed|Did)\s+([a-z]+ing)\b', _gerund_to_past, text).replace('\0 of ', ' ')
    part = plain_part(text)  # "Assisted with X" is still a part of X, in resume wording: "Supported X"
    if tense == 'past' and part != text and part.split()[0] in ('Support', 'Contribute', 'Collaborate'):
        part = past(part.split()[0]) + part[len(part.split()[0]):]  # "Help with exam timetables"
    text = as_work(part)
    text = re.sub(r'\b(bug) Bash(es)?\b', r'\1 bash\2', typed_small(canonical_case(text, vocabulary)), flags=re.IGNORECASE)  # an hour of finding bugs, not the shell
    text = proper_case(text)
    text = redundant_tail(text, tools)
    if tense:
        text = set_tense(text, tense)
    # Coordinated verbs in two tenses ("Validated X and troubleshooting Y"): the later one takes the opening's tense.
    first = words(text)[0] if words(text) else ''
    if verb_form(first) == 'past':
        text = re.sub(r'(\band\s+)([a-z]+ing)\b(?=\s+[a-z])', lambda m: m.group(1) + (
            past(base_of(m.group(2))) if base_of(m.group(2)) and not _parallel_participles(text, m.start())
            and _second_verb(text, m.start(2), m.end(2))
            and not re.search(
                r'\b(?:for|by|of|in|on|to|while|before|after|when|without|including)\s+(?:\w+\s+){0,3}$',
                text[:m.start()], re.I) else m.group(2)), text)
        text = THIRD_PERSON.sub(lambda m: _same_subject(text, m), text)
    text = text[:1].upper() + text[1:]
    # A final period only for a complete sentence: a line cut after a comma or "and" stays visibly incomplete, so
    # line_problems still finds it (a period would hide the cut).
    last = _bare(words(text)[-1]) if words(text) else ''
    if text[-1] not in '.!?,;:-&/' and verb_form(first) and last not in DANGLING:
        text = text.rstrip() + '.'
    return text


# Vendors whose product names are always written with capitals ("Microsoft fabric" is Microsoft Fabric). A name led by an
# ordinary word ("Data Modeling") is never recased inside a sentence.
BRANDS = {'microsoft', 'azure', 'aws', 'amazon', 'google', 'apache', 'spring', 'oracle', 'power', 'github', 'gitlab',
          'jetpack', 'android', 'apple', 'visual', 'sql', 'mongodb', 'redux', 'react', 'node', 'next', 'vue',
          'angular', 'tailwind', 'jira', 'confluence', 'salesforce', 'snowflake', 'databricks', 'delta', 'unity',
          'cloud', 'firebase', 'docker', 'kubernetes', 'terraform', 'ms', 'asp.net', 'entity', '.net', 'selenium'}


def proper_case(text):
    """Product names typed with a capital but otherwise in the wrong case ("Microsoft fabric", "AWS lambda", "Azure data
    factory") in their proper case. Only letter case changes."""
    from .facts_quality import skill_vocabulary
    text = str(text or '')
    for term in skill_vocabulary():
        parts = term.split()
        if len(parts) < 2 or parts[0].casefold() not in BRANDS:
            continue
        pattern = re.compile(r'(?<![\w.])' + re.escape(term) + r'(?![\w])', re.IGNORECASE)
        text = pattern.sub(lambda m: term if (m.group(0) != term and m.group(0)[:1].isupper()
                                              and not m.group(0).isupper()) else m.group(0), text)
    return text


def opened(line):
    """Their own line as a line of a resume: "training of new testers" opens with a capital, "npm scripts" and "iOS builds" stay."""
    return line[:1].upper() + line[1:] if re.match(r'(?!(?:npm|pytest|kubectl|git|jq|pip)\b)[a-z]+\s', line) else line


def listed_note(text):
    """A note typed as part of a list without its last comma: "login page," -> "login page". A cut sentence keeps it."""
    return text.rstrip(' ,;') if text[:1].islower() and re.search(r'\w\s*[,;]$', text) and _bare(text.split()[-1].strip(',;')) not in DANGLING else text


def join_wrapped(lines):
    """Lines cut where a PDF wrapped them, joined back: a line ending with a comma, "and", "or" or a preposition,
    followed by one that starts in lower case ("..., performing root-cause analysis, and" + "delivering fixes that
    ...") is one line. Notes in small letters are lines of their own, also with a comma at the end, and a line that ends with a
    number is complete ("split of one big module into 9" + "staged rollouts on Play Store"). Nothing is dropped or added."""
    out = []
    for line in lines:
        text = ' '.join(str(line).split())
        last = out[-1].rstrip().split()[-1] if out and out[-1].strip() else ''
        if out and text[:1].islower() and (last[-1:] in tuple(',;-') and not out[-1].lstrip()[:1].islower() or _bare(last) in DANGLING):
            out[-1] = out[-1].rstrip() + ' ' + text
        else:
            out.append(text)
    return out


def harmonize_tense(lines, ended):
    """One tense for a job's lines: the past for a job that ended; for a current job the tense most of its lines
    open with (the past on a tie), so "Design, develop ..." beside "Built ..." reads as one voice."""
    forms = [opening_form(line) for line in lines if words(line)]
    if ended:
        tense = 'past'
    else:
        past_count, present_count = forms.count('past'), forms.count('present')
        # A line with later past-tense actions ("Built the page, and deployed it") cannot be put in the present safely.
        tense = 'present' if present_count > past_count and not any(
            _later_verbs(line, 'past') for line in lines if opening_form(line) == 'past') else 'past'
    return [set_tense(line, tense) for line in lines], tense


CURRENT_WORDS = {'', 'present', 'current', 'now', 'ongoing', 'till date', 'to date', 'date', 'continuing'}


def job_ended(job):
    """The job has an end date (its lines are in the past tense); a current job ends "Present" or not at all."""
    return ' '.join(str(job.get('end') or '').split()).casefold() not in CURRENT_WORDS


def new_defects(line, source='', *, tense=None, kind='work'):
    """The problems of ``line`` (line_problems) that the ``source`` text it was written from does not share: a rewrite
    is never blamed for the candidate's own wording, and never allowed a defect the candidate did not write."""
    found = line_problems(line, tense=tense, kind=kind)
    if not source or not found:
        return found
    own = set(line_problems(repair_line(source, tense=tense), tense=tense, kind=kind))
    return [problem for problem in found if problem not in own and not (
        problem.startswith('filler wording') and problem.split('"')[1].casefold() in source.casefold())]


def repair_lines(lines, *, ended=False, kind='work'):
    """A job's lines (or a project's points) repaired: wrapped lines joined, each line repaired, one tense."""
    from .phrasing import as_work, feature_told
    lines = [kind == 'project' and feature_told(line) or as_work(line) for line in join_wrapped(lines)]
    tense = 'past' if kind == 'project' else None  # a project is work done: its points are in the past tense
    if kind == 'work':
        lines, tense = harmonize_tense(lines, ended)
    return [repair_line(line, tense=tense) for line in lines if str(line).strip()]


# ---------------------------------------------------------------------------------------------------------------
# Whole-resume findings (the standards report and the ATS content check)
# ---------------------------------------------------------------------------------------------------------------

# Problems that make a line ungrammatical or incomplete, as opposed to weak or wordy.
GRAMMAR = ('wrong verb form', 'doubled word', 'spacing', 'unbalanced', 'incomplete sentence', 'fragment', 'tense',
           'mixed tenses', 'empty line', 'no words')


def is_grammar(problem):
    return problem.startswith(GRAMMAR)


def resume_findings(profile):
    """Every language problem of a resume's work lines and project points: {'grammar': [...], 'wording': [...]},
    each item (where, line, problem). Grammar: fragments, cut sentences, wrong verb forms, two tenses in one job.
    Wording: weak openings, padding, filler, generic endings, first person, a fact stated twice in one job or
    project, one verb opening most lines."""
    from .generate import split_project
    found = {'grammar': [], 'wording': []}

    def add(where, line, problems):
        for problem in problems:
            found['grammar' if is_grammar(problem) else 'wording'].append((where, line, problem))

    for index, job in enumerate(profile.get('experience') or []):
        lines = [line for line in job.get('bullets') or [] if str(line).strip()]
        tense = 'past' if job_ended(job) else None
        where = f"{job.get('position') or 'job'} at {job.get('company') or ''}".strip()
        for line in lines:
            add(where, line, line_problems(line, tense=tense, kind='work'))
        add(where, '', section_problems(lines, kind='work', tense=tense))
    for project in profile.get('projects') or []:
        name, _, points = split_project(project)
        for point in points:
            add(name, point, line_problems(point, tense='past', kind='project'))
        add(name, '', [p for p in section_problems(points, kind='project') if 'tenses' not in p])
    return found


MIGRATION = re.compile(r'\b(?:migrat\w*|replac\w*|mov(?:ed|ing) from|switch\w* from|port(?:ed|ing) from|upgrad\w*)\b',
                       re.IGNORECASE)


def incoherent_stacks(profile):
    """[(where, tools)]: a work line, or a project, that uses two tools for the same job (Jenkins and GitHub Actions,
    MySQL and PostgreSQL) without saying why (a migration from one to the other). Drafts did this in the Dec 2026
    baseline ("Automated CI/CD pipelines with Jenkins and GitHub Actions."). Different lines of one job may use
    different tools of a kind: a candidate's own history can (Selenium for one product, Playwright for another)."""
    from .generate import conflicting_tools, named_tools, split_project
    from .workflow import matched_terms
    tools = named_tools()
    places = [(f"{job.get('position') or 'job'} at {job.get('company') or ''}".strip(), [line], [])
              for job in profile.get('experience') or [] for line in job.get('bullets') or []]
    places += [(name, points, stack) for name, stack, points in map(split_project, profile.get('projects') or [])]
    out = []
    for where, lines, stack in places:
        text = ' '.join(lines)
        if MIGRATION.search(text):
            continue
        clash = conflicting_tools([*stack, *matched_terms(tools, text)])
        if clash:
            out.append((where, clash))
    return out
