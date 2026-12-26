"""Work people really do with a tool, offered on the review card where a job or project says too little: the same for every model.

A small model asked for a data analyst's work writes "customer demographics for marketing campaigns", repeats itself, or
names only the tool; five requests did not change that (Dec 2026). Here each entry is one ordinary piece of work, said
without a subject, a purpose, a result, a number or a second tool, and the details people do it with. The candidate ticks the details
that are true; the line is printed with exactly those ("Wrote queries in SQL, using joins and date filters."), and not at all when none
is ticked. Only tools the candidate listed are asked about.

The line itself claims as little as the tool does: people who wrote SQL with window functions refused "queries in SQL for reports and
data checks", because nobody had asked about the reports (the sixth unseen set, 26 Dec 2026).

Every entry passes the checks an AI line passes (tests/test_substance.py)."""
import re

# One entry per line: the work | how the details follow it | the details, each a noun phrase.
ENTRIES = '''
Built view models in Kotlin | with | loading states | error states | input validation | background loading | saved screen state
Traced crashes and slow screens in Android Studio | using | the debugger | the layout inspector | memory profiling | log filters
Built app screens in Jetpack Compose | with | reusable composables | state hoisting | lazy lists | screen previews
Stored app data in Room | with | entity relationships | schema migrations | indexed columns | observable queries
Stored records in SQLite | with | primary keys | indexed columns | parameterized queries | schema upgrades
Connected the app to server endpoints with Retrofit | including | response parsing | request headers | timeout handling | error messages
Provided shared classes to the screens with Hilt | using | singleton scopes | module bindings | view model injection | test replacements
Scheduled background work with WorkManager | using | network constraints | retry with backoff | unique work names | periodic runs
Set up Firebase for the app | including | crash reports | push messages | user sign-in | remote settings
Wrote screen tests in Espresso | covering | form input | navigation between screens | error messages | list scrolling
Maintained the Gradle build files | with | build variants | signing settings | shared dependency versions | build caching
Wrote browser tests in Selenium WebDriver | with | page objects | explicit waits | screenshots of failed steps | data-driven input
Grouped the test suites in TestNG | with | smoke groups | regression groups | data providers | parallel runs
Wrote feature files in Cucumber | with | scenario outlines | shared step definitions | background steps | tagged runs
Wrote API tests in Rest Assured | covering | status codes | response fields | error messages | token checks
Built request collections in Postman | with | environment variables | test scripts | status code checks | chained requests
Wrote browser tests in Cypress | with | fixtures | intercepted requests | custom commands | form checks
Wrote browser tests in Playwright | with | role-based locators | saved sign-in state | traces of failed runs | parallel runs
Built load tests in JMeter | with | thread groups | ramp-up settings | test data files | response time assertions
Wrote app tests in Appium | with | device capabilities | explicit waits | gesture steps | screen objects
Wrote unit tests in JUnit | covering | boundary values | missing input | expected exceptions | parameterized cases
Mocked repositories and remote calls with Mockito | covering | failure paths | verified calls | captured arguments | empty results
Wrote automated tests in pytest | with | fixtures | parameterized cases | mocked calls | error paths
Wrote component and function tests in Jest | covering | mocked requests | loading states | error states | user events
Wrote unit tests in xUnit | with | shared fixtures | inline test data | mocked repositories | exception checks
Logged and retested defects in Jira | with | steps to reproduce | expected results | logs | screenshots | severity levels
Set up servers on EC2 | with | launch templates | security groups | system patches | start and stop schedules
Set up file storage in S3 | with | bucket policies | versioning | encryption | lifecycle rules
Wrote access policies in IAM | with | least-privilege actions | key rotation | service roles | access reviews
Set up private networks in VPC | with | public and private subnets | route tables | security groups | network access rules
Wrote serverless functions in Lambda | with | file upload triggers | scheduled runs | timeout settings | failed event queues
Wrote infrastructure templates in CloudFormation | with | stack parameters | stack outputs | change set reviews | nested stacks
Set up logs and alarms in CloudWatch | covering | error counts | processor load | disk space | log retention
Set up managed databases on RDS | with | automated backups | parameter groups | restore tests | private subnets
Ran container services on ECS | with | task definitions | health checks | rolling updates | service scaling rules
Ran container workloads on EKS | with | node groups | team namespaces | role mapping | resource limits
Set up request routes in API Gateway | with | request validation | throttling limits | access logs | stage settings
Set up web apps on Azure | with | deployment slots | application settings | managed identities | diagnostic logs
Wrote serverless jobs in Azure Functions | with | timer triggers | queue triggers | retry settings | structured logs
Built pipelines in Azure DevOps | with | separate test stages | approval steps | variable groups | published test results
Built Docker images | with | multi-stage builds | pinned base images | version tags | health checks | non-root users
Ran services on Kubernetes | with | readiness probes | resource limits | config maps | rolling updates
Built pipelines in Jenkins | with | automated test stages | stored credentials | failure messages | shared steps
Wrote infrastructure modules in Terraform | with | remote state | environment variables files | reviewed plans | reusable modules
Automated server setup with Ansible | using | reusable roles | host lists | check runs | encrypted variables
Packaged the services as Helm charts | with | environment values files | chart versions | tested rollbacks | shared templates
Set up service monitoring in Prometheus | with | scrape targets | alert rules | recording rules | service labels
Built monitoring dashboards in Grafana | covering | request rate | error rate | latency | disk space
Built pull request checks in GitHub Actions | with | linting | automated tests | cached dependencies | stored secrets
Built pipelines in GitLab CI/CD | with | automated test stages | stored build artifacts | manual release steps | cached dependencies
Set up application sync in Argo CD | with | health checks | drift alerts | sync waves | manual rollbacks
Maintained servers on Linux | including | user access | package updates | log rotation | disk checks | service restarts
Wrote maintenance scripts in Bash | for | backups | log clean-up | health checks | scheduled runs
Set up Nginx in front of the services | with | certificates | request limits | caching headers | health checks
Maintained release branches in Git | with | pull request reviews | merge conflict fixes | release tags | branch rules
Wrote queries in SQL | using | joins | aggregations | window functions | date filters
Built workbooks in Excel | with | lookup formulas | pivot tables | data validation | conditional formatting
Built reports in Power BI | with | calculated measures | slicers | drill-through pages | scheduled refresh
Built dashboards in Tableau | with | calculated fields | parameters | filter actions | scheduled extracts
Built report pages in Looker Studio | with | blended sources | calculated fields | date controls | shared filters
Defined reporting models in Looker | with | dimensions | measures | field descriptions | access filters
Wrote scripts in Python | with | input checks | error handling | run logs | command-line options
Cleaned data in Pandas | covering | missing values | duplicate rows | date formats | column types
Wrote numeric code in NumPy | using | array operations | masking | scaling | random seeds
Plotted source data in Matplotlib | covering | distributions | trends over time | outliers | group comparisons
Wrote analysis scripts in R | covering | data cleaning | summary statistics | hypothesis tests | charts
Built data jobs in PySpark | with | explicit schemas | partitioned output | broadcast joins | row count checks
Built data jobs in Apache Spark | with | explicit schemas | partitioned output | cached tables | row count checks
Built workflows in Airflow | with | task dependencies | retry settings | failure alerts | backfills
Sent and read messages through Kafka | with | message keys | consumer groups | message schemas | retry handling | failed message topics
Designed tables in Hive | with | date partitions | column file formats | external tables | bucketed columns
Arranged file storage in Hadoop | with | date folders | file formats | retention rules | arrival checks
Loaded source files into Snowflake | using | staged files | merge statements | scheduled tasks | access roles
Built data models in dbt | with | staging layers | key tests | documented columns | incremental loads
Built reporting tables in BigQuery | with | partitioned tables | clustered columns | scheduled queries | row count checks
Built data jobs in Databricks | with | incremental loads | schema checks | merge statements | job schedules | layered tables
Designed tables in Redshift | with | distribution keys | sort keys | bulk loads | table maintenance
Built pipelines in Azure Data Factory | with | pipeline parameters | incremental loads | scheduled triggers | failure alerts
Trained models in scikit-learn | with | cross-validation | held-out test data | feature scaling | category encoding | class weighting
Trained models in XGBoost | with | cross-validation | feature selection | class weighting | early stopping | parameter tuning
Trained neural networks in TensorFlow | with | validation splits | early stopping | saved checkpoints | data augmentation
Trained neural networks in PyTorch | with | custom data loaders | validation splits | saved checkpoints | learning rate schedules
Tracked model runs in MLflow | with | logged parameters | logged metrics | saved model files | registered versions
Explored source data in Jupyter | covering | distributions | missing values | outliers | column relationships
Wrote classes in C# | with | interfaces | asynchronous calls | input checks | logged exceptions
Built service endpoints in ASP.NET Core | with | model validation | token authentication | paging | shared error handling
Mapped database tables with Entity Framework Core | using | schema migrations | table relationships | no-tracking reads | paged queries
Wrote stored procedures in SQL Server | with | parameterized input | indexed columns | execution plan reviews | transaction handling
Wrote data queries in LINQ | with | joins | grouping | paging | projections
Built web pages in Blazor | with | reusable components | form validation | loading states | route parameters
Pushed status changes to open pages with SignalR | using | message groups | automatic reconnects | connection checks | typed hubs
Wrote page markup in HTML | with | labeled form fields | heading order | semantic elements | keyboard focus order
Built page layouts in CSS | with | flexible grids | phone breakpoints | shared color variables | hover states
Wrote page scripts in JavaScript | for | form checks | server requests | page updates | error messages
Defined shared types in TypeScript | for | server responses | component inputs | form values | strict null checks
Built page components in React.js | with | reusable hooks | form validation | loading states | error states
Managed shared page state in Redux | with | state slices | asynchronous actions | memoized selectors | error states
Built web pages in Next.js | with | server rendering | nested layouts | route handlers | page metadata
Built page components in Angular | with | reactive forms | route guards | request interceptors | lazy-loaded modules
Combined requests and form changes in RxJS | using | debounced input | cancelled requests | shared streams | error handling
Built page components in Vue.js | with | component props | emitted events | form validation | lazy-loaded routes
Styled the pages with Tailwind CSS | using | a shared theme | phone breakpoints | reusable classes | dark mode
Built page layouts with Bootstrap | using | grid columns | styled forms | modal dialogs | validation messages
Built a query layer in GraphQL | with | typed schemas | mutations | paged lists | batched reads
Built backend services in Node.js | with | request validation | paging | shared error handling | request logging | environment settings
Built server routes in Express.js | with | input validation | token checks | paging | shared error handling
Created collections in MongoDB | with | indexed fields | embedded documents | referenced documents | aggregation queries
Defined data schemas in Mongoose | with | field validation | document references | indexed fields | timestamps
Created database tables in MySQL | with | foreign keys | indexed columns | execution plan reviews | transaction handling
Created database tables in PostgreSQL | with | foreign keys | indexed columns | check constraints | versioned migrations
Wrote queries in Oracle | with | bind variables | exception handling | indexed columns | scheduled jobs
Set up caching in Redis | with | expiry times | cache invalidation on updates | key naming rules | fallback to the database
Sent background messages through RabbitMQ | with | message acknowledgements | retry limits | dead-letter queues | durable queues
Wrote server pages in PHP | with | prepared statements | form validation | session checks | error logging
Built server modules in Laravel | with | form requests | database migrations | queued jobs | access policies
Wrote classes in Java | with | input checks | custom exceptions | interfaces | request logging
Built service endpoints in Spring Boot | with | request validation | paging | shared exception handling | layered services
Secured the endpoints with Spring Security | using | token filters | role checks | hashed passwords | session settings
Mapped database tables with Hibernate | using | lazy relationships | fetch joins | paging | second-level caching
Wrote repositories in Spring Data JPA | with | custom queries | paging | transaction boundaries | derived queries
Maintained the Maven builds | with | shared parent settings | pinned dependency versions | separate test phases | build profiles
Built server modules in Django | with | model relationships | database migrations | form validation | permission checks
Built API endpoints in Django REST Framework | with | serializer validation | permission classes | filtering | pagination
Built API endpoints in FastAPI | with | request models | dependency injection | token checks | shared error handling
Built server routes in Flask | with | blueprints | input checks | error handlers | environment settings
Moved slow work into background tasks with Celery | using | retry limits | scheduled runs | time limits | failure logging
Mapped database tables with SQLAlchemy | using | model relationships | session handling | eager loading | versioned migrations
'''
TOOLS = '''Kotlin|Android Studio|Jetpack Compose|Room|SQLite|Retrofit|Hilt|WorkManager|Firebase|Espresso|Gradle|Selenium WebDriver|TestNG|
Cucumber|Rest Assured|Postman|Cypress|Playwright|JMeter|Appium|JUnit|Mockito|pytest|Jest|xUnit|Jira|EC2|S3|IAM|VPC|Lambda|CloudFormation|
CloudWatch|RDS|ECS|EKS|API Gateway|Azure|Azure Functions|Azure DevOps|Docker|Kubernetes|Jenkins|Terraform|Ansible|Helm|Prometheus|Grafana|
GitHub Actions|GitLab CI/CD|Argo CD|Linux|Bash|Nginx|Git|SQL|Excel|Power BI|Tableau|Looker Studio|Looker|Python|Pandas|NumPy|Matplotlib|R|
PySpark|Apache Spark|Airflow|Kafka|Hive|Hadoop|Snowflake|dbt|BigQuery|Databricks|Redshift|Azure Data Factory|scikit-learn|XGBoost|TensorFlow|
PyTorch|MLflow|Jupyter|C#|ASP.NET Core|Entity Framework Core|SQL Server|LINQ|Blazor|SignalR|HTML|CSS|JavaScript|TypeScript|React.js|Redux|
Next.js|Angular|RxJS|Vue.js|Tailwind CSS|Bootstrap|GraphQL|Node.js|Express.js|MongoDB|Mongoose|MySQL|PostgreSQL|Oracle|Redis|RabbitMQ|PHP|
Laravel|Java|Spring Boot|Spring Security|Hibernate|Spring Data JPA|Maven|Django|Django REST Framework|FastAPI|Flask|Celery|SQLAlchemy'''


def _entries():
    tools = [tool.strip() for tool in TOOLS.split('|')]
    rows = [[part.strip() for part in line.split('|')] for line in ENTRIES.strip().splitlines()]
    if len(tools) != len(rows):
        raise ValueError('every tool has one entry, in the same order')
    return {tool: {'line': row[0] + '.', 'lead': row[1], 'details': row[2:]} for tool, row in zip(tools, rows)}


# tool -> {line, lead, details}, as the review card's line_details have them. ALSO names the other ways a tool is written.
WORK = _entries()
ALSO = {
    'react': 'React.js', 'reactjs': 'React.js', 'selenium': 'Selenium WebDriver', 'apache airflow': 'Airflow', 'apache kafka': 'Kafka',
    'spark': 'Apache Spark', 'apache hive': 'Hive', 'amazon ec2': 'EC2', 'aws ec2': 'EC2', 'amazon s3': 'S3', 'aws s3': 'S3', 'aws iam': 'IAM',
    'aws lambda': 'Lambda', 'aws cloudformation': 'CloudFormation', 'amazon rds': 'RDS', 'aws rds': 'RDS', 'amazon vpc': 'VPC', 'aws vpc': 'VPC',
    'amazon cloudwatch': 'CloudWatch', 'amazon ecs': 'ECS', 'aws ecs': 'ECS', 'amazon eks': 'EKS', 'aws eks': 'EKS', 'amazon redshift': 'Redshift',
    'amazon api gateway': 'API Gateway', 'microsoft azure': 'Azure', 'entity framework': 'Entity Framework Core',
    'ef core': 'Entity Framework Core', 'gitlab ci': 'GitLab CI/CD', 'html5': 'HTML', 'css3': 'CSS', 'node': 'Node.js', 'nodejs': 'Node.js',
    'express': 'Express.js', 'expressjs': 'Express.js', 'vue': 'Vue.js', 'angularjs': '', 'postgres': 'PostgreSQL', 'mongo': 'MongoDB',
    'nextjs': 'Next.js', 'drf': 'Django REST Framework', 'jpa': 'Spring Data JPA', 'bash scripting': 'Bash', 'shell scripting': 'Bash',
    'microsoft excel': 'Excel', 'ms excel': 'Excel', 'advanced excel': 'Excel', 'powerbi': 'Power BI', 'jupyter notebook': 'Jupyter',
    'jupyter notebooks': 'Jupyter', 'google bigquery': 'BigQuery', 'sklearn': 'scikit-learn', 'jetpack room': 'Room', 'room database': 'Room',
    'microsoft sql server': 'SQL Server', 'mssql': 'SQL Server', 'dagger hilt': 'Hilt', 'argocd': 'Argo CD', 'firebase crashlytics': 'Firebase',
    'rest-assured': 'Rest Assured', 'oracle database': 'Oracle', 'apache maven': 'Maven', 'spring data': 'Spring Data JPA',
}
_KEYS = {key.casefold(): key for key in WORK}


def known_tool(tool):
    """The tool's name here, or '' when no entry is about it: "React" is React.js, "MySQL 8" is MySQL."""
    name = re.sub(r'\s+\d[\w./]*$', '', ' '.join(str(tool).split())).casefold()
    return ALSO.get(name, _KEYS.get(name, ''))


def ordinary_work(tools, told=(), most=3, start=0):
    """Up to ``most`` entries for the listed ``tools``, in their order from ``start`` on (so that two jobs are not asked
    the same). A tool a line of ``told`` already names is left out: its work is told there."""
    keys = list(dict.fromkeys(key for key in map(known_tool, tools) if key))
    start = start % len(keys) if keys else 0
    text = '\n'.join(told)
    return [{**WORK[key], 'details': list(WORK[key]['details'])} for key in keys[start:] + keys[:start]
            if not re.search(r'(?<![\w.])' + re.escape(key) + r'(?![\w#+])', text, re.IGNORECASE)][:most]
