"""A line that names the work, or says what users do, told as the work itself: deterministic, so it is the same for every
model and for candidates' own text.

Candidates write "Report generation in Excel for the sales offices", "Report charts in Matplotlib" or "Students order a
token and the kitchen marks it ready". Left to a model, the first became "Reported sales performance" (another fact), the
second "Reported charts" (another verb) and the third stayed a fragment (unseen people, 25 Dec 2026). ``as_work`` opens such
a line with the verb it already holds ("Generated reports in Excel for the sales offices."), with the plain verb for making
the thing it names ("Created report charts in Matplotlib.") or with what the work made possible ("Enabled students to order
a token and the kitchen to mark it ready."). Every other word stays; a line it is not sure about is returned unchanged."""
import re

# The noun for an action and the past tense of that action ("Preparation of test cases" -> "Prepared test cases").
ACTIONS = {
    'administration': 'administered', 'analysis': 'analyzed', 'automation': 'automated', 'collection': 'collected',
    'configuration': 'configured', 'conversion': 'converted', 'creation': 'created', 'customisation': 'customised',
    'customization': 'customized', 'deployment': 'deployed', 'design': 'designed', 'development': 'developed',
    'documentation': 'documented', 'evaluation': 'evaluated', 'execution': 'executed', 'extraction': 'extracted',
    'generation': 'generated', 'implementation': 'implemented', 'installation': 'installed', 'integration': 'integrated',
    'maintenance': 'maintained', 'management': 'managed', 'migration': 'migrated', 'modification': 'modified',
    'optimisation': 'optimised', 'optimization': 'optimized', 'preparation': 'prepared', 'publication': 'published',
    'review': 'reviewed', 'transformation': 'transformed', 'validation': 'validated', 'verification': 'verified',
    'visualisation': 'visualised', 'visualization': 'visualized', 'cleaning': 'cleaned', 'debugging': 'debugged',
    'monitoring': 'monitored', 'scheduling': 'scheduled', 'testing': 'tested', 'troubleshooting': 'troubleshot',
    'tuning': 'tuned', 'handling': 'handled', 'modelling': 'modelled', 'modeling': 'modeled', 'setup': 'set up',
    'upgradation': 'upgraded'}
# Work named as a practice: "Performed database tuning" is right where "Tuned databases" would guess.
PRACTICES = {'analysis', 'cleaning', 'debugging', 'maintenance', 'monitoring', 'testing', 'troubleshooting', 'tuning', 'validation',
             'verification'}
# Nouns with a plural, and nouns without one, that such lines act on.
COUNTABLE = set('''report dashboard page screen form chart script query table view module component document invoice template
endpoint workflow pipeline notebook model schema build release server job ticket email notification letter certificate
estimate forecast schedule backup api test'''.split())
MASS = set('''data code content software hardware infrastructure payroll inventory information traffic feedback metadata
documentation storage billing'''.split())

# What a line may name as the thing made, with the plain verb for making it.
CREATED = set('''chart graph report dashboard diagram document guide template spreadsheet presentation wireframe mockup prototype
notebook dataset checklist'''.split())
WRITTEN = set('script query test case runbook macro procedure playbook'.split())
DEVELOPED = set('''app application website site portal system tool page screen form module component api endpoint service widget
chatbot bot game extension plugin library feature pipeline dag function microservice website'''.split())
DELIVERED = {'fix'}
DEVELOPED |= {'queue', 'consumer', 'producer', 'gateway', 'classifier', 'loader', 'importer'}
CREATED |= {'task', 'view'}
# Parts of a larger thing: "Search filters for nearby donors" -> "Added search filters for nearby donors".
ADDED = set('filter option bar mode alert rule check button menu notification reminder badge counter limit field'.split())
# Features told without an article: "Login with cookies" -> "Implemented login with cookies".
FEATURES = set('login signup sign-in sign-up authentication authorization registration pagination upload uploads caching'.split())
THINGS = CREATED | WRITTEN | DEVELOPED | DELIVERED | ADDED
# After "Search", "Filter" or "Check", only these make a name of it: "Filter options on the map", but "Filter noisy alerts in Grafana".
ON_SCREEN = set('filter option bar button menu mode field page form screen module feature api endpoint service component widget tool'.split())

PEOPLE = set('''users students patients customers sellers buyers admins administrators teachers doctors drivers members visitors
guests owners parents farmers players readers employees managers residents tenants volunteers donors shoppers passengers tutors
learners candidates recruiters applicants agents clients people librarians nurses vendors shopkeepers travellers travelers
riders hosts organisers organizers citizens voters authors viewers friends subscribers staff receptionists cashiers waiters
trainers mentors landlords pharmacists editors operators technicians supervisors teams'''.split())
# What people do in an application, beside the action verbs of resume_bot.language.
DOING = set('''accept add answer apply approve ask assign attend book borrow browse buy call cancel chat check choose click close comment
compare complete confirm create delete donate download draw edit enter exchange explore fill filter find follow get give join
keep learn like list listen log look make manage mark match message move open order pay pick plan play post prepare print publish
rate reject read receive record register remove rent reply report request reserve return review save scan schedule search see select
sell send set share show sign solve sort start stop submit swap switch take tag tap tell test track transfer type update
upload use view visit vote watch withdraw write'''.split())
SYSTEMS = set('''app application website site system bot chatbot script service tool dashboard page api function model pipeline
platform portal module program game extension plugin component screen form job workflow classifier'''.split())
# What a system does, beside those: "The model predicts crop yield".
SYSTEM_DOING = set('''alert calculate classify clean collect convert copy count detect display estimate fetch forecast generate
group handle highlight identify load monitor notify parse poll predict process rank recommend refresh remind resize rotate route
run serve store suggest summarise summarize sync translate turn validate verify warn'''.split())
PREPOSITIONS = 'in|with|using|on|for|from|to|via|through|across|between|by|of|at|into|under|over|during|per|before|after'
WORD = r"[A-Za-z0-9][\w/+#.&'-]*"


# First words of product names that open an ordinary phrase far more often ("Unit testing", "Mobile app").
EVERYDAY_FIRST = {'unit', 'mobile', 'web', 'test', 'data', 'event', 'live', 'cloud', 'visual', 'material', 'pull', 'load', 'app', 'push',
                  'service', 'services', 'custom', 'design', 'open', 'stream', 'auto', 'content', 'shared', 'user', 'power', 'security'} - {
                      'power'}


def _singular(word):
    word = word.casefold()
    if word.endswith('ies') and len(word) > 4:
        return word[:-3] + 'y'
    if word.endswith(('ches', 'shes', 'xes', 'sses')):
        return word[:-2]
    return word[:-1] if word.endswith('s') and not word.endswith('ss') else word


def _plural(word):
    return word[:-1] + 'ies' if word.endswith('y') and word[-2:-1] not in 'aeiou' else word + 's'


def _lower_first(text):
    """``text`` inside a sentence: a name or an acronym keeps its capitals ("SQL", "Power BI", "Jenkins")."""
    from .claims import vocabulary
    first = re.split(r'[\s,]', text, maxsplit=1)[0]
    products = {term.split()[0].casefold() for term in vocabulary() if term[:1].isupper()} - EVERYDAY_FIRST
    if re.search(r'[A-Z0-9]', first[1:]) or _singular(first) not in THINGS | COUNTABLE | MASS and first.casefold() in products:
        return text
    return text[:1].lower() + text[1:]


def _third_person(word, verbs):
    """The base form of "marks", "sends", "identifies" when it is one of ``verbs``; else None."""
    w = word.casefold()
    for cut, add in (('ies', 'y'), ('es', ''), ('s', '')):
        if w.endswith(cut) and w[:-len(cut)] + add in verbs:
            return w[:-len(cut)] + add
    return None


def _people_line(text):
    """"Students order a token and the kitchen marks it ready." -> "Enabled students to order a token and the kitchen to
    mark it ready."; None when the line is not surely about what people do."""
    from .language import BASE_VERBS
    verbs = DOING | BASE_VERBS
    match = re.match(r'(?:the\s+)?((?:registered|new|logged-in|signed-in|local|busy)\s+)?([a-z]+)\s+'
                     r'(?:(?:can|could|may)\s+)?(?:also\s+)?([a-z]+)\s+(?=\S)', text, re.IGNORECASE)
    if not match or match.group(2).casefold() not in PEOPLE or match.group(3) not in verbs:
        return None
    rest = text[match.end():]
    # "Customers order history page": a thing named after them, not something they do.
    named = re.split(r'\b(?:' + PREPOSITIONS + r'|and|that|which|when|where)\b|[,.]', rest)[0].split()
    if named and _singular(named[-1]) in THINGS and named[-1].casefold() == _singular(named[-1]) \
            and named[0].casefold() not in ('a', 'an', 'the', 'their', 'its', 'any', 'each', 'one'):
        return None
    broken = []

    def second(found):
        subject, verb = found.group(2), found.group(3)
        many = subject.split()[-1].casefold() in PEOPLE
        base = verb if many and verb in verbs else None if many else _third_person(verb, verbs)
        if base is None:
            # "and the waiting time": a second thing they see; "and the kitchen cooks": an action we cannot place.
            return found.group(0)
        return f'{found.group(1)}{subject} to {base}'

    rest = re.sub(r"(\b(?:and|while)\s+)((?:the\s+|an?\s+)?[a-z][a-z-]*)\s+([a-z]+)\b(?=\s+\S)", second, rest)
    if re.search(r'[.!?;]\s+\S', rest) or re.search(r',\s*(?:then|so|but)\b', rest):
        broken.append(rest)
    if broken:
        return None
    who = ' '.join(part.strip().lower() for part in (match.group(1), match.group(2)) if part)
    return f'Enabled {who} to {match.group(3)} {rest}'


def _system_line(text):
    """"The app sends reminders before a dose." -> "Developed an app that sends reminders before a dose."; else None."""
    from .language import BASE_VERBS
    match = re.match(r'(?:(?:the|a|an|this|our|my)\s+)?((?:' + WORD + r'\s+){0,3}?)([a-z]+)\s+(?:also\s+|then\s+)?([a-z]+s)\s+(?=\S)',
                     text, re.IGNORECASE)
    if not match or match.group(2).casefold() not in SYSTEMS \
            or not _third_person(match.group(3), DOING | SYSTEM_DOING | BASE_VERBS):
        return None
    before = match.group(1)
    articled = re.match(r'(?:the|a|an|this|our|my)\s', text, re.IGNORECASE)
    if not articled and before:
        return None  # "Login page loads ..." without an article reads as a list of names
    thing = _lower_first(before + match.group(2).lower())
    return f'Developed {_article(thing)} {thing} that {match.group(3)} {text[match.end():]}'


def _article(thing):
    first = thing.split()[0]
    if re.match(r'[A-Z]{2,}', first):
        return 'an' if first[0] in 'AEFHILMNORSX' else 'a'
    return 'an' if re.match(r'[aeiou]', first, re.IGNORECASE) and not re.match(r'(?:uni|use|user|eu|one)', first, re.IGNORECASE) \
        else 'a'


def _action_line(text):
    """"Development of login pages in React" -> "Developed login pages in React"; "Report generation in Excel" ->
    "Generated reports in Excel"; "Database tuning for the billing system" -> "Performed database tuning ..."; else None."""
    names = '|'.join(sorted(ACTIONS, key=len, reverse=True))
    match = re.match(r'(' + names + r')\s+of\s+(?=\S)', text, re.IGNORECASE)
    if match:
        verb = ACTIONS[match.group(1).casefold()]
        return verb[:1].upper() + verb[1:] + ' ' + text[match.end():]
    match = re.match(r'(' + names + r')\s+and\s+(' + names + r')\s+of\s+(?=\S)', text, re.IGNORECASE)
    if match:
        first, last = (ACTIONS[group.casefold()] for group in match.groups())
        return first[:1].upper() + first[1:] + f' and {last} ' + text[match.end():]
    match = re.match(r'((?:' + WORD + r'\s+){1,3}?)(' + names + r')(?=\s+(?:' + PREPOSITIONS + r'|and)\b)', text, re.IGNORECASE)
    if not match:
        return None  # nor "Exploratory Data Analysis", the name of a practice on its own
    thing, noun, rest = match.group(1).split(), match.group(2).casefold(), text[match.end():]
    if any(word.casefold() in ('and', 'or', 'the', 'a', 'an', 'of', 'to', 'for', 'with', 'in') for word in thing) or not _nouns(thing):
        return None
    head = thing[-1].casefold()
    joined = re.match(r'\s+and\b', rest, re.IGNORECASE)
    if head in COUNTABLE and not joined and noun != 'testing':
        thing[-1] = _plural(thing[-1])
    elif head not in MASS and _singular(head) not in COUNTABLE or joined or noun in ('testing', 'maintenance'):
        if noun not in PRACTICES and not joined:
            return None
        return 'Performed ' + _lower_first(text)
    verb = ACTIONS[noun]
    return verb[:1].upper() + verb[1:] + ' ' + _lower_first(' '.join(thing)) + rest


def _nouns(phrase):
    """No word of ``phrase`` is surely a verb: "Automated report", "Create login" and "Building the" are not names."""
    from .language import BASE_VERBS, NOT_VERBS_AT_START, is_past
    for index, word in enumerate(phrase):
        w = word.casefold()
        if is_past(w) or (index == 0 and w in BASE_VERBS and w not in NOT_VERBS_AT_START and w not in NOUNS_TOO):
            return False
        if index == 0 and w.endswith('ing') and w not in ('billing', 'booking', 'landing', 'pricing', 'shipping', 'onboarding', 'reporting',
                                                          'marketing', 'training', 'parking', 'ticketing', 'accounting', 'banking'):
            return False
    return True


# Base forms that are at least as often the first noun of a name: "Order management", "Query optimization", "Load testing".
NOUNS_TOO = {'load', 'order', 'schedule', 'code', 'access', 'control', 'cost', 'data', 'document', 'market', 'package', 'script',
             'source', 'track', 'version', 'edit', 'store', 'filter', 'form', 'structure', 'upgrade', 'balance'}


def _thing_line(text):
    """"Report charts in Matplotlib" -> "Created report charts in Matplotlib"; "Order management module in Angular" ->
    "Developed an order management module in Angular"; None when the line does not open with a thing that is made."""
    phrase = re.split(r'\s+(?=(?:' + PREPOSITIONS + r'|that|which|where)\b)|(?=[.,;:(])', text.strip(), maxsplit=1)[0].split()
    if not 1 <= len(phrase) <= 6 or not all(re.fullmatch(WORD, word) for word in phrase):
        return None
    if phrase[-1].casefold() in FEATURES and len(phrase) < len(text.split()) and _nouns(phrase) \
            and not any(w.casefold() in PEOPLE | {'a', 'an', 'the', 'of', 'and', 'or'} for w in phrase) \
            and not re.search(r'\b(?:is|are|was|were|has|have|can)\b', text):
        return f'Implemented {_lower_first(text.strip())}'
    if len(phrase) < 2:
        return None
    article = phrase[0].casefold() in ('a', 'an', 'the')
    body = phrase[1:] if article else phrase
    head = body[-1].casefold() if body else ''
    single = _singular(head)
    if single not in THINGS or len(body) < 2 or not _nouns(body) or any(w.casefold() in PEOPLE for w in body[:1]):
        return None
    if body[0].casefold() in ('filter', 'search', 'check', 'limit', 'alert', 'monitor') and (len(body) > 2 or single not in ON_SCREEN) \
            and (body[0].casefold(), single) != ('alert', 'rule'):
        return None
    if any(w.casefold() in ('of', 'and', 'or') for w in body[:1]) or re.search(r'\b(?:is|are|was|were|has|have)\b', text):
        return None
    verb = ('Created' if single in CREATED else 'Wrote' if single in WRITTEN else 'Delivered' if single in DELIVERED else
            'Added' if single in ADDED else 'Developed')
    from .claims import vocabulary
    if ' '.join(phrase).casefold() in {term.casefold() for term in vocabulary()} or phrase == text.rstrip('.').split() and len(
            re.findall(r'[A-Z]', ''.join(word[0] for word in phrase))) == len(phrase):
        return None  # "Amazon Web Services": a product's name, or a title, says nothing was made
    if article:
        return f'{verb} {text.strip()[:1].lower()}{text.strip()[1:]}'
    line = _lower_first(text.strip())
    return f'{verb} {line}' if head != single else f'{verb} {_article(line)} {line}'


# "Report charts", "Test reports": the noun reading of a word that can also open a line as its verb.
THING_AFTER = (r'(?:charts?|graphs?|dashboards?|pages?|screens?|templates?|layouts?|scripts?|forms?|modules?|components?|apis?|endpoints?|'
               r'portals?|tools?|apps?|widgets?|services?|documents?|diagrams?|notebooks?|features?)')
NAMED_THING = re.compile(r'^\W*(?:report|process|log|map|record|index|tag|plan|score|support|release|profile|query|export|import)\s+'
                         + THING_AFTER + r'\s*(?:(?:' + PREPOSITIONS + r'|that|which)\b|[.,;]|$)', re.IGNORECASE)


def names_a_thing(text):
    """The line opens with a name whose first word could be read as its verb: "Report charts in Matplotlib" (but "Test login
    pages" and "Export the reports" are work told in the present tense)."""
    return bool(NAMED_THING.match(str(text or '')))


def _doing_line(text):
    """"Creating dashboards for the HR team" -> "Created dashboards for the HR team"; "Responsible for writing and running the
    API tests" -> "Wrote and ran the API tests". Only when every action of the line can be told; else None."""
    from .language import LATER_VERBS, base_of, past
    duty = re.match(r'(?:(?:was\s+|am\s+|is\s+)?responsible\s+for|duties\s+included?|in\s+charge\s+of)\s+(?:the\s+)?', text, re.IGNORECASE)
    rest = text[duty.end():] if duty else text
    match = re.match(r'([A-Za-z]+ing)(?:(\s+and\s+|,\s*(?:and\s+)?)([a-z]+ing))?\s+(?=[\w(])', rest)
    if not match:
        told = _action_line(rest) if duty else None
        return told
    first, link, last = match.groups()
    bases = [base_of(word) for word in (first, last) if word]
    if None in bases or not duty and bases[0] not in LATER_VERBS:
        return None  # "Training sessions for new staff", "Building maintenance"
    after = rest[match.end():]
    if re.match(r'of\b', after) or re.search(r'(?:,|\band)\s+[a-z]+ing\s+\w', after):
        return None
    told = past(bases[0].capitalize()) + ((' and ' if 'and' in link else ', ') + past(bases[1]) if last else '')
    return told + ' ' + after


def as_work(line):
    """``line`` as a statement of the work done (see the module), or unchanged. Idempotent; a line that already opens with an
    action verb is never touched."""
    from .language import NOUN_OPENING, opening_form, words
    text = ' '.join(str(line or '').split())
    if len(words(text)) < 3:
        return text
    if not (NOUN_OPENING.match(text) or names_a_thing(text)) and opening_form(text) is not None:
        return text
    for rule in (_people_line, _system_line, _doing_line, _action_line, _thing_line):
        told = rule(text)
        if told:
            return told if told[-1] in '.!?' else told + '.'
    return text
