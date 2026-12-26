"""A fourth set of 52 fictional IT candidates, never used to develop ResumeOps: 13 designations at four levels each.

The first three sets showed defects that were then fixed, so they are no longer unseen. These people were written before the
first run on them (26 December 2026). New here: ``did``, everything the person really did in that job or project, in their own
words and with the techniques they used, whether or not they typed it in the form. claim_judge.py uses it to judge not only
the tools a suggested line names, but also the kind of work, the business subject and every single detail offered for a line.
Many typed lines are short, as real ones are; some people only assisted, and one "Lead" never led anyone. All people,
employers and contacts are invented. Do not tune the product on them. Run again after editing."""
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('unseen_first', HERE.parent / 'it_roles_unseen' / 'make_fixtures.py')
first = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(first)
NOW = first.NOW


def job(position, start, end, used, did, *lines):
    return {**first.job(position, start, end, used, *lines), 'did': [item.strip() for item in did.split(';') if item.strip()]}


def project(name, stack, used, did, *lines):
    return {**first.project(name, stack, used, *lines), 'did': [item.strip() for item in did.split(';') if item.strip()]}


# role: {level: (input tier, years, skills typed in the form, [jobs], [projects])}
PEOPLE = {
    'Android Developer': {
        'fresher': ('detailed', 0, 'Kotlin, Room, Android Studio', [], [
            project('Water Tracker', 'Kotlin, Room', 'Android Studio, WorkManager, Git, Material Design',
                    'stored daily water intake in Room with DAO queries; reminder notifications with WorkManager and periodic work; screens '
                    'with input validation and error messages; charts of the week; schema migrations when a column was added',
                    'Stored daily water intake in Room.', 'Sent drink reminders with WorkManager.')]),
        'junior': ('detailed', 2, 'Kotlin, Retrofit, Firebase', [
            job('Android Developer', 'June 2024', NOW, 'Kotlin, Retrofit, Firebase, Git, Android Studio, JUnit, Figma, Coroutines',
                'built the warranty registration screens with input validation, loading states and error messages; called the product API '
                'with Retrofit, request interceptors and failed-call handling; read crash logs in Firebase and fixed crashes after '
                'step-by-step reproduction; unit tests for serial number rules with boundary values and invalid input cases',
                'Built warranty registration screens in Kotlin.', 'Connected the product API with Retrofit.',
                'Assisted with crash fixes reported in Firebase.')], []),
        'mid': ('minimal', 5, 'Kotlin, Jetpack Compose, Hilt, Room', [
            job('Android Engineer', 'March 2021', NOW, 'Kotlin, Jetpack Compose, Hilt, Room, Coroutines, Retrofit, Git, JUnit, Espresso, '
                'GitHub Actions, MVVM',
                'built the meter reading screens in Jetpack Compose with reusable UI components, loading states and input validation; '
                'offline reads in Room with DAO queries and schema migrations; dependency injection with Hilt; REST API integration with '
                'Retrofit and error handling; Espresso tests of the reading flow and JUnit tests of view models with mocked dependencies; '
                'GitHub Actions builds with automated test stages')], []),
        'senior': ('incomplete', 10, 'Kotlin, Java, Coroutines, Gradle', [
            job('Senior Android Engineer', 'January 2020', NOW, 'Kotlin, Java, Coroutines, Gradle, Hilt, Room, Git, Jenkins, Espresso, '
                'Jetpack Compose',
                'split the van sales app into Gradle modules with shared dependency versions and build variants; designed the offline '
                'sync with retry handling and conflict rules; moved Java screens to Kotlin and Jetpack Compose; reviewed code of the team '
                'for naming conventions, error handling and test coverage; Jenkins builds with signing configuration; UI tests in Espresso',
                'Split the van sales app into Gradle modules.', 'Designed the offline sync for van orders.'),
            job('Mobile Developer', 'May 2015', 'December 2019', 'Java, SQLite, Volley, Git, Android Studio',
                'developed prescription refill screens in Java with input validation; stored drafts in SQLite; called REST APIs with Volley; '
                'fixed bugs after log analysis and retests',
                'Developed prescription refill screens in Java.')], [])},
    'Automation Tester': {
        'fresher': ('incomplete', 0, 'Java, Selenium, JUnit', [], [
            project('Library Portal Tests', 'Java, Selenium, JUnit', 'Maven, Git, ChromeDriver, Page Object Model',
                    'automated login, book search and renewal checks of a demo library portal with page object classes and explicit waits; '
                    'negative test cases for wrong passwords; screenshots on failure; ran tests from Maven',
                    'Automated login and renewal checks on a demo library portal.')]),
        'junior': ('detailed', 2, 'Python, Selenium, Pytest', [
            job('QA Engineer', 'July 2024', NOW, 'Python, Selenium, Pytest, Git, Jira, Postman, SQL, Jenkins',
                'automated the loyalty card pages with Selenium, page object classes and explicit waits; data-driven test cases from CSV '
                'files; checked APIs in Postman with status code checks and negative test cases; logged defects in Jira with steps and '
                'screenshots; ran the regression suite from Jenkins; checked card balances with SQL queries',
                'Automated loyalty card pages with Selenium.', 'Checked card balances with SQL queries.', 'Logged defects in Jira.')], []),
        'mid': ('detailed', 4, 'Java, Rest Assured, TestNG, Jenkins', [
            job('SDET', 'April 2022', NOW, 'Java, Rest Assured, TestNG, Jenkins, Maven, Git, Postman, Allure, Jira, Docker',
                'automated the shipment APIs with Rest Assured, status code checks, response schema validation and authentication headers; '
                'grouped test runs and data providers in TestNG; nightly Jenkins runs with failure notifications and Allure reports; '
                'reviewed API contracts with developers; retests after fixes',
                'Automated shipment API checks with Rest Assured.', 'Grouped the tests with TestNG.', 'Ran the suites nightly in Jenkins.',
                'Worked with the developers on API contracts.')], []),
        'senior': ('incomplete', 9, 'Java, Selenium, Cucumber, SQL', [
            job('QA Lead', 'February 2021', NOW, 'Java, Selenium, Cucumber, SQL, Jenkins, Git, Jira, JMeter, Maven',
                'designed the test framework for the pension portal with page object classes and reusable step definitions; led three testers '
                'and reviewed their test cases; load tests in JMeter with ramp-up settings and response time assertions; regression suite in '
                'Jenkins; test plans with expected results',
                'Designed the test framework for the pension portal.', 'Led three testers.'),
            job('Test Engineer', 'August 2016', 'January 2021', 'Selenium, Java, SQL, HP ALM, Excel',
                'wrote and ran test cases for leave and payroll screens with boundary values and expected results; checked payroll totals with '
                'SQL queries; retests after fixes; defect reports',
                'Wrote test cases for leave and payroll screens.')], [])},
    'AWS Cloud Engineer': {
        'fresher': ('detailed', 0, 'AWS, Terraform, Linux', [], [
            project('Static Site Hosting', 'S3, CloudFront, Terraform', 'IAM, Route 53, Git, Linux',
                    'hosted a photography site on S3 behind CloudFront; bucket policies, versioning and lifecycle rules; Terraform variables '
                    'and remote state; DNS records in Route 53',
                    'Hosted a photography site on S3 behind CloudFront.', 'Wrote the setup in Terraform.')]),
        'junior': ('incomplete', 1, 'AWS, EC2, CloudWatch', [
            job('Cloud Support Engineer', 'April 2025', NOW, 'AWS, EC2, CloudWatch, S3, IAM, Linux, Bash, Git, SNS, Jira',
                'set up CloudWatch alarms for the ticketing servers with CPU usage metrics, alert thresholds and SNS notifications; patched '
                'EC2 servers with pre-patch snapshots and post-reboot checks; wrote Bash scripts for log rotation; helped review IAM users '
                'and removed unused keys; resolved server tickets after log analysis',
                'Set up CloudWatch alarms for the ticketing servers.', 'Helped with IAM access reviews.')], []),
        'mid': ('detailed', 5, 'AWS, Terraform, Lambda, Python', [
            job('Cloud Engineer', 'May 2021', NOW, 'AWS, Terraform, Lambda, Python, S3, RDS, IAM, VPC, CloudWatch, Git, GitHub Actions, '
                'DynamoDB',
                'wrote Terraform modules for VPC, RDS and Lambda with remote state and variables for each environment; Lambda functions in '
                'Python that resize scanned documents with event triggers, retry settings and error logging; least-privilege policies in '
                'IAM; RDS automated backups and restore tests; GitHub Actions deployments with environment approvals',
                'Wrote Terraform modules for VPC and RDS.', 'Built Lambda functions that resize scanned documents.',
                'Set up RDS backups.', 'Supported the security team with IAM policies.')], []),
        'senior': ('minimal', 11, 'AWS, EKS, Terraform, Python', [
            job('Senior Cloud Engineer', 'June 2019', NOW, 'AWS, EKS, Terraform, Python, Kubernetes, Helm, IAM, VPC, CloudWatch, Git, '
                'Docker, GitLab CI/CD, Prometheus, Grafana',
                'designed the EKS platform for the video archive with private subnets, resource limits and namespace separation; Terraform '
                'modules with remote state and plan reviews; Helm charts with values files for each environment; GitLab CI/CD deployments '
                'with approvals and rollback steps; monitoring in Prometheus and Grafana with alert thresholds; reviewed infrastructure '
                'code; mentored two engineers; wrote runbooks for incidents; documented network decisions'),
            job('Linux Administrator', 'March 2014', 'May 2019', 'Linux, Bash, Nagios, MySQL, Apache, VMware',
                'managed Linux servers with user accounts, package updates and log rotation; Bash backup scripts with retention rules and '
                'restore tests; monitored servers in Nagios with alert thresholds; resolved incidents after log analysis')], [])},
    'Data Analyst': {
        'fresher': ('incomplete', 0, 'Python, Excel, SQL', [], [
            project('Road Accident Study', 'Python, Pandas, Matplotlib', 'Excel, Jupyter Notebook, Seaborn, Git',
                    'cleaned city accident records with missing value handling and duplicate removal; summary statistics by hour and '
                    'weather; labelled axes and colour-coded charts in Matplotlib; written notes of the findings',
                    'Cleaned city accident records with Pandas.')]),
        'junior': ('detailed', 2, 'Excel, SQL, Power BI', [
            job('MIS Analyst', 'May 2024', NOW, 'Excel, SQL, Power BI, Power Query, MySQL, SharePoint',
                'built attendance dashboards in Power BI with slicers, date filters and scheduled refresh; wrote SQL queries with joins and '
                'date filters for monthly headcount reports; Excel reports with pivot tables and lookup formulas; totals checked against '
                'the source; corrected missing values',
                'Built attendance dashboards in Power BI.', 'Report preparation in Excel for plant managers.',
                'Wrote SQL queries for headcount reports.')], []),
        'mid': ('minimal', 4, 'SQL, Tableau, Python, Excel', [
            job('Data Analyst', 'February 2022', NOW, 'SQL, Tableau, Python, Excel, Pandas, PostgreSQL, Git, Jira',
                'built Tableau dashboards of delivery delays with calculated fields, filter actions and scheduled extracts; SQL queries and '
                'views with joins and aggregations in PostgreSQL; data cleaning in Pandas with duplicate removal and outlier checks; '
                'gathered report requirements from depot managers; metric definitions; weekly Excel reports')], []),
        'senior': ('detailed', 8, 'SQL, Power BI, Python, Snowflake', [
            job('Senior Data Analyst', 'July 2020', NOW, 'SQL, Power BI, Python, Snowflake, DAX, Excel, dbt, Git, Pandas, Azure DevOps',
                'owns the donor retention dashboards in Power BI with DAX measures, drill-through pages and scheduled refresh; segment-wise '
                'comparisons of donors in Python; wrote dbt models on Snowflake with schema tests; metric definitions with the fundraising '
                'team; reviewed analysts\' queries and mentored one analyst; row count checks',
                'Own the donor retention dashboards in Power BI.', 'Wrote dbt models on Snowflake.',
                'Defined campaign metrics with the fundraising team.', 'Mentored one junior analyst.'),
            job('Reporting Analyst', 'June 2017', 'June 2020', 'SQL, Excel, SSRS, SQL Server, VBA',
                'developed SSRS reports of hostel occupancy with date filters and summary tables; stored procedures in SQL Server with input '
                'parameters; Excel macros; checked totals against the source',
                'Developed hostel occupancy reports in SSRS.', 'Automated Excel files with VBA.')], [])},
    'Data Engineer': {
        'fresher': ('minimal', 0, 'Python, SQL, Airflow', [], [
            project('Weather Data Pipeline', 'Python, Airflow, PostgreSQL', 'SQL, Docker, Git, Pandas',
                    'pulled hourly weather data from a public API into PostgreSQL; Airflow tasks with task dependencies, retry settings and '
                    'scheduled runs; row count checks and duplicate removal; ran it in Docker with environment variables'),
            project('Book Ratings Warehouse', 'SQL, PostgreSQL', 'Python, dbt, Git',
                    'fact and dimension tables for book ratings; staging models in dbt with schema tests; SQL queries with joins')]),
        'junior': ('incomplete', 2, 'Python, SQL, Azure Data Factory', [
            job('Data Engineer', 'August 2024', NOW, 'Python, SQL, Azure Data Factory, Azure Databricks, Git, Azure DevOps, PySpark, Delta Lake',
                'built Data Factory pipelines for meter readings with incremental loads, column mappings and failure alerts; PySpark notebooks '
                'in Databricks with schema checks and date-based partitions; monitored nightly runs with rerun steps and failure notes; '
                'helped move jobs to Delta Lake',
                'Built Data Factory pipelines for meter readings.', 'Monitored the nightly runs.')], []),
        'mid': ('detailed', 5, 'Python, Spark, Kafka, Hive', [
            job('Data Engineer', 'March 2021', NOW, 'Python, Spark, PySpark, Kafka, Hive, Hadoop, Airflow, SQL, Git, Jenkins',
                'streamed set-top box events from Kafka with Spark, message schemas and consumer groups; Hive tables with date-based '
                'partitions and columnar file formats; Airflow DAGs with task dependencies, retry settings and failure alerts; tuned Spark '
                'joins with broadcast joins; row count checks; Jenkins deployments of jobs',
                'Streamed set-top box events from Kafka with Spark.', 'Designed Hive tables for viewing history.',
                'Scheduled the jobs in Airflow.', 'Helped tune slow Spark joins.')], []),
        'senior': ('incomplete', 9, 'Python, AWS Glue, Redshift, Airflow', [
            job('Senior Data Engineer', 'September 2020', NOW, 'Python, AWS Glue, Redshift, Airflow, S3, SQL, dbt, Terraform, Git, PySpark, AWS',
                'designed the insurance policy data warehouse in Redshift with fact and dimension tables and incremental loads; Glue jobs '
                'with column mappings and data checks; Airflow DAGs with failure alerts; dbt models with schema tests; Terraform for S3 '
                'and Glue with remote state; reviewed pull requests of four engineers; documented table designs',
                'Designed the policy data warehouse in Redshift.', 'Reviewed pull requests of four engineers.'),
            job('ETL Developer', 'May 2016', 'August 2020', 'Informatica, Oracle, SQL, Unix, PL/SQL',
                'developed Informatica mappings for customer addresses with column mappings and row count checks; PL/SQL procedures with '
                'error handling; scheduled loads from Unix scripts; fixed failed loads after log analysis',
                'Developed Informatica mappings for address data.')], [])},
    'Data Scientist': {
        'fresher': ('detailed', 0, 'Python, Scikit-learn, Pandas', [], [
            project('Bird Call Classifier', 'Python, TensorFlow, Librosa', 'NumPy, Jupyter Notebook, Git, Matplotlib',
                    'classified bird calls from audio clips turned into spectrograms; a held-out test set and confusion matrix reviews; class '
                    'weighting for rare birds; early stopping; plotted accuracy per epoch',
                    'Trained a bird call classifier in TensorFlow.', 'Plotted the results in Matplotlib.')]),
        'junior': ('minimal', 2, 'Python, Scikit-learn, SQL', [
            job('Junior Data Scientist', 'June 2024', NOW, 'Python, Scikit-learn, SQL, Pandas, Jupyter Notebook, Git, Matplotlib, XGBoost',
                'built models that predict machine downtime from sensor logs with feature selection and cross-validation; cleaned sensor data '
                'with missing value handling and outlier checks; SQL queries that pull training data; charts and written notes of the '
                'findings; compared XGBoost with logistic regression')], []),
        'mid': ('incomplete', 4, 'Python, XGBoost, MLflow, SQL', [
            job('Data Scientist', 'January 2022', NOW, 'Python, XGBoost, MLflow, SQL, Scikit-learn, FastAPI, Docker, Git, Airflow, Pandas',
                'built room price forecasts for hotels with lag features, seasonality checks and time-based validation; tracked experiments '
                'and versioned models in MLflow; served forecasts with FastAPI and request validation; scheduled retraining in Airflow; '
                'helped set up drift checks',
                'Built room price forecasts with XGBoost.', 'Helped with drift checks.')], []),
        'senior': ('detailed', 9, 'Python, PyTorch, NLP, AWS', [
            job('Lead Data Scientist', 'August 2020', NOW, 'Python, PyTorch, Hugging Face, AWS, SageMaker, SQL, MLflow, Git, Docker, spaCy',
                'built contract clause classification with a fine-tuned transformer in PyTorch, text cleaning, tokenisation and a held-out '
                'test set; deployed models on SageMaker with versioned models and input checks; led two data scientists; error analysis with '
                'the legal team; experiment tracking in MLflow; reviewed code',
                'Built contract clause classification in PyTorch.', 'Deployed the models on SageMaker.',
                'Reviewed errors with the legal team.', 'Led two data scientists.'),
            job('Data Scientist', 'July 2016', 'July 2020', 'Python, R, SQL, Scikit-learn, Tableau',
                'built driver attrition models in Scikit-learn with feature selection and cross-validation; survey analysis in R with summary '
                'statistics; Tableau dashboards of attrition',
                'Built driver attrition models in Scikit-learn.')], [])},
    'DevOps Engineer': {
        'fresher': ('incomplete', 0, 'Docker, Jenkins, Linux', [], [
            project('Quiz App Delivery', 'Docker, Jenkins, GitHub', 'Linux, Bash, Nginx, Git',
                    'packed a quiz app in Docker with multi-stage builds and environment variables; Jenkins pipeline with automated test '
                    'stages and image version tags; served it behind Nginx',
                    'Set up a Jenkins pipeline for a quiz app.')]),
        'junior': ('minimal', 2, 'Docker, GitLab CI/CD, AWS, Linux', [
            job('Junior DevOps Engineer', 'July 2024', NOW, 'Docker, GitLab CI/CD, AWS, Linux, Bash, EC2, S3, Git, Nginx, CloudWatch',
                'maintained GitLab CI/CD pipelines with automated test stages, stored build artifacts and failure notifications; wrote '
                'Dockerfiles with multi-stage builds and environment variables; Bash scripts for backups with retention rules; CloudWatch '
                'alarms with alert thresholds; deployed releases to EC2 with rollback steps')], []),
        'mid': ('detailed', 5, 'Kubernetes, Terraform, Azure, Ansible', [
            job('DevOps Engineer', 'June 2021', NOW, 'Kubernetes, Terraform, Azure, Ansible, Azure DevOps, Docker, Helm, Git, Prometheus, '
                'Grafana, Linux',
                'deployed exam result services to Kubernetes with rolling updates, readiness probes and resource limits; Azure DevOps '
                'pipelines with environment approvals; Ansible playbooks with reusable roles; Terraform modules with remote state; Grafana '
                'dashboards with error rate alerts; helped developers with Dockerfiles',
                'Deployed the exam result services to Kubernetes.', 'Wrote Ansible playbooks for the web servers.',
                'Built pipelines in Azure DevOps.', 'Helped developers with Dockerfiles.')], []),
        'senior': ('detailed', 12, 'Kubernetes, AWS, Terraform, Jenkins', [
            job('Principal DevOps Engineer', 'October 2019', NOW, 'Kubernetes, AWS, Terraform, Jenkins, Helm, ArgoCD, Argo CD, Prometheus, '
                'Python, Git, Vault, EKS',
                'designed the release process for the toll payment services with environment approvals and rollback steps; ArgoCD with '
                'Git-based sync and application manifests; Vault secrets with rotation; Terraform modules with plan reviews; mentored four '
                'engineers; on-call runbooks with restart steps and escalation contacts; Prometheus alerts',
                'Designed the release process for the toll payment services.', 'Introduced ArgoCD.', 'Mentored four engineers.',
                'Wrote on-call runbooks.'),
            job('System Administrator', 'June 2013', 'September 2019', 'Linux, Bash, Nagios, Apache HTTP Server, MySQL, VMware',
                'maintained Linux servers with package updates, user accounts and log rotation; nightly backups with restore tests; Nagios '
                'alerts; Apache configuration',
                'Maintained Linux servers.', 'Set up nightly backups with Bash.')], [])},
    '.NET Developer': {
        'fresher': ('incomplete', 0, 'C#, ASP.NET Core, SQL Server', [], [
            project('Parking Slot Booking', 'ASP.NET Core, SQL Server', 'C#, Entity Framework Core, HTML, CSS, Git, Bootstrap',
                    'drivers book a parking slot and see free slots; slot availability checks and duplicate booking checks; form validation; '
                    'EF Core model relationships and versioned migrations',
                    'Drivers book a parking slot and cancel it.')]),
        'junior': ('minimal', 1, 'C#, ASP.NET MVC, SQL Server', [
            job('Software Developer', 'March 2025', NOW, 'C#, ASP.NET MVC, SQL Server, Entity Framework, jQuery, HTML, CSS, Git, Visual Studio',
                'developed vehicle permit pages in ASP.NET MVC with form validation and error messages; stored procedures with input '
                'parameters; fixed bugs after step-by-step reproduction; wrote SQL queries for permit reports; Entity Framework entities')], []),
        'mid': ('incomplete', 5, 'C#, .NET 8, Azure, SQL Server', [
            job('.NET Developer', 'May 2021', NOW, 'C#, .NET 8, ASP.NET Core, Azure, Azure Functions, SQL Server, Entity Framework Core, Git, '
                'Azure DevOps, xUnit, Swagger',
                'built the tenancy agreement APIs in ASP.NET Core with request validation, error handling and pagination; Azure Functions '
                'that send renewal letters with event triggers and retry settings; xUnit tests with mocked dependencies; Azure DevOps '
                'pipelines; tuned SQL queries with execution plan reviews',
                'Built the tenancy agreement APIs in ASP.NET Core.', 'Moved letter jobs to Azure Functions.')], []),
        'senior': ('detailed', 10, 'C#, .NET, Azure, Microservices', [
            job('Technical Lead', 'November 2019', NOW, 'C#, .NET, ASP.NET Core, Azure, Microservices, Azure Service Bus, SQL Server, Docker, '
                'Git, Azure DevOps, Redis, xUnit',
                'designed the fleet maintenance services with ASP.NET Core and Azure Service Bus with dead-letter queues and retry handling; '
                'cached vehicle data in Redis with expiry times and cache invalidation on updates; led five developers with code reviews and '
                'planning; Azure DevOps pipelines with environment approvals; technical design documents',
                'Designed the fleet maintenance services.', 'Added Azure Service Bus messaging.', 'Cached vehicle data in Redis.',
                'Led five developers.'),
            job('Senior Software Engineer', 'June 2015', 'October 2019', 'C#, WCF, WPF, SQL Server, TFS, ASP.NET',
                'developed WPF screens for lab samples with data binding and input validation; WCF services with data contracts and fault '
                'handling; stored procedures with transaction handling',
                'Developed WPF screens for lab samples.', 'Worked on WCF services.')], [])},
    'Frontend Developer': {
        'fresher': ('detailed', 0, 'HTML, CSS, JavaScript, React.js', [], [
            project('Movie Night Planner', 'React.js, JavaScript, CSS', 'HTML, Git, Vite, REST APIs, Netlify',
                    'friends vote for a movie from a public movie API; reusable components, loading states and error messages; responsive '
                    'breakpoints; saved votes in localStorage; search with combined filters',
                    'Friends vote for a movie and see the winner.', 'Styled the pages with CSS.')]),
        'junior': ('incomplete', 2, 'React.js, TypeScript, CSS', [
            job('Frontend Developer', 'May 2024', NOW, 'React.js, TypeScript, CSS, HTML, Git, Jest, Figma, Redux, REST APIs',
                'built insurance quote forms in React.js with form validation, error messages and loading states; Redux with selectors and '
                'async actions; Jest tests with mocked dependencies; matched Figma designs with responsive breakpoints; helped fix '
                'accessibility problems with keyboard navigation and screen reader labels',
                'Built insurance quote forms in React.js.', 'Helped with accessibility fixes.')], []),
        'mid': ('minimal', 4, 'Angular, TypeScript, RxJS, SCSS', [
            job('UI Developer', 'April 2022', NOW, 'Angular, TypeScript, RxJS, SCSS, HTML, Git, Jasmine, Figma, REST APIs, NgRx',
                'developed crew roster pages in Angular with reactive form validation, reusable components and loading states; API calls with '
                'RxJS, error handling and pagination; NgRx with selectors; Jasmine unit tests; responsive layouts in SCSS with theme '
                'variables; lazy loaded modules; code reviews of teammates')], []),
        'senior': ('detailed', 9, 'React.js, TypeScript, Next.js, Storybook', [
            job('Lead Frontend Engineer', 'March 2020', NOW, 'React.js, TypeScript, Next.js, Storybook, Jest, Cypress, Git, GitHub Actions, '
                'CSS, REST APIs, Webpack',
                'designed the shared component library in Storybook with typed props, usage examples and theme variables; moved the travel '
                'guide site to Next.js with server-side rendering and a trial run; Cypress tests of booking flows; led three developers with '
                'code reviews; code splitting in Webpack; keyboard navigation checks',
                'Designed the shared component library in Storybook.', 'Moved the travel guide site to Next.js.',
                'Added Cypress tests for the booking pages.', 'Led three developers.'),
            job('Web Developer', 'July 2016', 'February 2020', 'HTML, CSS, JavaScript, jQuery, Bootstrap, PHP, Git',
                'developed club membership pages with form validation and error messages; responsive breakpoints in Bootstrap; fixed browser '
                'defects after step-by-step reproduction',
                'Developed club membership pages in jQuery.')], [])},
    'Full Stack Developer': {
        'fresher': ('incomplete', 0, 'React.js, Node.js, MySQL', [], [
            project('Hostel Laundry Tracker', 'React.js, Node.js, MySQL', 'Express.js, JavaScript, HTML, CSS, Git, JWT',
                    'students book a washing slot and staff mark it done; slot availability checks and booking status updates; JWT login with '
                    'password hashing and protected routes; Express.js routes with request validation; form validation',
                    'Students book a washing slot and staff mark it done.', 'Login with JWT.')]),
        'junior': ('detailed', 2, 'Python, Django, React.js, PostgreSQL', [
            job('Full Stack Developer', 'June 2024', NOW, 'Python, Django, React.js, PostgreSQL, Django REST Framework, JavaScript, Git, Docker, '
                'HTML, CSS, Pytest',
                'built Django REST APIs for grant applications with request validation, error handling and pagination; React.js application '
                'forms with form validation, error messages and loading states; PostgreSQL model relationships and versioned migrations; '
                'Pytest tests with invalid input cases; helped write Dockerfiles with environment variables',
                'Built Django APIs for grant applications.', 'Built the application forms in React.js.',
                'Assisted with Docker setup.')], []),
        'mid': ('minimal', 5, 'Java, Spring Boot, Angular, MySQL', [
            job('Full Stack Developer', 'March 2021', NOW, 'Java, Spring Boot, Angular, MySQL, TypeScript, Hibernate, REST APIs, Git, Jenkins, '
                'JUnit, Docker, Swagger',
                'developed tender submission APIs in Spring Boot with request validation, error handling and pagination; Angular pages with '
                'form validation and reusable components; Hibernate entities with model relationships and transaction handling; JUnit tests '
                'with mocked dependencies; Swagger documents with sample responses; Jenkins builds; Docker images; role-based access')], []),
        'senior': ('incomplete', 11, 'Node.js, React.js, AWS, PostgreSQL', [
            job('Senior Full Stack Engineer', 'December 2019', NOW, 'Node.js, React.js, AWS, PostgreSQL, TypeScript, Docker, Redis, Git, '
                'GitHub Actions, Jest, REST APIs, SQS',
                'designed the clinic referral platform in Node.js and React.js; queued letters in SQS with dead-letter queues and retry '
                'handling; Redis caching with expiry times; PostgreSQL indexes after slow query logs; GitHub Actions deployments with '
                'environment approvals; reviewed code of the team for error handling and test coverage; wrote design documents',
                'Designed the clinic referral platform in Node.js.', 'Queued referral letters with SQS.'),
            job('Web Developer', 'August 2014', 'November 2019', 'PHP, Laravel, MySQL, JavaScript, jQuery, HTML, CSS, Git',
                'developed Laravel modules for seminar registration with form request validation, route middleware and database migrations; '
                'payment status updates from the gateway; fixed bugs reported by the office',
                'Developed Laravel modules for seminar registration.')], [])},
    'Java Backend Developer': {
        'fresher': ('minimal', 0, 'Java, Spring Boot, MySQL', [], [
            project('Blood Bank Finder', 'Java, Spring Boot, MySQL', 'Spring Data JPA, Maven, Git, REST APIs, Postman',
                    'REST APIs to search blood banks by group and city with combined filters and pagination; request validation and error '
                    'handling; JPA model relationships; tested the APIs in Postman with status code checks'),
            project('Expense Splitter API', 'Java, Spring Boot, H2', 'JUnit, Maven, Git, Spring Data JPA',
                    'APIs that split shared bills between friends; JUnit tests with boundary values; transaction handling')]),
        'junior': ('detailed', 2, 'Java, Spring Boot, PostgreSQL', [
            job('Java Developer', 'July 2024', NOW, 'Java, Spring Boot, PostgreSQL, Hibernate, Maven, Git, JUnit, Mockito, REST APIs, Swagger, Jira',
                'developed APIs for warranty claims with request validation, error handling and pagination; Hibernate entities with model '
                'relationships and versioned migrations; JUnit and Mockito tests with mocked dependencies and invalid input cases; Swagger '
                'documents with request parameters, sample responses and error codes; fixed defects after log analysis',
                'Developed warranty claim APIs in Spring Boot.', 'Wrote JUnit tests for claim rules.', 'Documented the APIs in Swagger.')], []),
        'mid': ('incomplete', 5, 'Java, Spring Boot, Kafka, Oracle', [
            job('Backend Engineer', 'April 2021', NOW, 'Java, Spring Boot, Kafka, Oracle, Redis, Docker, Git, Jenkins, JUnit, REST APIs, '
                'Microservices',
                'built seat inventory services in Spring Boot with request validation and transaction handling; published seat events to Kafka '
                'with message keys and retry handling; cached seat maps in Redis with expiry times; Oracle queries tuned with composite '
                'indexes; JUnit tests; Jenkins builds with automated test stages; Docker images',
                'Built the seat inventory services in Spring Boot.', 'Published seat events to Kafka.')], []),
        'senior': ('detailed', 10, 'Java, Spring Boot, AWS, PostgreSQL, Kafka', [
            job('Lead Java Engineer', 'June 2020', NOW, 'Java, Spring Boot, AWS, PostgreSQL, Kafka, Spring Security, Docker, Kubernetes, Git, '
                'GitHub Actions, JUnit, Microservices',
                'designed the scholarship disbursement services with idempotent requests and transaction handling; Kafka consumer groups and '
                'message schemas; Spring Security with token expiry checks and role-based access; Kubernetes deployments with readiness '
                'probes; no direct reports; reviewed design documents and code for error handling and security checks',
                'Designed the scholarship disbursement services.', 'Secured the APIs with Spring Security.', 'Consumed bank events from Kafka.',
                'Reviewed code and design documents.'),
            job('Software Engineer', 'July 2015', 'May 2020', 'Java, Spring MVC, Hibernate, MySQL, JSP, SVN, Maven',
                'developed course timetable modules in Spring MVC and Hibernate with form validation and transaction handling; fixed defects '
                'after log analysis and retests',
                'Developed course timetable modules in Spring MVC.', 'Assisted with the MySQL upgrade.')], [])},
    'MERN Stack Developer': {
        'fresher': ('incomplete', 0, 'React.js, Node.js, MongoDB', [], [
            project('Pet Adoption Board', 'MongoDB, Express.js, React.js, Node.js', 'JavaScript, Mongoose, JWT, Git, HTML, CSS, Cloudinary',
                    'shelters post pets with photos and families send requests; Mongoose schema validation; photo uploads with file type checks; '
                    'JWT login with protected routes; React pages with reusable components and loading states',
                    'Shelters post pets and families send adoption requests.')]),
        'junior': ('minimal', 1, 'React.js, Node.js, Express.js, MongoDB', [
            job('MERN Stack Developer', 'February 2025', NOW, 'React.js, Node.js, Express.js, MongoDB, Mongoose, JavaScript, Git, JWT, Postman, '
                'HTML, CSS',
                'developed Express.js APIs for a coaching centre timetable with request validation and error handling; Mongoose schemas with '
                'indexed fields; React.js timetable pages with loading states and error messages; JWT login with token expiry checks; tested '
                'APIs in Postman')], []),
        'mid': ('detailed', 4, 'React.js, Node.js, MongoDB, TypeScript', [
            job('Full Stack Developer', 'May 2022', NOW, 'React.js, Node.js, MongoDB, TypeScript, Express.js, Redux, Jest, Docker, Git, REST '
                'APIs, Socket.IO',
                'built the lab report portal in React.js with reusable components, loading states and role-based access; Node.js APIs with '
                'request validation and paginated queries; MongoDB aggregation queries and indexed fields; report ready messages over '
                'Socket.IO with room-based events; Jest tests with mocked dependencies; helped with Docker images',
                'Built the lab report portal in React.js.', 'Wrote MongoDB aggregation queries for report counts.',
                'Sent report ready messages with Socket.IO.', 'Helped with Docker images.')], []),
        'senior': ('incomplete', 8, 'React.js, Node.js, MongoDB, AWS', [
            job('Senior MERN Stack Developer', 'January 2021', NOW, 'React.js, Node.js, MongoDB, AWS, Express.js, TypeScript, Redis, Docker, '
                'Git, GitHub Actions, Jest, S3, REST APIs',
                'designed the property listing platform in Node.js and MongoDB with paginated queries and indexed fields; cached search results '
                'in Redis with expiry times and cache invalidation on updates; photo uploads to S3 with file size limits; GitHub Actions '
                'pipelines with automated test stages; reviewed pull requests; mentored two developers',
                'Designed the property listing platform.', 'Cached search results in Redis.'),
            job('JavaScript Developer', 'June 2017', 'December 2020', 'JavaScript, Node.js, AngularJS, MySQL, HTML, CSS, Git',
                'developed courier rate pages in AngularJS with form validation and error messages; Node.js scripts for rate uploads',
                'Developed courier rate pages in AngularJS.')], [])},
    'Python Backend Developer': {
        'fresher': ('detailed', 0, 'Python, Flask, SQLite', [], [
            project('Seed Library API', 'Python, Flask, SQLite', 'SQLAlchemy, Pytest, Git, Postman, REST APIs',
                    'gardeners borrow and return seed packets through Flask APIs with request validation, error handling and clear status codes; '
                    'SQLAlchemy model relationships; Pytest tests with invalid input cases',
                    'Gardeners borrow and return seed packets.', 'Tested the API with Pytest.')]),
        'junior': ('incomplete', 2, 'Python, FastAPI, PostgreSQL', [
            job('Python Developer', 'May 2024', NOW, 'Python, FastAPI, PostgreSQL, SQLAlchemy, Alembic, Docker, Git, Pytest, REST APIs, Pydantic',
                'developed FastAPI endpoints for volunteer shifts with request validation, error handling and pagination; SQLAlchemy models '
                'and versioned migrations; Pytest tests with shared test data; helped with Docker setup and environment variables',
                'Developed FastAPI endpoints for volunteer shifts.', 'Assisted with Docker setup.')], []),
        'mid': ('minimal', 4, 'Python, Django, Celery, Redis', [
            job('Backend Developer', 'June 2022', NOW, 'Python, Django, Django REST Framework, Celery, Redis, PostgreSQL, Docker, Git, Pytest, '
                'GitHub Actions, REST APIs',
                'built Django APIs for equipment rental with request validation, pagination and role-based access; Celery tasks for return '
                'reminders with retry limits, scheduled runs and failure logging; Redis caching with expiry times; PostgreSQL model '
                'relationships and indexed columns; Pytest tests with mocked dependencies; GitHub Actions with automated test stages')], []),
        'senior': ('incomplete', 9, 'Python, FastAPI, AWS, Kafka', [
            job('Senior Python Engineer', 'October 2020', NOW, 'Python, FastAPI, AWS, Kafka, PostgreSQL, Docker, Terraform, Git, Pytest, Redis, '
                'GitLab CI/CD, Microservices',
                'designed the crop insurance services in FastAPI with request validation and token expiry checks; Kafka consumers with '
                'consumer groups, retry handling and message schemas; PostgreSQL indexes after execution plan reviews; Terraform with remote '
                'state; reviewed code for error handling and test coverage; GitLab CI/CD pipelines; design documents',
                'Designed the crop insurance services in FastAPI.', 'Consumed claim events from Kafka.'),
            job('Software Developer', 'June 2016', 'September 2020', 'Python, Django, MySQL, Linux, Git, Celery',
                'developed Django modules for gym memberships with form validation, admin pages and model relationships; Celery tasks for '
                'renewal emails with scheduled runs; fixed bugs after log analysis',
                'Developed Django modules for gym memberships.')], [])},
}


def write_people(here, people, names, label, digit):
    first.write(here, people, names, label, digit)
    for role, levels in people.items():
        for level, (_, _, _, jobs, projects) in levels.items():
            path = next(p for p in (here / 'truth').glob(f'*_{level}.json') if json.loads(p.read_text(encoding='utf-8'))['role'] == role)
            truth = json.loads(path.read_text(encoding='utf-8'))
            for place, source in zip(truth['jobs'], jobs):
                place['did'] = source['did']
            for source in projects:
                truth['projects'][source['name']]['did'] = source['did']
            path.write_text(json.dumps(truth, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    write_people(HERE, PEOPLE, ('Meera', 'Nikhil', 'Ojas', 'Pari'), 'unseen4', 8)
