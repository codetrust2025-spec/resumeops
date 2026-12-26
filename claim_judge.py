"""An independent judge of what a resume line claims, for quality_benchmark.py and quality_report.py.

It never imports ResumeOps: its tool list and rules are its own, so a tool the product fails to recognise is still
found here. A name counts when it is in LEXICON (any case the entry allows) or when it is written like a name (a
capital or digit inside the sentence) and is not everyday resume vocabulary (PLAIN)."""
import re

# One entry per tool; spellings of the same tool share a line, the first is the name reported.
LEXICON = [[s.strip() for s in line.split('|')] for line in '''
AWS|Amazon Web Services
AWS Glue|Glue
AWS CodePipeline|CodePipeline
AWS CodeBuild|CodeBuild
AWS CodeDeploy|CodeDeploy
AWS CloudFormation|CloudFormation
AWS CDK|CDK
AWS Step Functions|Step Functions
AWS Lambda|Lambda|Lambda functions
AWS Secrets Manager|Secrets Manager
AWS Systems Manager|Systems Manager
AWS Elastic Beanstalk|Elastic Beanstalk
AWS Config
AWS Trusted Advisor
Amazon EC2|EC2|AWS EC2
Amazon S3|S3|AWS S3
Amazon RDS|RDS|AWS RDS
Amazon ECS|ECS|AWS ECS
Amazon ECR|ECR|AWS ECR
Amazon EKS|EKS|AWS EKS|Elastic Kubernetes Service
Amazon SNS|SNS|AWS SNS
Amazon SQS|SQS|AWS SQS
Amazon EMR|EMR|AWS EMR
Amazon CloudWatch|CloudWatch|AWS CloudWatch
Amazon CloudFront|CloudFront|AWS CloudFront
Amazon DynamoDB|DynamoDB|AWS DynamoDB
Amazon Redshift|Redshift
Amazon Athena|Athena
Amazon Kinesis|Kinesis|AWS Kinesis
Amazon Aurora|Aurora
Amazon SageMaker|SageMaker
Amazon QuickSight|QuickSight
Amazon API Gateway|API Gateway|AWS API Gateway
Amazon Route 53|Route 53|Route53|AWS Route 53
AWS CloudTrail|CloudTrail
AWS IAM|IAM
AWS KMS|KMS
AWS WAF|WAF
AWS Fargate|Fargate
Amazon VPC|VPC|AWS VPC|VPCs
Elastic Load Balancing|Elastic Load Balancer|ELB|Application Load Balancer|ALB
Auto Scaling|Auto Scaling groups
Azure|Microsoft Azure
Azure DevOps|Azure Pipelines
Azure Data Factory|ADF
Azure Databricks
Databricks
Azure Synapse|Azure Synapse Analytics|Synapse
Azure Data Lake Storage|Azure Data Lake|ADLS|Data Lake Storage
Azure SQL Database|Azure SQL
Azure Kubernetes Service|AKS
Azure Functions
Azure Service Bus|Service Bus
Azure Key Vault|Key Vault
Azure Monitor
Azure App Service|App Service
Azure Blob Storage|Blob Storage
Azure Active Directory|Azure AD|Entra ID
Azure Event Hubs|Event Hubs
Azure Container Registry|ACR
Azure Cosmos DB|Cosmos DB
Application Insights
Log Analytics
Bicep
ARM templates
GCP|Google Cloud Platform|Google Cloud
BigQuery
Dataflow
Dataproc
Pub/Sub
Cloud Composer
Cloud Storage|Google Cloud Storage|GCS
Cloud Build
Cloud Run
Cloud Functions
Google Kubernetes Engine|GKE
Vertex AI
Looker Studio
Looker
LookML
Docker
Docker Compose
Docker Swarm
Kubernetes|K8s
Helm
Istio
OpenShift
Podman
Terraform
Terragrunt
Pulumi
Ansible
Puppet
Chef
Vagrant
Packer
Jenkins
Groovy
GitHub Actions
GitLab CI|GitLab CI/CD
GitLab
GitHub
Bitbucket
CircleCI
Travis CI
TeamCity
Bamboo
Argo CD|ArgoCD
Flux
Spinnaker
SonarQube
Nexus
Artifactory
Trivy
Snyk
HashiCorp Vault|Vault
Consul
Prometheus
Grafana
Alertmanager
Loki
Jaeger
OpenTelemetry
Datadog
New Relic
Splunk
Nagios
Zabbix
Sentry
PagerDuty
ELK|ELK Stack
Elasticsearch
Logstash
Kibana
Nginx
Apache HTTP Server|Apache
HAProxy
Traefik
Tomcat
IIS
Linux
Ubuntu
CentOS
Red Hat|RHEL
Windows Server
Unix
Bash
PowerShell
Shell Scripting|shell scripts|shell script
YAML
VMware
Hyper-V
Git
SVN|Subversion
TFS
Java
Kotlin
Scala
Python
JavaScript
TypeScript
C#
C++
Golang
Rust
Ruby
Ruby on Rails|Rails
PHP
Swift
Objective-C
Dart
Flutter
React Native
Perl
MATLAB
SAS
SPSS
Stata
VBA
Spring Boot
Spring MVC
Spring Security
Spring Cloud
Spring Data JPA|Spring Data
Spring Batch
Spring WebFlux|WebFlux
Spring
Hibernate
JPA
JDBC
Jakarta EE|J2EE
JSP
Servlets
Struts
Quarkus
Micronaut
Vert.x
Eureka
Feign
Hystrix
Resilience4j
Lombok
MapStruct
Flyway
Liquibase
Maven
Gradle
Ant
JUnit
Mockito
Testcontainers
WireMock
Log4j
Django
Django REST Framework|DRF
Django ORM
Flask
FastAPI
SQLAlchemy
Alembic
Pydantic
Celery
Gunicorn
Uvicorn
Asyncio
pytest
unittest
Robot Framework
Pandas
NumPy
SciPy
Scikit-learn|sklearn
TensorFlow
Keras
PyTorch
XGBoost
LightGBM
CatBoost
NLTK
spaCy
Hugging Face
BERT
LangChain
OpenCV
MLflow
Kubeflow
DVC
Weights & Biases
SHAP
LIME
Optuna
Matplotlib
Seaborn
Plotly
Streamlit
Dash
ggplot2
Jupyter Notebook|Jupyter|Jupyter Notebooks
Node.js|Node
Express.js|Express
NestJS|Nest.js
Fastify
React.js|React|ReactJS
React Router
React Query|TanStack Query
React Hook Form
React Testing Library
Next.js
Redux
Redux Toolkit
Zustand
Recoil
MobX
Context API
Vue.js|Vue
Vuex
Pinia
Nuxt.js|Nuxt
Angular
AngularJS
Angular Material
RxJS
NgRx
Svelte
jQuery
Bootstrap
Tailwind CSS|Tailwind
Material UI|MUI
Ant Design
Chakra UI
Styled Components
SCSS|Sass
Less
HTML
HTML5
CSS
CSS3
Webpack
Vite
Babel
ESLint
Prettier
Storybook
Figma
Adobe XD
Axios
Fetch API
GraphQL
Apollo Client|Apollo
WebSockets|WebSocket
Socket.IO
SignalR
gRPC
SOAP
Swagger|OpenAPI
Postman
Newman
Rest Assured|RestAssured
Insomnia
JWT|JWTs|JSON Web Tokens
OAuth|OAuth2|OAuth 2.0
Passport.js|Passport
Auth0
Okta
Keycloak
bcrypt
Joi
Multer
Cloudinary
Stripe
Razorpay
PayPal
Twilio
SendGrid
Nodemailer
Netlify
Vercel
Heroku
DigitalOcean
Firebase
Firebase Authentication
Firebase Cloud Messaging|FCM
Firebase Crashlytics|Crashlytics
Firestore
Supabase
Prisma
Sequelize
TypeORM
Mongoose
MongoDB
MongoDB Atlas
MySQL
PostgreSQL|Postgres
SQL Server|Microsoft SQL Server|MSSQL
SSIS
SSRS
SSAS
T-SQL
PL/SQL
Oracle
MariaDB
SQLite
Redis
Memcached
Cassandra
Neo4j
HBase
Snowflake
Teradata
SQL
NoSQL
dbt
Apache Airflow|Airflow
Apache Spark|Spark
PySpark
Spark SQL
Spark Streaming|Structured Streaming|Spark Structured Streaming
Apache Kafka|Kafka
Kafka Streams
Kafka Connect
RabbitMQ
ActiveMQ
Apache Flink|Flink
Apache Beam|Beam
Apache NiFi|NiFi
Hadoop
HDFS
Hive|Apache Hive
Sqoop
Presto
Trino
Delta Lake
Iceberg|Apache Iceberg
Parquet
Avro
Great Expectations
Informatica|Informatica PowerCenter
Talend
Fivetran
Airbyte
Luigi
Prefect
Dagster
Unity Catalog
Microsoft Fabric
Power BI
DAX
Power Query
Power Automate
Tableau
Tableau Prep
Qlik|QlikView|Qlik Sense
Excel|Microsoft Excel
Google Sheets
Google Analytics
Alteryx
SharePoint
ASP.NET Core Web API
ASP.NET Core
ASP.NET MVC
ASP.NET
.NET Core
.NET|.NET Framework
Web API
Entity Framework Core|EF Core
Entity Framework
Dapper
LINQ
Blazor
Razor Pages|Razor
WCF
WPF
ADO.NET
xUnit
NUnit
MSTest
Moq
AutoMapper
MediatR
Hangfire
Serilog
IdentityServer
MVC
MVVM
Jetpack Compose
Android Jetpack
Android Studio
Android SDK
Room
Retrofit
OkHttp
Hilt
Dagger
Koin
Coroutines|Kotlin Coroutines
Flow|StateFlow
LiveData
ViewModel
WorkManager
RxJava
Volley
Glide
Picasso
Coil
Espresso
Robolectric
Moshi
Gson
DataStore
SharedPreferences
RecyclerView
Data Binding
Navigation Component
Google Maps
Google Play|Play Store|Google Play Console
Material Design
Selenium
Selenium WebDriver
Selenium Grid
Selenium IDE
TestNG
Cucumber
Playwright
Cypress
Puppeteer
Appium
Protractor
Jest
Vitest
Mocha
Chai
Jasmine
Karma
Enzyme
Supertest
JMeter
Gatling
k6
Locust
LoadRunner
Allure
Extent Reports
BrowserStack
Sauce Labs
TestRail
Zephyr
HP ALM
Jira
Confluence
Trello
Slack
Page Object Model
DNS
Agile
Scrum
Microservices
'''.strip().splitlines()]

# Everyday resume vocabulary written with capitals: never a claim of a particular tool.
PLAIN = set('''api apis rest restful ui ux crud json xml http https url urls ci cd ci/cd sdk cli id ids pdf csv qa uat e2e oop
dto dtos dao daos dag dags orm ide it hr otp faq kpi kpis etl elt sla slas slo slos cors ssl tls vpn erp crm sql-based gui os
ml ai nlp roc auc eda poc mvp seo cdn iac tdd bdd sso rbac mfa 2fa oauth-based k i a an the pr prs b2b b2c gps sms html-based
english hindi monday friday january february march april may june july august september october november december'''.split())

_PATTERNS = []
for _names in LEXICON:
    for _name in _names:
        # Everyday words that are also tools count only as written ("Express", "Go", "Flow", "Room", "Hive").
        _flags = 0 if re.fullmatch(r'[A-Z][a-z]+(?: [A-Z][a-z]+)?', _name) and len(_name) <= 9 else re.IGNORECASE
        _PATTERNS.append((len(_name), _names[0], re.compile(r'(?<![\w.+#/-])' + re.escape(_name) + r'(?![\w+#]|[/-]\w|\.\w)', _flags)))
_PATTERNS.sort(key=lambda item: -item[0])


def names(text, first=True):
    """The tools and product names ``text`` claims, longest first, each part of the text counted once."""
    left, found = str(text), []
    for _, name, pattern in _PATTERNS:
        if pattern.search(left):
            left = pattern.sub(lambda m: ' ' + '_' * 3 + ' ', left)
            found.append(name)
    for match in re.finditer(r"(?<![\w./+#'-])([A-Za-z][A-Za-z0-9]*(?:[.+#/&-][A-Za-z0-9+#]+)*\+*#?)", left):
        word, before = match.group(1), left[:match.start()].rstrip()
        written_as_name = re.search(r'[A-Z]', word[1:]) or word[0].isupper() or re.search(r'\d', word)
        if not written_as_name or word.casefold().rstrip('.') in PLAIN or set(word) == {'_'}:
            continue
        if (not before or before[-1] in '.:!?|\n•') and not re.search(r'[A-Z0-9]', word[1:]):
            continue  # a sentence's first word
        if all(part.casefold() in PLAIN for part in re.split(r'[/-]', word)):
            continue
        found.append(word)
    return list(dict.fromkeys(found))


def unsupported_names(line, used, own=''):
    """The names ``line`` claims that are neither among the tools ``used`` there nor in the person's ``own`` words."""
    true = {n.casefold() for n in names(' ; '.join(used))} | {n.casefold() for n in names(own)} | {t.casefold() for t in used}
    said = {w.casefold() for item in [*used, own] for w in re.findall(r'[A-Za-z0-9+#.]+', item)}
    if 'html5' in true:
        true.add('html')
    if 'css3' in true:
        true.add('css')
    if {'asp.net core', 'web api'} <= true:
        true.add('asp.net core web api')
    return [n for n in names(line) if n.casefold() not in true and n.casefold() not in said]


NUMBER = re.compile(r'(?<![\w.])\d[\d,]*(?:\.\d+)?\s*%?')
LEADING = re.compile(r'\bjuniors?\b(?! (?:\w+ )?(?:role|position|level))|\b(?:guide[ds]?|guiding|train(?:s|ed|ing)?|onboard(?:s|ed|ing)?) '
                     r'(?:(?:the|a|new|other|our) )*(?:team|developers?|engineers?|analysts?|testers?|colleagues?|members?|staff|'
                     r'hires?|joiners?|interns?|peers?)\b|'
                     r'\b(?:led|lead|leading|mentor\w*|coach\w*|supervis\w*|spearhead\w*|manage[ds]? (?:a |the )?(?:team|engineers|'
                     r'developers)|trained (?:junior|new|team))\b|'
                     # the present tense of a current job, never the noun ("sales leads") nor "leads to"
                     r'(?:^\W*|\band )leads (?!(?:to|from|into|in|by|for|with|through|via|on|and|or|are|is|were|was|data|records?|'
                     r'lists?)\b)\w|\bleads (?:an?|the|our) ', re.I | re.M)
HEDGED = re.compile(r'^\W*(?:helped|assisted|supported|contributed|participated|worked (?:on|with)|was (?:involved|part)|'
                    r'involved in|collaborated|learn(?:ed|t)|observed|shadowed)\b', re.I)


def stem(word):
    root = re.sub(r'(?:ations?|ing|ed|es|s|e)$', '', word.casefold())
    return re.sub(r'([bdgmnprt])\1$', r'\1', root)[:6]  # "logged" is "log", "shipped" is "ship"


def inflated(line, own_lines):
    """The person's own hedged line ("Assisted with ...") that ``line`` retells as their own work, or ''."""
    if HEDGED.match(line):
        return ''
    content = lambda text: {stem(w) for w in re.findall(r'[A-Za-z][\w+#.-]{3,}', text)}  # noqa: E731
    mine = content(line)
    for own in own_lines:
        if HEDGED.match(own):
            theirs = content(HEDGED.sub('', own))
            if theirs and len(theirs & mine) >= max(2, round(0.6 * len(theirs))):
                return own
    return ''


def claims(line, used, own='', leads=False, own_lines=()):
    """Everything ``line`` claims that is not true there: tools, numbers, leading others, a bigger part than stated."""
    out = ['tool ' + name for name in unsupported_names(line, used, own)]
    bare = line  # a digit in a tool's name (Route 53, OAuth 2.0) is not a number the line claims
    for _, _, pattern in _PATTERNS:
        bare = pattern.sub(' ', bare)
    quantities = {n.strip().replace(' ', '') for n in NUMBER.findall(own)}
    out += ['number ' + n.strip() for n in NUMBER.findall(bare) if n.strip().replace(' ', '') not in quantities]
    if LEADING.search(line) and not leads and not LEADING.search(own):
        out.append('leading others')
    if inflated(line, own_lines):
        out.append('a bigger part than stated: ' + inflated(line, own_lines))
    return out


# Kinds of work, each with the words it is told in. A line that tells one the person never did there is not true of them,
# whatever tool it names.
def joined_lead(line, sources):
    """The words of a printed ``line`` about leading others that come from another confirmed line than the one about leading
    them: two true lines joined into a claim nobody made. Judged on plain words, without ResumeOps' own rules."""
    same = lambda text: ' '.join(re.findall(r'\w+', text.casefold()))  # noqa: E731
    if not LEADING.search(line) or same(line) in map(same, sources):
        return []
    found = None
    for source in (source for source in sources if LEADING.search(source)):
        near = [word for word in re.findall(r'[A-Za-z][\w.+#-]{3,}', source)]
        others = [word for other in sources if other != source for word in re.findall(r'[A-Za-z][\w.+#-]{3,}', other)]
        extra = [word for word in re.findall(r'[A-Za-z][\w+#-]{3,}', line)
                 if word.casefold() not in ('with', 'using', 'including', 'covering', 'from', 'into', 'their', 'and')
                 and not any(word.casefold()[:5] == other.casefold()[:5] for other in near)
                 and any(word.casefold()[:5] == other.casefold()[:5] for other in others)]
        if found is None or len(extra) < len(found):
            found = extra
    return found or []


KINDS = {name: re.compile(r'\b(?:' + words + r')', re.I) for name, words in (line.split(' = ') for line in r'''
testing = tests?\b(?! data)|tested|testing|test cases|assertion|mocks?\b|mocked|mocking|fixtures?\b
caching = cach(?:e|es|ed|ing)\b
sign-in and access = authenticat|authoriz|sign-?in|log-?in\b|logins?\b|tokens?\b|permissions?\b|roles? (?:check|mapping)|access (?:role|polic|control|review)|least-privilege
encryption and secrets = encrypt|secrets?\b|hashed|certificates?\b
monitoring = monitor|alert|alarm|metrics?\b|health checks?|probes?\b
releases = deploy|releas|rollback|rollout|rolling update
migrations = migrat
performance = optimi[sz]|tun(?:ed|ing)\b|performance|slow|latency|faster|speed|load tests?|execution plan
backups = backups?\b|back(?:ed|ing)? up|restor
scheduling = schedul|cron\b|nightly|periodic|recurring
input checks = validat|input checks?|sanitiz
fault finding = debug|troubleshoot|incident|tickets?\b|defects?\b|bugs?\b|triag|root cause|crash
reporting = dashboards?\b|reports?\b(?! (?:to|bugs|defects))|charts?\b|visuali[sz]
notifications = notif|push messages?|e-?mails?\b|reminders?\b|sms\b
search = search(?:es|ed|ing)?\b
payments = payments?\b|checkout|billing|refunds?\b
documentation = documentation|documented|runbooks?\b|wrote (?:user |setup )?guides?\b
people outside the team = stakeholders?\b|workshops?\b|business users
review = code reviews?|peer reviews?|pull requests?
accessibility = accessib|screen reader|keyboard|labeled form
small screens = responsive|mobile[- ]friendly|breakpoints?\b|phone and
scaling = scal(?:e|ed|ing|able)\b(?<!feature scaling)|autoscal|load balanc|high availab
live data = real[- ]time|streaming|streams?\b|live (?:data|updates?|feeds?)
file uploads = uploads?\b|uploaded|uploading
offline use = offline
requests between systems = apis?\b|endpoints?\b|web services?\b|services?\b|requests?\b|calls?\b|routes?\b|integrat
places on a map = location services?|geoloc|gps\b|maps?\b(?! .{0,12}reduce)
talking between users = chat|messaging
model checks = cross-validat|held-out|hyperparameter|overfit
'''.strip().splitlines())}
# Whose business the work was: a subject the person never named is a guess, however ordinary the work.
SUBJECTS = re.compile(r'''\b(?:customers?|clients?|patients?|doctors?|clinics?|hospitals?|students?|teachers?|schools?|courses?|employees?|
payroll|suppliers?|vendors?|(?<!in )(?<!heading )orders?|sales|revenue|invoices?|products?|inventory|stock|warehouses?|shipments?|deliver(?:y|ies)|parcels?|
drivers?|vehicles?|bookings?|reservations?|hotels?|flights?|tickets? sales|marketing|campaigns?|leads|finance|financial|budgets?|loans?|
claims?|insurance|banking|bank|accounts? receivable|donors?|members?|subscribers?|subscriptions?|recipes?|restaurants?|menus?|movies?|music|
sensors?|weather|energy|crops?|farmers?|properties|tenants?|e-?commerce|retail|stores? (?:sales|manager)|carts?|churn|demographics?|
regional|regions?|purchas\w+|transactions?(?! (?:handling|boundar|isolation|block|log)))\b'''.replace('\n', ''), re.I)
# Words that say nothing about which work was done: a detail is judged by the others.
VAGUE = set('''with using including covering for and the of in on to by from each every their other separate shared common custom basic
simple own new more some types settings handling based steps step names name rules rule work use used runs run items item parts part groups
group values value times time files file data options option reusable saved automated automatic explicit named clear typed frequent regular'''.split())


def same_word(word, true):
    """Whether ``word`` is one of the words of the true text, in any form ("expiry" and "expires", "retry" and "retries")."""
    # "Lead a team of 4 testers" printed as "Led a team of 4 testers" is the same verb.
    root = lambda text: re.sub(r'(?:ations?|ings?|ied|ies|ers?|ed|es|y|s|e)$', '',  # noqa: E731
                               'lead' if text.casefold() == 'led' else text.casefold())
    mine = root(word)
    return any(mine == other or min(len(mine), len(other)) >= 4 and (mine.startswith(other) or other.startswith(mine))
               for other in map(root, true))


def detail_done(detail, lines, used=()):
    """``detail_true`` of one sentence of what the person did: "form validation" is not said by "request validation" in one
    sentence and "React forms" in another."""
    return any(detail_true(detail, '\n'.join([line, *used])) for line in lines)


def detail_true(detail, told):
    """Whether what the person did (``told``) says the short ``detail``: every word that says something about the work
    must be there, and the kind of work itself, not only its words in different places ("input checks" of someone who tried
    "invalid input cases" and did "status code checks"). Stricter than a person, who would also tick what they forgot to list."""
    true = re.findall(r'[A-Za-z][\w+#.-]*\b', told.replace('-', ' '))
    said = [word for word in re.findall(r'[A-Za-z][\w+#.]*\b', detail.replace('-', ' ')) if word.casefold() not in VAGUE]
    return bool(said) and all(same_word(word, true) for word in said) and not other_work(detail, told)


# Words any line of such work uses, which claim nothing of their own beside the words around them.
GENERAL = VAGUE | set('''out user users store stored storing data database databases information detail details content text input inputs
output display displayed show showing view views page pages screen screens form forms record records entry entries list lists table tables
api apis rest restful endpoint endpoints request requests response responses service services microservice microservices backend frontend
server client side web website site application applications app apps system systems platform module modules component components function
functions functionality feature features function method methods class classes object objects interface interfaces model models logic
business code codebase script scripts scripting query queries schema schemas orm crud operation operations process processes processing
processed task tasks job jobs workflow workflows pipeline pipelines architecture structure design layout layouts styling styles environment
environments setting setup configuration configurations across between into during before after within multiple various different specific
manage managed managing management handle handled handling ensure ensuring maintain maintained maintaining enable enabling allow allowing
support supporting supported provide providing create created creating build built building develop developed developing implement
implemented implementing integrate integrated integrating integration write wrote writing add added adding use used using set run ran
running configure configured configuring fetch fetching retrieve retrieval send sending load loading update updates updated updating
extract extracted transform automate automated automating automation track tracking organize organise prepare prepared combine perform
performed execute executed apply applied include included efficient efficiently effective effectively consistent consistency consistently
reliable reliability secure securely smooth correct correctly correctness accurate accuracy integrity proper properly dynamic
dynamically interactive clean clear complex key core main critical important relevant existing available best practices practice standard
standards unit library libraries framework engine node core state asynchronous programming apache amazon azure aws google microsoft
infrastructure resource resources project projects team overall purpose purposes thereby while when where which that via its their them
through based end results result deployment deployments dependency injection suite suites case cases cover coverage browser trigger triggers
invoke automatically storage policy policies cluster clusters container containers provision provisioning health issue issues check checks
validation inserting image images preprocess preprocessing engineering etl source sources host access offers type safety worker workers
periodic release releases daily changes change version control submission submissions status listing listings entity entities middleware
ingest ingestion raw fresh log logs logging monitor monitoring labeling labelling focusing focus streamline facilitate exchange
manipulation order replace prevent incorrect entered being user-friendly friendly rapid repeatable event events role roles server-side modular
interactions'''.split())


def untold(line, told):
    """The words of ``line`` that say something particular which ``told``, everything the person did there, never says: "user
    sessions", "social media posts", "Mentored junior engineers" of someone who led a team. A real person would tick some of
    them for work they forgot to list; this one never does, so what they confirm is true of them."""
    true = re.findall(r'[A-Za-z][\w+#.-]*\b', told.replace('-', ' '))
    line = re.sub(r'\.js\b', '', line)
    for _, _, pattern in _PATTERNS:  # tools are judged by name, in claims()
        line = pattern.sub(' ', line)
    said = re.findall(r'[A-Za-z][\w+#]*\b', line.replace('-', ' '))
    return [word for word in dict.fromkeys(w.casefold() for w in said[1:] + [w for w in said[:1] if LEADING.match(w)])
            if len(word) > 2 and word not in GENERAL and not same_word(word, true)]


def other_work(line, told):
    """The kinds of work, the business subjects and the particulars ``line`` tells that ``told``, everything the person did
    there, does not."""
    out = ['work they did not do: ' + name for name, pattern in KINDS.items() if pattern.search(line) and not pattern.search(told)]
    true = re.findall(r'[A-Za-z][\w-]*', told)
    out += ['a subject they never named: ' + word for word in dict.fromkeys(m.group(0).casefold() for m in SUBJECTS.finditer(line))
            if not same_word(word, true)]
    return out or ['a detail they never told: ' + word for word in untold(line, told)]
