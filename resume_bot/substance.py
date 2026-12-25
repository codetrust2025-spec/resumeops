"""What an AI-drafted line really says, checked the same way for every model.

Three faults of lines that are correct English and name only the right tools, all seen in benchmarks (Dec 2026):

* an empty purpose: "..., for data access", "to ensure functionality", "contributing to team knowledge". It is cut
  (``without_empty_purpose``): the work before it stays.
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
'''.split())
PURPOSE = re.compile(
    r'(?:,?\s+and|,)?\s+(?:to\s+(?:ensure|maintain|provide|support|streamline|facilitate|enable|allow|simplify|guarantee|promote|deliver|'
    r'drive|meet|achieve|help)|for|(?:thereby\s+|thus\s+)?(?:ensuring|contributing\s+to|supporting|enabling|facilitating|allowing|'
    r'maintaining|providing|streamlining|promoting|fostering|following|driving|meeting))\s+(?P<what>[^,.;]+)\.$', re.IGNORECASE)
_WORD = re.compile(r"[A-Za-z][A-Za-z0-9+#./'-]*")
MIN_LEFT = 6  # words a line keeps: a shorter one is no longer a sentence about work
# Said of any work by anyone: the words of a job advertisement or of the drafting prompt itself.
STOCK = re.compile(
    r'\b(?:(?:industry\s+|coding\s+)?best\s+practices|technical\s+(?:decisions?|excellence|guidance|standards?|expertise|solutions)|'
    r'design\s+decisions\s+and\s+standards|incident\s+follow-up|team\s+(?:knowledge|standards)|agile\s+methodolog\w+|'
    r'(?:clean|quality|maintainable)\s+code|user[- ]friendly|modern\s+(?:design|look|ui)|'
    r'high(?:ly)?[- ]availab\w+|day-to-day|cross-functional|(?<!to-)end\s+users?|stakeholder\s+(?:needs|requirements)|business\s+(?:needs|requirements|goals|value))\b',
    re.IGNORECASE)
_PRACTICES = re.compile(r'\s+(?:on|in)\s+(?:the\s+)?(?:industry\s+|coding\s+)?best\s+practices\s+(?:for|in|of|on|with|when\s+using)\s+', re.IGNORECASE)
# Left hanging once its purpose is cut: "..., preparing it for analysis", "..., transforming raw data into a usable format".
_HANGING = re.compile(r'(?:,\s*(?:and\s+)?\w+ing\s+(?:it|them|(?:raw\s+|the\s+)?data)(?:\s+into\s+(?:an?\s+)?(?:usable|structured|clean|suitable)\s+'
                      r'(?:format|form))?|\s+and\s+\w+\s+(?:it|them))\.$', re.IGNORECASE)
_FOLLOWING = re.compile(r',?\s+(?:following|applying|adhering\s+to|according\s+to|in\s+line\s+with|using|with)\s+(?:the\s+)?(?:industry\s+|coding\s+)?'
                        r'(?:best\s+practices|(?:coding|team|industry)\s+standards)\b(?:\s+(?:for|in)\s+[^,.;]+)?', re.IGNORECASE)


def _empty(text):
    words = [w.casefold().strip(".'") for w in _WORD.findall(text)]
    return bool(words) and all(w in EMPTY for w in words)


def without_empty_purpose(line):
    """An AI line without a closing purpose that says nothing, and without "best practices"; the line as it is when
    too little would be left of it."""
    told = _PRACTICES.sub(' on ', str(line).strip())
    shorter = _FOLLOWING.sub('', told)
    told = shorter if len(shorter.split()) >= MIN_LEFT else told
    while True:
        bare = _HANGING.sub('.', told)
        told = bare if len(bare.split()) >= MIN_LEFT else told
        match = PURPOSE.search(told)
        # "for" may stand inside the clause: the last one that is empty is cut first.
        while match and not _empty(match.group('what')):
            match = PURPOSE.search(told, match.start() + 1)
        if not match:
            return told
        left = told[:match.start()].rstrip(' ,;') + '.'
        if len(left.split()) < MIN_LEFT or re.search(r'\b(?:and|or|to|for|with|of|by|using|the|a)\.$', left):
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
monitored monitoring write wrote review reviewed optimize optimise code codebase coding script scripts tool tools
library libraries framework frameworks api apis restful rest component components module modules container containers
server servers cloud infrastructure network database databases pipeline pipelines model models dashboards dashboard visualization
visualizations visualisation report reports result results language programming technology technologies cluster clusters node nodes instance instances conducted performed
business logic error errors handling existing internal external collaborated collaborate
technique techniques method methods approach concept concepts principles pattern patterns object-oriented
'''.split())


def says_nothing(line, tools):
    """Why an AI line cannot be offered although it is well formed, or None."""
    stock = STOCK.search(line)
    if stock:
        return f'say what was done instead of "{stock.group(0)}"'
    if not _own_words(line, tools):
        return 'name the part of the work: the screen, table, endpoint, check, job or file it was about, not only the tool'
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
_LIVE = re.compile(r'\s*\bin\s+real[- ]time(?=[,.;]|$)|\breal[- ]time\s+(?=\w)', re.IGNORECASE)
_STREAMS = re.compile(r'\b(?:real[- ]time|stream\w*|kafka|kinesis|pub/sub|flink|web\s?sockets?|socket\.io|signalr|event\s+hubs?|live|push\s+notifications?)\b',
                      re.IGNORECASE)


def without_live_claim(line, stated):
    """``line`` without "real-time", unless the candidate works with streams or says so: "displaying real-time data from
    MongoDB" claims more than a page that reads a database."""
    if not _LIVE.search(line) or _STREAMS.search(line.replace('real-time', '').replace('Real-time', '')) \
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
