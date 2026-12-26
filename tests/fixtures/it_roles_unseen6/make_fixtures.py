"""A sixth set of 52 fictional IT candidates, never used to develop ResumeOps: 13 designations at four levels each.

Written and committed before the first run on them (26 December 2026), because the resumes of the fifth set were read and the
wording rules changed after that. As there, ``did`` is everything the person really did, and what they type is short and often
clumsy. The simulated person is stricter since this set: a line with any particular they never told is not ticked
(claim_judge.untold). All people, employers and contacts are invented. Do not tune the product on them. Run again after editing."""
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
        'fresher': ('incomplete', 0, 'Kotlin, Room', [], [
            project('Bird Watch Log', 'Kotlin, Room', 'Android Studio, Git, XML, RecyclerView',
                    'watchers add a sighting with species, place and date; sightings saved in Room and shown in a RecyclerView; species search; '
                    'empty field checks; delete with undo',
                    'Add a bird sighting with place and date.')]),
        'junior': ('detailed', 2, 'Kotlin, Retrofit, Jetpack Compose, Git', [
            job('Android Developer', 'September 2024', NOW, 'Kotlin, Retrofit, Jetpack Compose, Git, Hilt, Coroutines, JUnit, Android Studio',
                'built the canteen token screens in Jetpack Compose with loading states and error messages; called the token API with Retrofit '
                'and request interceptors; Hilt modules; fixed crashes after log analysis; JUnit tests for token rules',
                'Canteen token screens in Jetpack Compose.', 'Connected the app to the token API with Retrofit.', 'Fixing of crashes.')], []),
        'mid': ('minimal', 5, 'Kotlin, MVVM, Room, Firebase', [
            job('Mobile Developer', 'March 2021', NOW, 'Kotlin, MVVM, Room, Firebase, Retrofit, WorkManager, Git, Gradle, Hilt, Espresso',
                'developed the water meter reading app with view models, input validation and photo capture; offline readings in Room; periodic sync '
                'with WorkManager and retry with backoff; Firebase Crashlytics log reviews; Gradle build variants for two cities')], []),
        'senior': ('detailed', 8, 'Kotlin, Java, Coroutines, Jetpack Compose', [
            job('Senior Android Engineer', 'August 2020', NOW, 'Kotlin, Java, Coroutines, Jetpack Compose, Hilt, Retrofit, Room, Git, GitHub Actions, Espresso',
                'designed the module structure of the ambulance driver app; moved callbacks to Coroutines with timeouts; Compose screens with reusable '
                'components; guided two juniors through code reviews on naming conventions and error handling; GitHub Actions builds with '
                'automated test stages',
                'Designed the module structure of the ambulance driver app.', 'Guided 2 juniors.', 'Moved callbacks to Coroutines.'),
            job('Android Developer', 'May 2017', 'July 2020', 'Java, SQLite, Retrofit, Git, Android Studio',
                'built laundry pickup screens in Java with form validation; SQLite storage; REST calls with Retrofit; release signing',
                'Built laundry pickup screens in Java.')], [])},
    'Automation Tester': {
        'fresher': ('minimal', 0, 'Java, Selenium', [], [
            project('Quiz Portal Checks', 'Java, Selenium', 'TestNG, Maven, Git, Page Object Model',
                    'automated login, quiz start and score page checks of a demo quiz portal; page object classes; wrong password cases; '
                    'grouped test runs in TestNG')]),
        'junior': ('detailed', 1, 'Python, Selenium, Pytest, Postman', [
            job('Junior QA Engineer', 'July 2025', NOW, 'Python, Selenium, Pytest, Postman, Git, Jira',
                'wrote Pytest cases for the hostel fee pages with boundary values and invalid input cases; checked fee APIs in Postman with status '
                'code checks; helped with smoke checks after each release; logged defects in Jira with screenshots',
                'Pytest cases for the hostel fee pages.', 'Helped with smoke checks after each release.', 'Log defects in Jira.')], []),
        'mid': ('incomplete', 4, 'Cypress, JavaScript, Jenkins', [
            job('QA Automation Engineer', 'January 2022', NOW, 'Cypress, JavaScript, Jenkins, Git, Postman, Docker, SQL, Jira',
                'automated the pharmacy order pages in Cypress with custom commands, stubbed network calls and failure screenshots; nightly Jenkins '
                'runs with failure notifications; test data scripts in SQL; reviewed test scripts of two colleagues',
                'Automated the pharmacy order pages in Cypress.', 'Nightly runs in Jenkins.')], []),
        'senior': ('detailed', 9, 'Selenium, Java, Rest Assured, Cucumber, Jenkins', [
            job('QA Lead', 'June 2019', NOW, 'Selenium, Java, Rest Assured, Cucumber, Jenkins, Maven, Git, Docker, TestNG, SQL, Jira',
                'leads four testers on the pension portal; built the Selenium framework with page object classes and data providers; Rest Assured API '
                'tests with response schema validation; Cucumber scenarios with reusable step definitions; parallel Jenkins runs in Docker',
                'Lead a team of 4 testers.', 'Built the Selenium framework for the pension portal.', 'API tests in Rest Assured.'),
            job('Test Engineer', 'April 2016', 'May 2019', 'Selenium, Java, TestNG, SQL, Jira',
                'automated library card pages in Selenium with explicit waits; regression checks before releases; SQL checks of stored records',
                'Regression checks before releases.')], [])},
    'AWS Cloud Engineer': {
        'fresher': ('detailed', 0, 'AWS, EC2, S3, Linux', [], [
            project('Village Notice Site', 'AWS, EC2, S3', 'Nginx, Linux, CloudWatch, IAM, Git',
                    'hosted a static notice site on an EC2 server with Nginx; images in S3 with versioning; disk space alarms in CloudWatch; '
                    'least-privilege IAM user for uploads',
                    'Notice site is hosted on EC2 with Nginx.', 'Images in S3.')]),
        'junior': ('minimal', 2, 'AWS, EC2, IAM, CloudWatch', [
            job('Cloud Support Engineer', 'May 2024', NOW, 'AWS, EC2, IAM, CloudWatch, S3, Linux, Bash, RDS',
                'handled server access requests with least-privilege IAM policies; EC2 start and stop schedules in Bash; CloudWatch alarms for disk space '
                'and CPU usage; RDS snapshots and restore tests; wrote restart steps in runbooks')], []),
        'mid': ('detailed', 5, 'AWS, Terraform, ECS, Docker', [
            job('Cloud Engineer', 'November 2020', NOW, 'AWS, Terraform, ECS, Docker, ECR, CloudWatch, IAM, GitHub Actions, RDS, VPC',
                'moved the seed testing lab apps to ECS with a trial run and a rollback plan; Terraform modules with remote state for VPC and RDS; '
                'image scans in ECR; GitHub Actions deployments with environment approvals; CloudWatch dashboards',
                'Moved lab apps to ECS.', 'Terraform for VPC and RDS.', 'ECS deployments through GitHub Actions.')], []),
        'senior': ('incomplete', 10, 'AWS, EKS, Terraform, Python', [
            job('Senior Cloud Engineer', 'February 2019', NOW, 'AWS, EKS, Terraform, Python, Lambda, Transit Gateway, IAM, CloudTrail, Helm, CloudWatch, Git',
                'designed the network for three AWS accounts with Transit Gateway, private subnets and route tables; EKS clusters with namespace '
                'separation and resource limits; Lambda functions in Python for unused key removal; reviewed Terraform changes of the team; '
                'CloudTrail access logs',
                'Designed the network for three AWS accounts.', 'Runs EKS clusters for the timber auction site.'),
            job('Linux Administrator', 'January 2015', 'January 2019', 'Linux, Bash, Nagios, Apache, MySQL',
                'maintained Linux servers with patch windows and log rotation; Nagios checks; nightly MySQL backups with restore tests in Bash',
                'Maintenance of Linux servers.')], [])},
    'Data Analyst': {
        'fresher': ('incomplete', 0, 'Python, Pandas, Excel', [], [
            project('Bus Delay Study', 'Python, Pandas', 'Matplotlib, Excel, Jupyter Notebook',
                    'cleaned bus arrival records with missing value handling; delay by route and hour; bar charts with labelled axes in Matplotlib; '
                    'summary table in Excel',
                    'Charts of bus delay by route.')]),
        'junior': ('detailed', 1, 'SQL, Power BI, Excel', [
            job('Junior Data Analyst', 'April 2025', NOW, 'SQL, Power BI, Excel, DAX, Power Query, MySQL',
                'built greenhouse yield reports in Power BI with DAX measures and slicers; SQL queries with joins across tables and date filters; '
                'cleaned planting sheets in Power Query; assisted with the monthly audit file',
                'Greenhouse yield reports in Power BI.', 'SQL queries for planting dates.', 'Assisted with the monthly audit file.')], []),
        'mid': ('minimal', 4, 'SQL, Tableau, Python', [
            job('Data Analyst', 'October 2021', NOW, 'SQL, Tableau, Python, Pandas, PostgreSQL, Excel, Airflow',
                'built noise complaint dashboards in Tableau with calculated fields and filter actions; PostgreSQL queries with window functions; '
                'Pandas scripts for duplicate removal and date format fixes; scheduled extracts; weekly findings for the ward offices')], []),
        'senior': ('detailed', 8, 'SQL, Python, Power BI, Snowflake', [
            job('Senior Data Analyst', 'March 2020', NOW, 'SQL, Python, Power BI, Snowflake, dbt, DAX, Pandas, Git, Excel',
                'owns the reporting model for ferry ticket sales in Snowflake with fact and dimension tables; dbt staging models and schema tests; '
                'Power BI dashboards with scheduled refresh; trained 3 analysts on SQL; metric definitions agreed with the finance team',
                'Reporting model for ferry ticket sales in Snowflake.', 'Trained 3 analysts on SQL.', 'Agree metric definitions with the finance team.'),
            job('MIS Executive', 'June 2017', 'February 2020', 'Excel, VBA, SQL Server, SSRS',
                'prepared daily stock sheets in Excel with lookup formulas and pivot tables; VBA macros; SSRS reports with date filters',
                'Prepared daily stock sheets in Excel.')], [])},
    'Data Engineer': {
        'fresher': ('minimal', 0, 'Python, SQL, Pandas', [], [
            project('Library Loans Pipeline', 'Python, SQL', 'Pandas, SQLite, Git, Airflow',
                    'daily load of library loan files into SQLite with Pandas; duplicate removal; row count checks; one Airflow DAG with retry settings')]),
        'junior': ('incomplete', 2, 'Python, SQL, Airflow, PostgreSQL', [
            job('Data Engineer', 'June 2024', NOW, 'Python, SQL, Airflow, PostgreSQL, Pandas, Docker, Git, S3',
                'built Airflow DAGs for ambulance call records with retry settings and failure alerts; Python loaders from S3 into PostgreSQL with '
                'schema checks; helped with backfills; row count checks',
                'Airflow DAGs for ambulance call records.', 'Helped with backfills.')], []),
        'mid': ('detailed', 5, 'Spark, Kafka, Scala, Hive', [
            job('Big Data Engineer', 'July 2021', NOW, 'Spark, Kafka, Scala, Hive, HDFS, Airflow, Git, SQL, Jenkins',
                'built Spark jobs in Scala for smart meter readings with date-based partitions and broadcast joins; Kafka consumers with message schemas '
                'and retry handling; Hive tables with columnar file formats; Airflow scheduled runs; tuned two slow jobs',
                'Spark jobs in Scala for smart meter readings.', 'Meter events are read from Kafka.', 'Tuned 2 slow jobs.')], []),
        'senior': ('minimal', 11, 'Python, Spark, Databricks, Azure Data Factory', [
            job('Lead Data Engineer', 'May 2020', NOW, 'Python, Spark, Databricks, Azure Data Factory, Delta Lake, SQL, Azure DevOps, Git, Azure Key Vault',
                'designed the hospital bed usage lake on Databricks with Delta Lake tables, incremental loads and schema checks; Data Factory pipelines '
                'with failure alerts; leads a team of five engineers; reviewed notebooks for error handling; secrets in Azure Key Vault'),
            job('ETL Developer', 'July 2014', 'April 2020', 'Informatica, Oracle, SQL, Unix, PL/SQL',
                'developed Informatica mappings for tax receipts with column mappings and row count checks; PL/SQL procedures with error handling; Unix '
                'scripts for file transfers')], [])},
    'Data Scientist': {
        'fresher': ('detailed', 0, 'Python, Scikit-learn, Pandas', [], [
            project('Mango Grade Classifier', 'Python, Scikit-learn', 'Pandas, OpenCV, Matplotlib, Jupyter Notebook',
                    'graded mango photos into three classes; image resizing in OpenCV; random forest with cross-validation; confusion matrix reviews; '
                    'colour features',
                    'Grades mango photos into three classes.', 'Random forest with cross-validation.')]),
        'junior': ('minimal', 2, 'Python, SQL, XGBoost', [
            job('Associate Data Scientist', 'March 2024', NOW, 'Python, SQL, XGBoost, Pandas, Scikit-learn, Git, MLflow',
                'built a lift breakdown model in XGBoost with feature selection and class weighting; SQL queries for sensor history; tracked runs in '
                'MLflow; charts of the findings for the service team')], []),
        'mid': ('detailed', 5, 'Python, TensorFlow, OpenCV, Docker', [
            job('Machine Learning Engineer', 'September 2020', NOW, 'Python, TensorFlow, OpenCV, Docker, FastAPI, MLflow, Git, AWS, S3',
                'trained road crack detection models in TensorFlow with image augmentation and a held-out test set; served them with FastAPI and input '
                'checks; Docker images with multi-stage builds; labelled photos with label definitions and sample checks; versioned models in MLflow',
                'Trained road crack detection models in TensorFlow.', 'Model served with FastAPI.', 'Photo labelling with written rules.')], []),
        'senior': ('incomplete', 9, 'Python, SQL, PyTorch, Spark', [
            job('Principal Data Scientist', 'January 2021', NOW, 'Python, SQL, PyTorch, Spark, Airflow, MLflow, Docker, Git, SHAP, XGBoost',
                'forecast ferry passenger numbers for 12 routes with lag features and seasonality checks; explained models with SHAP plots; Airflow '
                'retraining runs; mentors three data scientists; drift checks',
                'Forecast passenger numbers for 12 ferry routes.', 'Mentor three data scientists.'),
            job('Statistician', 'August 2016', 'December 2020', 'R, SQL, Excel, SAS',
                'analysed crop insurance claims in R with summary statistics and outlier checks; survey sampling; reports with written notes',
                'Analysis of crop insurance claims in R.')], [])},
    'DevOps Engineer': {
        'fresher': ('incomplete', 0, 'Docker, Jenkins, Linux', [], [
            project('Recipe App Pipeline', 'Docker, Jenkins', 'Linux, Git, Nginx, Bash',
                    'Jenkins pipeline that builds, tests and deploys a recipe app on every push; Docker image with environment variables; Nginx in front; '
                    'rollback script in Bash',
                    'Jenkins builds and deploys the recipe app on every push.')]),
        'junior': ('minimal', 2, 'Docker, GitLab CI/CD, Ansible', [
            job('Junior DevOps Engineer', 'August 2024', NOW, 'Docker, GitLab CI/CD, Ansible, Linux, Git, Prometheus, Bash',
                'maintained GitLab pipelines with automated test stages and stored build artifacts; Ansible roles for web servers with templated '
                'configuration files; Prometheus alert thresholds; Docker images with version tags')], []),
        'mid': ('detailed', 4, 'Kubernetes, Helm, Argo CD, AWS', [
            job('DevOps Engineer', 'December 2021', NOW, 'Kubernetes, Helm, Argo CD, AWS, EKS, Terraform, GitHub Actions, Grafana, Git, Prometheus',
                'Helm charts for the veterinary booking services with values files for each environment and resource limits; Argo CD with Git-based sync '
                'and rollback to earlier revisions; readiness probes; Grafana alerts for error rates; on-call for the cluster',
                'Helm charts for the veterinary booking services.', 'Releases with Argo CD.', 'Set readiness probes.')], []),
        'senior': ('detailed', 10, 'Terraform, Azure, Kubernetes, Azure DevOps', [
            job('DevOps Lead', 'April 2019', NOW, 'Terraform, Azure, Kubernetes, Azure DevOps, AKS, Helm, Azure Key Vault, Prometheus, Grafana, Git, PowerShell',
                'set up AKS clusters for the port authority with Terraform, remote state and plan reviews; Azure DevOps pipelines with environment '
                'approvals; secrets in Key Vault; led five engineers; ran incident reviews with root cause notes',
                'AKS clusters for the port authority.', 'Led five engineers.', 'Pipelines in Azure DevOps.'),
            job('Systems Administrator', 'July 2015', 'March 2019', 'Windows Server, PowerShell, VMware, Active Directory',
                'managed Windows servers with patch windows; PowerShell scripts for user accounts; VMware snapshots; backup schedules',
                'User account scripts in PowerShell.')], [])},
    '.NET Developer': {
        'fresher': ('minimal', 0, 'C#, ASP.NET Core, SQL Server', [], [
            project('Parking Slot Tracker', 'C#, ASP.NET Core', 'SQL Server, Entity Framework Core, Bootstrap, Git',
                    'guards mark slots taken or free; list of free slots by floor; Entity Framework model relationships; form validation; login with '
                    'role-based access')]),
        'junior': ('detailed', 2, 'C#, ASP.NET Core, SQL Server', [
            job('Software Developer', 'July 2024', NOW, 'C#, ASP.NET Core, SQL Server, Entity Framework Core, Git, xUnit, Azure DevOps',
                'developed fire safety inspection forms in ASP.NET Core with input validation; Entity Framework migrations; xUnit tests with mocked '
                'dependencies; assisted with stored procedures for the yearly summary',
                'Inspection forms in ASP.NET Core.', 'Assisted with stored procedures.', 'Unit tests using xUnit.')], []),
        'mid': ('incomplete', 5, '.NET Core, C#, Azure, SQL Server', [
            job('.NET Developer', 'May 2021', NOW, '.NET Core, C#, Azure, SQL Server, Azure Functions, Azure Service Bus, Entity Framework Core, Git, Azure DevOps',
                'developed crane rental APIs with request validation, error handling and pagination; Azure Functions with retry settings that read '
                'Service Bus messages; dead-letter queue checks; indexed lookups for two slow queries',
                'Crane rental APIs in .NET Core.', 'Azure Functions read messages from Service Bus.')], []),
        'senior': ('detailed', 12, 'C#, .NET, Azure, Microservices', [
            job('Technical Lead', 'September 2018', NOW, 'C#, .NET, Azure, Microservices, Docker, SQL Server, Azure DevOps, Redis, xUnit, Angular, Git',
                'split the meat inspection system into services with Docker images and versioned contracts; Redis caching with expiry times; leads six '
                'developers; reviews pull requests for naming conventions and test coverage; Azure DevOps releases with rollback steps',
                'Split the inspection system into services.', 'Leads 6 developers.', 'Redis cache for inspection codes.'),
            job('.NET Developer', 'August 2013', 'August 2018', 'C#, ASP.NET, WCF, SQL Server, jQuery',
                'developed WCF services for railway passes with fault handling; ASP.NET pages; stored procedures with transaction handling',
                'WCF services for railway passes.')], [])},
    'Frontend Developer': {
        'fresher': ('detailed', 0, 'HTML, CSS, JavaScript', [], [
            project('Temple Fair Guide', 'HTML, CSS, JavaScript', 'Git, Bootstrap, GitHub',
                    'visitors filter stalls by food or craft and open a stall card; responsive breakpoints; stall data from a JSON file; keyboard navigation',
                    'Visitors filter stalls by food or craft.', 'Works on phones.')]),
        'junior': ('incomplete', 1, 'React.js, JavaScript, CSS', [
            job('Frontend Developer', 'June 2025', NOW, 'React.js, JavaScript, CSS, HTML, Git, Axios, Jest',
                'built the blood test report page in React with loading states and error messages; reusable table component with sort options; calls with '
                'Axios; Jest tests for the table',
                'Blood test report page in React.')], []),
        'mid': ('detailed', 4, 'Angular, TypeScript, RxJS, SCSS', [
            job('UI Developer', 'February 2022', NOW, 'Angular, TypeScript, RxJS, SCSS, NgRx, Jest, Git, Storybook',
                'built the toll gate operator console in Angular with reactive forms and error messages; NgRx selectors and async actions; shared '
                'components with usage examples in Storybook; SCSS theme variables; Jest tests',
                'Toll gate operator console in Angular.', 'State management in NgRx.', 'Shared components are documented in Storybook.')], []),
        'senior': ('minimal', 9, 'React.js, TypeScript, Next.js, Webpack', [
            job('Senior Frontend Engineer', 'October 2019', NOW, 'React.js, TypeScript, Next.js, Webpack, Redux, Cypress, Git, GitHub Actions, Storybook',
                'rebuilt the auction catalogue in Next.js with code splitting and image lazy loading; design system with typed props and version notes; '
                'Cypress tests of the bid form; code reviews for accessibility and naming; Webpack bundle checks'),
            job('Web Developer', 'June 2015', 'September 2019', 'JavaScript, jQuery, HTML, CSS, PHP, WordPress',
                'developed hotel sites in WordPress with custom themes; jQuery sliders and form validation; responsive layouts')], [])},
    'Full Stack Developer': {
        'fresher': ('detailed', 0, 'React.js, Node.js, MongoDB', [], [
            project('Lost Pet Finder', 'React.js, Node.js, MongoDB', 'Express.js, Git, Mongoose, JWT',
                    'owners post a lost pet with photo and last seen place; finders send a message to the owner; Express routes with request validation; '
                    'login with JWT; Mongoose schema validation',
                    'Owners post lost pets and finders message them.', 'Photo upload with file size limits.')]),
        'junior': ('minimal', 2, 'Python, Django, React.js, PostgreSQL', [
            job('Associate Software Engineer', 'May 2024', NOW, 'Python, Django, React.js, PostgreSQL, Django REST Framework, Git, Docker, Pytest',
                'built the bee keeper registry with Django REST endpoints, request validation and pagination; React forms with error messages; PostgreSQL '
                'migrations; Pytest tests for the endpoints')], []),
        'mid': ('incomplete', 5, 'Java, Spring Boot, React.js, MySQL', [
            job('Full Stack Developer', 'August 2020', NOW, 'Java, Spring Boot, React.js, MySQL, Redis, Docker, JUnit, Git, Jenkins',
                'developed stadium seating plans in React with reusable components and loading states; Spring Boot services with shared exception handling; '
                'MySQL indexed columns; Redis expiry times; JUnit tests with mocked dependencies',
                'Stadium seating plans in React.', 'Spring Boot services for seat blocks.')], []),
        'senior': ('detailed', 9, 'Node.js, React.js, PostgreSQL, AWS', [
            job('Senior Software Engineer', 'January 2021', NOW, 'Node.js, React.js, PostgreSQL, AWS, TypeScript, Docker, ECS, GitHub Actions, Jest, Redis',
                'designed the claims desk for crop damage in Node.js and React; PostgreSQL schema with foreign keys and audit records; ECS deployments; '
                'onboarded two new joiners; GitHub Actions with automated test stages; cut page load from 6 to 2 seconds with paginated queries',
                'Designed the crop damage claims desk.', 'Cut page load from 6 to 2 seconds.', 'Onboarded two new joiners.'),
            job('Web Developer', 'July 2016', 'December 2020', 'PHP, Laravel, MySQL, Vue.js, Git',
                'developed Laravel modules for school bus passes with form request validation and route middleware; Vue pages; MySQL queries',
                'Laravel modules for school bus passes.')], [])},
    'Java Developer': {
        'fresher': ('detailed', 0, 'Java, Spring Boot, MySQL', [], [
            project('Blood Bank Stock API', 'Java, Spring Boot', 'MySQL, JPA, Maven, Git, Postman',
                    'endpoints to add and issue units by blood group; low stock flag; JPA model relationships; request validation; tried in Postman',
                    'Adds and issues units by blood group.', 'Low stock is flagged.')]),
        'junior': ('incomplete', 1, 'Java, Spring Boot, Hibernate', [
            job('Trainee Software Engineer', 'August 2025', NOW, 'Java, Spring Boot, Hibernate, MySQL, Git, Maven, JUnit',
                'fixed validation errors in the tax form service after log analysis; added two endpoints with clear status codes; helped write JUnit tests',
                'Added two endpoints to the tax form service.', 'Helped write JUnit tests.')], []),
        'mid': ('minimal', 6, 'Java, Spring Boot, Kafka, PostgreSQL', [
            job('Backend Developer', 'June 2019', NOW, 'Java, Spring Boot, Kafka, PostgreSQL, Docker, Redis, JUnit, Mockito, Git, Jenkins',
                'built parcel locker services with request validation and shared exception handling; Kafka messages with retry handling and message keys; '
                'PostgreSQL versioned migrations; JUnit and Mockito tests; Redis caching with expiry times')], []),
        'senior': ('detailed', 11, 'Java, Spring Boot, Microservices, AWS', [
            job('Engineering Lead', 'March 2020', NOW, 'Java, Spring Boot, Microservices, AWS, Kafka, Docker, Kubernetes, PostgreSQL, Jenkins, JUnit, Git',
                'designed the freight quote services with Kafka events and idempotent consumers; manages a team of 7; Kubernetes rolling updates and '
                'readiness probes; Jenkins pipelines with automated test stages; design reviews',
                'Designed the freight quote services.', 'Manages a team of 7.', 'Kafka events between quote services.'),
            job('Java Developer', 'May 2014', 'February 2020', 'Java, Spring MVC, Oracle, Hibernate, SVN, Tomcat',
                'developed leave approval modules in Spring MVC with form validation; Oracle queries with indexed columns; Tomcat releases',
                'Leave approval modules in Spring MVC.')], [])},
    'MERN Stack Developer': {
        'fresher': ('minimal', 0, 'React.js, Express.js, MongoDB', [], [
            project('Hostel Mess Poll', 'React.js, Express.js, MongoDB', 'Node.js, Git, Mongoose, Socket.IO',
                    'students vote for the next day menu and see the count change live with Socket.IO; one vote per student; Mongoose schema validation; '
                    'admin page to add dishes')]),
        'junior': ('detailed', 2, 'React.js, Node.js, MongoDB, Express.js', [
            job('Software Developer', 'April 2024', NOW, 'React.js, Node.js, MongoDB, Express.js, Git, Jest, Redux, JWT',
                'built the coaching centre fee pages in React with form validation; Express APIs with error handling and pagination; Redux async actions; '
                'worked with the support team on payment complaints',
                'Fee pages for a coaching centre in React.', 'Express APIs for fee receipts.', 'Worked with the support team on payment complaints.')], []),
        'mid': ('detailed', 5, 'MongoDB, Express.js, React.js, Node.js, AWS', [
            job('MERN Stack Developer', 'November 2020', NOW, 'MongoDB, Express.js, React.js, Node.js, AWS, S3, Redis, Docker, Jest, GitHub Actions, TypeScript',
                'developed the scrap pickup app with Express routes, request validation and rate limits; pickup photos in S3 with file type checks; '
                'MongoDB aggregation queries; Redis caching with expiry times; Jest tests with mocked dependencies',
                'Developed the scrap pickup app.', 'Pickup photos are kept in S3.', 'Aggregation queries in MongoDB.')], []),
        'senior': ('incomplete', 8, 'Node.js, React.js, MongoDB, Docker, Kubernetes', [
            job('Team Lead', 'July 2021', NOW, 'Node.js, React.js, MongoDB, Docker, Kubernetes, Express.js, TypeScript, Redis, Jest, GitHub Actions, Git',
                'leads four developers on the museum ticket platform; designed Node services with paginated queries and indexed fields; Kubernetes '
                'deployments with resource limits; reviewed pull requests; GitHub Actions stages',
                'Lead four developers on the museum ticket platform.', 'Kubernetes deployments of Node services.'),
            job('Node.js Developer', 'May 2018', 'June 2021', 'Node.js, Express.js, MySQL, JavaScript, Git, Redis',
                'developed courier rate APIs in Express with request validation; Redis caching; MySQL queries',
                'Courier rate APIs in Express.')], [])},
    'Python Backend Developer': {
        'fresher': ('detailed', 0, 'Python, Flask, SQLite', [], [
            project('Seed Library API', 'Python, Flask', 'SQLite, Git, Pytest, Postman',
                    'members borrow a seed packet and return seeds after harvest; Flask routes with input checks and clear status codes; SQLite tables with '
                    'foreign keys; Pytest cases for borrow limits',
                    'Borrow limits for members.', 'Flask routes for packets and returns.')]),
        'junior': ('incomplete', 1, 'Python, Django, PostgreSQL', [
            job('Python Developer', 'May 2025', NOW, 'Python, Django, PostgreSQL, Django REST Framework, Git, Docker, Pytest',
                'built kennel booking endpoints in Django REST Framework with slot availability checks; PostgreSQL migrations; assisted with Docker '
                'setup; Pytest tests with shared test data',
                'Kennel booking endpoints in Django.', 'Assisted with Docker setup.')], []),
        'mid': ('detailed', 5, 'Python, FastAPI, RabbitMQ, PostgreSQL', [
            job('Backend Developer', 'March 2021', NOW, 'Python, FastAPI, RabbitMQ, PostgreSQL, SQLAlchemy, Docker, Redis, Pytest, Git, GitLab CI/CD',
                'developed elevator inspection APIs in FastAPI with token expiry checks and error handling; RabbitMQ consumers with dead-letter queues and '
                'retry handling; SQLAlchemy model relationships; Pytest tests with mocked dependencies; GitLab pipelines',
                'Elevator inspection APIs in FastAPI.', 'RabbitMQ consumers for inspection reminders.', 'Write Pytest tests for the APIs.')], []),
        'senior': ('minimal', 9, 'Python, Django, AWS, Kafka', [
            job('Senior Python Engineer', 'February 2020', NOW, 'Python, Django, AWS, Kafka, PostgreSQL, Docker, Kubernetes, Redis, Celery, Pytest, Git',
                'designed the bulk milk payment system in Django with idempotent payments and transaction logging; Kafka consumers with message schemas; '
                'Celery tasks with retry limits; mentored two developers in code reviews; Kubernetes resource limits'),
            job('Software Developer', 'July 2016', 'January 2020', 'Python, Flask, MySQL, Linux, Git',
                'developed Flask services for lottery results with input checks; MySQL queries with indexed columns; Linux log rotation')], [])},
}


if __name__ == '__main__':
    # The fourth set's writer adds the truth of every job and project (``did``) to the files of the first set's writer.
    fourth.write_people(HERE, PEOPLE, ('Vani', 'Wasim', 'Xavier', 'Yash'), 'unseen6', 6)
