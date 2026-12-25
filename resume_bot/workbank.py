"""Work people really do with a tool, for the suggestions a model leaves short: the same for every model.

A small model asked for a data analyst's work writes "customer demographics for marketing campaigns", repeats itself, or
names only the tool; five requests did not change that (Dec 2026). These lines say one ordinary piece of work each, with the
technique, and no subject, result, number or second tool. They are suggestions like any other: unticked, only for a tool the
candidate listed, only where the model wrote too few usable lines, and printed only when the candidate confirms them.

Every line passes the checks an AI line passes (tests/test_substance.py)."""
import re

# tool -> lines. The key is written as the line writes it; ALSO names the other ways a candidate may write it.
WORK = {
    # Mobile
    'Kotlin': ['Built Kotlin screens and view models that load records in the background and show loading, empty and error states.',
               'Wrote Kotlin data classes and mapping functions that turn server responses into the models used by the screens.'],
    'Android Studio': ['Traced crashes and slow screens in Android Studio with the debugger, layout inspector and memory profiler.'],
    'Jetpack Compose': ['Built Jetpack Compose screens from small composables, with state hoisted to view models and previews for each state.'],
    'Room': ['Defined Room entities, access objects and schema migrations so that saved records stay readable after an app update.'],
    'SQLite': ['Created SQLite tables with keys and indexes, and read and updated the records through parameterized queries.'],
    'Retrofit': ['Set up Retrofit interfaces with request headers, response parsing and separate handling of timeouts and server errors.'],
    'Hilt': ['Provided repositories and network classes through Hilt modules, with scopes that match the life of each screen.'],
    'WorkManager': ['Scheduled background sync with WorkManager, using network constraints, unique work names and a retry with backoff.'],
    'Firebase': ['Set up Firebase crash reports and push messages, and followed up new crashes by app version and device.'],
    'Espresso': ['Wrote Espresso tests that open the main screens, fill in the forms and check the messages shown for wrong input.'],
    'Gradle': ['Maintained Gradle build files with separate debug and release variants, signing settings and shared dependency versions.'],
    # Testing
    'Selenium WebDriver': ['Wrote Selenium WebDriver tests with page objects, explicit waits and screenshots saved for every failed step.'],
    'TestNG': ['Grouped TestNG suites into smoke and regression groups, with data providers for valid and invalid input.'],
    'Cucumber': ['Wrote Cucumber feature files with scenario outlines and shared step definitions for the main user journeys.'],
    'Rest Assured': ['Wrote Rest Assured tests that check status codes, response fields and error messages for valid and invalid requests.'],
    'Postman': ['Built Postman collections with environment variables and test scripts that check status codes, fields and error responses.'],
    'Cypress': ['Wrote Cypress tests with fixtures and intercepted requests to check forms, navigation and error messages.'],
    'Playwright': ['Wrote Playwright tests with role-based locators, saved sign-in state and traces kept for failed runs.'],
    'JMeter': ['Built JMeter test plans with thread groups, ramp-up settings, test data files and response time assertions.'],
    'Appium': ['Wrote Appium tests for the main app screens, with capabilities set per device and waits for slow views.'],
    'JUnit': ['Wrote JUnit tests for the service classes, covering boundary values, missing input and expected exceptions.'],
    'Mockito': ['Mocked repositories and remote calls with Mockito to test each service class alone, including the failure paths.'],
    'pytest': ['Wrote pytest suites with fixtures, parameterized cases and mocked calls for the service functions and the error paths.'],
    'Jest': ['Wrote Jest tests for components and helper functions, with mocked requests and checks on loading and error states.'],
    'xUnit': ['Wrote xUnit tests for the service classes, with shared fixtures, inline test data and mocked repositories.'],
    'Jira': ['Logged defects in Jira with steps to reproduce, expected and actual behavior, logs and screenshots, and retested the fixes.'],
    # Cloud
    'EC2': ['Set up EC2 instances with launch templates, security groups and tags, and applied system patches on a fixed schedule.'],
    'S3': ['Set up S3 buckets with access policies, versioning, encryption and lifecycle rules for older files.'],
    'IAM': ['Wrote IAM roles and policies limited to the actions and resources each service needs, and removed unused access keys.'],
    'VPC': ['Set up VPC networks with public and private subnets, route tables, address translation and security group rules per tier.'],
    'Lambda': ['Wrote Lambda functions triggered by file uploads and schedules, with timeouts, retries and a queue for failed events.'],
    'CloudFormation': ['Wrote CloudFormation templates with parameters and outputs, and reviewed change sets before each stack update.'],
    'CloudWatch': ['Set up CloudWatch log groups, metric filters and alarms on error counts, processor load and disk space.'],
    'RDS': ['Set up RDS instances with parameter groups, automated backups and a tested restore from snapshot.'],
    'ECS': ['Ran services on ECS with task definitions, health checks and rolling updates behind a load balancer.'],
    'EKS': ['Ran workloads on EKS with node groups, namespaces per team and access mapped to roles.'],
    'API Gateway': ['Set up API Gateway routes with request validation, throttling limits and access logs for each stage.'],
    'Azure': ['Set up Azure web apps with deployment slots, application settings, managed identities and diagnostic logs.'],
    'Azure Functions': ['Wrote Azure Functions with timer and queue triggers, retry settings and structured logs for every run.'],
    'Azure DevOps': ['Built Azure DevOps pipelines with separate build, test and release stages and an approval step before release.'],
    # DevOps
    'Docker': ['Wrote multi-stage Docker files with pinned base images, a non-root user, health checks and a small final layer.'],
    'Kubernetes': ['Wrote Kubernetes manifests with readiness probes, resource limits, config maps and rolling update settings.'],
    'Jenkins': ['Built Jenkins pipelines with build, test and publish stages, stored credentials and a message on every failed run.'],
    'Terraform': ['Wrote Terraform modules with variables for each environment, remote state and a reviewed plan before each apply.'],
    'Ansible': ['Wrote Ansible roles for packages, users and service settings, with host lists for each environment and check runs.'],
    'Helm': ['Packaged the services as Helm charts with values files for each environment and a tested rollback.'],
    'Prometheus': ['Set up Prometheus scrape targets, recording rules and alert rules on error rate, latency and disk space.'],
    'Grafana': ['Built Grafana dashboards with panels for request rate, errors, latency and disk space, each linked to its alert.'],
    'GitHub Actions': ['Built GitHub Actions workflows that run linting and tests on each pull request, with cached dependencies and stored secrets.'],
    'GitLab CI/CD': ['Built GitLab CI/CD pipelines with cached dependencies, parallel test jobs and a manual step before release.'],
    'Argo CD': ['Set up Argo CD applications that sync manifests from version control, with health checks and drift alerts.'],
    'Linux': ['Looked after Linux servers: user access, package updates, log rotation, disk checks and service restarts.'],
    'Bash': ['Wrote Bash scripts for backups, log clean-up and health checks, with exit codes and messages on failure.'],
    'Nginx': ['Set up Nginx as a reverse proxy with certificates, request limits, caching headers and upstream health checks.'],
    'Git': ['Maintained Git branches and release tags, reviewed pull requests and resolved merge conflicts before each release.'],
    # Data analysis
    'SQL': ['Wrote SQL queries with joins, window functions and date filters, and checked the totals against the source tables.',
            'Built SQL views and summary tables with documented column meanings, and checked for duplicate and missing rows.'],
    'Excel': ['Built Excel workbooks with lookups, pivot tables and data validation, and reconciled the totals with the source files.'],
    'Power BI': ['Built Power BI reports with a date table, calculated measures, slicers and drill-through pages, and scheduled the refresh.'],
    'Tableau': ['Built Tableau dashboards with calculated fields, parameters and filters, and published extracts on a refresh schedule.'],
    'Looker Studio': ['Built Looker Studio reports with blended sources, calculated fields, date controls and shared filters.'],
    'Looker': ['Defined Looker explores, dimensions and measures, with field descriptions and row-level access filters.'],
    'Python': ['Wrote Python scripts that read files and tables, check for missing or duplicate rows and write a cleaned output with a run log.',
               'Divided Python code into small functions with type hints, logged errors and command-line options for each run.'],
    'Pandas': ['Cleaned source files in Pandas: column types, missing values, duplicate rows and date formats, with row counts before and after.'],
    'NumPy': ['Replaced row-by-row loops with NumPy array operations for scaling, masking and distance calculations.'],
    'Matplotlib': ['Plotted distributions, trends and outliers in Matplotlib to check the data before and after cleaning.'],
    'R': ['Wrote R scripts and notebooks for data cleaning, summary statistics, hypothesis tests and charts with stated assumptions.'],
    # Data engineering
    'PySpark': ['Built PySpark jobs with explicit schemas, partitioned output, broadcast joins and row counts checked after each load.'],
    'Apache Spark': ['Built Apache Spark jobs with explicit schemas, partitioned output and row counts checked after each load.'],
    'Airflow': ['Built Airflow workflows with task dependencies, retries, alerts on failure and backfills for missed dates.'],
    'Kafka': ['Set up Kafka producers and consumers with keyed messages, committed offsets and a separate topic for failed messages.'],
    'Hive': ['Designed partitioned Hive tables with column formats chosen for the queries, and loaded new rows by date.'],
    'Hadoop': ['Arranged Hadoop storage by source and date, with file formats, retention rules and checks on daily arrivals.'],
    'Snowflake': ['Loaded files into Snowflake through stages and scheduled tasks, with merge statements for changed rows and separate roles per team.'],
    'dbt': ['Built dbt models with staging and mart layers, tests on keys and missing values, and documented columns.'],
    'BigQuery': ['Built partitioned and clustered BigQuery tables with scheduled queries and checks on row counts after each load.'],
    'Databricks': ['Built Databricks notebooks and scheduled jobs that merge changed rows into layered tables and log each run.'],
    'Redshift': ['Set up Redshift tables with distribution and sort keys, bulk loads from files and regular table maintenance.'],
    'Azure Data Factory': ['Built Azure Data Factory pipelines with parameters, incremental copies by date and alerts on failed runs.'],
    # Data science
    'scikit-learn': ['Built scikit-learn pipelines for scaling, encoding and training, with a held-out test set and cross-validation.'],
    'XGBoost': ['Trained XGBoost models with early stopping and cross-validation, and reviewed feature importance and wrong predictions.'],
    'TensorFlow': ['Trained TensorFlow models with a validation split, early stopping and saved checkpoints, and reviewed the loss curves.'],
    'PyTorch': ['Wrote PyTorch data loaders and training loops with a validation split, saved checkpoints and logged loss for each run.'],
    'MLflow': ['Logged parameters, metrics and model files for each run in MLflow, and registered the chosen model version.'],
    'Jupyter': ['Explored source data in Jupyter: distributions, missing values, outliers and links between columns, with written notes.'],
    # .NET
    'C#': ['Wrote C# service classes with interfaces, asynchronous calls, input checks and logged exceptions.'],
    'ASP.NET Core': ['Built ASP.NET Core endpoints with model validation, token authentication, paging and consistent error responses.'],
    'Entity Framework Core': ['Mapped tables with Entity Framework Core, including migrations, relationships and queries that load only the needed columns.'],
    'SQL Server': ['Wrote SQL Server stored procedures and views, and added indexes after reading the execution plans of slow queries.'],
    'LINQ': ['Wrote LINQ queries with filters, joins and grouping, and checked the statements sent to the database.'],
    'Blazor': ['Built Blazor pages from reusable components, with form validation, loading states and calls to the server endpoints.'],
    'SignalR': ['Set up SignalR hubs that push status changes to open pages, with groups per screen and automatic reconnects.'],
    # Front end
    'HTML': ['Wrote semantic HTML with labelled form fields, heading order and keyboard focus checked on each page.'],
    'CSS': ['Built page layouts in CSS with grid and flexible boxes, breakpoints for phones and tablets and shared color variables.'],
    'JavaScript': ['Wrote JavaScript for form checks, page updates and requests to the server, with clear messages when a request fails.'],
    'TypeScript': ['Defined TypeScript types for server responses, component inputs and form values, with strict null checks switched on.'],
    'React.js': ['Built React.js components with hooks, controlled forms, loading and error states and lists that load page by page.',
                 'Divided React.js pages into reusable components with clear inputs, shared hooks for requests and routes that load on demand.'],
    'Redux': ['Set up Redux slices for shared page data, with asynchronous actions and selectors for loading and error states.'],
    'Next.js': ['Built Next.js pages with server rendering, nested layouts, route handlers and metadata for each page.'],
    'Angular': ['Built Angular components with reactive forms, route guards, services for requests and interceptors for tokens and errors.'],
    'RxJS': ['Combined requests and form changes with RxJS streams, using debounce, cancellation of old requests and shared error handling.'],
    'Vue.js': ['Built Vue.js components with props, emitted events, form validation and routes that load on demand.'],
    'Tailwind CSS': ['Styled pages with Tailwind CSS using a shared theme, breakpoints for phones and tablets and reusable component classes.'],
    'Bootstrap': ['Built page layouts with the Bootstrap grid, styled forms, modal dialogs and validation messages.'],
    'GraphQL': ['Defined a GraphQL schema with queries, mutations and paging, and resolvers that batch the database reads.'],
    # Back end
    'Node.js': ['Built Node.js services with separate routes, service functions and data access, request logging and graceful shutdown.'],
    'Express.js': ['Built Express.js routes with validation middleware, token checks, paging and one shared error handler.'],
    'MongoDB': ['Designed MongoDB collections with indexes, embedded and referenced documents and aggregation queries for the list pages.'],
    'Mongoose': ['Defined Mongoose schemas with validators, references, indexes and hooks for created and updated dates.'],
    'MySQL': ['Designed MySQL tables with foreign keys and indexes, and rewrote slow queries after reading the execution plans.'],
    'PostgreSQL': ['Designed PostgreSQL tables with foreign keys, constraints and indexes, and rewrote slow queries after reading the query plans.'],
    'Oracle': ['Wrote Oracle queries and stored procedures with bind variables, exception handling and indexes for the slow lookups.'],
    'Redis': ['Cached frequent lookups in Redis with expiry times, clear key names and removal of entries when a record changes.'],
    'RabbitMQ': ['Set up RabbitMQ queues with acknowledgements, retry delays and a separate queue for messages that keep failing.'],
    'PHP': ['Wrote PHP pages and classes with prepared statements, form validation, session checks and logged errors.'],
    'Laravel': ['Built Laravel controllers with form requests, database migrations, queued jobs and policies for access checks.'],
    'Java': ['Wrote Java service classes with interfaces, input checks, custom exceptions and logs that carry a request identifier.',
             'Refactored long Java methods into smaller classes with unit tests around the existing behavior.'],
    'Spring Boot': ['Built Spring Boot endpoints with request validation, paging, a shared exception handler and separate service and repository layers.'],
    'Spring Security': ['Set up Spring Security with token filters, role checks on each endpoint and hashed passwords.'],
    'Hibernate': ['Mapped entities with Hibernate, including lazy relationships, paging and fetch joins for the pages that need related rows.'],
    'Spring Data JPA': ['Wrote Spring Data JPA repositories with paging, custom queries and transaction boundaries in the service layer.'],
    'Maven': ['Maintained Maven builds with shared parent settings, pinned dependency versions and separate unit and integration test phases.'],
    'Django': ['Built Django models, migrations and views with form validation, permission checks and paging on the list pages.'],
    'Django REST Framework': ['Built Django REST Framework endpoints with serializers, permission classes, filtering and paging.'],
    'FastAPI': ['Built FastAPI endpoints with typed request models, dependency injection, token checks and consistent error responses.'],
    'Flask': ['Built Flask routes grouped in blueprints, with input checks, error handlers and settings read from the environment.'],
    'Celery': ['Moved slow work into Celery tasks with retries, time limits, scheduled runs and logged results.'],
    'SQLAlchemy': ['Mapped tables with SQLAlchemy models, relationships and sessions per request, and loaded related rows in one query.'],
}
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


def work_lines(tools, taken=(), start=0):
    """[(tool, line), ...] for the listed ``tools``, in their order from ``start`` on (so that two jobs do not get the same
    ones), one line per tool first. A tool a line of ``taken`` already names is left out: its work is told there."""
    keys = []
    for tool in tools:
        name = re.sub(r'\s+\d[\w./]*$', '', ' '.join(str(tool).split())).casefold()
        key = ALSO.get(name, _KEYS.get(name, ''))
        if key and key not in keys:
            keys.append(key)
    if not keys:
        return []
    start %= len(keys)
    keys = keys[start:] + keys[:start]
    told = '\n'.join(taken)
    free = [key for key in keys if not re.search(r'(?<![\w.])' + re.escape(key) + r'(?![\w#+])', told, re.IGNORECASE)]
    return [(key, WORK[key][turn]) for turn in range(2) for key in free if turn < len(WORK[key])]
