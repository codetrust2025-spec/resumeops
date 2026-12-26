"""What an AI-drafted line really says, checked the same way for every model.

Three faults of lines that are correct English and name only the right tools, all seen in benchmarks (Dec 2026):

* an empty purpose: "..., for data access", "to ensure functionality", "contributing to team knowledge". It is cut
  (``without_empty_purpose``): the work before it stays, and what the purpose was about stays with it ("to ensure the
  integrity of loan records" is "for loan records").
* no work at all: "Integrated Matplotlib APIs.", "Implemented C# and .NET best practices." It is refused (``says_nothing``).
* an invented subject: "to predict customer churn" for a candidate who never said what their models were about. It is
  refused (``invented_subject``): what a system, a report or a data set was about is the candidate's to say.

Only AI drafts are judged here, never the candidate's own words."""
import re

# Words that name no thing a recruiter could ask about. A purpose made only of them is empty.
EMPTY = set('''
a an the and or of in on at by with for to as from into across between within through per its their our all any each every more most
ensure ensuring maintain maintaining provide providing support supporting facilitate facilitating streamline streamlining enable
enabling allow allowing simplify simplifying manage managing handle handling guarantee deliver delivering drive meet meeting met promote
foster contribute contributing help helping keep keeping track resolve identify address make making achieve follow following
consistent consistency consistently quality reliable reliability reliably robust robustness integrity stable stability accurate accuracy
accurately correct correctness correctly functional functionality functionalities function functions functioning performance behavior
behaviour smooth timely secure securely security safe safety efficient efficiency effective effectiveness maintainable maintainability
scalable scalability usability modular modularity clean clear proper properly easy easier better good best high
user users experience experiences interface system systems service services application applications app apps web software platform platforms
process processes processing operation operations operational workflow workflows development developments management maintenance use
usage usability purpose purposes need needs requirement requirements task tasks data information content storage access insight insights
analysis analytics analytical reporting real-time realtime update updates modern responsive dynamic interactive
backend back-end frontend front-end project projects new various multiple different several other key critical important overall
feature features environment environments team teams knowledge technical excellence standard standards practice practices
decision decisions decision-making collaboration communication issue issues problem problems solution solutions structure structured
architecture microservices compatibility flexibility productivity teamwork organization organisation health
availability disaster recovery fault tolerance resilience uptime
handles edge cases works working behaves runs running expected intended control resource resources delivery that
privacy protection sensitive handled processed cohesive comprehensive uniform seamless seamlessly valid compliance compliant uninterrupted through
persistence retrieval proactive proactively prompt promptly regularly rapid rapidly quick quickly faster transparent complex exchange scaling intuitive
identifying resolving addressing detection troubleshooting debugging
'''.split())
# With one of these, a purpose of plain words is praise: "for consistent deployment", "for faster test execution".
_PRAISE = re.compile(r'\b(?:consistent|consistency|reliable|reliability|efficient|efficiency|faster|quick(?:er)?|rapid|smooth\w*|seamless\w*|robust|scalable|'
                     r'scalability|maintainab\w+|transparent|better|easy|easier|optimal|stable|stability|effective|accurate|repeatable|'
                     r'intuitive|proactive\w*|prompt\w*|timely|high|clean|proper\w*|flexib\w+)\b', re.IGNORECASE)
PURPOSE = re.compile(
    r'(?:,?\s+and|,)?\s+(?:to\s+(?:ensure|maintain|provide|support|streamline|facilitate|enable|allow|simplify|guarantee|promote|deliver|'
    r'drive|meet|achieve|help)|for|(?:thereby\s+|thus\s+)?(?:ensuring|contributing\s+to|supporting|enabling|facilitating|allowing|'
    r'maintaining|providing|streamlining|promoting|fostering|following|driving|meeting)|(?<=,\s)(?:identifying|addressing|resolving|troubleshooting|automating|'
    r'monitoring|managing)(?:\s+and\s+(?:addressing|resolving|fixing))?)\s+(?P<what>[^,.;]+)\.$', re.IGNORECASE)
# A benefit told after the work: nobody measured it, whatever it is said of ("..., simplifying code structure").
_BENEFIT = re.compile(r',?\s+(?:and\s+|thereby\s+|thus\s+)?(?:simplifying|improving|enhancing|centrali[sz]ing|optimi[sz]ing|boosting|strengthening|'
                      r'easing|speeding\s+up|increasing|reducing|minimi[sz]ing|maximi[sz]ing|accelerating)\s+[^,.;]+\.$', re.IGNORECASE)
# "to ensure ..." with something real in it: a quality of a thing ("the reliability of payment APIs") or an empty sentence
# about it ("log data was handled securely").
_ENSURE = re.compile(r'(?P<and>,?\s+and)?,?\s+(?:to\s+)?(?:ensur(?:e|ing)|guarantee(?:ing)?|maintain(?:ing)?|'
                     r'streamlin(?:e|ing)|support(?:ing)?)\s+(?:that\s+)?(?P<what>(?:[^,.;]|\.(?=\w))+)\.$', re.IGNORECASE)
_OF = re.compile(r'\s+(?P<word>of|for|in|across|between|within|throughout|before|after|during)\s+', re.IGNORECASE)
_STATE = re.compile(r'\s+(?:is|are|was|were|be|being|remains?|remained|functions?|functioned|works?|worked|behaves?|behaved|runs?|ran|meets?|met)(?:\s+(?P<how>.+))?$',
                    re.IGNORECASE)
_WORD = re.compile(r"[A-Za-z][A-Za-z0-9+#./'-]*")
LEAST_LEFT = 5  # the same once praise is cut: "Implemented Hilt for dependency injection."
MIN_LEFT = 6  # words a line keeps: a shorter one is no longer a sentence about work
# Said of any work by anyone: the words of a job advertisement or of the drafting prompt itself.
STOCK = re.compile(
    r'\b(?:(?:industry\s+|coding\s+)?best\s+practices|technical\s+(?:decisions?|excellence|guidance|standards?|expertise|solutions)|'
    r'design\s+decisions\s+and\s+standards|incident\s+follow-up|team\s+(?:knowledge|standards)|agile\s+methodolog\w+|'
    r'(?:clean|quality|maintainable)\s+code|production[- ]read(?:y|iness)|(?:thorough|extensive|comprehensive)\s+(?:\w+\s+)?test(?:s|ing)|user[- ]friendly|modern\s+(?:design|look|ui)|'
    r'high(?:ly)?[- ]availab\w+|day-to-day|cross-functional|(?<!to-)end\s+users?|stakeholder\s+(?:needs|requirements)|business\s+(?:needs|requirements|goals|value))\b',
    re.IGNORECASE)
_PRACTICES = re.compile(r'\s+(?:on|in)\s+(?:the\s+)?(?:industry\s+|coding\s+)?best\s+practices\s+(?:for|in|of|on|with|when\s+using)\s+', re.IGNORECASE)
# Left hanging once its purpose is cut: "..., preparing it for analysis", "..., transforming raw data into a usable format".
_HANGING = re.compile(r'(?:,\s*(?:and\s+)?\w+ing\s+(?:it|them|(?:raw\s+|the\s+)?data)(?:\s+into\s+(?:an?\s+)?(?:usable|structured|clean|suitable)\s+'
                      r'(?:format|form))?|\s+and\s+\w+\s+(?:it|them))\.$', re.IGNORECASE)
_FOLLOWING = re.compile(r',?\s+(?:following|applying|adhering\s+to|according\s+to|in\s+line\s+with|using|with)\s+(?:the\s+)?(?:industry\s+|coding\s+)?'
                        r'(?:best\s+practices|(?:coding|team|industry)\s+standards)\b(?:\s+(?:for|in)\s+[^,.;]+)?|'
                        r',?\s+(?:to\s+ensure|ensuring|maintaining|enforcing)\s+(?:the\s+)?(?:adherence\s+to|compliance\s+with|consistency\s+with)?\s*'
                        r'[^,;]*?\b(?:standards|best\s+practices|guidelines|conventions)(?=[,.;])', re.IGNORECASE)


# What users do is a subject of its own ("analytics on user behavior"), however plain the words.
_BEHAVIOUR = re.compile(r'\buser\s+(?:behaviou?r|activity|journeys?)\b', re.IGNORECASE)


def _empty(text):
    if _BEHAVIOUR.search(text):
        return False
    words = [w.casefold().strip(".'") for w in _WORD.findall(text)]
    return bool(words) and all(w in EMPTY for w in words)


# Of what is only "ensured": the thing itself says nothing either ("code quality", "the model's robustness", "test reliability").
ENSURED = set('''correct correctness complete completeness initial basic generalizability generalisability generalization component
method methods layer accessible authorization predictions intervention resolution alerts cross-browser response responses robust growth interaction ongoing optimal coverage ui adhere adhering document
error-free issue-free working interactions elements consistent visual design designs
manipulation fetching flow flows'''.split())
# "to ensure invoice processing accuracy and reliability": the thing, then only qualities of it.
_QUALITY = re.compile(r'^(?P<thing>.+?)(?:,?\s+(?:and\s+)?(?:accuracy|reliability|quality|performance|consistency|stability|correctness|robustness|'
                      r'compatibility|security|efficiency|(?<!referential )integrity))+$', re.IGNORECASE)
_AND_PREVENT = re.compile(r'\b(?P<to>to\s+)ensure\s+(?P<what>[^,.;]+?),?\s+and\s+(?=(?:prevent|protect|avoid|block|catch|detect)\s)', re.IGNORECASE)
# "ensuring seamless data exchange with the warehouse": a promise, whatever it is made about.
_PROMISE = re.compile(r',?\s+(?:and\s+)?(?:to\s+(?:ensure|enable|provide|allow|facilitate|deliver|support)|ensuring|enabling|providing|allowing|facilitating|'
                      r'delivering|supporting)\s+(?:an?\s+)?(?:\w+\s+and\s+)?(?:seamless|smooth|timely|efficient|optimal|effortless|hassle-free|fast|quick|proper|easy)\s+[^.;]+\.$',
                      re.IGNORECASE)
# How well it was done, told of any work: "in a structured way".
_MANNER = re.compile(r'\s+in\s+an?\s+(?:structured|clean|clear|organi[sz]ed|systematic|consistent|efficient|effective|secure|proper|professional|user-friendly)\s+'
                     r'(?:way|manner|fashion|format)(?=[,.]|$)', re.IGNORECASE)
# "to ensure accurate search results": what it was for, under an adjective that nobody measured.
_JUDGED = (r'(?:consistent|reliable|accurate|secure|smooth|efficient|stable|correct|proper|fast(?:er)?|timely|high-quality|seamless|safe|robust|clean|'
           r'effective|optimal|quick(?:er)?|uniform|better|dependable|error-free|repeatable|reproducible)')
_OF_ANYTHING = re.compile(r'(?:quality|performance|behaviou?r|operations?|functionality|experiences?|data flow)\b', re.IGNORECASE)
_AND_BETTER = re.compile(r'\s+and\s+(?:reduc|improv|increas|minimi|enhanc|speed|boost|cut)', re.IGNORECASE)
_JUDGED_THING = re.compile(r'^' + _JUDGED + r'(?:(?:\s*,\s*|\s+and\s+|\s*,\s*and\s+)' + _JUDGED + r')*\s+(?P<thing>[^,;]+)$', re.IGNORECASE)
# "in a new component", "for a new microservice": a place anyone could name.
_NEW_PART = re.compile(r'\s+(?:in|for|on|of|to|within)\s+(?:a|an|the)\s+new\s+(?:component|feature|module|micro-?service|service|functionality|project|'
                       r'application|app|system|tool|page|screen)s?(?=[,.;]|$)', re.IGNORECASE)
_WHEN = re.compile(r'\s+(?:before|after|during)\s+.+$', re.IGNORECASE)


def _hollow(text):
    words = [re.sub(r"'s$", '', w.casefold().strip('.')) for w in _WORD.findall(text)]
    return bool(words) and all(w in EMPTY or w in PLAIN or w in ENSURED for w in words)


# "for faster feedback" is praise; in "for consistent API testing across staging environments" only the adjective is.
_PRAISED = re.compile(r'\s+for\s+(?:(?:more|a|an)\s+)?(?:consistent(?!\s+hashing)|reliable|efficient|faster|better|eas(?:y|ier)|smooth(?:er)?|quick(?:er)?|rapid|'
                      r'seamless|clean(?:er)?|optimal)(?:\s+and\s+(?:more\s+)?\w+(?=\s+\w))?\s+(?P<what>(?!and\b|or\b)[^,.;]+)\.$', re.IGNORECASE)
_PRAISED_THING = set('''execution feedback styling style layout layouts release releases appearance look rendering delivery environments states runs iteration
access lookup lookups loading reading readability reuse triage'''.split())


def _without_praise(line):
    match = _PRAISED.search(line)
    if not match:
        return line
    what = match.group('what')
    head = re.split(r'\s+(?:across|between|in|on|of|during|over|with)\s+', what)[0]
    words = [w.casefold() for w in _WORD.findall(head)]
    if head == what and len(words) == 1 or re.search(r'\b(?:improved|reduced|optimi[sz]ed|better|performance|speed)\b', what, re.IGNORECASE):
        return line[:match.start()].rstrip(' ,;') + '.'
    if all(w in EMPTY or w in PLAIN or w in ENSURED or w in _PRAISED_THING for w in words) and 'api' not in words and 'apis' not in words:
        return line[:match.start()].rstrip(' ,;') + '.'
    return f'{line[:match.start()]} for {what}.'


def _without_ensuring(line):
    """``line`` without a closing "to ensure ..." that only names a quality, or None when it says something."""
    match = _ENSURE.search(line)
    if not match or not line[:match.start()].strip():
        return None
    left, what = line[:match.start()].rstrip(' ,;'), match.group('what')
    when = _WHEN.search(what)
    if re.search(r'streamlin(?:e|ing)\s+(?:that\s+)?$', line[:match.start('what')], re.IGNORECASE):
        return left + '.'  # a benefit nobody measured, whatever it is said of
    state = _STATE.search(_WHEN.sub('', what))
    if state and _hollow(state.group('how') or 'correct'):
        return left + (when.group(0) if when and not match.group('and') and not _hollow(when.group(0)) else '') + '.'
    for of in _OF.finditer(what):
        if not _hollow(what[:of.start()]):
            return None  # it names a thing of its own: "to ensure test coverage of ..."
        about, word = what[of.end():], of.group('word').casefold()
        if _hollow(about) or match.group('and'):
            return left + '.'
        word = 'for' if word == 'of' else word
        # A second "for" (or "in") would tie the thing to the wrong word.
        return left + '.' if re.search(rf'\b{word}\b', left, re.IGNORECASE) else f'{left} {word} {about}.'
    if _hollow(what):
        return left + '.'
    judged = _JUDGED_THING.match(what)
    if judged and not re.search(r'\bto\b|\bthat\b|\bis\b|\bare\b', judged.group('thing')):
        thing = judged.group('thing')
        if _AND_BETTER.search(thing) or _OF_ANYTHING.match(thing):
            return left + '.'
        if re.match(r'and\b|or\b', thing):
            return None
        said = {w.casefold()[:6] for w in _WORD.findall(left)}
        nothing = len(thing.split()) == 1 or all(w.casefold()[:6] in said for w in _WORD.findall(thing)) or _hollow(thing)
        return left + ('.' if nothing or match.group('and') or re.search(r'\bfor\b', left) else f' for {thing}.')
    quality = _QUALITY.match(what)
    if not quality:
        return None
    return left + ('.' if match.group('and') or re.search(r'\bfor\b', left) else f" for {quality.group('thing')}.")


_CUT = re.compile(r'\b(?:and|or|to|for|with|of|by|using|the|a|an|while|in|on|from|that|as|into|at|than|via|when|its|their)\.$', re.IGNORECASE)


def _shorter(cut, told, least=MIN_LEFT):
    """``cut`` when it is still a whole sentence of at least ``least`` words, else ``told``."""
    return cut if cut and len(cut.split()) >= least and not _CUT.search(cut) else told


def without_empty_purpose(line):
    """An AI line without a closing purpose that says nothing, and without "best practices"; the line as it is when
    too little would be left of it."""
    told = _PRACTICES.sub(' on ', str(line).strip())
    told = _shorter(_MANNER.sub('', told), told)
    told = _shorter(_NEW_PART.sub('', told), told, LEAST_LEFT)
    told = _shorter(_FOLLOWING.sub('', told), told)
    told = _AND_PREVENT.sub(lambda m: m.group('to') if _hollow(m.group('what')) else m.group(0), told)
    told = _shorter(_BENEFIT.sub('.', told), told, LEAST_LEFT)
    promised = _ENSURE.search(told)
    told = _shorter(_without_ensuring(told), told, LEAST_LEFT if promised and _JUDGED_THING.match(promised.group('what')) else MIN_LEFT)
    told = _shorter(_PROMISE.sub('.', told), told, LEAST_LEFT)
    told = _shorter(_without_praise(told), told, LEAST_LEFT)
    while True:
        told = _shorter(_HANGING.sub('.', told), told)
        match = PURPOSE.search(told)
        # "for" may stand inside the clause: the last one that is empty is cut first.
        while match and not (_empty(match.group('what')) or _hollow(match.group('what')) and _PRAISE.search(match.group('what'))):
            match = PURPOSE.search(told, match.start() + 1)
        left = _shorter(told[:match.start()].rstrip(' ,;') + '.', told) if match else told
        if left == told:
            return told
        told = left


def _own_words(line, tools):
    """The words of ``line`` that say something: without its verb, its tools and the words anyone could write."""
    from .generate import matched_terms
    text = str(line)
    for tool in sorted(matched_terms(tools, text), key=len, reverse=True):
        text = re.sub(r'(?<!\w)' + re.escape(tool) + r'(?!\w)', ' ', text, flags=re.IGNORECASE)
    words = [w.casefold().strip(".'") for w in _WORD.findall(text)][1:]
    return [w for w in words if w not in EMPTY and w not in PLAIN]


# Work in general: with nothing beside it, the line says only that a developer developed.
PLAIN = set('''
using used via based build builds built building test tests tested testing deploy deployed deployment deployments run running set setup up
implement implemented implementing design designed develop developed developing create created creating integrate integrated
integrating integration integrations configure configured configuration configurations automate automated automating automation monitor
monitored monitoring write wrote review reviewed optimize optimise merged code codebase coding script scripts tool tools
library libraries framework frameworks api apis restful rest component components module modules container containers
server servers cloud infrastructure network database databases pipeline pipelines model models dashboards dashboard visualization
visualizations visualisation report reports result results language programming technology technologies cluster clusters node nodes instance instances conducted performed
check checks checked checking validation validate validated validations business logic error errors handling existing internal external collaborated collaborate
technique techniques method methods approach concept concepts principles pattern patterns object-oriented
'''.split())


_ABOUT = re.compile(r'\b(?:for|of|on|in|cover(?:ing|s)?|that|against)\s+(.+?)(?=\s+(?:using|with|in|via)\b|[,;]|\.?$)', re.IGNORECASE)


def names_only_tools(line, tools):
    """Whether an AI line is short of a subject and nothing worse: no stock phrase, no quality it was "to ensure"."""
    return not STOCK.search(line) and _without_ensuring(line) is None and not _own_words(line, tools)


# Moving a system from one tool to another is work that needs no other subject: "Migrated the app from Java to Kotlin."
_MOVED = re.compile(r'^(?:Migrated|Moved|Ported|Converted|Upgraded|Rewrote|Replaced)\b.*\b(?:from\b.*\bto|to|with)\s', re.IGNORECASE)


def says_nothing(line, tools):
    """Why an AI line cannot be offered although it is well formed, or None."""
    stock = STOCK.search(line)
    if stock:
        return f'say what was done instead of "{stock.group(0)}"'
    if _MOVED.search(line):
        return None
    bare = _without_ensuring(line)
    own = _own_words(bare or line, tools)
    about = any(not _empty(told) for told in _ABOUT.findall(bare or line))
    if not own or set(own) <= {'unit', 'end-to-end'} and not about:  # "Automated unit tests with Jest."
        return 'name the part of the work: the screen, table, endpoint, check, job or file it was about, not only the tool'
    if bare and len(bare.split()) < MIN_LEFT:
        return 'leave out what it was "to ensure": say which part of the work was done, and how'
    return None


# What systems are about. A group is one subject: a candidate who writes "invoices" may be offered a line on billing.
SUBJECTS = {name: re.compile(r'\b(?:' + words + r')\b', re.IGNORECASE) for name, words in {
    'customers': r'(?:customers?|clients?(?!-)|buyers?|shoppers?)(?!\s+(?:side|library|libraries|certificates?|apps?|requests?))',
    'churn': r'churn\w*|retention\s+of\s+\w+', 'segments': r'segment(?:s|ation|ed|ing)?',
    'sales': r'sales|revenue|deals|leads', 'marketing': r'marketing|campaigns?|advert\w*|promotions?',
    'finance': r'financ\w+|account(?:ing|ancy)|budget\w*|bank\w*|transactions?(?=\s+(?:data|records?|amounts?|history|fraud))|fraud\w*|credit|'
               r'loans?|lending|mortgages?|trading|invest\w+|stock\s+(?:price|market)s?|expenses?',
    'payments': r'payments?|billing|invoic\w+|refunds?|checkout|cart', 'insurance': r'insurance|claims?|polic(?:y|ies)holders?',
    'orders': r'(?:customer|product|purchase|food|online)\s+orders?|order\s+(?:history|data|details|processing|placement|tracking|management|status)|orders',
    'products': r'products?(?!\s+(?:owners?|teams?|managers?|backlog))|catalogu?es?|inventor(?:y|ies)|stock\s+(?:levels?|updates?|counts?)|e-?commerce|retail|pric(?:es?|ing)',
    'bookings': r'bookings?|reservations?|hotels?|flights?|travel\w*|tourism|trips?|tickets?(?=\s+(?:booking|sales))|appointments?',
    'staff': r'employees?|payroll|attendance|leave\s+(?:requests?|management)|recruit\w*|human\s+resources|hiring|job\s+applicants?',
    'health': r'patients?|hospitals?|medical|clinic\w*|health\s?care|doctors?|disease\w*|diagnos(?:is|es)(?=\s+(?:data|of))',
    'education': r'students?|courses?|schools?|teachers?|exams?|universit\w+|e-?learning|quiz\w*|tutors?',
    'logistics': r'shipments?|shipping|deliver(?:y|ies)\s+(?:routes?|times?|status)|logistics|couriers?|fleets?|parcels?|suppliers?|vendors?',
    'property': r'house\s+prices?|housing|property\s+(?:listings?|prices?)|real\s+estate|tenants?(?!\s+isolation)|rentals?',
    'media': r'movies?|music|songs?|news|articles?|blogs?|social\s+media|tweets?|posts?(?=\s+(?:feed|and\s+comments))|comments|videos?',
    'food': r'restaurants?|menus?(?=\s+items)|recipes?|meals?', 'farming': r'agricultur\w+|crops?|farm\w*|soil|livestock',
    'environment': r'weather|climate|energy|electricity|sensors?|traffic\s+(?:data|flow|sensors?)|pollution',
    'library': r'librar(?:y|ies)\s+(?:books?|members?|loans?)|books?', 'reviews': r'sentiment|(?:product|customer|movie)\s+reviews?|feedback(?=\s+(?:data|text|forms?))',
    'recommendations': r'recommend(?:ation|er)\w*|personali[sz]\w+', 'forecasts': r'demand\s+forecast\w*|sales\s+forecast\w*|future\s+\w+\s+trends?',
    'onboarding': r'onboarding|registrations?|sign-?ups?|enrol\w+', 'support': r'support\s+tickets?|complaints?|call\s+cent(?:er|re)s?|help\s?desk',
    'sports': r'sports?|matches|players?|games?', 'events': r'event\s+(?:registration|tickets?|venues?)|venues?', 'chat': r'chat(?:s|bots?)?|instant\s+messag\w+',
    'images': r'faces?|facial|images?(?!\s*(?:builds?|tags?|scan\w*|registry|registries|pull|layers?|versions?|sizes?|updates?))|photos?',
    'tasks': r'to-?do(?:\s+(?:lists?|apps?|items?))|task\s+(?:lists?|creation|management|entries|items?)',
}.items()}


_IMAGES = re.compile(r'\b(?:docker|container|base|application|service)\s+images?\b', re.IGNORECASE)
_LIVE = re.compile(r'\s*\bin\s+real[- ]time(?=[,.;]|$|\s+(?:using|with|via|through|by|from|to|for|on|across|and|as|at|when|while|into)\b)|'
                   r'\breal[- ]time\s+(?=\w)', re.IGNORECASE)
_STREAMS = re.compile(r'\b(?:real[- ]time|stream\w*|kafka|kinesis|pub/sub|flink|web\s?sockets?|socket\.io|signalr|event\s+hubs?|live|push\s+notifications?)\b',
                      re.IGNORECASE)


_HOW_WELL = re.compile(r'\s+(?:(?:and\s+)?(?:securely|efficiently|effectively|seamlessly|smoothly|promptly|properly|successfully|reliably|easily|'
                       r'accurately|consistently|quickly|correctly))+(?=\s*(?:[,.;]|$))', re.IGNORECASE)


def without_empty_adverb(line, stated=()):
    """``line`` without a closing "securely" or "efficiently" the candidate (``stated``) never spoke of: "Implemented the data model to
    store poll data securely" claims a security nobody told."""
    match = _HOW_WELL.search(line)
    if not match or any(match.group(0).split()[-1].casefold()[:6] in str(item).casefold() for item in stated):
        return line
    told = _HOW_WELL.sub('', line)
    return told if len(told.split()) >= 5 else line


def without_live_claim(line, stated):
    """``line`` without "real-time", unless the candidate works with streams or says so: "displaying real-time data from
    MongoDB" claims more than a page that reads a database."""
    if not _LIVE.search(line) or _STREAMS.search(re.sub(r'\breal[- ]time\b', '', line, flags=re.IGNORECASE)) \
            or _STREAMS.search(' '.join(str(item) for item in stated)):
        return line
    told = ' '.join(_LIVE.sub('', line).split())
    told = re.sub(r'\b([Aa]) (?=[aeio]\w)', r'\1n ', told)  # "a real-time application"
    return told[:1].upper() + told[1:]


def invented_subject(line, stated):
    """The word of ``line`` that names a subject the candidate's own words (``stated``: a list of texts) do not, or ''."""
    known, line = ' '.join(str(item) for item in stated), _IMAGES.sub(' ', line)  # a Docker image is no picture
    for pattern in SUBJECTS.values():
        match = pattern.search(line)
        if match and not pattern.search(known):
            return match.group(0)
    return ''
