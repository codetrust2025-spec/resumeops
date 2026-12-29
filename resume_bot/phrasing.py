"""A line that names the work, or says what users do, told as the work itself: deterministic, so it is the same for every
model and for candidates' own text.

Candidates write "Report generation in Excel for the sales offices", "Report charts in Matplotlib" or "Students order a
token and the kitchen marks it ready". Left to a model, the first became "Reported sales performance" (another fact), the
second "Reported charts" (another verb) and the third stayed a fragment (unseen people, 25 Dec 2026). ``as_work`` opens such
a line with the verb it already holds ("Generated reports in Excel for the sales offices."), with the plain verb for making
the thing it names ("Created report charts in Matplotlib.") or with what the work made possible ("Enabled students to order
a token and the kitchen to mark it ready."). Every other word stays; a line it is not sure about is returned unchanged."""
import re

from .openings import PAIRS, PREPOSITIONS, STOPS, SURE, TRADES, does, done_to_it, doing, opens_with_a_name, phrase_after, plural_name, singular as _singular, surely_its_verb, unclear, was_done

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
    'upgradation': 'upgraded', 'estimation': 'estimated', 'selection': 'selected', 'segmentation': 'segmented', 'coordination': 'coordinated',
    'reconciliation': 'reconciled', 'replication': 'replicated', 'investigation': 'investigated', 'resolution': 'resolved',
    'calculation': 'calculated', 'submission': 'submitted', 'allocation': 'allocated', 'normalization': 'normalized',
    'normalisation': 'normalised', 'clustering': 'clustered', 'archival': 'archived'}
# Of these, what is as often a thing as the act of making it: a "payment API collection in Postman" is no collecting of APIs, once printed
# as "Collected payment APIs in Postman". Told as the act only of these.
THINGS_TOO = {'collection': {'data', 'feedback', 'requirement', 'metric', 'log'}, 'selection': {'feature', 'model'}, 'submission': set(), 'allocation': set(), 'calculation': set(), 'resolution': set(),
              'segmentation': {'customer'}, 'clustering': {'customer'}, 'publication': set(), 'installation': {'software', 'server', 'printer', 'hardware'}, 'management': {'state', 'server', 'release', 'backup', 'infrastructure', 'api', 'incident'},
              'administration': {'server', 'database'}, 'estimation': set(), 'coordination': {'release'}, 'review': {'code', 'test', 'script', 'query', 'design'}, 'implementation': {'api', 'feature', 'dashboard', 'pipeline'}}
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
notebook dataset checklist table index constraint relationship collection visual workbook
dictionary mock extract'''.split())
WRITTEN = set('''script query test case runbook macro procedure playbook manual doc specification story policy manifest dockerfile article
measure assertion jenkinsfile note config mixin scenario code'''.split())
PREPARED = set('plan estimate summary list sheet timetable proposal agenda budget invoice statement'.split())
DESIGNED = set('schema'.split())
DEVELOPED = set('''app application website site portal system tool page screen form module component api endpoint service widget
chatbot bot game extension plugin library feature pipeline dag function microservice website'''.split())
DELIVERED = {'fix'}
DEVELOPED |= set('''queue consumer producer gateway classifier loader importer model calendar tracker planner route handler middleware
controller hook resolver parser grid layout workflow console editor viewer finder wizard panel cart display map gallery carousel player
timeline adapter connector wrapper crawler scraper simulator converter scheduler recommender framework interface backend frontend program
utility package mapping backoffice engine software listener entity client mailer animation'''.split())
CREATED |= {'task', 'view', 'forecast', 'roster'}
# Work that is run, put in place or carried out, not made: "Nightly suites in Jenkins", "Alerts in Grafana", "Refund events in
# Kafka". "Kubernetes deployments" were deployments to Kubernetes, never "Deployed Kubernetes".
RAN = set('suite build load import export backup job batch scan survey experiment'.split())
SET_UP = set('''alert cache bucket topic cluster environment namespace repository subnet trigger monitor alarm webhook server instance vpc vm
certificate firewall vpn network balancer registry proxy database account role group host monitoring logging alerting tracing'''.split())
CARRIED_OUT = set('''deployment release rollout run review audit migration upgrade drill triage cleanup research merge ocr study round walkthrough
rehearsal rewrite rebuild inspection retest redesign'''.split())
ATTENDED = set('meeting call'.split())
CONDUCTED = set('session workshop demo demonstration interview'.split())
# What an application does, told without an article: "State management in NgRx" -> "Implemented state management in NgRx".
IMPLEMENTED = set('''limiting event chat search loading routing scaling access integration navigation throttling encryption hashing paging
sorting filtering binding injection localisation localization theme aggregation streaming checkout sync cdc sso mfa oauth rbac ssl cors csrf pwa ssr crud'''.split())
# Parts of a larger thing: "Search filters for nearby donors" -> "Added search filters for nearby donors".
ADDED = set('''filter option bar alert rule check button menu notification reminder badge counter limit field message toggle tooltip
icon link banner column label tag step box mode'''.split())
# Features told without an article: "Login with cookies" -> "Implemented login with cookies".
FEATURES = set('login signup sign-in sign-up authentication authorization registration pagination upload uploads caching'.split())
THINGS = CREATED | WRITTEN | PREPARED | DESIGNED | DEVELOPED | DELIVERED | ADDED
TASKS = RAN | SET_UP | CARRIED_OUT | ATTENDED | CONDUCTED
VERBS = ((CREATED, 'Created'), (WRITTEN, 'Wrote'), (PREPARED, 'Prepared'), (DESIGNED, 'Designed'), (DELIVERED, 'Delivered'),
         (ADDED, 'Added'), (DEVELOPED, 'Developed'), (RAN, 'Ran'), (SET_UP, 'Set up'), (CARRIED_OUT, 'Carried out'),
         (ATTENDED, 'Attended'), (CONDUCTED, 'Conducted'))
# One of a kind in its application, so "the": "Backend for a food app" -> "Developed the backend for a food app".
ONLY_ONE = {'backend', 'frontend', 'interface', 'database', 'network'}
# Languages and frameworks: what is "in" one of them was developed, whatever it is called ("Stadium seating plans in React").
CODE_TOOLS = re.compile(r'\b(?:in|using|with)\s+(?:React(?:\.js|\s+Native)?|Angular(?:JS)?|Vue(?:\.js)?|Next\.js|Nuxt(?:\.js)?|Svelte|Node(?:\.js)?|'
                        r'Express(?:\.js)?|NestJS|Java|Spring(?:\s+(?:Boot|MVC))?|Kotlin|Swift(?:UI)?|Flutter|Dart|Jetpack\s+Compose|HTML5?|CSS3?|'
                        r'JavaScript|TypeScript|jQuery|Python|Django|Flask|FastAPI|Ruby|Rails|PHP|Laravel|CodeIgniter|WordPress|C#|C\+\+|'
                        r'\.NET(?:\s+Core)?|ASP\.NET(?:\s+(?:Core|MVC))?|Blazor|WPF|WinForms|Go|Rust|Scala|Streamlit|Thymeleaf|JSP)(?![\w#+])')
# Methods named alone were used: "Random forest with cross-validation".
METHODS = re.compile(r'(?:random\s+forests?|decision\s+trees?|(?:linear|logistic|ridge|lasso)\s+regression|gradient\s+boosting|neural\s+networks?|'
                     r'k-means(?:\s+clustering)?|transfer\s+learning|cross-validation|grid\s+search|cnn|lstm|bert|yolo\w*|arima|svm|pca|smote|'
                     r'tf-idf)$', re.IGNORECASE)
# After "Search", "Filter" or "Check", only these make a name of it: "Filter options on the map", but "Filter noisy alerts in Grafana".
MADE_ALONE = ('event', 'theme', 'dimension')
ON_SCREEN = set('filter option bar button menu mode field page form screen module feature api endpoint service component widget tool'.split())

# A tool this long known to everyone, in lower case, so that it keeps its capital inside a sentence.
PRODUCTS = set('''windows laravel pytest django flask git github gitlab bitbucket jira confluence figma postman docker kubernetes ansible
puppet chef nagios zabbix splunk grafana prometheus kibana logstash elasticsearch rabbitmq celery nginx apache tomcat linux ubuntu python java
kotlin swift flutter dart scala ruby rails php wordpress magento shopify salesforce tableau excel informatica talend pentaho qlik looker
snowflake oracle mysql postgresql mongodb mongoose redis kafka spark hive hadoop airflow databricks terraform helm jenkins maven gradle
hibernate quartz angular react vue svelte bootstrap tailwind webpack redux cypress playwright selenium appium cucumber mockito junit testng jmeter
swagger axios formik blazor xamarin unity firebase retrofit hilt espresso stripe razorpay twilio sendgrid heroku netlify vercel crystal
azure aws android ios postgres node slack nexus razor telegram alembic pydantic keras pytorch tensorflow numpy pandas dockerfile dockerfiles'''.split())

PEOPLE = set('''users students patients customers sellers buyers admins administrators teachers doctors drivers members visitors
guests owners parents farmers players readers employees managers residents tenants volunteers donors shoppers passengers tutors
learners candidates recruiters applicants agents clients people librarians nurses vendors shopkeepers travellers travelers
riders hosts organisers organizers citizens voters authors viewers friends subscribers staff receptionists cashiers waiters
trainers mentors landlords pharmacists editors operators technicians supervisors teams
families shelters schools shops restaurants clinics hospitals companies colleges stores groups'''.split())
# Any other plural that ends the way people do ("commuters", "cyclists", "trainees"), except what systems are made of.
LIKE_PEOPLE = re.compile(r'[a-z]{2,}(?:ers|ors|ists|ants|ees)$', re.IGNORECASE)
NOT_PEOPLE = set('''adapters answers assistants banners barriers brokers buffers builders calculators carriers centers chapters characters
checkers checklists classifiers clusters collectors colors committees computers connectors constants consumers containers controllers
counters editors errors exporters factors fees filters flyers folders footers generators grants guarantees handlers headers helpers
importers indicators integers layers letters listeners lists loaders markers masters mirrors monitors numbers observers offers orders
papers parameters parsers planners plants pointers posters printers processors producers providers publishers quarters reducers
registers reminders renderers reporters resolvers restaurants rivers routers runners scanners schedulers selectors sensors servers
simulators sliders spinners stickers testers tiers timers trackers transfers transformers trees triggers validators variants vectors
vouchers workers wrappers'''.split())
# What people do in an application, beside the action verbs of resume_bot.language.
DOING = set('''accept add answer apply approve ask assign attend book borrow browse buy call cancel chat check choose click close comment
compare complete confirm create delete donate download draw edit enter exchange explore fill filter find follow get give join
keep learn like list listen log look make manage mark match message move open order pay pick plan play post prepare print publish
rate reject read receive record register remove rent reply report request reserve return review save scan schedule search see select
bid claim collect donate invite issue lend raise redeem renew split sponsor unlock sell send set share show sign solve sort start stop submit swap switch take tag tap tell test track transfer type update
upload use view visit vote watch withdraw write'''.split())
SYSTEMS = set('''app application website site system bot chatbot script service tool dashboard page api function model pipeline
platform portal module program game extension plugin component screen form job workflow classifier'''.split())
# What a system does, beside those: "The model predicts crop yield".
SYSTEM_DOING = set('''alert calculate classify clean collect convert copy count detect display estimate fetch forecast generate
group handle highlight identify load monitor notify parse poll predict process rank recommend refresh remind resize respond listen connect talk rotate route
run serve store suggest summarise summarize sync translate turn validate verify warn'''.split())
# A line that opens with one of these tells what the application does: "Shows watering dates for each plant".
TOLD_OF_IT = {'shows': 'displayed', 'displays': 'displayed', 'lets': 'enabled', 'allows': 'enabled', 'makes': 'made', 'sends': 'sent',
              'predicts': 'predicted', 'suggests': 'suggested', 'recommends': 'recommended', 'warns': 'warned', 'reminds': 'reminded',
              'notifies': 'notified', 'calculates': 'calculated', 'detects': 'detected', 'stores': 'stored', 'keeps': 'kept',
              'finds': 'found', 'classifies': 'classified', 'identifies': 'identified', 'converts': 'converted',
              'translates': 'translated', 'summarises': 'summarised', 'summarizes': 'summarized', 'fetches': 'fetched', 'saves': 'saved'}
WORD = r"[A-Za-z0-9][\w/+#.&'-]*"


# First words of product names that open an ordinary phrase far more often ("Unit testing", "Mobile app").
EVERYDAY_FIRST = {'unit', 'mobile', 'web', 'test', 'data', 'event', 'live', 'cloud', 'visual', 'material', 'pull', 'load', 'app', 'push',
                  'service', 'services', 'custom', 'design', 'open', 'sales', 'nightly', 'daily', 'weekly', 'monthly',
                  'change', 'compute', 'context', 'core', 'fetch', 'lightning', 'parcel', 'provider', 'render', 'vector', 'combine', 'route',
                  'rest', 'cursor', 'room', 'stream', 'auto', 'content', 'shared', 'user', 'power', 'security'} - {
                      'power'}


def _plural(word):
    return word[:-1] + 'ies' if word.endswith('y') and word[-2:-1] not in 'aeiou' else word + 's'


def _lower_first(text):
    """``text`` inside a sentence: a name or an acronym keeps its capitals ("SQL", "Power BI", "Jenkins")."""
    from .claims import OWN_NAME, vocabulary
    first = re.split(r'[\s,]', text, maxsplit=1)[0]
    if re.match(OWN_NAME, first) or re.match(r'Express\s+(?:routes?|apis?|servers?|middlewares?|handlers?|controllers?|endpoints?|'
                                             r'backend|services?|apps?)\b', text, re.IGNORECASE):  # "Databricks notebooks"
        return text
    if re.match(r'Node\s+(?:pools?|groups?|drains?|scaling|failures?)\b', text):
        return text[:1].lower() + text[1:]  # the nodes of a cluster, not Node.js
    products = {term.split()[0].casefold() for term in vocabulary() if term[:1].isupper()} - EVERYDAY_FIRST | PRODUCTS
    second = re.match(r'\S+\s+([A-Z][a-z]\S*)', text)
    if re.match(r'Dockerfiles?\b|Route\s+53\b|Room\s+(?:databases?|entit|daos?|migrations?|schemas?|tables?)', text):
        return text
    if second and second.group(1).casefold() not in products and first.casefold() not in EVERYDAY_FIRST:
        return text  # "Play Store releases"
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


def _named_after_people(text):
    """"Customers order history page", "Staff leave request pages": a thing named after them, not something they do."""
    match = re.match(r'(?:the\s+)?([a-z]+)\s+([a-z]+)\s+(?=\S)', text, re.IGNORECASE)
    if not match or match.group(1).casefold() not in PEOPLE:
        return False
    named = re.split(r'\b(?:' + PREPOSITIONS + r'|and|that|which|when|where)\b|[,.]', text[match.end():])[0].split()
    return bool(named) and _singular(named[-1]) in THINGS \
        and (named[-1].casefold() == _singular(named[-1]) or match.group(2).casefold() in NOUNS_TOO) \
        and named[0].casefold() not in ('a', 'an', 'the', 'their', 'its', 'any', 'each', 'one')


# What people do without naming a thing: "sign in with OTP", "search by city", "chat in the app".
ALONE_DONE = {'sign': 'in up out', 'log': 'in out', 'chat': 'with in on', 'pay': 'by with via through in from for', 'search': 'by for across in with', 'browse': 'by',
              'go': 'to', 'subscribe': 'to', 'register': 'for with', 'apply': 'for', 'talk': 'to with', 'write': 'to', 'vote': 'for on', 'reply': 'to',
              'connect': 'with to', 'respond': 'to', 'filter': 'by', 'sort': 'by', 'join': 'by with from', 'check': 'in out', 'come': 'to', 'look': 'for at', 'ask': 'for',
              'upload': 'from', 'collaborate': 'on with', 'work': 'on with in', 'learn': 'about from', 'play': 'with against in', 'compete': 'in with', 'switch': 'between to'}
# One thing without an article that is not the last word of a name: "marks attendance", "approves leave".
UNCOUNTED = set('''absence leave attendance location food tea coffee money income weight progress status water medicine blood time rent salary online cash help feedback homework
milk rice fuel gas electricity stock work weather music news information data content grain wheat fish meat bread clothing furniture jewellery jewelry access'''.split())


def _surely_done(verb, rest):
    """What stands behind "Users <verb>" shows that it is a deed: "Users book slots", "Users list and search" and "Customers order history"
    may be the names of things."""
    rest = rest.strip()
    follows = re.match(r'(' + PREPOSITIONS + r'|and|or)\b\s*([a-z]*)(\s+\S)?', rest, re.IGNORECASE)
    if not follows:
        phrase = phrase_after(rest)
        last = phrase[-1].casefold() if phrase else ''
        return bool(SURE.match(rest) or re.match(r'(?:who|what|which|how|when|where|whether|if|that|another|other|more|money|and)\b', rest)
                    or phrase and (last != _singular(last) or last in MASS | UNCOUNTED or not re.fullmatch(r'[a-z]+', last) or last.endswith('ly')))
    word, then = follows.group(1).casefold(), follows.group(2).casefold()
    if word in ('and', 'or'):
        from .language import BASE_VERBS
        return then in DOING | BASE_VERBS or bool(_third_person(then, DOING | BASE_VERBS)) and bool(follows.group(3))
    return word in ALONE_DONE.get(verb, '').split() and not (verb in ('log', 'check') and then in ('the', 'a', 'an', 'our', 'this'))


def _one_person(text):
    """"Admin adds products and sees orders" -> "Admins add products and see orders", for ``_people_line``."""
    match = re.match(r'(?:(?:the|an?|each|every)\s+)?([a-z]+)\s+(?:(can|could|may)\s+)?([a-z]+)\s+(?=\S)', text, re.IGNORECASE)
    who = match and _plural(match.group(1))
    verbs = DOING | {'see', 'get', 'add', 'go', 'fill', 'choose'}
    if not match or who.casefold() not in PEOPLE or match.group(1).casefold() in PEOPLE:
        return text
    if re.match(r'(?:[a-z]+ed|sent|kept|built|shown|written|taken)\s+(?:' + PREPOSITIONS + r'|every|each|daily|weekly)\b', text[match.end():]):
        return text  # "Patient records moved from paper to the system"
    verb = match.group(3) if match.group(2) else _third_person(match.group(3), verbs)
    if verb not in verbs or not match.group(2) and re.match(r'(?:' + PREPOSITIONS + r'|every|each|twice|once|daily|weekly|monthly)\b', text[match.end():]) \
            and verb not in ('log', 'sign', 'go'):
        return text  # "Vendor calls about API changes", "Client calls every Friday"
    rest = re.sub(r'((?:,|\band)\s+)([a-z]+s)\b(?=\s+\S)', lambda m: m.group(1) + (_third_person(m.group(2), verbs) or m.group(2)),
                  text[match.end():]) if not match.group(2) else text[match.end():]
    return f'{who} {verb} {rest}'


def _people_line(text):
    """"Students order a token and the kitchen marks it ready." -> "Enabled students to order a token and the kitchen to
    mark it ready."; None when the line is not surely about what people do."""
    from .language import BASE_VERBS
    verbs = DOING | BASE_VERBS
    text = _one_person(text)
    match = re.match(r'(?:the\s+)?((?:registered|new|logged-in|signed-in|local|busy)\s+)?([a-z]+)\s+'
                     r'(?:(?:can|could|may)\s+)?(?:also\s+)?([a-z]+)\s+(?=\S)', text, re.IGNORECASE)
    if not match or match.group(3) not in verbs:
        return None
    who = match.group(2).casefold()
    if who not in PEOPLE and (not LIKE_PEOPLE.match(who) or who in NOT_PEOPLE) or _named_after_people(text):
        return None
    rest = text[match.end():]
    if not re.match(r'\S+(?:\s+\S+)?\s+(?:can|could|may)\s', text) and not _surely_done(match.group(3), rest):
        return None  # "Friend requests and blocks", "Customers order history"
    broken = []

    def second(found):
        subject, verb = found.group(2), found.group(3)
        many = subject.split()[-1].casefold() in PEOPLE
        base = verb if many and verb in verbs else None if many else _third_person(verb, verbs)
        after = found.string[found.end():]
        if many and re.match(r'\s+(?:' + PREPOSITIONS + r')\b', after) and verb in ('list', 'order', 'plan', 'record', 'report', 'review', 'request'):
            return found.group(0)  # "view classes and teachers list in the app"
        if base is None and subject.endswith('s') and not subject.startswith(('a ', 'an ')) and (
                verb in verbs or re.match(r'\s+(?:the|an?|their|its?|them)\b', after)):
            broken.append(found.group(0))  # "and buses reach the depot": others act here too, and we cannot say who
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
            or not _third_person(match.group(3), DOING | SYSTEM_DOING | BASE_VERBS) \
            or re.match(r'(?:[a-z]+ed|sent|kept|built|shown|written)\s+(?:' + PREPOSITIONS + r'|every|each|daily|weekly)\b', text[match.end():]):
        return None  # "Model scores shared with the credit team": the scores were shared
    before = match.group(1)
    articled = re.match(r'(?:the|a|an|this|our|my)\s', text, re.IGNORECASE)
    if not articled and (before or re.match(r'(?:' + PREPOSITIONS + r')\b', text[match.end():])
                         and match.group(3) not in ('replies', 'responds', 'listens', 'connects', 'talks')):
        return None  # "Login page loads ..." without an article reads as a list of names, and so do "API tests in Rest Assured"
    head = match.group(2)
    thing = _lower_first(before + (head.upper() if head.casefold() in ('api', 'ui') else head.lower()))
    return f'Developed {_article(thing)} {thing} that {match.group(3)} {text[match.end():]}'


def _systems_line(text):
    """The same for several: "Python scripts clean old logs every night." -> "Wrote Python scripts that clean old logs every
    night."; "Azure Functions read messages from Service Bus." -> "Used Azure Functions to read messages ..."; else None."""
    from .claims import vocabulary
    from .language import BASE_VERBS
    match = re.match(r'((?:' + WORD + r'\s+){0,3}?' + WORD + r's)\s+([a-z]+)\s+(?!(?:' + PREPOSITIONS + r'|and|or|that|which|is|are)\b)(?=\S)', text)
    if not match or match.group(2) not in DOING | SYSTEM_DOING | BASE_VERBS | {'cover', 'clean', 'move', 'trigger'} \
            or re.search(r'[.!?;]\s+\S', text):
        return None
    things, does, rest = match.group(1), match.group(2), text[match.end():]
    if things in vocabulary():
        return f'Used {things} to {does} {rest}'
    single = _singular(things.split()[-1])
    if len(things.split()) < 2 or single not in {'script', 'dag', 'job', 'function', 'test', 'workflow', 'pipeline', 'service', 'trigger',
                                                  'procedure', 'consumer', 'rule', 'alert', 'macro', 'query'} or not _nouns(things.split()):
        return None
    return f"{_verb_for(single, ' '.join(things.split()[:-1])) or 'Developed'} {_lower_first(things)} that {does} {rest}"


def _told_of_it(text):
    """"Shows watering dates for each plant." -> "Displayed watering dates for each plant."; "Lets users book a slot" ->
    "Enabled users to book a slot"; else None."""
    match = re.match(r'([a-z]+)\s+(?!(?:' + PREPOSITIONS + r'|and|or|that|which)\b)(?=\S)', text, re.IGNORECASE)
    told = match and TOLD_OF_IT.get(match.group(1).casefold())
    if not told or re.search(r'[.!?;]\s+\S', text):
        return None
    rest = text[match.end():]
    if told == 'enabled':
        who = re.match(r'((?:(?:the|a|an|registered|new|other)\s+)?[a-z]+)\s+(?:to\s+)?([a-z]+)\s+(?=\S)', rest)
        return f'Enabled {who.group(1)} to {who.group(2)} {rest[who.end():]}' if who and who.group(1).split()[-1] in PEOPLE else None
    return told[:1].upper() + told[1:] + ' ' + rest


PARTICIPLES = {'written': 'wrote', 'drawn': 'drew', 'taken': 'took', 'given': 'gave', 'chosen': 'chose', 'run': 'ran'}


def _passive_line(text):
    """"Ticket photos are stored in S3." -> "Stored ticket photos in S3."; None when it says by whom, or is no such sentence."""
    from .language import is_past
    match = re.match(r'((?:(?:the|all|our)\s+)?(?:' + WORD + r'\s+){1,4}?)(?:is|are|was|were)\s+(?:also\s+)?([a-z]+)\s+(?=(?:' + PREPOSITIONS
                     + r'|every|each|daily|nightly|weekly)\b)', text, re.IGNORECASE)
    did = match and PARTICIPLES.get(match.group(2).casefold(), match.group(2))
    if not match or not is_past(did) or re.search(r'\bby\b|[.!?;]\s+\S|\b(?:and|but|which|that|when)\b', text) \
            or match.group(2).casefold() in ('based', 'done', 'located', 'made', 'trained', 'mentored', 'coached', 'guided', 'supervised', 'interested', 'involved'):
        return None
    return _did_to(did, match.group(1).strip(), text[match.end():])


def _did_to(verb, thing, rest):
    """("hosted", "Notice site", "on EC2.") -> "Hosted the notice site on EC2."."""
    head = thing.split()[-1].casefold()
    one = head == _singular(head) and head not in MASS and not re.search(r'(?:ing|tion|ment|ance|ence|ity|ware|staff)$', head)
    known = re.match(r'(?:the|a|an|all|our|each|every|\d+)\b', thing, re.IGNORECASE)
    thing = _lower_first(thing) if not known else thing[:1].lower() + thing[1:]
    return f"{verb[:1].upper()}{verb[1:]} {'the ' if one and not known else ''}{thing} {rest}".strip()


# What was done to a thing by others, or befell it: "Tickets closed per agent", "Items damaged in transit". Never told as the person's deed.
BEFELL = set('''damaged lost sold missed spent paid earned saved passed failed worked owed borrowed ordered booked watched visited expired eaten played taken returned
cancelled canceled rejected requested skipped purchased bought broken stolen wasted consumed enrolled gained burnt burned scored won left born died grown raised registered admitted'''.split())


def _done_line(text):
    """The same without "is": "Model served with FastAPI." -> "Served the model with FastAPI."; "Logs shipped to Elasticsearch."
    -> "Shipped logs to Elasticsearch."; else None."""
    from .language import is_past
    match = re.match(r'((?:' + WORD + r'\s+){1,4}?)([a-z]+)\s+(?=(?:' + PREPOSITIONS + r'|every|each|daily|nightly|weekly)\b)', text)
    cut = match and match.group(2) == 'cut' and re.match(r'(?:from|by)\s+(?:about\s+)?\d', text[match.end():])  # "Build time cut from 25 to 9 minutes"
    if not match or not was_done(match.group(2)) or re.search(r'\bby\b|[.!?;]\s+\S|\b(?:is|are|was|were|has|have|that|which)\b', text) \
            or not cut and match.group(2) in ('set', 'cut', 'split', 'cast', 'input', 'output', 'forecast', 'broadcast', 'based', 'done', 'located', 'made', 'trained', 'mentored', 'coached', 'guided', 'supervised', 'interested', 'involved', 'handled', 'used', 'needed', 'required', 'related', 'dedicated'):
        return None
    after = text[match.end():]
    if re.match(r'per\b', after) or match.group(2) in BEFELL and not re.match(r'(?:to|into)\b|in\s+(?:a\s+|the\s+)?[A-Z]|(?:from|by)\s+(?:about\s+)?\d', after):
        return None
    thing = match.group(1).split()
    if any(is_past(w) or w.casefold() in PEOPLE | {'and', 'or', 'of', 'i', 'we', 'team'} | set(PREPOSITIONS.split('|')) for w in thing):
        return None
    return _did_to(match.group(2), ' '.join(thing), text[match.end():])


def _tool_line(text):
    """"Lambda makes thumbnails when a photo reaches S3." -> "Used Lambda to make thumbnails when a photo reaches S3."; None
    when the line does not open with a tool that does something ("Jenkins builds for the API" names builds)."""
    from .claims import OWN_NAME, vocabulary
    match = re.match(r'(' + WORD + r'(?:\s+' + WORD + r'){0,2}?)\s+([a-z]+s)\s+(?!(?:' + PREPOSITIONS + r'|or|that|which|is|are)\b)'
                     r'(?!and\s+(?![a-z]+s\s+(?:the|an?|them|it)\b))'
                     r'(?![a-z]+(?:ing|ed)\b)(?=\S)', text)
    if not match:
        return None
    tool, verbs = match.group(1), SYSTEM_DOING | set('build cache check create deploy make move read send test trigger update write'.split())
    verb = _third_person(match.group(2), verbs)
    if not verb or not (re.fullmatch(OWN_NAME, tool) or tool in vocabulary()) or re.search(r'[.!?;]\s+\S', text):
        return None
    rest = re.sub(r'((?:^|\b)and\s+)([a-z]+s)\b(?=\s+(?:the\s+|a\s+|an\s+|them\b|it\b))',
                  lambda m: m.group(1) + (_third_person(m.group(2), verbs | DOING) or m.group(2)), text[match.end():])
    return f'Used {tool} to {verb} {rest}'


def _article(thing):
    first = thing.split()[0]
    if re.match(r'(?:SOAP|REST\w*|SAML|SCIM|SOC|SIEM|SLAM|LAMP|LAN|MEAN|MERN|NAT|RAG|RAM|ROM|SAP|FAQ|LIFO|FIFO|LEAP|SARIMA|LDAP|SMOTE)\b', first):
        return 'a'  # said as a word
    if re.match(r'[A-Z]{2,}', first):
        return 'an' if first[0] in 'AEFHILMNORSX' else 'a'
    return 'an' if re.match(r'[aeiou]|hour|honest', first, re.IGNORECASE) and not re.match(r'(?:uni|use|user|eu|one)', first, re.IGNORECASE) \
        else 'a'


def _action_line(text):
    """"Development of login pages in React" -> "Developed login pages in React"; "Report generation in Excel" ->
    "Generated reports in Excel"; "Database tuning for the billing system" -> "Performed database tuning ..."; else None."""
    from .language import base_of, past
    names = '|'.join(sorted(ACTIONS, key=len, reverse=True))
    match = re.match(r'(' + names + r')\s+of\s+(?=\S)', text, re.IGNORECASE)
    if match:
        verb = ACTIONS[match.group(1).casefold()]
        return verb[:1].upper() + verb[1:] + ' ' + text[match.end():]
    match = re.match(r'([a-z]+ing)\s+of\s+(?=\S)', text, re.IGNORECASE)
    if match and base_of(match.group(1)):  # "Fixing of crashes", "Mentoring of two interns"
        return past(base_of(match.group(1))).capitalize() + ' ' + text[match.end():]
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
    if _feature(' '.join(thing), noun):
        return 'Implemented ' + _lower_first(text)  # "Form validation with Formik" checks what users type, it did not validate forms
    joined = re.match(r'\s+and\b', rest, re.IGNORECASE)
    if head in COUNTABLE and not joined and noun != 'testing':
        thing[-1] = _plural(thing[-1])
    elif head not in MASS and _singular(head) not in COUNTABLE or joined or noun in ('testing', 'maintenance'):
        if noun not in PRACTICES and not joined:
            return None
        return 'Performed ' + _lower_first(text)
    if noun in THINGS_TOO and head not in THINGS_TOO[noun]:
        return None
    verb = ACTIONS[noun]
    return verb[:1].upper() + verb[1:] + ' ' + _lower_first(' '.join(thing)) + rest


def _nouns(phrase):
    """No word of ``phrase`` is surely a verb: "Automated report", "Create login" and "Building the" are not names."""
    from .language import BASE_VERBS, LATER_VERBS, NOT_VERBS_AT_START, base_of, is_past
    named = opens_with_a_name(' '.join(phrase)) or plural_name(' '.join(phrase))
    if len(phrase) > 1 and re.fullmatch(r'[a-z]{3,}ing', phrase[0], re.IGNORECASE) and phrase[0].casefold() not in TRADES | NO_ACTIVITY | QUALITIES \
            and phrase[-1].casefold() != _singular(phrase[-1]) and not doing_named(phrase):
        return False  # "Caching menus": done to them; "Booking screens" and "Missing values" are names
    if len(phrase) > 1 and phrase[-1].casefold() != _singular(phrase[-1]) and phrase[0].endswith('s') and _third_person(phrase[0], DOING | SYSTEM_DOING):
        return False  # "Plays quiz rounds with a timer"; but "Orders page"
    for index, word in enumerate(phrase):
        w = word.casefold()
        if index == 0 and named or '-' in w or w == 'based' or w == 'stored' and phrase[1:2] and _singular(phrase[1]) == 'procedure' or w == 'route' and '53' in phrase:
            continue  # "Role-based access", "Stored procedures", "Route 53 records"
        if is_past(w) or (index == 0 and w in BASE_VERBS and w not in NOT_VERBS_AT_START and w not in NOUNS_TOO):
            return False
        if index == 0 and w in LIGHT and w not in ('share', 'store', 'host', 'push', 'pull', 'work'):
            return False
        if index == 0 and (doing(' '.join(phrase)) or w.endswith('ing') and len(phrase) > 1 and base_of(w) in LATER_VERBS and w not in ('billing', 'booking', 'landing', 'pricing', 'shipping', 'onboarding', 'reporting',
                                                          'marketing', 'training', 'parking', 'ticketing', 'accounting', 'banking')):
            return False
    return True


# "-ing" words that say which: "Missing values", "Floating buttons", "Recurring payments".
QUALITIES = set('''missing floating sliding rolling moving scrolling incoming upcoming outgoing remaining existing recurring running trending pending outstanding
matching tuning swiping blinking engaging following supporting nesting cascading slowly self-serving rotating nursing cooking gardening reading writing drawing
painting swimming walking hiking cycling singing dancing sewing knitting fishing hunting camping boarding polling caching testing naming coding branching
versioning'''.split())


def doing_named(phrase):
    """An "-ing" word before what is planned or written about the doing: "Tagging rules", "Naming conventions"."""
    from .openings import _PLANNED
    return _singular(phrase[-1]) in _PLANNED


# Base forms that are at least as often the first noun of a name: "Order management", "Query optimization", "Load testing".
NOUNS_TOO = {'issue', 'claim', 'request', 'review', 'report', 'record', 'book', 'shift', 'port', 'stock', 'seat', 'plant', 'permit',
             'leave', 'trade', 'express', 'load', 'order', 'schedule', 'code', 'access', 'control', 'cost', 'data', 'document', 'market', 'package', 'script',
             'source', 'track', 'version', 'edit', 'store', 'filter', 'form', 'structure', 'upgrade', 'balance'}


# Things and tasks with one name and several meanings: which words before it settle what was done.
WHICH = (
    ('test', r'smoke|sanity|regression|load|scale|speed|soak|stress|performance|manual|restore|acceptance|hypothesis|a/b|split|usability|penetration|failover|recovery', 'Ran'),
    ('sync', r'daily|weekly|monthly|team|status', 'Attended'), ('set', r'icon|training|test|data|rule', 'Created'),
    ('check', r'regression|smoke|sanity|health|quality|daily|nightly|weekly|manual|security|compliance|accessibility|performance', 'Ran'),
    ('job', r'cron|scheduled|nightly|agent', 'Set up'), ('image', r'docker|container|base', 'Built'), ('record', r'dns|53', 'Set up'),
    ('call', r'apis?|http|rest|ajax|service|network|graphql', 'Implemented'), ('store', r'redux|vuex|ngrx|pinia|state', 'Set up'),
    ('gateway', r'nat|internet|transit|vpn|api', 'Set up'), ('list', r'recyclerview|listview|scroll\w*|drop-?down|paged', 'Developed'), ('control', r'version|source', 'Carried out'),
    ('transfer', r'knowledge', 'Conducted'), ('training', r'model', 'Carried out'), ('dimension', r'changing', 'Implemented'))
# These count only with such a word: "Code reviews", never "Customer reviews on the product page".
ONLY_WITH = {'certificate': r'ssl|tls|https|wildcard|acm|x\.?509|server',
    'scan': r'images?|vulnerability|security|container|code|nightly|weekly|network|port|virus|dependency|sast|dast|daily|trivy', 'review': r'code|design|peer|security|access|architecture|sprint|pr', 'set': r'icon|training|test|data|rule', 'session': r'design|pairing|review|qa|planning|training|transfer|kt|feedback|mentoring|onboarding|demo|grooming',
    'call': r'client|vendor|customer|support|team|daily|weekly|apis?|http|rest|ajax|service|network|graphql|supplier|partner',
    'account': r'user|users|service|aws|admin|email|staff', 'role': r'iam|user|aws|access|service|database|admin',
    'group': r'security|iam|ad|target|resource|user|scaling', 'image': r'docker|container|base', 'record': r'dns|53',
    'client': r'api|feign|http|rest|grpc|soap|web|mobile|email|desktop', 'entity': r'jpa|room|hibernate|core data|ef',
    'note': r'release', 'step': r'rollback|build|deployment|pipeline|test', 'tag': r'seo|meta|html|image|version', 'label': r'accessibility|form|aria',
    'config': r'\w+', 'animation': r'\w+|', 'merge': r'code|branch', 'cleanup': r'\w+', 'host': r'bastion|jump|docker|virtual',
    'run': r'browser|nightly|daily|weekly|test|regression|pipeline|manual|scheduled|parallel|jenkins', 'interview': r'user|customer|technical|stakeholder',
    'ticket': r'support|bug|jira', 'story': r'user', 'measure': r'dax', 'account ': r'', 'display': r'queue|token|status|menu|board|led|score|order'}


def _verb_for(single, before='', after=''):
    """The plain verb for having made, run or set up ``single``; None when it is no such thing, or could be several."""
    if single in ONLY_WITH and not re.search(r'\b(?:' + ONLY_WITH[single] + r')\s*$', before, re.IGNORECASE):
        return None
    for thing, words, verb in WHICH:
        if single == thing and (re.search(r'\b(?:' + words + r')\b', before, re.IGNORECASE)
                                or thing == 'test' and re.match(r'\s*(?:after|before|every|each)\b', after)):
            return verb
    if single == 'alert' and re.match(r'\s+(?:in|on|with|using)\s+[A-Z]', after):
        return 'Set up'
    if single in ('server', 'trigger', 'database', 'job', 'export', 'import') and CODE_TOOLS.search(after):
        return 'Developed'
    return next((verb for things, verb in VERBS if single in things), None)


def _asked(word):
    """What users ask an application to do: "view", "pay", "sort"."""
    return does(word) or word in ('view', 'download', 'browse', 'like', 'preview', 'pay', 'rate', 'return', 'buy', 'rent', 'cancel', 'reorder', 'bookmark')


def _thing_line(text):
    """"Report charts in Matplotlib" -> "Created report charts in Matplotlib"; "Order management module in Angular" ->
    "Developed an order management module in Angular"; "Nightly suites in Jenkins" -> "Ran nightly suites in Jenkins"; "Alerts in
    Grafana for failed logins" -> "Set up alerts in Grafana for failed logins"; None when the line does not open with a thing
    that is made, run or set up."""
    from .claims import vocabulary
    line = text.strip()
    phrase = re.split(r'\s+(?=(?:' + PREPOSITIONS + r'|that|which|where|every|each|twice|once)\b)|' + STOPS, line, maxsplit=1)[0].split()
    if not 1 <= len(phrase) <= 7 or not all(re.fullmatch(WORD, word) for word in phrase) or re.search(r'\b(?:is|are|was|were|has|have|can)\b', line):
        return None
    if re.search(r'\b(?:[a-z]+ed|built|kept|sent|done|run)\s+(?:every|each|daily|weekly|monthly|nightly|within|before|after)\b', line[len(' '.join(phrase)):]):
        return None  # "Crash reports from Crashlytics fixed weekly": the reports were fixed, not made
    if phrase[-1].casefold() == 'run' and len(phrase) > 1 and phrase[-2].endswith('s'):
        return None  # "Builds and tests run in Jenkins"
    from .language import LATER_VERBS
    if any(one[-1:] == 's' and two in LATER_VERBS and _singular(one) in THINGS for one, two in zip(phrase, phrase[1:])):
        return None  # "Python scripts extract and transform data": a sentence, no name
    after, whole = line[len(' '.join(phrase)):], len(phrase) == len(line.split())
    article = phrase[0].casefold() in ('a', 'an', 'the')
    body = phrase[1:] if article else phrase
    if not body or any(w.casefold() in ('a', 'an', 'the', 'of', 'no', 'all', 'zero', 'or') for w in body) or not _nouns(body):
        return None
    if ' '.join(phrase).casefold() in {term.casefold() for term in vocabulary()} \
            and (whole or _singular(phrase[-1]) not in SET_UP | {'api', 'function', 'report', 'service'}) \
            or whole and all(word[:1].isupper() for word in phrase):
        return None  # "Amazon Web Services": a product's name, or a title, says nothing was made
    if body[0].casefold() == 'building' and not article:
        return None  # "Building maintenance portal": a portal for buildings, or a maintenance portal being built
    if body[0].casefold() in PEOPLE and not (body[0].casefold() == 'staff' and _named_after_people(text)):
        return None
    first = body[:next((i for i, w in enumerate(body) if w.casefold() == 'and'), len(body))]  # "RDS backups and restore tests"
    if not first or body[-1].casefold() == 'and':
        return None
    asked = [word.casefold() for word in re.findall(r'[A-Za-z]+', re.split(r'\s+(?:' + PREPOSITIONS + r')\b', line)[0]) if word not in ('and', 'or')]
    if re.match(r'[A-Za-z]+(?:,\s*[a-z]+)*,?\s+(?:and|or)\s+[a-z]+\s+[a-z]', line) and len(asked) > 2 and all(_asked(word) for word in asked[:-1]) \
            and not PAIRS.match(line) and _singular(asked[-1]) not in THINGS | TASKS:
        return None  # "View and pay bills", "Search, filter and sort hotels": what users do, no name
    if len(first) == 1 and len(first) < len(body) - 2 and (
            _singular(body[-1]) in THINGS and first[0].casefold() in FEATURES | IMPLEMENTED | {'student', 'teacher'} or does(first[0])):
        first = body  # "Login and profile screens": both are screens; "Backup and restore scripts"
    elif len(first) == 1 and len(first) < len(body) - 2 and _singular(first[0]) == first[0].casefold() and _singular(body[-1]) != body[-1].casefold() \
            and _verb_for(_singular(first[0])) != _verb_for(_singular(body[-1]), ' '.join(body[2:-1])):
        return None  # "Database and nightly backups": set up, or run?
    if PAIRS.match(' '.join(body)) and len(body) > 3 and _singular(body[-1]) in THINGS | {'board', 'builder', 'planner', 'list'} and _singular(body[-1]) == body[-1].casefold():
        return f"Developed {'' if article else 'a ' if body[0][:1].casefold() not in 'aeiou' else 'an '}{_lower_first(line)}"  # "Drag and drop rota board"
    head = first[-1].casefold()
    single = _singular(head)
    before = ' '.join(first[:-1])
    if len(first) > 1 and first[-2].casefold() in ('clean', 'mock', 'follow') and head in ('up', 'ups'):
        single = first[-2].casefold() + 'up'  # "Code clean ups"
    if single in ('export', 'import') and len(body) == 1 and re.match(r'\s+(?:to|from)\b', after):
        return 'Implemented ' + _lower_first(line)  # "Export to Excel for managers"
    if single == 'check' and re.match(r'\s+(?:at|during|every|each|twice|once|before|after)\b(?!.*\b(?:load|save|submit|submission|checkout|upload|import)\b)', after) \
            and not re.search(r'\b(?:regression|smoke|sanity|health|quality|security)\b', before, re.IGNORECASE):
        return 'Carried out ' + _lower_first(line)  # "Balance sheet checks at month end"
    if single == 'cluster' and not re.search(r'\b(?:kubernetes|k8s|eks|aks|gke|kafka|spark|hadoop|redis|ecs|emr|database|elasticsearch|mongodb|docker|server|vm|openshift|rancher)\b',
                                           line, re.IGNORECASE):
        return None  # "Customer clusters by spend"
    if head == 'builds' and re.match(r'\s+(?:for|to)\s+(?:the\s+)?(?:\w+\s+)?(?:testers?|clients?|customers?|stores?|team|qa|users|review|reviewers)\b', after, re.IGNORECASE):
        return 'Prepared ' + _lower_first(line)  # "Debug builds for testers"
    if single == 'demo' and re.match(r'\s+(?:in|with|using)\b', after) and CODE_TOOLS.match(after.strip()):
        return f"Developed {'' if head != single else _article(before or head) + ' '}{_lower_first(line)}"  # "Merge sort demo in JavaScript"
    if head == 'sync' and re.search(r'\b(?:daily|weekly|monthly|team|status)\b', before, re.IGNORECASE):
        return 'Attended ' + _lower_first(line)
    if head in FEATURES | IMPLEMENTED - {'handling'} or single in MADE_ALONE or _feature(before, head):
        if len(body) == 1 and (whole or head in ('event', 'events', 'access', 'mode', 'integration', 'handling')):
            return None  # "Events in Kafka" says too little to tell what was done with them
        told = _lower_first(line) if not article else line[:1].lower() + line[1:]
        return f"Implemented {'a ' if single == 'theme' and head == single and not article else ''}{told}"
    if first[0].casefold() in ('filter', 'search', 'check', 'limit', 'alert', 'monitor') and (len(first) > 2 or single not in ON_SCREEN) \
            and (first[0].casefold(), single) != ('alert', 'rule') and len(first) > 1:
        return None
    verb = _verb_for(single, before, after)
    if single == 'test' and verb == 'Wrote' and re.match(r'\s+on\s+(?:(?:\d+|two|three|four|five|six|real|many|several|old|low[- ]end|android|different)\s+)+(?:browsers?|devices?|phones?|tablets?)\b', after, re.IGNORECASE):
        verb = 'Ran'  # "Login tests on 5 browsers"
    if single == 'data' and re.search(r'\b(?:test|sample|master|seed|training)$', before, re.IGNORECASE):
        verb = 'Prepared'
    elif single in KEPT and re.match(r'\s+(?:in|on)\s+' + STORES, after):
        verb = 'Stored'
    elif verb in (None, 'Prepared') and re.match(r'\s+' + CODE_TOOLS.pattern, after) and not (verb is None and (
            single in ONLY_WITH or single in TASKS | NO_ACTIVITY | NOT_MADE or head.endswith(('ing', 'tion', 'ment', 'sis', 'ance')))):
        verb = 'Wrote' if head == 'code' else 'Developed'
    if not verb or whole and len(body) < (3 if single in ('deployment', 'release', 'migration') else 2) or single == 'session' and 'training' in before.casefold() or len(body) == 1 and single in RAN | CARRIED_OUT - {'release', 'deployment'} and not re.match(
            r'\s+(?:of|for|to|every|each)\b', after) or first[0].casefold() in ('support', 'help'):
        return None
    if verb in ('Prepared', 'Created', 'Wrote') and re.match(r'\s+that\s+(?:also\s+)?(?:works?|opens?|loads?|updates?|syncs?|refreshes|saves?|scrolls?)\b', after):
        verb = 'Developed'  # "Pickup list that works without network" is a screen
    told = _lower_first(line) if not article else line[:1].lower() + line[1:]
    if article or head != single or head in MASS_THINGS or len(first) < len(body):
        return f'{verb} {told}'
    return f"{verb} {'the' if single in ONLY_ONE and len(first) == 1 else _article(told)} {told}"


# What is kept somewhere: "Images in S3" -> "Stored images in S3".
KEPT = set('secret password image photo picture file video document attachment receipt log record note message session token upload'.split())
STORES = (r'(?:(?:Amazon\s+|AWS\s+)?(?:S3|DynamoDB|RDS)\b|(?:Azure\s+)?Blob\s+Storage|(?:Google\s+)?Cloud\s+Storage|Firebase|Firestore|MongoDB|MySQL|PostgreSQL|'
          r'SQLite|(?:Azure\s+)?(?:Key\s+)?Vault|(?:AWS\s+)?Secrets\s+Manager|SQL\s+Server|Redis|Room\b|HDFS)')
# "in Python", and still nothing that was made: "Experience in Java", "Bugs in the React app".
NOT_MADE = set('''skill expertise course degree proficiency basic fundamental work task project bug issue problem change team developer
internship hand year month intern colleague ticket training coding programming language framework library'''.split())
MASS_THINGS = {'monitoring', 'logging', 'alerting', 'tracing', 'cleanup', 'software', 'control', 'transfer', 'triage', 'training', 'ocr',
               'research', 'data', 'logic', 'code'}


def _feature(before, head):
    """What an application does for its users or for itself, named: "form validation", "role-based access control", "state management",
    "location tracking"."""
    named = {'validation': r'form|input|field|request|schema|token|client-side|server-side|data', 'control': r'access',
             'management': r'state|session|role|memory|cache|token|inventory\s+state', 'tracking': r'location|order|parcel|time|live|expense|gps',
             'design': r'responsive', 'updates': r'live|real-time|status|signalr|websocket',
             'handling': r'session|errors?|exceptions?|events?|requests?|token|file|state|retry|input|gesture|message|response|permission'}.get(head)
    return bool(named and re.search(r'\b(?:' + named + r')$', before, re.IGNORECASE))


# Nouns that end like an activity and are none: nothing was "carried out" there.
NO_ACTIVITY = set('''ageing aging improvement experience sharing knowledge understanding certification education responsibility position location station version session question
section solution information condition transaction connection subscription region competence audience science reference sentence evidence
difference license conference preference environment department document comment payment government assignment equipment requirement element
statement attachment apartment appointment investment training thing nothing building ceiling string king ring spring wing morning evening
meeting setting listing reading writing heading beginning warning learning engineering marketing accounting banking pricing booking billing
landing shipping parking holding clothing housing advertising function application station nation edition mission permission commission
exception option action section portion fraction caption mention attention ambition tradition addition instruction'''.split())


# What software does once it is made so, not work of the hand: "Implemented load balancing with Nginx", never "Carried out" it.
BY_SOFTWARE = set('''balancing versioning partitioning rotation splitting masking detection recognition validation printing sharing pooling batching queuing queueing
compression autoscaling geofencing geocoding tokenisation tokenization deduplication vending chunking sharding replication lifecycle'''.split())


BY_PEOPLE = re.compile(r'\b(?:every|each|twice|once|by hand|manual(?:ly)?|at (?:events|the)|on[- ]call|job|shift|duty|staff|team)\b', re.IGNORECASE)


def _activity_line(text):
    """Work named as an activity, whatever it is: "Photo labelling with written rules" -> "Carried out photo labelling with written
    rules"; "On-call support for production" -> "Provided on-call support for production"; else None."""
    line = text.strip()
    phrase = re.split(r'\s+(?=(?:' + PREPOSITIONS + r'|every|each|twice|once)\b)|' + STOPS, line, maxsplit=1)[0].split()
    after = line[len(' '.join(phrase)):]
    if not 1 <= len(phrase) <= 6 or not all(re.fullmatch(WORD, word) for word in phrase) or len(phrase) == len(line.split()) and (
            len(phrase) < 2 or all(word[:1].isupper() for word in phrase)):
        return None
    if any(w.casefold() in PEOPLE | {'a', 'an', 'the', 'of', 'or', 'no', 'and', 'good', 'strong', 'basic'} for w in phrase) or not _nouns(phrase) \
            or re.search(r'\b(?:is|are|was|were|has|have|can)\b', line):
        return None
    head = phrase[-1].casefold()
    together = re.match(r'(coordinat|collaborat|communicat|interact)ion$', head)
    if re.fullmatch(r'submission|calculation|allocation|selection|resolution|publication|collection', head) and len(phrase) > 1 and _singular(phrase[-2].casefold()) not in THINGS_TOO.get(head, ()) and not re.match(r'\s+(?:with\s+the\s+\S+\s+team|for\s+(?:the|\d+|new))\b', after):
        return None  # what an application does as often: "Tax calculation in the billing module"
    if together and len(phrase) == 1 and re.match(r'\s+with\b', after):
        return together.group(1).capitalize() + 'ed' + after
    if head == 'documentation':
        return 'Wrote ' + _lower_first(line)
    if len(phrase) < 2 and head not in ('monitoring', 'testing', 'debugging', 'troubleshooting', 'reporting', 'patching'):
        return None
    if head == 'support':
        return 'Provided ' + _lower_first(line)
    if head in ('response', 'design', 'engineering') and phrase[0].casefold() in ('incident', 'database', 'schema', 'feature', 'api', 'ui', 'network') \
            or head not in NO_ACTIVITY and re.search(r'(?:[a-z]{3}ing|[a-z]{2}(?:tion|sion)|[a-z]{3}ment|[a-z]lysis|setup|[a-z]{3}ance)$', head):
        coded = CODE_TOOLS.match(after.strip()) and head not in ('testing', 'debugging', 'troubleshooting', 'reporting', 'scripting', 'analysis') \
            or head in BY_SOFTWARE and not BY_PEOPLE.search(line) and not (head == 'validation' and phrase[0].casefold() in ('data', 'model', 'cross', 'manual', 'migration', 'report'))
        return ('Implemented ' if coded else 'Carried out ') + _lower_first(line)
    return None


def _used_line(text):
    """"Terraform for VPC and RDS" -> "Used Terraform for VPC and RDS"; "Random forest with cross-validation" -> "Used random forest
    with cross-validation": a line that opens with nothing but tools or methods, and what for."""
    from .claims import OWN_NAME, vocabulary
    match = re.match(r'(' + WORD + r'(?:\s+' + WORD + r'){0,5}?)\s+(?=(?:(?:for|with|in|on)\b|to\s+[a-z]))', text)
    if not match or re.search(r'[.!?;]\s+\S|\b(?:is|are|was|were|has|have|can)\b', text):
        return None
    from .language import BASE_VERBS
    moved = re.match(r'to\s+([\w-]+)\s+(?:(?!(?:an?|the|each|every|all|our)\s)[\w-]+\s+)?(?:move|migration|switch|shift|cutover|conversion|port|rewrite)\b', text[match.end():])
    if moved and moved.group(1).casefold() not in BASE_VERBS:
        return None  # "WPF to web move": from one to the other, not what WPF was used for
    known = {term.casefold() for term in vocabulary()} | PRODUCTS
    names = re.split(r'\s+and\s+', match.group(1))
    if not all(name.casefold() in known or re.fullmatch(OWN_NAME, name) or METHODS.fullmatch(name) for name in names) \
            or _singular(names[0].split()[-1]) in SET_UP | IMPLEMENTED | FEATURES | {'api', 'function', 'report', 'service', 'dockerfile'} \
            and (names[0].casefold() not in PRODUCTS or names[0].casefold().startswith('dockerfile')) \
            or names[0].casefold() in ('rest', 'agile', 'scrum', 'ci/cd', 'oop', 'mvc', 'microservices', 'authentication', 'monitoring'):
        return None
    return 'Used ' + (_lower_first(text) if METHODS.fullmatch(names[0]) else text)


# "Add a bird sighting with place and date", told of a project: what its users do. Of a job it would be the work itself.
USER_ACT = re.compile(r'(add|book|borrow|browse|buy|cancel|choose|compare|donate|download|enter|join|log|mark|order|pay|post|rate|record|report|request|'
                      r'reserve|save|search|sell|send|share|submit|track|upload|view|vote)\s+((?:for\s+)?(?:an?|their|your|any|one)\s+)(?=\S)', re.IGNORECASE)


def feature_told(line):
    """A project line that tells in the base form what its users do -> "Enabled users to add a bird sighting with place and date.";
    None when it could be what the candidate built ("Add a search bar")."""
    text = ' '.join(str(line or '').split())
    match = USER_ACT.match(text)
    if not match or re.search(r'[.!?;]\s+\S', text):
        return None
    rest = text[match.end():]
    phrase = re.split(r'\s+(?=(?:' + PREPOSITIONS + r'|that|which|and|or|every|each|twice|once)\b)|' + STOPS, rest, maxsplit=1)[0].split()
    if not phrase or _singular(phrase[-1]) in THINGS - {'document', 'list', 'policy', 'table', 'plan', 'message', 'note'} | TASKS - {
            'review', 'session', 'interview', 'call', 'meeting', 'request', 'account', 'group'} | SYSTEMS | IMPLEMENTED | FEATURES | {'way', 'support'}:
        return None
    told = f"Enabled users to {match.group(1).lower()} {match.group(2).lower().replace('your', 'their')}{rest}"
    return told if told[-1] in '.!?' else told + '.'


LIGHT = {'take': 'took', 'make': 'made', 'give': 'gave', 'attend': 'attended', 'discuss': 'discussed', 'share': 'shared', 'raise': 'raised',
         'agree': 'agreed', 'look': 'looked', 'do': 'carried out', 'work': 'worked', 'meet': 'met', 'keep': 'kept', 'send': 'sent',
         'follow': 'followed', 'host': 'hosted', 'store': 'stored', 'fetch': 'fetched', 'decide': 'decided', 'pull': 'pulled', 'push': 'pushed'}


def _light_line(text):
    """"Take backups of the database" -> "Took backups of the database"; "Working on payment APIs" -> "Worked on payment APIs"; "Use of
    Python for scripting" -> "Used Python for scripting": everyday verbs the action list does not know; else None."""
    from .claims import plain_part
    from .language import BASE_VERBS, NOT_VERBS_AT_START, past
    used = re.match(r'(use|backfill|interview|review|audit|repair|rewrite|redesign|refactor|upgrade|update|rebuild|restore|test|check|import|export|'
                    r'load|launch|release|install|archive|purge|transfer|sync)\s+of\s+(?!(?:the\s+)?(?:month|year|week|day)\b)(?=\S)', text, re.IGNORECASE)
    if used:
        return past(used.group(1)).capitalize() + ' ' + re.sub(r'^the\s+(?=[A-Z])', '', text[used.end():])
    if re.match(r'clean[- ]?up\s+of\s+\S', text, re.IGNORECASE):
        return 'Cleaned up ' + re.sub(r'^clean[- ]?up\s+of\s+', '', text, flags=re.IGNORECASE)
    done = re.match(r'(written|taken|given|drawn|chosen)\s+(?!(?:' + PREPOSITIONS + r'|and)\b)(?=[a-z])', text, re.IGNORECASE)
    if done:  # "Written tests for the parser"
        return PARTICIPLES[done.group(1).casefold()].capitalize() + ' ' + text[done.end():]
    proof = re.match(r'(?:a\s+)?proof\s+of\s+concept\b', text, re.IGNORECASE)
    if proof:
        return 'Developed a proof of concept' + text[proof.end():]
    if re.match(r'split\s+of\s+\S', text, re.IGNORECASE):  # "Split of the reservation system into services"
        return 'Split ' + re.sub(r'^split\s+of\s+', '', text, flags=re.IGNORECASE)
    if re.match(r'support\s+(?:to|for|on|during|at)\b', text, re.IGNORECASE):
        return 'Provided ' + text[:1].lower() + text[1:]
    if re.match(r'research\s+on\b', text, re.IGNORECASE):
        return 'Carried out ' + text[:1].lower() + text[1:]
    match = re.match(r'([a-z]+)\s+(?=\S)', text, re.IGNORECASE)
    word = match and match.group(1).casefold()
    base = word and next((b for b in LIGHT if word in (b, b.removesuffix('e') + 'ing')
                          or word == b + 's' and b not in ('make', 'keep', 'send', 'store')), None)
    if not base or STATE.match(text) or word == base and opens_with_a_name(text):
        return None  # "Store managers trained on the new till"
    rest = text[match.end():]
    if word == 'meeting' and phrase_after(rest) and not SURE.match(rest) and phrase_after(rest)[-1].casefold() not in PEOPLE:
        return None  # "Meeting notes in Confluence", "Meeting room booking app"
    if word.endswith('ing') and re.match(r'of\b', rest):
        rest = rest[3:]  # "Hosting of the alumni portal on EC2" -> "Hosted the alumni portal on EC2"
    elif re.match(r'(?:of|for)\b', rest) and base not in ('look', 'work', 'follow'):
        return f'Provided {text[:1].lower()}{text[1:]}' if word == 'hosting' else None
    phrase = re.split(r'\s+(?=(?:' + PREPOSITIONS + r')\b)|' + STOPS, rest, maxsplit=1)[0].split()
    single = _singular(phrase[-1]) if phrase else ''
    if base == 'work' and re.search(r'\bto\s+[a-z]+\s[^,]*,', rest):
        return None  # "Work with teams to gather requirements, develop models, and deploy solutions": whose part was what?
    if base in ('look', 'work') and not re.match(r'(?:after|into|for|with|on|as|closely)\b', rest) \
            or base in ('share', 'store', 'host', 'pull', 'push', 'work') and word == base and len(phrase) in (1, 2) \
            and (phrase[-1] == single or base in ('push', 'pull')) and single in THINGS | TASKS | IMPLEMENTED | {'request'}:
        return None  # "Store locator in React", "Share button"
    verb = 'created' if base == 'make' and single in CREATED | WRITTEN | DEVELOPED else LIGHT[base]
    rest = re.sub(r'(\band\s+)([a-z]+)(?=\s+\S)', lambda m: m.group(1) + (
        past(m.group(2)) if m.group(2) in BASE_VERBS - NOT_VERBS_AT_START - NOUNS_TOO else LIGHT.get(m.group(2), m.group(2))), rest)
    return plain_part(verb[:1].upper() + verb[1:] + ' ' + rest)


# "Report charts", "Test reports": the noun reading of a word that can also open a line as its verb.
THING_AFTER = (r'(?:charts?|graphs?|dashboards?|pages?|screens?|templates?|layouts?|scripts?|forms?|modules?|components?|apis?|endpoints?|'
               r'portals?|tools?|apps?|widgets?|services?|documents?|diagrams?|notebooks?|features?)')
# Words that are verbs too but name a business far more often: "Port traffic dashboards in Power BI" is about a harbour.
NAMED_FOR = re.compile(r'^\W*(?:port|shift|stock|seat|plant|permit|leave|trade|book|ticket|order|claim|crew|park|water|fee|issue|request)\s+'
                       r'(?!(?:the|a|an|our|all|new|old|legacy|existing|these|those|this|its|their)\b)(?:[a-z-]+\s+){1,2}'
                       + THING_AFTER + r'(?=\s*(?:(?:' + PREPOSITIONS + r'|that|which)\b|[.,;]|$))(?!\s+(?:to|from|into|onto)\b)', re.IGNORECASE)
NAMED_THING = re.compile(r'^\W*(?:report|process|log|map|record|index|tag|plan|score|support|release|profile|query|export|import)\s+'
                         + THING_AFTER + r'\s*(?:(?:' + PREPOSITIONS + r'|that|which)\b|[.,;]|$)', re.IGNORECASE)


# The same for one word: "Releases with Argo CD", "Queries in PostgreSQL", "Logs shipped to Elasticsearch", "Model served with
# FastAPI", "Stock report automated in Excel"; and for fixed pairs: "Load tests in k6", "Route 53 records", "Use of Python".
PLURAL_NAME = re.compile(r'^\W*(?:releases|builds|reports|tests|queries|indexes|scripts|logs|loads|models|designs|updates|backups|records|documents|'
                         r'exports|imports|uploads|downloads|changes|reviews|plans|schedules|upgrades|patches|forecasts|prototypes|profiles|maps)\s+'
                         r'(?:in|with|for|of|on|through|via|between|after|before|during|using|from|every|each)\b|^\W*(?:scripts|queries|models)\s+to\s+[a-z]',
                         re.IGNORECASE)
NAME_DONE = re.compile(r'^\W*(?:model|report|test|record|process|profile|index|map|log|plan|design|release|export|import|query|score|script|build|'
                       r'document|forecast|schedule|backup|update|form|package)s?\s+(?!(?:need|speed|feed|seed)\b)(?:[a-z]+ed|built|written|sent|kept|'
                       r'read|run|set|made)\s+(?:' + PREPOSITIONS + r'|every|each|daily|nightly|weekly)\b', re.IGNORECASE)
FIXED_NAME = re.compile(r'^\W*(?:route\s+53|use\s+of|stored\s+procedures?|(?:load|stress)\s+(?:tests?|testing|balanc\w+)\s+(?!the\b)(?:in|with|for|on|'
                        r'using|of|before|after)|test\s+(?:reports?|results?|summar(?:y|ies)|data)\b(?!\s+(?:the|a|an)\b)|log\s+(?:rotation|cleanup|retention|'
                        r'shipping|collection)|research\s+on|training\s+(?:for|of|to)|query\s+plans?|test\s+runs?|code\s+for|support\s+(?:to|for)|train\s+(?:tickets?|fares?|schedules?|timetables?|timings?|times|bookings?|stations?|seats?|routes?)|test\s+environments?|proof\s+of\s+concept|search\s+(?:by|with|across|over|for\s+\w+\s+by)|[a-z]+-(?:based|driven|oriented|sided|level)\s+[a-z]+)\b', re.IGNORECASE)
# What an application is like: "Runs on Android 10 and above", "Works offline". Nobody "ran on Android 10".
# "Model monitoring for drift", "Release coordination with three teams", "Version control using Git", "Log search in Kibana".
WORK_NAME = re.compile(r'^\W*(?:model|release|log|version|code|test|process|record|load|schedule|report|change|query|index|access|design|query|map|plan)\s+'
                       r'(?:[a-z]{3,}(?:ing|tion|ment)|search|control|merge|clean-?up)(?=\s+(?:' + PREPOSITIONS + r'|and)\b|\.?$)', re.IGNORECASE)
# "Backfill of two years of sales", "Interview of candidates": the verb it is made of tells it.
OF_IT = re.compile(r'^\W*(?:use|import|export|load|launch|release|archive|purge|transfer|sync|design|backfill|interview|clean[- ]?up|split|review|audit|repair|rewrite|redesign|refactor|upgrade|update|rebuild|restore|replacement|test|check)\s+of\s+',
                   re.IGNORECASE)
STATE = re.compile(r'^\W*(?:(?:runs|works|loads|opens|fits)\s+(?:offline|online|without|even|in\s+(?:any|all|both|the\s+browser)|on\s+(?:any|all|both|phones?|'
                   r'mobiles?|tablets?|desktops?|android|ios|iphones?|windows|chrome|small|slow|low|old|web)))\b', re.IGNORECASE)


# "Reports are reviewed by the lead", "Builds and tests run in Jenkins": the first word is what the sentence is about, no verb. "Ensured
# backups were running" opens with its verb.
SUBJECT = re.compile(r'^\W*(?!(?:ensur|verif|check|confirm|mak|made|valid|prov|show|not|track|learn|found|saw)\w*\b)'
                     r'(?:(?!(?:that|which|who|where|when|if|what|how|while|because|so|as|until|after|before)\b)[\w./+#-]+\s+){1,4}?'
                     r'(?:is|are|was|were)\s+(?!(?:a|an|the)\s)\w|^\W*(?:builds|tests|reports|checks|loads|schedules|scans|updates|backups)\s+'
                     r'(?:and\s+[a-z]+s\s+)?(?:run|ran|fail|pass|start|go)\b', re.IGNORECASE)


def names_a_thing(text):
    """The line opens with a name whose first word could be read as its verb: "Report charts in Matplotlib" (but "Test login
    pages" and "Export the reports" are work told in the present tense), or says what the application is like."""
    text = str(text or '')
    return opens_with_a_name(text) or plural_name(text) or unclear(text) or _known_name(text)


def _known_name(text):
    return any(rule.match(text) for rule in (NAMED_THING, NAMED_FOR, PLURAL_NAME, NAME_DONE, FIXED_NAME, WORK_NAME, OF_IT, SUBJECT, STATE))


def _doing_line(text):
    """"Creating dashboards for the HR team" -> "Created dashboards for the HR team"; "Responsible for writing and running the
    API tests" -> "Wrote and ran the API tests". Only when every action of the line can be told; else None."""
    from .language import LATER_VERBS, base_of, past
    duty = re.match(r'(?:(?:was\s+|am\s+|is\s+)?responsible\s+for|duties\s+included?|in\s+charge\s+of)\s+(?:the\s+)?', text, re.IGNORECASE)
    rest = text[duty.end():] if duty else text
    single = None if duty else doing(rest)
    if single and not re.search(r'(?:,|\band)\s+[a-z]+ing\s+\w', single[1]):
        return past(single[0]).capitalize() + ' ' + single[1]
    match = re.match(r'([A-Za-z]+ing)(?:(\s+and\s+|,\s*(?:and\s+)?)([a-z]+ing))?\s+(?!(?:' + PREPOSITIONS + r')\b)(?=[\w(])', rest)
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


def document_topic(line):
    """A document can be read, edited, reviewed or authored. A title alone says none of these."""
    text = line.strip(' .')
    head = re.split(r'\s+(?:in|for|on|with|by|about|to|from|of|that|every)\s+', text, maxsplit=1, flags=re.I)[0]
    if not re.fullmatch(r"(?:[\w.+/#-]+\s+){0,6}(?:checklists?|notes?|guides?|manuals?|specifications?|"
                        r"runbooks?|playbooks?|templates?|agendas?|documents?)", head, re.I):
        return False
    first = head.split()[0].casefold()
    return not (first in {'i', 'we', 'wrote', 'built', 'made', 'kept', 'read', 'sent', 'help', 'reviewed',
                          'write', 'create', 'update', 'edit', 'maintain', 'maintained', 'prepare', 'use',
                          'creating', 'writing', 'editing', 'updating', 'reviewing', 'indexing'}
                or first.endswith('ed'))


# A short note can state the object, method and purpose in a single line.
# Only explicit connectors count. Never attach an adjacent skill or another line.
def structured_note(text):
    parts = re.split(r'\s*;\s*', text.rstrip('.'))
    if not 2 <= len(parts) <= 3:
        return text
    main = parts[0]
    if not re.fullmatch(r'(?:Wrote|Built|Tested|Checked|Validated|Created|Updated|Reviewed|Compared|'
                        r'Fixed|Tracked|Prepared|Verified|Analyzed|Developed|Implemented|Processed|'
                        r'Configured|Documented|Investigated|Supported|Helped) [\w #+./-]+', main, re.I):
        return text
    details = {}
    for part in parts[1:]:
        pair = re.fullmatch(r'(using|with|for|to|including|before|after):\s+([\w #+./-]+)', part, re.I)
        if not pair or not pair[2].strip() or re.search(r'\b(?:not|never|possibly|maybe|pending|planned)\b', part, re.I):
            return text
        key = pair[1].lower()
        if key in details or key in ('using', 'with') and set(details) & {'using', 'with'}:
            return text
        details[key] = pair[2]
    return main[:1].upper() + main[1:] + ''.join((', ' if k == 'including' else ' ') + k + ' ' + v
                                                for k, v in details.items()) + '.'


def as_work(line):
    """``line`` as a statement of the work done (see the module), or unchanged. Idempotent; a line that already opens with an
    action verb is never touched."""
    from .language import NOUN_OPENING, listed_note, opening_form, words
    text = listed_note(' '.join(str(line or '').split()))
    if document_topic(text):
        return text
    text = structured_note(text)
    if len(words(text)) < 2:
        return text
    if not (NOUN_OPENING.match(text) or names_a_thing(text)) and opening_form(text) is not None:
        return text
    told = done_to_it(text)
    if told and not STATE.match(text) and not _known_name(text):
        from .language import past
        return past(told).capitalize() + text[len(told):] + ('' if text[-1] in '.!?' else '.')
    if STATE.match(text) or (unclear(text) or surely_its_verb(text)) and not _known_name(text):
        return text
    for rule in (_people_line, _passive_line, _light_line, _tool_line, _system_line, _systems_line, _told_of_it, _done_line, _used_line,
                 _doing_line, _action_line, _thing_line, _activity_line):
        told = rule(text)
        if told:
            return told if told[-1] in '.!?' else told + '.'
    return text
