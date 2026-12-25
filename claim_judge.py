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
    return re.sub(r'(?:ations?|ing|ed|es|s|e)$', '', word.casefold())[:6]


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
