"""Whether the word a note opens with is its verb, or the first word of a name.

"Restore databases", "patch servers" and "code pages" tell what was done. "Restore drills", "patch rounds" and "code walkthroughs"
name something, and reading them as verbs says another thing than the candidate did ("Restored drills for RDS", unseen people,
26 Dec 2026). English does not mark the difference, so it is settled by what follows: such a word is a verb only before
something that is really done to it (``DONE_TO``), before an article, a number or the like, or, for words that are verbs far
more often, unless what follows makes a name of it (``NAMED``). What is unknown counts as a name, and a name the wording rules
have no plain verb for prints as typed: never a wrong verb, whoever wrote it."""
import re

PREPOSITIONS = ('in|with|using|on|for|from|to|via|through|across|between|by|of|at|into|under|over|during|per|before|after|behind|about|against|'
                'without|within|inside|until')
STOPS = r'(?=[,;:(]|\.(?:\s|$))'  # where a phrase ends; the dot of "Socket.IO" and "Node.js" is none
# After one of these the word before is surely a verb: "Test the login page", "Training five manual testers".
SURE = re.compile(r'(?:the|an?|its|their|our|his|her|my|this|these|those|all|each|every|any|both|some|several|many|new|old|legacy|existing|outdated|incoming|broken|missing|failed|stale|unused|duplicate|multiple|various|\d[\d,.]*\+?|one|two|three|four|five|six|'
                  r'seven|eight|nine|ten|eleven|twelve|about|over|up\s+to|more\s+than)\s+(?=\S)', re.IGNORECASE)

_SOFTWARE = '''app application website site portal system tool page screen form module component api endpoint service microservice widget chatbot bot
game extension plugin library feature function dashboard database schema table architecture solution infrastructure network environment cluster
algorithm product prototype interface ui ux flow software integration layout view program platform workflow frontend backend server gateway'''
_TEXTS = 'data record file table csv row document transaction event feed list order product contact statement invoice result dataset catalogue catalog user report'

# The verb: what is done to, all in the singular.
DONE_TO = {verb: set(things.split()) for verb, things in {
    'design': _SOFTWARE + ''' structure hierarchy contract rule test mapping solution data logo banner poster template icon button wireframe query experiment class diagram strategy process brochure flyer survey
              circuit index pipeline model mockup report chart curriculum leaflet newsletter creative''',
    'build': _SOFTWARE + ' logic tooling automation report chart graph package image container binary apk installer dataset cube warehouse lake mart model team trust relationship',
    'test': _SOFTWARE + ' release link button device change fix upload login payment hardware hypothesis model pipeline functionality requirement',
    'deploy': _SOFTWARE + ' build container image change release update stack code fix patch model pipeline',
    'code': 'page screen module component feature function class form template algorithm website app',
    'load': _TEXTS, 'import': _TEXTS, 'export': _TEXTS,
    'lead': '''teams developers engineers testers analysts juniors trainees people members colleagues interns designers scientists project meeting review
             standup making initiative workstream integration migration design development sprint effort delivery group implementation workshop session initiative redesign release testing call
             training squad discussion planning rollout planning module demo hiring transition adoption interview''',
    'clean': 'data dataset file record address list table log text image column csv sheet database input feed entry folder disk room email transcript',
    'secure': '''endpoint api route server network access application app website site system data page panel account bucket database port cluster secret
               environment infrastructure service connection password communication login pod image''',
    'setup': '''server environment pipeline network lab account alert monitoring repository database cluster laptop machine vpn dashboard backup job project tool
              system domain email printer router tracking''',
    'own': 'module feature service roadmap backlog release delivery pipeline system process platform product deployment api quality documentation',
    'complete': '''task ticket project course training certification module assignment story milestone migration work sprint internship audit form order survey
                 documentation testing''',
    'direct': 'team project developer work traffic colleague request', 'bootstrap': 'project cluster environment node instance account repository',
    'present': 'finding result insight report idea demo dashboard paper progress data update design recommendation prototype work',
    'free': '', 'double': '', 'open': 'pull', 'separate': 'concern data service environment',
    'patch': '''server system host machine vm node device library bug vulnerability software os instance laptop desktop pc kernel firmware application
             database container image dependency''',
    'index': 'table column document data field file content record page', 'query': 'database table data api record warehouse',
    'restore': 'database backup data file service system server record table snapshot environment site website access',
    'model': 'data table entity process domain dimension', 'crash': '',
    'audit': 'account access user permission role server system bill invoice data process configuration vendor code website policy book expense inventory',
    'release': 'app application game package library plugin version feature update app application hotfix fix patch software product module package library artifact',
    'log': 'defect bug issue ticket error call time hour request complaint incident event result exception activity message data',
    'report': 'bug defect issue incident error finding problem progress status result metric vulnerability outage kpi number figure revenue risk',
    'process': '''invoice order claim payment file data image record request application transaction refund form payroll event message ticket return batch log
               salary bill video text document''',
    'track': '''expense order defect bug issue metric kpi inventory progress shipment attendance time delivery asset cost budget stock package parcel ticket
             change status project usage task risk lead hour vehicle location sale experiment spend spending''',
    'document': '''lineage logic migration query metric dataset pipeline mapping api requirement process procedure step endpoint issue finding workflow change code design solution test result defect bug architecture system
                standard configuration decision meeting incident outage data setup installation schema feature policy lesson practice case''',
    'review': '''implementation backlog test pipeline configuration migration code request design document requirement log report script case plan contract application change resume query pr data test content article
              policy work model spec specification story invoice''',
    'schedule': 'job meeting interview report backup task appointment post call shift class dag query pipeline maintenance delivery visit refresh workflow session demo',
    'plan': 'sprint project release migration capacity event test trip route campaign lesson work budget rollout workshop',
    'map': 'requirement process field data column entity journey network value table dependency',
    'record': 'data transaction expense attendance result video sale demo minute reading payment entry measurement sample issue',
    'score': 'offer lead customer application model risk record candidate loan transaction', 'claim': '', 'stock': '', 'order': 'part item supply equipment material',
    'tag': 'image resource data photo post ticket record document release build customer',
    'issue': 'invoice ticket refund certificate card pass receipt token'}.items()}

# ... but before these the noun is the usual reading: "Test environment for QA", "Design system for the web team", "Build server".
for _verb, _things in (('test', 'architecture environment server database cluster infrastructure solution tool table schema network'), ('design', 'system'),
                       ('build', 'server tool workflow environment infrastructure cluster plugin platform network')):
    DONE_TO[_verb] -= set(_things.split())

# ... and what surely makes a name of them. Any other plural after them can be read both ways ("Test backups every month").
NAMES_OF = {verb: set(things.split()) for verb, things in {
    'design': 'pattern token doc brief award guideline change spec specification document note standard principle decision portfolio contest',
    'build': 'failure pipeline script agent log queue time number error warning artifact job step status tool server environment workflow',
    'test': '''case script suite plan data result environment cycle scenario automation coverage step sheet strategy bed lab account score paper book kit
             certificate server phone centre center user builder class method framework document''',
    'deploy': 'key hook script pipeline step job tool', 'code': 'sample snippet quality coverage standard smell camp editor quiz change base owner gate comment example split splitting',
    'load': 'balancer time alert failure script job shedding test error state spinner graph figure', 'import': 'job screen script button error tool wizard feature module log option page',
    'export': 'job screen script button error tool wizard feature module log option page', 'patch': 'management report schedule status script level job',
    'index': 'tuning maintenance page design usage', 'query': 'plan tuning fix log optimisation optimization performance builder result editor time cache tool screen',
    'restore': 'test point script step time procedure job', 'model': 'registry card drift score file accuracy version endpoint result metric artifact parameter alert',
    'crash': 'report log rate free fix alert dump analytic course', 'audit': 'log finding fix table screen file query script report',
    'release': 'build checklist train calendar branch call manager day night cycle script pipeline tag process script board plan job', 'log': '''book retention parser viewer level file shipping
     table alert query dashboard screen collector agent''', 'report': '''card builder filter template page screen format header chart dashboard module query script job viewer
     schedule layout server generator pack''', 'process': 'map flow change diagram improvement documentation automation guide chart engineer owner monitor',
    'track': 'record list and', 'document': 'upload template type management scanner viewer store library portal scan search checklist number', 'review': '''comment score board cycle checklist app
     site portal page widget star rating screen form module process tool''', 'schedule': 'change screen board planner conflict', 'plan': 'document page', 'map': '''view tile marker
     pin screen page feature app widget''', 'record': 'player keeping label screen page type', 'score': 'card board sheet endpoint table page chart screen threshold', 'claim': '''form
     dashboard screen page file portal module status report number letter app''', 'stock': '''alert report app page screen count list price movement register take sheet module file level
     dashboard value table feed data''', 'order': '''screen page form status history ticket tracking flow table book number report module return summary list service api event queue email app
     confirmation dashboard data entry''', 'tag': 'line cloud filter list page', 'issue': 'tracker list board log template report tracking type'}.items()}
# What people build comes with these words before it: "Design login page" is a verb where "Design award site" may be a name.
_BUILT_WITH = set('''login signup sign-up register registration home landing web website user database product payment admin responsive profile checkout cart search contact
mobile company college student employee e-commerce ecommerce simple menu booking inventory portfolio feedback shopping landing main new custom internal interactive rest crud chat
java react angular python sql django flask spring static dynamic multi-page single-page full front back data relational basic online small'''.split())

# Verbs far more often: what makes a name of them.
NAMED = {verb: set(things.split()) for verb, things in {
    'check': 'box list digit in out point sum', 'monitor': 'stand setup screen mount', 'fix': 'list window', 'install': 'script guide step rate base kit',
    'train': 'ticket fare schedule time timing booking station seat route timetable status delay set',
    'support': '''ticket rota desk call hour request page queue chat email shift line agent bot portal case number contact centre center message group
     engineer analyst executive specialist representative role system tool plan contract form screen section''',
    'supply': 'chain order list store', 'return': 'order label policy flow screen form', 'store': 'performance sale revenue footfall inventory opening chain audit manager owner keeper locator location staff hour page visit front listing layout room credit policy', 'host': 'family name header machine list city',
    'drive': 'folder link space test sheet', 'correct': 'answer option parsing output result', 'produce': 'order stock supplier buyer price seller', 'champion': 'list role program',
    'engineer': 'rota team roster', 'architect': 'review team', 'meet': 'link', 'follow': 'up ups', 'explore': 'page tab screen view button section',
    'compare': 'page tab screen view button section', 'discover': 'page tab screen view button section', 'visualize': 'page tab screen view button',
    'apply': 'page button form link', 'learn': 'page tab section',
    'share': 'price button holder market value link count icon screen sheet capital register', 'trade': 'report book data show date log history ledger screen', 'launch': 'page plan checklist date screen event',
    'merge': 'statement request conflict rule queue script', 'commit': 'message hook rule history', 'debug': 'log build tool screen mode session',
    'edit': 'screen page form history button mode option', 'control': 'panel room system plan chart unit flow logic board',
    'access': 'control log right review card point key policy token request management level list role', 'sort': 'order option button filter key',
    'source': 'record code control file data system map table', 'author': 'bio page portal profile list name', 'backfill': 'job script run process task pipeline', 'brainstorm': 'session meeting board',
    'compute': 'cluster instance node cost engine resource service capacity environment', 'coordinate': 'system data mapping transformation',
    'instrument': 'panel cluster data reading calibration list page control log', 'join': 'query condition request screen link flow key page',
    'mentor': 'portal app dashboard matching booking program programme profile meeting session feedback network list',
    'outline': 'view map button', 'partition': 'key table scheme strategy count column pruning plan maintenance job rule layout map setup',
    'plot': 'screen page function style title', 'refactor': 'work plan ticket project task', 'render': '''time engine farm function loop test speed block props service
     job queue script''', 'run': 'time book sheet rate tracker history list plan screen stat chart summary data map', 'select': '''box query menu list option component
     screen field input''', 'set': 'top design list operation menu theory score code builder', 'size': '''chart guide filter selector option table limit check estimate
     picker report field''', 'structure': 'diagram change chart tree plan design', 'submit': 'button form handler action event',
    'write': 'access api performance path up throughput load lock speed latency',
    'style': 'guide sheet change fix rule library', 'split': 'screen test view key',
    'sync': 'retry job script error issue call meeting service status button logic engine tool', 'route': '''map planner optimisation optimization planning guard table change
     finder screen page list handler sheet data file module test''',
    'update': 'script job notice statement button reminder log note manager trigger cycle', 'upgrade': 'path plan step script project guide note window',
    'aggregate': 'storage table function', 'upload': 'period bar screen page form button feature api service module limit size progress widget component endpoint flow error speed',
    'package': 'manager update delivery tracking version upgrade file list name booking tour', 'partner': '''portal api team onboarding meeting integration program page
     dashboard site login''', 'pilot': 'project run study test phase launch site rollout program release', 'port': 'forwarding scan rule setting authority',
    'profile': 'page screen photo picture view form module card section setting setup header editing report', 'program': '''manager management committee page office plan
     budget schedule guide fee note''', 'market': 'analysis research data report analysis study trend price basket segment survey share watch visit',
    'label': 'definition printer design template maker sheet text change quality error studio printing encoder', 'interview': '''panel question schedule note scheduling coordination
     process app slot feedback round screen booking''', 'guide': 'book page line app', 'help': '''desk page center centre section text article file screen menu document line
     video content ticket portal topic''', 'rank': 'tracker tracking list page report', 'scale': 'model factor reading test set',
    'scope': 'document change creep note statement discussion call review meeting', 'script': '''change file library error fix review writing maintenance run update migration
     kit execution''', 'segment': 'report analysis page size list performance data', 'transform': 'job script step rule logic layer function stage view',
    'triage': 'call meeting board queue note duty session rota tool', 'version': '''control history upgrade update number check change bump note tag management
     migration''', 'wire': 'frame transfer diagram harness', 'benchmark': 'test suite report run result study script data score comparison tool price',
    'balance': 'sheet check report transfer inquiry enquiry screen page update reconciliation alert', 'capture': 'screen page form module tool device rate',
    'catalog': 'page module service app update screen import api management data search site', 'catalogue': '''page module service app update screen import api management data
     search site''', 'change': 'request log set order management window control note ticket history list tracker report approval board event plan',
    'address': 'book form field validation lookup verification screen page change search data proof list label', 'compile': 'error time script step job flag issue',
    'draft': 'version mode status save list copy', 'estimate': 'sheet page report module template screen form tool review request approval',
    'experiment': 'tracking log result report design setup note run dashboard data platform', 'extract': 'job script file report layer step process logic query program',
    'forecast': 'accuracy report model sheet accuracy dashboard screen page data review error tool job file horizon template', 'mock': '''api test data interview server exam service
     drill up screen object response class audit design''', 'prototype': 'app screen board model testing demo review build version page circuit design',
    'rebuild': 'script job step plan project', 'redesign': 'project work plan', 'rewrite': 'rule project plan work', 'repair': '''ticket order request tracker service shop
     booking job history status app module estimate log cost''', 'register': 'page screen form module api entry service office',
    'research': 'paper project report work assistant study data article group internship note publication finding topic thesis lab survey', 'use': 'case',
    'transfer': 'screen module limit page api job script learning order request form service certificate feature history fee desk'}.items()}
# As often things as deeds: before one thing without an article they are the first word of its name, whatever it is, for a verb is
# not followed by one: "Market data feed", "Interview scheduler", "Change data capture"; "Market products" is a verb.
AS_OFTEN_A_NAME = set('''train join share trade interview market change capture scale rank research source style partner pilot port profile program label guide
route script segment version wire benchmark balance catalog catalogue address experiment forecast mock prototype package control access scope author mentor
partition plot size structure rework compute instrument store host produce drive'''.split())
PAIRS = re.compile(r'(?:track and trace|drag and drop|pick and pack|import and export|search and filter|like and share|read and write|copy and paste|'
                   r'test and trace|load and performance|design and code)\s+(?!(?:the|an?|all|its|their)\b)(?=[a-z])', re.IGNORECASE)
IN_OR_OUT = re.compile(r'(?:check\s+(?:in|out)|(?:sign|log)\s+(?:in|up|out)|(?:pick|follow|clean)\s+up|drop\s+off)\s+(?=[a-z])', re.IGNORECASE)  # "Check in screen"
# "Routes planned with Google Maps", "Labels checked by a second person": the first word is what it was done to.
DONE_BEHIND = re.compile(r'(?:[a-z]+ed|sent|kept|built|shown|written|taken|drawn|made|given|lost|sold|won|spent|paid|found|held|met|bought|brought|caught|left|done|seen|told|begun|led|'
                         r'fed|taught|grown|driven|chosen|broken|stolen|frozen|eaten|hidden|read)\s+(?:' + PREPOSITIONS + r'|every|each|daily|weekly|monthly|twice|once)\b')
PURPOSE = re.compile(r'\b(?:using|ensuring|to\s+(?:manage|support|maintain|ensure|enforce|improve|reduce|enable|provide|meet|handle|allow|keep|help|standardi[sz]e|'
                     r'automate|simplify|verify|validate|track|monitor|prevent|identify|store|process|streamline))\s+\w', re.IGNORECASE)
# With no object at all these are things: "Export to Excel for managers", "Index on the phone column", "Support for 200 users".
ALONE = set('''sort filter search group plot partition label process cache access audit balance benchmark change control draft edit estimate export forecast guide import index install interview label launch load map
measure model patch pilot plan profile prototype query rebuild record redesign repair research restore review rewrite route schedule score
script segment setup support sync triage update upgrade upload version'''.split())
ALONE_FOR = ALONE | set('design test build release log report document fix lead'.split())  # before "for" and "of" only
# Happenings and results, which nobody "patches", "codes" or "designs": after any of the words above they make a name of it.
HAPPENING = set('''round drill walkthrough rehearsal retro retrospective session meeting workshop demo standup handover trial inspection failure trail
clean-up cleanup ups retest retesting retraining rework rotation backlog freeze window note review audit rebuild rewrite'''.split())
# Verbs in "-ing" that are the first word of a name before a thing of an application: "Booking screens", "Onboarding pages".
TRADES = set('''billing booking landing pricing shipping onboarding reporting marketing training parking ticketing accounting banking scoring matching
messaging trading gaming tracking ordering staging loading hosting staffing learning monitoring lending rating polling routing logging
shopping voting dating bidding ranking forecasting tutoring coaching streaming catering farming cleaning recruiting recruitment dining mapping scheduling planning'''.split())
# Of these, the ones that are just as well done to jobs, data and orders: "Loading data", "Scheduling jobs", "Tracking orders".
DONE_TOO = set('tracking ordering loading hosting monitoring routing logging cleaning mapping scheduling planning streaming scoring matching ranking forecasting'.split())


_ENDS_IN_S = set('status campus bus virus corpus radius bonus nexus consensus focus census chorus'.split())


# What the other words of ``NAMED`` are done to. Anything else after them can be read both ways, so the line stays as typed:
# "Store performance dashboards" (of a shop chain) was once printed as "Stored performance dashboards".
_PEOPLE = 'developer engineer junior intern tester analyst trainee student team staff user customer colleague joiner hire employee member scientist'
_SYSTEMS = '''server service application app system database cluster network pipeline job workflow process site website platform portal infrastructure
environment instance container pod queue api endpoint device machine'''
USED_ON = {verb: set(things.split()) for verb, things in {
    'address': 'issue bug feedback comment concern bottleneck vulnerability finding defect complaint risk gap error problem crash',
    'aggregate': 'data metric log result event record', 'author': 'script runbook document', 'backfill': 'data table partition record', 'balance': 'load account ledger book',
    'benchmark': 'model algorithm framework database', 'cache': 'response query result data page image session list detail product menu',
    'capture': 'requirement data image photo signature event screenshot payment metric', 'catalog': 'product asset item book', 'catalogue': 'product asset item book',
    'check': _SYSTEMS + ' fix log report bug backup data result code file link invoice bill stock alert account output entry figure total number order design dashboard ticket',
    'commit': 'change code', 'control': '', 'draft': 'email letter document policy contract proposal reply', 'drive': 'adoption', 'estimate': 'effort cost task story timeline',
    'fix': '''bug issue defect error crash vulnerability problem failure test layout glitch typo fault warning leak flaw regression''',
    'forecast': 'demand sale footfall spend', 'guide': _PEOPLE, 'host': 'site website app application platform api portal', 'interview': 'candidate user applicant',
    'label': 'image data photo record text', 'launch': 'app site website product campaign instance feature', 'market': 'product', 'measure': '''performance time accuracy
     coverage latency result usage speed''', 'mentor': _PEOPLE, 'merge': 'branch file change code data record table', 'mock': 'api service response call dependency',
    'monitor': _SYSTEMS + ' log metric performance alert traffic health usage cost dashboard backup build deployment resource kpi sla task execution latency playbook dag error',
    'package': 'application app model service code chart library', 'partition': 'data table', 'plot': 'result chart graph curve loss trend', 'port': 'code application app report module script service plugin screen page',
    'profile': 'code query data application', 'program': 'robot microcontroller plc', 'prototype': 'feature screen', 'rank': 'candidate result', 'rebuild': 'index site',
    'redesign': 'page site website screen app dashboard', 'repair': 'laptop printer computer device pc', 'rewrite': 'query script code module', 'route': 'call request ticket traffic',
    'scale': _SYSTEMS, 'segment': 'customer user', 'share': 'status progress file report feedback update knowledge insight finding document result', 'sort': 'data result order photo',
    'source': 'candidate material data', 'store': 'data record file image photo log message session token event document detail result information', 'style': 'component page form screen layout element',
    'supply': '', 'return': '', 'support': _PEOPLE + ' ' + _SYSTEMS + '''  client manager branch product release migration deployment project operation function vendor teacher department process uat testing rollout
     store move decision planning analytic growth processing decision-making development query workflow''',
    'sync': 'data contact order note file', 'train': _PEOPLE + ' model classifier network algorithm', 'transfer': 'data file record', 'transform': 'data record file feed',
    'triage': 'ticket bug issue defect incident alert', 'update': '''status record page content website data profile document stock price library package dependency script ticket report
     site system software list spreadsheet sheet configuration documentation inventory schema plugin module test case dashboard''', 'upgrade': _SYSTEMS + ' version library framework package os plugin',
    'upload': 'file photo document image data report product', 'version': 'api data model schema', 'use': 'python java sql git'}.items()}
# The rest of the verbs that are nouns too, with what they are done to. "Access rules per depot" was once printed as "Accessed rules".
USED_ON.update({verb: set(things.split()) for verb, things in {
    'access': '', 'architect': _SOFTWARE + ' pipeline structure', 'break': 'monolith', 'champion': '', 'change': 'currency setting configuration password colour color layout', 'cluster': 'customer document shop text user',
    'coach': _PEOPLE, 'compose': 'email letter screen', 'compute': 'metric feature statistic', 'debug': 'issue error code api script application app service test problem crash query pipeline job program', 'delegate': 'task work',
    'draw': 'diagram chart plan map wireframe', 'edit': 'video photo image content article text page', 'embed': 'dashboard report chart video', 'engineer': 'feature prompt solution pipeline system', 'experiment': '',
    'extract': 'data row feature text record value information metric insight field table', 'fetch': 'data record price detail result news weather', 'fill': 'form gap', 'filter': 'data result list log alert record row comment lead spam',
    'grant': 'access permission', 'hand': '', 'handle': '''return ticket request error incident refund escalation call issue query payment exception customer data deployment release complaint event
     backup failure webhook state order client support''', 'help': _PEOPLE + ' client student', 'install': 'printer software package server window update patch driver tool antivirus os laptop router camera',
    'instrument': 'service app application code api', 'join': 'table data file stream dataset', 'pair': '', 'pilot': '', 'partner': '', 'paint': '', 'photograph': '', 'produce': 'report document chart', 'raise': '''bug defect ticket invoice
     issue request pr''', 'register': 'user vendor customer member student farmer asset device patient', 'research': '', 'run': 'test suite script query cluster job server report campaign migration workshop training sprint standup experiment container',
    'script': 'test dump deployment backup', 'select': 'feature model vendor', 'shadow': _PEOPLE, 'size': '', 'slim': 'image', 'split': 'data dataset system file monolith bill traffic',
    'structure': 'code project data', 'study': 'data requirement', 'text': '', 'trade': '', 'tutor': _PEOPLE, 'wash': '', 'wire': 'api component', 'correct': 'data record error entry bug', 'direct': '', 'follow': ''}.items()})
# Before one thing without an article these are its name whatever it is: "Study planner with reminders".
_FIRST_OF_ONE = set('study hand coach break shadow help run pair paint champion cluster access research size text trade photograph pilot partner wash change'.split())
# "-ing" words that name a thing as often as they tell a deed ("Opening balances", "Building blocks"): a deed only with one of these,
# or with what their verb is done to.
DOING_ON = {word: set(things.split()) for word, things in {
    'opening': 'ticket account', 'closing': 'ticket defect issue bug', 'working': '', 'leading': 'team standup meeting call developer engineer tester junior', 'guiding': _PEOPLE, 'running': 'test script query job report server suite',
    'serving': 'model page image', 'selling': '', 'buying': '', 'reading': 'log', 'spending': '', 'cutting': '', 'rating': 'product driver', 'ranking': 'result candidate product shop', 'setting': 'alert laptop alarm', 'matching': '''name
     statement invoice payment order post record''', 'mapping': '', 'loading': '', 'trading': '', 'sorting': 'email order result data', 'counting': 'bed stock vehicle people item', 'billing': '', 'building': '''api rest reusable page service
     report chart screen app website dashboard component pipeline model form module application tool etl ui''', 'operating': '', 'planning': 'route shift sprint release', 'scoring': 'vendor lead customer', 'logging': 'defect error bug call issue login',
    'tracking': 'cost expense status order bug', 'testing': 'api screen page form app website module release payment', 'training': _PEOPLE + ' manager model', 'monitoring': 'job log server alert pipeline database', 'cleaning': 'data name record file',
    'packing': '', 'printing': 'label bill invoice', 'posting': 'update', 'listing': '', 'mailing': 'report invoice receipt', 'messaging': '', 'marking': 'attendance', 'pricing': '', 'coding': 'page screen reply', 'drawing': 'diagram', 'filing': '', 'filling': 'form gap',
    'holding': '', 'lending': '', 'moving': 'file stock data server', 'offering': '', 'paying': 'vendor', 'picking': '', 'playing': '', 'polling': '', 'processing': 'refund order claim invoice payment data image', 'recording': 'video sale attendance',
    'reporting': 'bug issue defect error', 'returning': '', 'saving': 'draft data file', 'scanning': 'barcode image document', 'shopping': '', 'signing': 'pdf document', 'staffing': '', 'starting': '', 'streaming': 'data video event log',
    'teaching': 'basic student junior', 'timing': '', 'turning': '', 'viewing': '', 'visiting': 'client customer site', 'voting': '', 'waiting': '', 'walking': '', 'warning': '', 'watching': 'log', 'writing': '''case note sql test script query code
     document report article api function python java selenium macro policy runbook blog content''', 'hosting': 'portal site website app model api', 'sharing': 'file result report', 'switching': '', 'sampling': '', 'learning': '', 'grading': '', 'marketing': '',
    'caching': 'menu result response page query data', 'clustering': 'customer shop', 'routing': 'ticket request call', 'scaling': 'server service', 'styling': 'page component', 'tagging': 'resource image', 'tuning': 'query index model job parameter',
    'versioning': 'api data', 'wiring': '', 'joining': 'feed table data file', 'comparing': 'model price', 'supporting': _PEOPLE, 'handling': '''escalation failure refund webhook error ticket request complaint call incident exception
     return payment customer query''', 'generating': 'caption report invoice data', 'packaging': 'app model'}.items()}

# Things first and deeds second. Before several things they are told as the first word of a name only where the two make one:
# "Name badges", "Email templates"; "Match invoices to payments" and "Scan documents into SharePoint" stay as typed.
THINGS_OF = {thing: set(heads.split()) for thing, heads in {
    'answer': 'key sheet', 'back': 'screen', 'badge': 'design', 'batch': 'job script', 'bill': 'photo reminder template', 'block': 'diagram list', 'book': 'list review', 'bookmark': 'list', 'call': 'log note report recording',
    'card': 'payment component', 'cash': 'report', 'chart': 'component', 'chat': 'log message', 'collect': '', 'comment': 'box thread', 'contact': 'form list page', 'contract': 'reminder template',
    'copy': '', 'cost': 'report sheet dashboard alert center centre', 'date': 'filter picker', 'deposit': 'slip form', 'discount': 'code rule', 'dispute': 'form ticket', 'email': '''template reminder alert notification
     message campaign report queue job digest receipt list newsletter header signature''', 'face': 'attendance', 'field': 'visit form report', 'file': 'upload check format export import', 'fit': '', 'flag': '', 'flow': 'chart diagram',
    'form': 'validation field check screen page component', 'format': 'check', 'function': 'test key', 'grade': 'sheet report', 'grid': 'layout', 'group': 'policy', 'head': '', 'hire': '', 'image': 'tag scan gallery upload',
    'input': 'check form', 'invoice': 'template pdf report reminder screen', 'key': '', 'layer': '', 'leave': 'form report module screen', 'limit': '', 'link': 'check', 'list': 'page screen view',
    'loan': 'form rule check report', 'lock': '', 'mail': 'template alert merge', 'mark': 'sheet card', 'match': 'report result score', 'message': 'template queue', 'name': 'badge tag plate', 'note': '',
    'offer': 'letter banner', 'open': '', 'page': 'test template layout component', 'parse': '', 'pay': 'slip sheet', 'phone': 'number script', 'place': '', 'play': 'release', 'point': '', 'poll': '', 'post': 'check',
    'power': 'dashboard report', 'price': 'list alert report chart tag feed', 'print': 'layout', 'push': 'notification alert message', 'question': 'paper bank', 'queue': 'token alert worker',
    'quote': '', 'rate': 'limit alert', 'reference': '', 'refund': 'form event screen report rule', 'reply': 'template', 'result': 'sheet page', 'row': 'count check', 'sample': 'report app', 'scan': 'report result log',
    'scope': 'document note', 'screen': 'recording design', 'seat': 'check map', 'service': 'message worker test', 'shape': '', 'shift': 'report plan roster', 'ship': '', 'sign': 'sheet', 'site': 'report visit map', 'sketch': '', 'slot': 'check', 'smoke': 'test',
    'spot': 'check', 'staff': 'token list roster report', 'stage': '', 'state': 'chart diagram', 'step': '', 'stock': 'report alert sheet', 'stream': '', 'survey': 'answer form report result chart', 'switch': '', 'table': 'test',
    'target': '', 'task': 'list board template reminder', 'team': 'report calendar', 'ticket': 'priority report template dashboard', 'time': 'sheet slot report zone', 'title': '', 'token': 'refresh', 'total': '',
    'touch': '', 'tour': '', 'translate': '', 'trend': 'chart report line', 'trial': '', 'trigger': '', 'unit': 'test', 'value': '', 'view': 'model', 'visit': 'note report', 'cover': 'letter page', 'refresh': 'token rate', 'save': '', 'toggle': 'switch button', 'turn': '', 'trim': '', 'wrap': '',
    'seed': 'data script file', 'trace': 'log', 'mask': '', 'mirror': '', 'move': '', 'pack': 'list slip', 'pick': 'list', 'pull': 'request', 'rotate': '', 'keep': '', 'swap': 'request', 'drop': 'box zone',
    'count': 'report sheet', 'close': 'report', 'crop': 'form report', 'fund': 'report', 'gather': '', 'hold': '', 'pass': '', 'spend': 'report', 'start': '', 'stop': '', 'stamp': '', 'weigh': '', 'warehouse': 'alert report', 'watch': 'list', 'work': 'order',
    'zip': ''}.items()}


def _of_two_things(word, phrase):
    """``word`` and the several things after it make no name we know, and it may be the verb."""
    head, last = singular(phrase[-1]), phrase[-1].casefold()
    return (last != head or head in MASS) and not {head, last, singular(phrase[0])} & THINGS_OF[word] and not any(w[:1].isupper() for w in phrase)


def _doing_or_name(text):
    """Of a word in ``DOING_ON`` before several things: neither known as its deed nor as the first word of a name."""
    match = re.match(r'\W*([A-Za-z]+)\s+(?=\S)', text)
    word, rest = match.group(1).casefold(), text[match.end():]
    if SURE.match(rest) or re.match(r'(?:' + PREPOSITIONS + r'|and|or)\b|[,/&]', rest, re.IGNORECASE) or DONE_BEHIND.match(rest) or doing(text):
        return False
    phrase = phrase_after(rest)
    if len(phrase) > 1 and was_done(phrase[-1]):
        phrase = phrase[:-1]
    head = phrase and singular(phrase[-1])
    if not phrase or head == phrase[-1].casefold() and head not in MASS:
        return False
    return not (head in HAPPENING or head in _PLANNED or word in TRADES and head in _OF_A_TRADE)


def _does_or_names(word, rest):
    """Of a word in "-s" before several things: "Tracks orders by phone" tells what is done, "Claims reports by region" may be a name."""
    if word not in DONE_TO and word not in USED_ON and not (word in THINGS_OF and does(word)) or word in ONLY_VERBS or SURE.match(rest) \
            or re.match(r'(?:' + PREPOSITIONS + r'|and|or|&)\b|[,/&]', rest, re.IGNORECASE) or DONE_BEHIND.match(rest):
        return False
    phrase = phrase_after(rest)
    if len(phrase) > 1 and was_done(phrase[-1]):
        phrase = phrase[:-1]
    head = phrase and singular(phrase[-1])
    if not phrase or head == phrase[-1].casefold() and head not in MASS:
        return False
    if word == 'use' or re.search(r'\binto\b', rest) or len(rest.split()) > 7 and PURPOSE.search(rest):
        return False  # "Loads river levels into PostgreSQL": it tells where to
    return head not in DONE_TO.get(word, set()) | USED_ON.get(word, set())


def surely_its_verb(text):
    """The first word is one of ``THINGS_OF`` and here a deed: "Shift old servers to a new rack", "Turn paper forms into web forms",
    "Page through results". No name of a thing is made of it."""
    match = re.match(r'\W*([A-Za-z]+)\s+(?=\S)', str(text or ''))
    word = match and match.group(1).casefold()
    if not match or word not in THINGS_OF and word not in EVERYDAY:
        return False
    rest = text[match.end():]
    phrase = phrase_after(rest)
    if done_to_it(text):
        return True  # "Draw maps for bus routes"
    if word not in THINGS_OF:
        return False
    return bool(SURE.match(rest) or re.match(r'through\b', rest, re.IGNORECASE)
                or re.search(r'\binto\b', rest) and not (phrase and was_done(phrase[-1])) and not DONE_BEHIND.match(rest))


def done_to_it(text):
    """The base verb ``text`` opens with, when what follows is known as what it is done to: "Draw maps", "Raise invoices"; else ''."""
    match = re.match(r'\W*([A-Za-z]+)\s+(?=\S)', str(text or ''))
    word = match and match.group(1).casefold()
    phrase = phrase_after(text[match.end():]) if match else []
    if match and _goes_somewhere(word, text[match.end():]):
        return word
    if not phrase or phrase[-1].casefold() == singular(phrase[-1]) and singular(phrase[-1]) not in MASS or opens_with_a_name(text):
        return ''
    return word if {singular(phrase[-1]), phrase[-1].casefold()} & (USED_ON.get(word, set()) | DONE_TO.get(word, set())) else ''


# These are hardly ever the first word of a name beyond what ``NAMED`` lists.
ONLY_VERBS = set('''submit render write compile visualize compare apply learn discover explore refactor coordinate set meet brainstorm outline'''.split())


def _reads_both_ways(word, phrase):
    """Of a word in ``DONE_TO``, with neither what it is done to nor what makes a name of it behind it."""
    head, last = singular(phrase[-1]), phrase[-1].casefold()
    if head in DONE_TO[word] or last in DONE_TO[word]:
        # "Load trucks list", "Design award site"; but "Design login page", "Clean data", "Test five modules"
        return word in NAMES_OF and len(phrase) > 1 and last == head and head not in MASS and not {w.casefold() for w in phrase[:-1]} & _BUILT_WITH \
            and not any(w[:1].isupper() for w in phrase[:-1])
    if last == head and head not in MASS:
        return word in ('code', 'design', 'build') and singular(phrase[0]) in _BUILT_WITH  # "Code login and signup pages"; else a name
    if word not in NAMES_OF:
        return False
    return not {head, last, singular(phrase[0])} & (NAMES_OF[word] | HAPPENING)


NAMED['cluster'] = set('upgrade setup migration autoscaling node cost size monitoring alert backup maintenance resource access quota health report template config configuration'.split())
_MOVES = set('move migrate convert switch transfer copy turn split merge load sync push pull rewrite relocate upload download'.split())


def _goes_somewhere(base, rest):
    """What is moved is named with where it goes: "Move code from SVN to Git", "Split the file into parts". Surely a deed."""
    return base in _MOVES and not re.match(r'(?:' + PREPOSITIONS + r')\b', rest, re.IGNORECASE) and not DONE_BEHIND.match(rest) \
        and bool(re.match(r'(?:(?!to\b)[\w-]+\s+){1,4}(?:into\s+\S|from\s+(?:[\w.+#-]+\s+){1,4}?to\s+\S)', rest)) \
        and not was_done((phrase_after(rest) or ['x'])[-1])


# The verbs that are told without an object, and the words that then follow: "Work with vendors", "Deploy to AWS". Any other verb of
# work with nothing it is done to is a name: "Help for developers", "Add to cart", "Report on sales".
WITHOUT_OBJECT = {verb: set(words.split()) for verb, words in {
    'work': 'with on across under within alongside', 'deploy': 'to on in with via through using across into', 'migrate': 'from to into',
    'collaborate': 'with on across in', 'coordinate': 'with across between on', 'communicate': 'with across to via', 'liaise': 'with between',
    'interact': 'with', 'partner': 'with', 'consult': 'with on for', 'contribute': 'to', 'participate': 'in', 'assist': 'with in on', 'help': 'with in',
    'respond': 'to', 'report': 'to on', 'test': 'on across against', 'adhere': 'to', 'comply': 'with', 'focus': 'on', 'specialize': 'in', 'specialise': 'in', 'connect': 'to with',
    'integrate': 'with', 'experiment': 'with', 'deal': 'with', 'meet': 'with', 'learn': 'about from', 'engage': 'with', 'publish': 'to on',
    'subscribe': 'to', 'iterate': 'on', 'operate': 'in within under', 'present': 'to at', 'brainstorm': 'with',
    'transition': 'from to', 'negotiate': 'with', 'troubleshoot': 'across on in', 'debug': 'across', 'volunteer': 'at for with', 'write': 'for',
    'compete': 'in', 'speak': 'at', 'train': 'with under', 'study': 'under', 'pair': 'with', 'follow': 'through', 'look': 'after into', 'care': 'for', 'enter': 'into'}.items()}


def _with_no_object(word, rest):
    """Of a verb of work in its base form: a preposition follows at once, and it is no verb that is told so."""
    follows = re.match(r'(' + PREPOSITIONS + r')\b', rest, re.IGNORECASE)
    return bool(follows) and does(word) and follows.group(1).casefold() not in WITHOUT_OBJECT.get(word, ())


def _joined(text):
    """Several words a note opens with that can each be a noun, joined by "and" or commas, before something neither is known to be
    done to: "Build and scan jobs in GitLab CI", "Test and deploy stages"; False for "Build and deploy services", "Build and maintain ..."."""
    match = re.match(r'\W*([A-Za-z]+(?:\s*,\s*[a-z]+)*(?:\s*,)?\s*(?:\band\b|\bor\b|&|/)\s*[a-z]+)\s+(?=\S)', text)
    verbs = match and [word.casefold() for word in re.findall(r'[A-Za-z]+', match.group(1)) if word not in ('and', 'or')]
    if not verbs or PAIRS.match(text) or not all(does(verb) for verb in verbs) or not all(verb in DONE_TO or verb in USED_ON or verb in THINGS_OF or verb in AS_OFTEN_A_NAME for verb in verbs) \
            or any(verb in ONLY_VERBS for verb in verbs):
        return False
    rest = text[match.end():]
    if SURE.match(rest) or len(text.split()) > 8 and PURPOSE.search(rest):
        return False
    phrase = phrase_after(rest)
    if not phrase or re.match(r'(?:' + PREPOSITIONS + r')\b', rest, re.IGNORECASE):
        return True
    thing = {singular(phrase[-1]), phrase[-1].casefold()}
    if singular(phrase[-1]) == phrase[-1].casefold() and singular(phrase[-1]) not in MASS:
        return True  # "Build and release pipeline"
    return bool(any(thing & (NAMES_OF.get(verb, set()) | NAMED.get(verb, set())) for verb in verbs)
                or not any(thing & (DONE_TO.get(verb, set()) | USED_ON.get(verb, set())) for verb in verbs))


def unclear(text):
    """The first word of ``text`` may be its verb or the first word of a name, and nothing tells which: "Update tariff slabs"."""
    match = re.match(r'\W*([A-Za-z]+)\s+(?=\S)', str(text or ''))
    word = match and match.group(1).casefold()
    if _joined(str(text or '')):
        return True
    if match and _goes_somewhere(doing_base(word) or word, text[match.end():]):
        return False
    if match and word in DOING_ON:
        return _doing_or_name(text)
    if match and word not in USED_ON and word not in DONE_TO and word not in THINGS_OF and word.endswith('s'):
        return _does_or_names(singular(word), text[match.end():])
    if not match or word not in USED_ON and word not in DONE_TO and word not in THINGS_OF or word in ONLY_VERBS:
        return False
    rest = text[match.end():]
    if SURE.match(rest) or re.match(r'(?:' + PREPOSITIONS + r'|and|or|&)\b|[,/&]', rest, re.IGNORECASE) or DONE_BEHIND.match(rest):
        return False
    phrase = phrase_after(rest)
    if len(phrase) > 1 and was_done(phrase[-1]):
        phrase = phrase[:-1]
    head = phrase and singular(phrase[-1])
    if phrase and word in DONE_TO and word != 'lead' and len(text.split()) > 8 and PURPOSE.search(rest):
        return False
    if phrase and word in DONE_TO:
        return _reads_both_ways(word, phrase)
    if phrase and word in THINGS_OF:
        return _of_two_things(word, phrase)
    if not phrase or opens_with_a_name(text) or word in _FIRST_OF_ONE and head == phrase[-1].casefold() and head not in MASS:
        return False
    if (head != phrase[-1].casefold() or head in MASS) and len(text.split()) > 8 and PURPOSE.search(rest):
        return False
    return head not in USED_ON[word] and phrase[-1].casefold() not in USED_ON[word]


def singular(word):
    word = word.casefold()
    if word in _ENDS_IN_S or word.endswith('sis'):
        return word  # "Market analysis", "Update status"
    if word.endswith('ies') and len(word) > 4:
        return word[:-3] + 'y'
    if word.endswith(('ches', 'shes', 'xes', 'sses')):
        return word[:-2]
    return word[:-1] if word.endswith('s') and not word.endswith('ss') else word


def phrase_after(rest):
    """The words up to where the first thing ends: "drills for RDS every quarter" -> ["drills"]."""
    if re.match(r'(?:' + PREPOSITIONS + r')\b', rest, re.IGNORECASE):
        return []  # "Help for developers"
    cut = re.split(r'\s+(?=(?:' + PREPOSITIONS + r'|and|or|that|which|where|when|while|if|so|every|each|twice|once|daily|weekly|monthly|nightly|quarterly)\b)|'
                   + STOPS, rest, maxsplit=1)[0]
    return re.sub(r'[.!?]+$', '', cut).split()


def opens_with_a_name(text):
    """The first word of ``text`` could be its verb and is the first word of a name instead (see the module)."""
    text = str(text or '')
    match = re.match(r'\W*([A-Za-z]+)\s+(?=\S)', text)
    word = match and match.group(1).casefold()
    if PAIRS.match(text) or match and _with_no_object(word, text[match.end():]):
        return True
    if not match or word not in DONE_TO and word not in NAMED and word not in ALONE_FOR:
        return False
    rest = text[match.end():]
    if word == 'set' and re.match(r'up\b(?!\s+of\b)', rest, re.IGNORECASE):
        return False
    if DONE_BEHIND.match(rest):
        return True
    if (word, phrase_after(rest)[:1]) in ((a, [b]) for a, b in (('test', 'drive'), ('trade', 'show'), ('trade', 'offs'), ('code', 'camp'))):
        return True
    way = IN_OR_OUT.match(text)
    if way:
        phrase = phrase_after(text[way.end():])
        if phrase and singular(phrase[-1]) == phrase[-1].casefold() and singular(phrase[-1]) not in MASS and way.group(0)[:5].casefold() == 'check':
            return True  # "Check in kiosk"

        return text[way.end():].startswith('of ') or bool(phrase) and singular(phrase[-1]) in _OF_A_TRADE | {'call', 'mail', 'visit', 'round'}
    follows = re.match(r'(?:' + PREPOSITIONS + r')\b', rest, re.IGNORECASE)
    if follows:
        if follows.group(0).casefold() == 'of':
            return True  # "Code of conduct page", "Register of visitors"
        return word in ALONE or word in ALONE_FOR and follows.group(0).casefold() in ('for', 'of')
    if SURE.match(rest):
        return False
    beside = re.match(r'(?:,\s*[a-z-]+)*,?\s*(?:and|or|&)\s+([a-z-]+)(?:\s+(?=\S)|$)', ' ' + rest if rest[:1].isalpha() else rest)
    if beside:  # "Build and deployment pipeline", "Secure and reliable payments"; but "Build and deploy services"
        after = rest[beside.end() - (1 if rest[:1].isalpha() else 0):]
        many = not SURE.match(after) and phrase_after(after)
        return not does(beside.group(1)) or bool(many) and singular(many[-1]) in ('process', 'pipeline', 'workflow', 'stage', 'step', 'cycle', 'phase', 'operation')
    if re.match(r'[,/]', rest):
        return False
    phrase = phrase_after(rest)
    if len(phrase) > 1 and was_done(phrase[-1]):
        phrase = phrase[:-1]  # "Build failures fixed within the day"
    if not phrase:
        return False
    head = singular(phrase[-1])
    if word in DONE_TO and word != 'lead' and head not in HAPPENING and (head != phrase[-1].casefold() or head in MASS) and len(text.split()) > 8 \
            and PURPOSE.search(rest):
        return False  # "Design data modelling structures in Snowflake using SQL to support reporting": a whole sentence
    if head in HAPPENING and head == phrase[-1].casefold() and head not in MASS and word != 'lead':
        return True  # "Document review with the legal team"
    if head in HAPPENING and head not in DONE_TO.get(word, ()):
        return word not in ('schedule', 'plan', 'support', 'record', 'document', 'run', 'lead', 'present', 'submit', 'write', 'set', 'complete', 'own')
    if word in ('secure', 'clean') and (head == phrase[-1].casefold() and (word == 'secure' or head not in MASS)):
        return True  # "Secure login for members", "Clean architecture"; but "Secure endpoints", "Clean data"
    if word in DONE_TO:  # "Lead developers on the portal", but "Lead developer for the portal" is a title
        return head not in DONE_TO[word] and phrase[-1].casefold() not in DONE_TO[word]
    if len(phrase) > 1 and singular(phrase[0]) in NAMED.get(word, ()) or word in AS_OFTEN_A_NAME and phrase[-1].casefold() == head and head not in MASS:
        return True  # "Upload progress bar"
    return head in NAMED.get(word, ())


def plural_name(text):
    """"Changes to the pricing engine", "Plots of error by week", "Reports module in React": the first word is a plural noun; None
    of "Tests login pages" and "Deploys to AWS"."""
    match = re.match(r'\W*([A-Za-z]+s)\s+(?=\S)', str(text or ''))
    word = match and singular(match.group(1))
    if not match or word not in DONE_TO and word not in NAMED and word not in ALONE_FOR or word in ('clean', 'secure', 'own', 'direct', 'present'):
        return False
    rest = text[match.end():]
    if DONE_BEHIND.match(rest):
        return True
    follows = re.match(r'(?:' + PREPOSITIONS + r')\b', rest, re.IGNORECASE)
    if follows:
        return word != 'deploy' and not (word in ('report', 'lead') and follows.group(0).casefold() == 'to')
    if SURE.match(rest) or re.match(r'(?:and|or|&)\s|[,/]', rest) or word == 'lead':
        return False
    phrase = phrase_after(rest)
    if len(phrase) > 1 and was_done(phrase[-1]):
        phrase = phrase[:-1]  # "Reports database tuned for month end"
    return bool(phrase) and phrase[-1].casefold() == singular(phrase[-1]) and singular(phrase[-1]) in _OF_A_TRADE - MASS


_DOES = set()


def does(word):
    """The word is the base form of a verb of work: "deploy", not "deployment"."""
    from .language import BASE_VERBS, LATER_VERBS
    if not _DOES:
        _DOES.update(BASE_VERBS, LATER_VERBS, EVERYDAY, DONE_TO, NAMED, ('send', 'show', 'work', 'help', 'run', 'write', 'set'))
    return word.casefold() in _DOES


def was_done(word):
    """The word is the past tense of a verb of work: "tested", "fetched"."""
    from .language import is_past
    w = str(word or '').casefold()
    return is_past(w) or w.endswith('ed') and any(w in (b + 'ed', b + 'd', b + b[-1] + 'ed') for b in EVERYDAY)


def doing_base(word):
    """The base form of an "-ing" word that is a verb people use for their work: "retesting" -> "retest"; else None."""
    from .language import base_of
    w = str(word or '').casefold()
    if not w.endswith('ing') or len(w) < 6:
        return None
    base = base_of(w)
    if base:
        return base
    if w.startswith('re') and len(w) > 7 and base_of(w[2:]):
        return 're' + base_of(w[2:])
    return next((b for b in EVERYDAY if w in (b + 'ing', b.removesuffix('e') + 'ing', b + b[-1] + 'ing')), None)


# Everyday verbs the action list has no reason to know.
EVERYDAY = set('''break bring choose pay put speed spend submit study show batch slim grant hand post mail text answer pair watch call follow print sell scan file count enter book fill raise close solve send reply attend take make keep give hold meet
draw sketch shadow coach host store fetch cache group crop trim filter search limit format recognise recognize trace agree clear play match approve refresh switch cluster transfer balance sign sample rotate decode encode zip print paint wash photograph convert compare tutor translate label collect chase order pack ship clean mark grade crop merge
rename resize sort copy move add remove delete replace open handle look care share'''.split())
WITH_PEOPLE = set('pair work collaborate coordinate communicate experiment interact partner consult sync meet liaise deal'.split())


def doing(text):
    """(base form, the rest) of a note that opens with work in "-ing" and what it was done to: "retesting bug fixes before each
    release" -> ("retest", "bug fixes ..."); None for a name ("Training sessions", "Scoring model for loans") and where it could
    be either ("Building maintenance portal")."""
    match = re.match(r'([A-Za-z]+ing)\s+(?=\S)', str(text or ''))
    base = match and doing_base(match.group(1))
    if not base or base == 'learn' or all(word[:1].isupper() for word in text.split()):
        return None  # "Engineering Lead" is a title
    word, rest = match.group(1).casefold(), text[match.end():]
    if re.match(r'with\b', rest) and base in WITH_PEOPLE:
        return base, rest
    if re.match(r'(?:' + PREPOSITIONS + r'|and|or)\b|[,/&]', rest, re.IGNORECASE):
        return None
    if SURE.match(rest) or _goes_somewhere(base, rest):
        return base, rest
    phrase = phrase_after(rest)
    if not phrase or word == 'meeting':
        return None  # "Meeting notes in Confluence"
    last, head = phrase[-1].casefold(), singular(phrase[-1])
    many = last != head or head in MASS or not re.fullmatch(r'[a-z]+', phrase[-1])
    if not many:
        return None  # "Building maintenance portal", "scoring model": one thing without an article is a name
    if word in DOING_ON and not {head, last, *(w.casefold() for w in phrase[:1])} & (DOING_ON[word] | DONE_TO.get(base, set()) | USED_ON.get(base, set())):
        return None  # "Opening balances for each branch", "Building blocks"
    if word == 'building' and len(phrase) > 1 and phrase[0].casefold() in ('maintenance', 'management', 'control', 'security', 'access', 'permit'):
        return None
    if word == 'testing' and head in _PLANNED or word in ('logging', 'staffing') and head == 'level':
        return None  # "Testing notes for each build"
    if word == 'training' and head in ('model', 'classifier', 'network', 'staff', 'team', 'user', 'colleague'):
        return base, rest
    if word in TRADES and (head in HAPPENING or head in (_OF_A_TRADE - {'job', 'data', 'list', 'event', 'order', 'request', 'ticket', 'record', 'server', 'email', 'log',
                                                                        'file', 'product', 'material', 'environment', 'cluster', 'network', 'metric', 'cost', 'error'}
                                                         if word in DONE_TOO else _OF_A_TRADE)):
        return None  # "Booking screens", "Training sessions", "Loading states"
    if head in _PLANNED and base not in TAKES_ALL:
        return None  # "Tagging rules for AWS resources", "Naming conventions"
    return base, rest


_PLANNED = set('''rule convention logic strategy layer option policy method approach technique setting guideline standard practice note tool guide checklist
sheet phase cycle status slip kit desk queue tutorial lesson course class exercise contest club material'''.split())
TAKES_ALL = set('''write rewrite create define update add build develop design review fix test maintain manage configure implement document prepare check
change make set revise improve enforce establish apply follow share explain publish simplify propose refine'''.split())
_OF_A_TRADE = set((_SOFTWARE + ''' state report chart rule video material document plan email message notification reminder history status detail option step check
strategy model engine list job event data metric material module certificate software programme program course feedback session platform ticket
request question need record sheet manual guide slot price fee chart costs log alert error environment staff team area centre'''.replace('\n', ' ')).split())
MASS = set('''status language footfall speech handwriting demand spend cash stock staff text music video data code content software hardware infrastructure payroll inventory information traffic feedback metadata documentation storage attendance
stock access equipment sql python java css html javascript javascripts git excel email mail csv json xml research homework maths english science
queries sentiment progress quality performance accuracy security compliance onboarding'''.split())
