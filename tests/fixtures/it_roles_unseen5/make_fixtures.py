"""A fifth set of 52 fictional IT candidates, never used to develop ResumeOps: 13 designations at four levels each.

Written and committed before the first run on them (26 December 2026), because the fourth set was read while the shared fact
check was built. As in that set, ``did`` is everything the person really did there. New here: clumsy typed lines, as real ones
are (no verb, present tense in a job that ended, a lost capital); numbers and leading of their own, which must print as typed;
people who only helped; a "Lead" who led nobody. All people, employers and contacts are invented. Do not tune the product on
them. Run again after editing."""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('unseen_fourth', HERE.parent / 'it_roles_unseen4' / 'make_fixtures.py')
fourth = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fourth)
job, project, NOW = fourth.job, fourth.project, fourth.NOW

# role: {level: (input tier, years, skills typed in the form, [jobs], [projects])}
PEOPLE = {
    'Android Developer': {
        'fresher': ('detailed', 0, 'Kotlin, Firebase, XML', [], [
            project('Blood Donor Finder', 'Kotlin, Firebase', 'Android Studio, Git, RecyclerView, XML',
                    'donors register with blood group and city; list of nearby donors in a RecyclerView with search filters; phone number validation; '
                    'Firebase Authentication sign-in; error messages when the network is off',
                    'Donors register with blood group and city.', 'Search filters for nearby donors.')]),
        'junior': ('minimal', 1, 'Kotlin, Room, MVVM, Git', [
            job('Junior Android Developer', 'August 2025', NOW, 'Kotlin, Room, MVVM, Git, Android Studio, Retrofit, JUnit, Material Design',
                'built the tea stock screens with view models, input validation and loading states; stored counts in Room with DAO queries; '
                'called the stock API with Retrofit and error handling; fixed layout bugs; JUnit tests for stock rules')], []),
        'mid': ('detailed', 4, 'Kotlin, Coroutines, Dagger, Espresso', [
            job('Android Developer', 'February 2022', NOW, 'Kotlin, Coroutines, Dagger, Espresso, Room, Retrofit, Git, Jenkins, MVVM, Firebase',
                'built the parcel scanning screens with camera permission handling and barcode checks; offline scan queue in Room with retry with '
                'backoff; background uploads with Coroutines; Dagger modules with scoped dependencies; Espresso tests of the scan flow; '
                'crash fixes from Firebase reports',
                'Built parcel scanning screens in Kotlin.', 'Offline scan queue using Room.', 'Wrote Espresso tests for the scan flow.')], []),
        'senior': ('incomplete', 9, 'Kotlin, Java, Jetpack Compose, CI/CD', [
            job('Lead Android Developer', 'April 2021', NOW, 'Kotlin, Java, Jetpack Compose, GitHub Actions, Hilt, Room, Git, Espresso, Gradle, CI/CD',
                'led a team of 4 on the milk collection app; moved screens to Jetpack Compose with reusable composables and screen previews; reviewed '
                'code for naming conventions, error handling and test coverage; GitHub Actions builds with automated test stages; release '
                'signing; offline collection entries in Room with sync retries',
                'Led a team of 4 on the milk collection app.', 'Moved the entry screens to Jetpack Compose.'),
            job('Android Developer', 'June 2016', 'March 2021', 'Java, SQLite, Retrofit, Git, Android Studio, Dagger',
                'developed hotel housekeeping screens in Java with input validation; SQLite storage for room lists; REST calls with Retrofit; '
                'bug fixes after log analysis',
                'Developed hotel housekeeping screens in Java.')], [])},
    'Automation Tester': {
        'fresher': ('detailed', 0, 'Python, Selenium, Pytest', [], [
            project('Ticket Site Checks', 'Python, Selenium, Pytest', 'Git, ChromeDriver, Page Object Model',
                    'automated seat selection and fare checks of a demo bus ticket site with page object classes and explicit waits; invalid date '
                    'cases; screenshots on failure; HTML test report',
                    'Automated seat selection on a demo bus ticket site.', 'Used explicit waits.')]),
        'junior': ('incomplete', 2, 'Java, Selenium, TestNG, Jira', [
            job('QA Engineer', 'May 2024', NOW, 'Java, Selenium, TestNG, Jira, Maven, Git, Postman, SQL',
                'automated membership renewal pages with Selenium, page object classes and explicit waits; TestNG groups and data providers; '
                'checked renewal APIs in Postman with status code checks; logged defects in Jira with steps and screenshots; helped with regression runs',
                'Automate membership renewal pages with Selenium.', 'Helped with regression runs.')], []),
        'mid': ('minimal', 5, 'Playwright, TypeScript, GitHub Actions, API Testing', [
            job('Test Automation Engineer', 'October 2020', NOW, 'Playwright, TypeScript, GitHub Actions, Postman, Git, Docker, Jira, SQL, API Testing',
                'automated the museum booking site in Playwright with page object classes, stored sign-in state and network mocks; API tests with '
                'response schema validation; GitHub Actions runs on every pull request with test reports; test data scripts in SQL; '
                'logged defects in Jira')], []),
        'senior': ('detailed', 10, 'Java, Selenium, Cucumber, Jenkins, SQL', [
            job('Senior QA Automation Engineer', 'July 2019', NOW, 'Java, Selenium, Cucumber, Jenkins, SQL, Rest Assured, Git, Docker, TestNG, Jira',
                'designed the Cucumber suite for the ferry reservation system with feature files, step definitions and hooks; ran suites in Jenkins '
                'with nightly triggers and failure notifications; mentored two testers on step definitions; Rest Assured API checks with response '
                'schema validation; Selenium Grid in Docker; reviewed test cases',
                'Designed the Cucumber suite for the ferry reservation system.', 'Mentored two testers.', 'Nightly suites in Jenkins.'),
            job('Software Tester', 'January 2015', 'June 2019', 'SQL, Jira, Selenium, Java, Excel',
                'wrote test cases for warehouse returns with boundary values and negative test cases; checked return totals with SQL queries; '
                'regression testing before releases; logged defects in Jira',
                'Wrote test cases for warehouse returns.')], [])},
    'AWS Cloud Engineer': {
        'fresher': ('incomplete', 0, 'AWS, Linux, Python', [], [
            project('Photo Backup Bucket', 'AWS, S3, Lambda', 'Python, IAM, CloudWatch, Git, Linux',
                    'Lambda function in Python that makes thumbnails when a photo reaches an S3 bucket; IAM role with least-privilege access; '
                    'lifecycle rules that move old photos; CloudWatch logs for errors',
                    'Lambda makes thumbnails when a photo reaches S3.')]),
        'junior': ('detailed', 2, 'AWS, EC2, S3, Terraform', [
            job('Cloud Engineer', 'March 2024', NOW, 'AWS, EC2, S3, Terraform, IAM, CloudWatch, Linux, Bash, Git, VPC',
                'set up EC2 servers for the crop survey team with security group rules and tagged resources; S3 buckets with bucket policies and '
                'lifecycle rules; helped with Terraform modules for the VPC; CloudWatch alarms on CPU and disk; Bash scripts for log rotation; '
                'patched Linux servers every month',
                'Set up EC2 servers for the crop survey team.', 'Assisted with Terraform modules for the VPC.', 'patched Linux servers every month')], []),
        'mid': ('incomplete', 5, 'AWS, Terraform, EKS, Python', [
            job('AWS Engineer', 'January 2021', NOW, 'AWS, Terraform, EKS, Python, Docker, IAM, VPC, CloudWatch, RDS, Git, GitLab CI/CD',
                'moved the bus tracking services to EKS with resource limits, readiness probes and rolling updates; Terraform modules with remote '
                'state and reviewed plans; RDS backups with restore tests; Python scripts that stop idle servers; GitLab pipelines with manual '
                'approval steps',
                'Moved bus tracking services to EKS.')], []),
        'senior': ('minimal', 11, 'AWS, CloudFormation, Lambda, DynamoDB, Networking', [
            job('Senior Cloud Engineer', 'September 2020', NOW, 'AWS, CloudFormation, Lambda, DynamoDB, VPC, IAM, API Gateway, Python, CloudWatch, Git, '
                'Networking, Jenkins',
                'designed serverless claim intake for a pet insurer with API Gateway, Lambda and DynamoDB; partition keys and expiry times; '
                'CloudFormation stacks with change set reviews; VPC endpoints and route tables; IAM roles with least-privilege access; '
                'guided three engineers on stack reviews'),
            job('Systems Engineer', 'July 2014', 'August 2020', 'Linux, Networking, Bash, VMware, AWS, Nagios',
                'ran Linux servers for a sugar mill with package updates, user accounts and log rotation; Nagios checks with alert thresholds; '
                'Bash backup scripts with restore tests; moved file shares to AWS')], [])},
    'Data Analyst': {
        'fresher': ('minimal', 0, 'Excel, SQL, Power BI', [], [
            project('Cafe Footfall Report', 'Excel, Power BI', 'SQL, DAX, Power Query',
                    'counted visitors by hour in Excel with pivot tables and lookup formulas; Power BI page with slicers and DAX measures; '
                    'removed duplicate rows and blank dates')]),
        'junior': ('detailed', 1, 'SQL, Tableau, Excel', [
            job('Data Analyst', 'April 2025', NOW, 'SQL, Tableau, Excel, PostgreSQL, Google Sheets',
                'built Tableau views of tyre returns with filters and calculated fields; SQL queries with joins and date filters for weekly numbers; '
                'prepared monthly return sheets in Excel with pivot tables; checked totals against the source',
                'Tableau views for tyre returns.', 'Prepares monthly return sheets in Excel.', 'Wrote SQL queries for weekly numbers.')], []),
        'mid': ('incomplete', 5, 'SQL, Python, Pandas, Looker', [
            job('Product Analyst', 'December 2020', NOW, 'SQL, Python, Pandas, Looker, BigQuery, Git, Google Sheets, A/B Testing',
                'studied sign-up drop-off of a language course app with SQL funnels and window functions; Looker dashboards with filters and scheduled '
                'refresh; compared test groups with significance checks; cleaned event data in Pandas with duplicate removal and missing value handling',
                'Studied sign-up drop-off for a language course app.', 'Looker dashboards for course managers.')], []),
        'senior': ('detailed', 9, 'SQL, Power BI, DAX, Snowflake', [
            job('Lead Data Analyst', 'May 2021', NOW, 'SQL, Power BI, DAX, Snowflake, Python, Git, Excel, dbt',
                'owns the port traffic dashboards in Power BI with DAX measures, row-level security and scheduled refresh; Snowflake views with '
                'documented column definitions; agreed measure definitions with the harbour office; reviewed queries for totals and joins',
                'Port traffic dashboards in Power BI.', 'Agreed measure definitions with the harbour office.', 'Built Snowflake views for cargo weights.'),
            job('MIS Analyst', 'August 2016', 'April 2021', 'Excel, VBA, SQL, SQL Server',
                'daily attendance reports of 12 warehouses in Excel with pivot tables and lookup formulas; VBA macros that merge files; SQL Server '
                'queries with date filters',
                'Prepared daily attendance reports for 12 warehouses.', 'Merged files with VBA macros.')], [])},
    'Data Engineer': {
        'fresher': ('detailed', 0, 'Python, SQL, PostgreSQL', [], [
            project('River Level Loader', 'Python, PostgreSQL', 'Pandas, SQL, Git, Cron',
                    'loads daily river levels from CSV files into PostgreSQL with input checks, duplicate checks and run logs; tables with primary and '
                    'foreign keys; daily schedule with Cron',
                    'Loads daily river levels into PostgreSQL.', 'Duplicate checks before every load.')]),
        'junior': ('incomplete', 2, 'Python, Spark, AWS Glue', [
            job('Data Engineer', 'July 2024', NOW, 'Python, Spark, AWS Glue, S3, SQL, Athena, Git, Airflow',
                'built Glue jobs for solar panel readings with schema checks, incremental loads and row count checks; S3 folders partitioned by date; '
                'Athena queries for checks; helped with Airflow schedules',
                'Built Glue jobs for solar panel readings.', 'Helped with Airflow schedules.')], []),
        'mid': ('detailed', 5, 'Azure Data Factory, Databricks, PySpark, SQL', [
            job('Azure Data Engineer', 'June 2021', NOW, 'Azure Data Factory, Databricks, PySpark, SQL, ADLS, Delta Lake, Azure DevOps, Git, Synapse',
                'loaded dairy delivery data with Data Factory pipelines, incremental loads and failure alerts; Databricks notebooks in PySpark with '
                'broadcast joins, schema checks and date-based partitions; Delta tables with merge statements; Azure DevOps releases with '
                'environment approvals',
                'Loaded dairy delivery data with Data Factory.', 'Databricks notebooks in PySpark.', 'Released jobs with Azure DevOps.')], []),
        'senior': ('minimal', 12, 'Snowflake, Airflow, dbt, Python, Kafka', [
            job('Principal Data Engineer', 'February 2020', NOW, 'Snowflake, Airflow, dbt, Python, Kafka, AWS, Terraform, Git, SQL',
                'designed the freight data warehouse in Snowflake with fact and dimension tables; dbt models with schema tests and incremental models; '
                'Airflow workflows with task dependencies, retry settings and failure alerts; Kafka events with message schemas; reviewed '
                'pull requests; led six engineers'),
            job('ETL Developer', 'October 2013', 'January 2020', 'Talend, Oracle, SQL, Unix, Python',
                'developed Talend jobs for pension payments with column mappings, reject files and row count checks; Oracle procedures with error '
                'handling; Unix schedules')], [])},
    'Data Scientist': {
        'fresher': ('incomplete', 0, 'Python, Scikit-learn, Pandas', [], [
            project('Crop Leaf Sorter', 'Python, Scikit-learn', 'Pandas, NumPy, Matplotlib, Jupyter Notebook',
                    'sorted leaf photos into healthy and spotted with colour features and a random forest; cross-validation; confusion matrix plots',
                    'Sorts leaf photos into healthy and spotted.')]),
        'junior': ('detailed', 2, 'Python, SQL, XGBoost', [
            job('Junior Data Scientist', 'January 2024', NOW, 'Python, SQL, XGBoost, Pandas, Scikit-learn, Git, Matplotlib',
                'predicted late rent payments with XGBoost, class weighting and cross-validation; SQL features from payment history; error analysis with '
                'the collections desk; assisted with model reports',
                'Predicted late rent payments with XGBoost.', 'Assisted with model reports.')], []),
        'mid': ('minimal', 4, 'Python, PyTorch, NLP, Docker', [
            job('Data Scientist', 'August 2022', NOW, 'Python, PyTorch, NLP, Docker, FastAPI, Hugging Face, Git, MLflow, SQL',
                'tagged court notices by subject with fine-tuned Hugging Face models in PyTorch; labelled samples with written guidelines; class '
                'weighting; served predictions through FastAPI with input checks; tracked model runs in MLflow; Docker images')], []),
        'senior': ('detailed', 10, 'Python, TensorFlow, Spark, SQL', [
            job('Senior Data Scientist', 'March 2020', NOW, 'Python, TensorFlow, Spark, SQL, Airflow, MLflow, Docker, Git, AWS',
                'forecast blood bank demand for 40 hospitals with TensorFlow, lag features and time-based validation; Spark feature tables with '
                'date-based partitions; model registry in MLflow; drift checks with Airflow; mentored one junior data scientist',
                'Forecast blood bank demand for 40 hospitals.', 'Built feature tables in Spark.', 'Mentored one junior data scientist.'),
            job('Statistical Analyst', 'July 2015', 'February 2020', 'R, SQL, Excel, SAS',
                'analysed soil trial results in R with regression models and residual checks; SAS reports for field officers; SQL extracts',
                'Analysed soil trial results in R.')], [])},
    'DevOps Engineer': {
        'fresher': ('minimal', 0, 'Docker, Linux, Git, GitHub Actions', [], [
            project('Notice Board Pipeline', 'Docker, GitHub Actions', 'Linux, Git, Nginx, Bash',
                    'GitHub Actions pipeline that tests and builds a notice board app with automated test stages and stored build artifacts; Docker '
                    'image with multi-stage builds; Nginx in front of the container')]),
        'junior': ('detailed', 2, 'Jenkins, Docker, Ansible, Linux', [
            job('DevOps Engineer', 'June 2024', NOW, 'Jenkins, Docker, Ansible, Linux, Git, Bash, Nginx, Grafana',
                'maintains Jenkins jobs for the payroll releases with automated test stages and failure notifications; Ansible playbooks for web '
                'servers with reusable roles; helped move apps to Docker; Nginx certificates; Grafana dashboards',
                'Maintain Jenkins jobs for the payroll releases.', 'Helped move apps to Docker.', 'Wrote Ansible playbooks for web servers.')], []),
        'mid': ('incomplete', 5, 'Kubernetes, Helm, GitLab CI/CD, Terraform', [
            job('Platform Engineer', 'November 2020', NOW, 'Kubernetes, Helm, GitLab CI/CD, Terraform, Docker, Prometheus, Grafana, Git, AWS, Bash',
                'runs the ticket gate services on Kubernetes with Helm charts per environment, resource limits, readiness probes and rolling updates; '
                'GitLab pipelines with manual approval steps; Prometheus alert thresholds; Terraform with remote state',
                'Kubernetes deployments for ticket gate services.', 'Wrote Helm charts for each environment.')], []),
        'senior': ('detailed', 11, 'AWS, Terraform, Kubernetes, Jenkins', [
            job('DevOps Lead', 'August 2019', NOW, 'AWS, Terraform, Kubernetes, Jenkins, Docker, Vault, Prometheus, Python, Git, Argo CD',
                'planned the release process for hospital bed services with rollback steps and environment approvals; Terraform modules with remote '
                'state and reviewed plans; secrets in Vault with rotation; on-call runbooks; Jenkins shared libraries; Argo CD deployments',
                'Planned the release process for hospital bed services.', 'Moved secrets to Vault.', 'Wrote Terraform modules for the shared network.'),
            job('Build Engineer', 'May 2014', 'July 2019', 'Jenkins, Maven, Linux, SVN, Bash, Nexus',
                'kept Maven builds of 30 Java projects running in Jenkins with stored build artifacts in Nexus; Bash scripts for release '
                'folders; Linux package updates',
                'Kept Maven builds of 30 Java projects running.')], [])},
    '.NET Developer': {
        'fresher': ('detailed', 0, 'C#, ASP.NET Core, SQL Server', [], [
            project('Cricket Kit Rental', 'ASP.NET Core, SQL Server', 'C#, Entity Framework Core, Git, Bootstrap',
                    'members reserve cricket kits and return them; availability checks and late fee rules; Entity Framework Core migrations; sign-in with '
                    'cookies; form validation',
                    'Members reserve cricket kits and return them.', 'Login with cookies.')]),
        'junior': ('incomplete', 2, 'C#, .NET, Web API, SQL Server', [
            job('.NET Developer', 'September 2024', NOW, 'C#, .NET, Web API, SQL Server, Entity Framework Core, Git, Postman, Swagger',
                'develops Web API endpoints for elevator service calls with request validation, error handling and pagination; stored procedures with '
                'parameterized input; Swagger pages; fixed defects from the support desk',
                'Develop Web API endpoints for elevator service calls.')], []),
        'mid': ('detailed', 5, 'C#, ASP.NET Core, Azure, Angular', [
            job('Software Engineer', 'April 2021', NOW, 'C#, ASP.NET Core, Azure, Angular, SQL Server, Azure DevOps, xUnit, Entity Framework Core, Git',
                'built parking permit APIs in ASP.NET Core with token expiry checks and request validation; Angular forms with reactive forms; xUnit '
                'tests with mocked dependencies; Azure App Service releases through Azure DevOps; slow query fixes with execution plan reviews',
                'Built parking permit APIs in ASP.NET Core.', 'Angular forms for permit renewals.', 'Fixed slow permit queries.')], []),
        'senior': ('minimal', 12, 'C#, .NET Core, Microservices, RabbitMQ, SQL Server', [
            job('Technical Lead', 'June 2018', NOW, 'C#, .NET Core, RabbitMQ, SQL Server, Docker, Redis, Git, Azure DevOps, xUnit, Microservices',
                'led five developers on grain auction services; RabbitMQ queues with retry handling and dead-letter queues; Redis caching with '
                'expiry times; code reviews for error handling and naming conventions; SQL Server indexes after execution plan reviews; '
                'Docker images; design documents'),
            job('Software Developer', 'July 2013', 'May 2018', 'C#, ASP.NET MVC, SQL Server, jQuery, IIS',
                'developed tender document pages in ASP.NET MVC with form validation and role-based access; stored procedures; IIS releases')], [])},
    'Frontend Developer': {
        'fresher': ('incomplete', 0, 'HTML, CSS, JavaScript, React.js', [], [
            project('Plant Care Diary', 'React.js, CSS', 'JavaScript, HTML, Git, Vite',
                    'watering dates and plant photos in React components with form validation; responsive breakpoints in CSS; saved entries in the browser',
                    'Shows watering dates for each plant.')]),
        'junior': ('minimal', 2, 'React.js, TypeScript, Redux, Jest', [
            job('Frontend Developer', 'February 2024', NOW, 'React.js, TypeScript, Redux, Jest, HTML, CSS, Git, Figma, REST APIs',
                'built furniture order screens in React.js with loading states, error messages and form validation; Redux slices for the cart; Jest tests '
                'with mocked dependencies; pages from Figma designs with responsive breakpoints; REST API integration')], []),
        'mid': ('detailed', 5, 'Vue.js, JavaScript, SCSS, Cypress', [
            job('UI Developer', 'May 2021', NOW, 'Vue.js, JavaScript, SCSS, Cypress, Git, Vuex, Webpack, REST APIs, Jest',
                'built the choir event calendar in Vue.js with reusable components, lazy-loaded pages and form validation; SCSS variables and responsive '
                'breakpoints; Cypress tests of the booking flow; worked with designers on spacing and colours; Webpack bundle splitting',
                'Choir event calendar in Vue.js.', 'Worked with designers on page layouts.', 'Tested the booking flow with Cypress.')], []),
        'senior': ('incomplete', 8, 'React.js, Next.js, TypeScript, GraphQL', [
            job('Senior Frontend Engineer', 'October 2021', NOW, 'React.js, Next.js, TypeScript, GraphQL, Jest, Storybook, Git, GitHub Actions, Tailwind CSS',
                'planned the auction house site in Next.js with server-side rendering, image size limits and route-based code splitting; GraphQL queries '
                'with pagination; Storybook components with keyboard navigation and screen reader labels; reviewed pull requests; guided two developers',
                'Planned the auction house site in Next.js.', 'Guided two developers.'),
            job('Web Developer', 'June 2017', 'September 2021', 'JavaScript, jQuery, HTML, CSS, PHP, Git',
                'developed dental clinic pages in jQuery with form validation and error messages; CSS with responsive breakpoints; small PHP forms',
                'Developed dental clinic pages in jQuery.')], [])},
    'Full Stack Developer': {
        'fresher': ('minimal', 0, 'JavaScript, Node.js, React.js, MongoDB', [], [
            project('Second Hand Books', 'Node.js, React.js, MongoDB', 'Express.js, JavaScript, Git, JWT, CSS',
                    'students list and buy used books; Express routes with request validation; React pages with loading states and search filters; JWT '
                    'sign-in with token expiry checks')]),
        'junior': ('detailed', 2, 'Node.js, React.js, PostgreSQL', [
            job('Full Stack Developer', 'April 2024', NOW, 'Node.js, React.js, PostgreSQL, Express.js, Git, Jest, Docker, REST APIs, TypeScript',
                'built the volunteer roster in React.js with form validation and loading states; Express APIs with request validation, error handling '
                'and pagination; PostgreSQL tables with foreign keys; helped with Docker images; Jest tests',
                'Built the volunteer roster in React.js.', 'Express APIs for shift swaps.', 'Helped with Docker images.')], []),
        'mid': ('incomplete', 5, 'Java, Spring Boot, Angular, MySQL', [
            job('Software Engineer', 'January 2021', NOW, 'Java, Spring Boot, Angular, MySQL, Hibernate, Git, Jenkins, JUnit, Docker, REST APIs',
                'developed scholarship forms in Angular with reactive forms and error messages; Spring Boot APIs with request validation, paging and '
                'shared exception handling; Hibernate mappings; MySQL indexes; JUnit tests with mocked dependencies; Jenkins jobs',
                'Developed scholarship forms in Angular.')], []),
        'senior': ('detailed', 10, 'Python, Django, React.js, AWS, PostgreSQL', [
            job('Senior Full Stack Engineer', 'September 2019', NOW, 'Python, Django, React.js, AWS, PostgreSQL, Docker, Redis, Celery, Git, GitHub Actions',
                'designed the seed catalogue platform in Django and React.js with paginated queries, role-based access and image uploads to S3; Celery '
                'tasks with retry limits; Redis caching with expiry times; reviewed code of 3 developers; GitHub Actions releases',
                'Designed the seed catalogue platform.', 'Reviewed the code of 3 developers.', 'Celery tasks for price updates.'),
            job('Web Developer', 'June 2015', 'August 2019', 'PHP, Laravel, MySQL, JavaScript, jQuery, Git',
                'developed coaching centre admin pages in Laravel with form validation and role-based access; MySQL queries with indexed columns; '
                'fee receipts as PDF files',
                'Developed coaching centre admin pages in Laravel.')], [])},
    'Java Developer': {
        'fresher': ('detailed', 0, 'Java, Spring Boot, MySQL', [], [
            project('Canteen Token System', 'Java, Spring Boot, MySQL', 'Hibernate, JUnit, Maven, Git, REST APIs',
                    'staff issue meal tokens and count them at closing; Spring Boot APIs with request validation and clear status codes; Hibernate '
                    'mappings; JUnit tests with invalid input cases',
                    'Staff issue meal tokens and count them at closing.', 'Tested with JUnit.')]),
        'junior': ('incomplete', 2, 'Java, Spring Boot, Oracle', [
            job('Java Developer', 'November 2023', NOW, 'Java, Spring Boot, Oracle, Hibernate, Maven, Git, JUnit, Postman, REST APIs',
                'worked on courier claim APIs in Spring Boot with request validation and shared exception handling; Oracle queries with date '
                'filters; JUnit tests with mocked dependencies; fixed defects raised in testing',
                'Worked on courier claim APIs.', 'Fixed defects raised in testing.')], []),
        'mid': ('detailed', 5, 'Java, Spring Boot, Kafka, PostgreSQL', [
            job('Backend Developer', 'March 2021', NOW, 'Java, Spring Boot, Kafka, PostgreSQL, Docker, JUnit, Mockito, Jenkins, Git, Redis, Microservices',
                'developed toll refund services in Spring Boot with request validation and shared exception handling; Kafka consumers with retry handling '
                'and message schemas; PostgreSQL indexes after execution plan reviews; Mockito tests; Redis caching with expiry times',
                'Developed toll refund services in Spring Boot.', 'Refund events in Kafka.', 'Unit tests with Mockito.')], []),
        'senior': ('incomplete', 11, 'Java, Microservices, AWS, Spring Boot', [
            job('Senior Java Developer', 'July 2019', NOW, 'Java, Microservices, AWS, Spring Boot, Kafka, MySQL, Redis, Docker, Kubernetes, Git, Jenkins, JUnit',
                'split the stadium booking system into Spring Boot services with service boundaries by subject and versioned APIs; Kafka events; Redis '
                'caching with expiry times; code reviews for error handling; trained two new joiners; Kubernetes deployments with readiness probes',
                'Split the stadium booking system into services.', 'Trained two new joiners.'),
            job('Java Developer', 'June 2014', 'June 2019', 'Java, Spring MVC, Hibernate, Oracle, JSP, SVN, Maven',
                'developed payroll slip pages in Spring MVC and JSP with form validation; Hibernate mappings; Oracle procedures; bug fixes after log analysis',
                'Developed payroll slip pages in Spring MVC.')], [])},
    'MERN Stack Developer': {
        'fresher': ('incomplete', 0, 'MongoDB, Express.js, React.js, Node.js', [], [
            project('Carpool Board', 'MongoDB, Express.js, React.js, Node.js', 'JavaScript, Mongoose, Git, CSS, JWT',
                    'commuters post rides and ask for seats; seat availability checks; Mongoose schema validation; Express routes with error handling; React '
                    'pages with form validation; JWT sign-in',
                    'Commuters post rides and ask for seats.')]),
        'junior': ('detailed', 1, 'React.js, Node.js, MongoDB', [
            job('MERN Developer', 'March 2025', NOW, 'React.js, Node.js, MongoDB, Express.js, Git, Postman, Redux, JavaScript, REST APIs',
                'built the gym class timetable in React.js with loading states and form validation; Express routes with request validation and error '
                'handling; MongoDB queries with indexed fields; checked APIs in Postman',
                'Built the gym class timetable in React.js.', 'Express routes for class bookings.')], []),
        'mid': ('minimal', 4, 'MongoDB, Express.js, React.js, Node.js, TypeScript', [
            job('Full Stack JavaScript Developer', 'May 2022', NOW, 'MongoDB, Express.js, React.js, Node.js, TypeScript, Redis, Docker, Git, Jest, REST APIs',
                'built the wedding hall enquiry system with Express routes, request validation and rate limits; MongoDB aggregation queries and indexed '
                'fields; React pages with reusable components and lazy-loaded pages; Redis caching with expiry times; Jest tests with mocked '
                'dependencies; Docker images')], []),
        'senior': ('detailed', 8, 'Node.js, React.js, MongoDB, AWS, Docker', [
            job('Lead MERN Developer', 'June 2021', NOW, 'Node.js, React.js, MongoDB, AWS, Docker, Express.js, TypeScript, Redis, Git, GitHub Actions, Jest, S3',
                'designed the event ticket marketplace in Node.js and MongoDB with paginated queries and indexed fields; leads three developers and '
                'reviews their pull requests; photo uploads to S3 with file size limits; GitHub Actions with automated test stages',
                'Designed the event ticket marketplace.', 'Lead three developers.', 'Ticket photos are stored in S3.'),
            job('Software Developer', 'July 2017', 'May 2021', 'JavaScript, Node.js, MySQL, HTML, CSS, jQuery, Git',
                'developed bakery order pages in jQuery with form validation; Node.js scripts for price uploads with input checks; MySQL queries',
                'Developed bakery order pages in jQuery.')], [])},
    'Python Backend Developer': {
        'fresher': ('minimal', 0, 'Python, Django, SQLite', [], [
            project('Chess Club Ladder', 'Python, Django', 'SQLite, Git, HTML, Django REST Framework',
                    'players report results and the ladder is sorted again; Django models with validation; admin pages; REST endpoints with clear '
                    'status codes')]),
        'junior': ('detailed', 2, 'Python, Django, MySQL', [
            job('Python Developer', 'August 2024', NOW, 'Python, Django, MySQL, Django REST Framework, Git, Pytest, Celery, Redis, REST APIs',
                'built donation receipt APIs in Django with request validation and pagination; MySQL model relationships; assisted with Celery tasks for '
                'emails; Pytest tests with shared test data',
                'Built donation receipt APIs in Django.', 'Assisted with Celery tasks for emails.', 'unit tests in Pytest')], []),
        'mid': ('incomplete', 4, 'Python, FastAPI, PostgreSQL, Docker', [
            job('Backend Engineer', 'February 2022', NOW, 'Python, FastAPI, PostgreSQL, Docker, SQLAlchemy, Alembic, Redis, Git, Pytest, GitHub Actions',
                'developed FastAPI services for fishing permits with request validation, error handling and token expiry checks; PostgreSQL model '
                'relationships and versioned migrations; Redis caching with expiry times; Pytest tests with mocked dependencies; Docker images '
                'with multi-stage builds',
                'Developed FastAPI services for fishing permits.', 'Versioned migrations with Alembic.')], []),
        'senior': ('detailed', 10, 'Python, Django, AWS, Celery, PostgreSQL', [
            job('Senior Backend Developer', 'January 2020', NOW, 'Python, Django, AWS, Celery, PostgreSQL, Redis, Docker, Terraform, Git, Pytest, GitLab CI/CD',
                'designed the tour operator settlement system in Django with idempotent payments and audit records; Celery tasks with retry limits and '
                'scheduled runs; PostgreSQL indexes after execution plan reviews; coached two developers on test design; GitLab pipelines',
                'Designed the tour operator settlement system.', 'Coached two developers.', 'Settlement tasks in Celery.'),
            job('Software Engineer', 'June 2015', 'December 2019', 'Python, Flask, MySQL, Linux, Git, jQuery',
                'developed Flask pages for spare part requests with form validation; MySQL queries with indexed columns; Linux releases; bug fixes after '
                'log analysis',
                'Developed Flask pages for spare part requests.')], [])},
}


if __name__ == '__main__':
    # The fourth set's writer adds the truth of every job and project (``did``) to the files of the first set's writer.
    fourth.write_people(HERE, PEOPLE, ('Rhea', 'Sunil', 'Tara', 'Uday'), 'unseen5', 7)
