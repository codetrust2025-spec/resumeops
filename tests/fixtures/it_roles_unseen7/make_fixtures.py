"""A seventh set: 26 fictional IT candidates, 13 designations at two levels each, never used to develop ResumeOps.

Written and committed before the first run on them (26 December 2026), because the first resumes of the sixth set were read and the
wording of short notes was rebuilt after that. What changed between that commit and the first run came from the test suite. ``did`` is everything the person really did;
what they type is what people type: notes, small letters, "&", a missing full stop. The simulated person ticks no line with a
particular they never told (claim_judge.untold). Its resumes were read on 26 December 2026 and the reading of a note's first word was rebuilt after that, so this
set is no longer unseen; the eighth is. All people, employers and contacts are invented.
Run again after editing."""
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
        'fresher': ('detailed', 0, 'Kotlin, Firebase', [], [
            project('Mess Menu App', 'Kotlin, Firebase', 'Android Studio, Git, XML, Firestore',
                    'shows the hostel mess menu for each day; students rate a meal and leave a comment; ratings stored in Firestore; a reminder '
                    'notification before dinner; empty comment check',
                    'Students see the weekly mess menu and rate each meal.', 'Reminder before dinner time.')]),
        'senior': ('incomplete', 9, 'Kotlin, Java, Room, Hilt', [
            job('Lead Android Developer', 'July 2021', NOW, 'Kotlin, Java, Room, Hilt, Retrofit, WorkManager, Coroutines, Git, Jenkins, Espresso',
                'leads three developers on a tanker delivery app; offline trip sheets in Room with sync by WorkManager and retry with backoff; split '
                'the app into feature modules; Hilt modules; Espresso tests of the delivery flow; reviews merge requests',
                'offline trip sheets for tanker drivers', 'Leading three developers', 'split app into feature modules'),
            job('Android Developer', 'January 2017', 'June 2021', 'Java, SQLite, Retrofit, Git',
                'made the outlet billing app in Java with a Bluetooth printer; local storage in SQLite; login with token refresh',
                'outlet billing app with bluetooth printer support')], [])},
    'Automation Tester': {
        'junior': ('incomplete', 2, 'Selenium, Java, TestNG', [
            job('QA Engineer', 'August 2024', NOW, 'Selenium, Java, TestNG, Maven, Git, Jira, Postman',
                'automated the seat booking flow of a cinema site with page object classes and explicit waits; data driven cases from Excel; checks bug '
                'fixes before each release; status code checks in Postman',
                'automation of seat booking flow using selenium', 'retesting bug fixes before each release')], []),
        'senior': ('detailed', 10, 'Playwright, TypeScript, Selenium, Azure DevOps', [
            job('Test Automation Lead', 'March 2020', NOW, 'Playwright, TypeScript, Selenium, Azure DevOps, Docker, Git, SQL, Postman',
                'moved 300 Selenium cases to Playwright for a visa appointment portal; parallel runs in Azure DevOps with trace files kept for failures; '
                'trained five manual testers in TypeScript; test data builders; flaky test triage every week',
                'Moved 300 selenium cases to Playwright', 'Training five manual testers in TypeScript.', 'Pipeline runs with trace files for failed cases.'),
            job('Senior QA Analyst', 'June 2015', 'February 2020', 'Selenium, Java, Jira, SQL',
                'wrote the regression pack for a land records system; SQL checks of migrated records; took part in requirement reviews',
                'Regression pack for the land records system', 'took part in requirement reviews')], [])},
    'AWS Cloud Engineer': {
        'fresher': ('incomplete', 0, 'AWS, Lambda, Python', [], [
            project('Rain Alert Service', 'AWS, Lambda, Python', 'SNS, DynamoDB, EventBridge, IAM, Git',
                    'a scheduled Lambda reads a public rain forecast and texts farmers through SNS; phone numbers in DynamoDB; failed calls are retried; '
                    'least-privilege role for the function',
                    'Texts farmers when heavy rain is forecast')]),
        'mid': ('detailed', 6, 'AWS, Terraform, EKS, Python', [
            job('Cloud Engineer', 'October 2019', NOW, 'AWS, Terraform, EKS, Python, RDS, CloudWatch, IAM, Lambda, Git, Jenkins',
                'runs the hosting of a parcel tracking platform; Terraform modules with remote state; EKS node groups with autoscaling; RDS snapshots and '
                'restore drills; Python scripts that stop idle servers at night; CloudWatch alarms on queue length',
                'hosting for the parcel tracking platform on EKS', 'Python scripts to stop idle servers at night', 'restore drills for RDS every quarter')], [])},
    'Data Analyst': {
        'fresher': ('detailed', 0, 'Excel, SQL, Power BI', [], [
            project('Canteen Waste Report', 'Excel, Power BI', 'SQL, Power Query',
                    'weighed food waste for six weeks in a college canteen; cleaned the sheet in Power Query; bar charts by meal and weekday in Power BI; '
                    'slicer for the week',
                    'Six weeks of canteen food waste data, cleaned in Power Query', 'Bar charts by meal & weekday')]),
        'junior': ('minimal', 2, 'SQL, Tableau, Excel', [
            job('Business Data Analyst', 'June 2024', NOW, 'SQL, Tableau, Excel, Python, Jira',
                'weekly courier delay dashboard in Tableau with filter actions; SQL joins across order and route tables; pivot tables for branch managers; '
                'checks totals against the source system')], [])},
    'Data Engineer': {
        'junior': ('detailed', 2, 'Python, SQL, Airflow, AWS', [
            job('Associate Data Engineer', 'July 2024', NOW, 'Python, SQL, Airflow, AWS, S3, Glue, Redshift, Git',
                'loads clinic visit files from S3 to Redshift with Glue jobs; Airflow schedule with retries and failure mails; row count checks; '
                'rewrote two Python scripts that failed on empty files',
                'loading clinic visit files from S3 into Redshift', 'airflow schedule with retries', 'rewrote 2 python scripts which failed on empty files')], []),
        'senior': ('incomplete', 11, 'Spark, Scala, Kafka, Snowflake, dbt', [
            job('Principal Data Engineer', 'April 2019', NOW, 'Spark, Scala, Kafka, Snowflake, dbt, Airflow, Python, Docker, Git, Terraform',
                'designed the toll plaza event pipeline from Kafka to Snowflake with Spark structured streaming and checkpointing; dbt models with tests; '
                'guides four engineers; schema checks on incoming events; backfills after outages',
                'toll plaza event pipeline from Kafka to Snowflake', 'dbt models & tests', 'guiding four engineers'),
            job('Data Warehouse Developer', 'May 2014', 'March 2019', 'Informatica, Oracle, PL/SQL, Unix',
                'Informatica workflows for policy renewals; PL/SQL packages; index tuning on fact tables',
                'Informatica workflows for policy renewals')], [])},
    'Data Scientist': {
        'fresher': ('minimal', 0, 'Python, Pandas, TensorFlow', [], [
            project('Pottery Crack Finder', 'Python, TensorFlow', 'Pandas, NumPy, OpenCV, Matplotlib, Jupyter Notebook',
                    'photographed 800 clay pots; resized and augmented the photos; trained a small convolutional network with early stopping; confusion matrix '
                    'on held-out photos')]),
        'mid': ('detailed', 5, 'Python, scikit-learn, SQL, MLflow', [
            job('Data Scientist', 'November 2020', NOW, 'Python, scikit-learn, SQL, MLflow, Pandas, LightGBM, Docker, FastAPI, Git',
                'scores loan top-up offers with a LightGBM model; feature tables in SQL; experiment tracking in MLflow; model explained to the credit team with '
                'SHAP plots; monthly drift checks; serves scores through FastAPI',
                'scoring model for loan top-up offers', 'monthly drift checks on model inputs', 'explained model results to the credit team')], [])},
    'DevOps Engineer': {
        'junior': ('incomplete', 1, 'Docker, Jenkins, Linux, Git', [
            job('DevOps Trainee', 'September 2025', NOW, 'Docker, Jenkins, Linux, Git, Bash, Nginx, Grafana',
                'writes Dockerfiles for four internal services; Jenkins job for nightly database dumps; Nginx reverse proxy with TLS certificates; helped the '
                'team with server patching',
                'dockerfiles for 4 internal services', 'jenkins job for nightly database dumps', 'helped with server patching')], []),
        'mid': ('minimal', 6, 'Kubernetes, Helm, Azure, Terraform', [
            job('Site Reliability Engineer', 'December 2019', NOW, 'Kubernetes, Helm, Azure, Terraform, Prometheus, Grafana, Python, Azure DevOps, Git',
                'on call for a ticket resale platform; Prometheus alerts by service; Helm charts with values per environment; Terraform for AKS; wrote incident '
                'notes and runbooks; blue-green releases')], [])},
    '.NET Developer': {
        'fresher': ('incomplete', 0, 'C#, ASP.NET Core, SQL Server', [], [
            project('Tuition Attendance Register', 'C#, ASP.NET Core', 'SQL Server, Entity Framework Core, Bootstrap, Git',
                    'teachers mark attendance for a batch; parents get a monthly summary by email; SQL Server tables with foreign keys; login with roles',
                    'Teachers mark attendance and parents get a monthly summary')]),
        'senior': ('detailed', 12, 'C#, .NET Core, Azure, SQL Server, Angular', [
            job('Solution Lead', 'February 2018', NOW, 'C#, .NET Core, Azure, SQL Server, Angular, Azure Service Bus, Docker, Entity Framework Core, Git, xUnit',
                'broke a warehouse monolith into six .NET Core services; Service Bus messages between them with dead-letter handling; code reviews for a team of '
                'eight; Azure App Service slots for releases; SQL query tuning with execution plans',
                'Breaking the warehouse monolith into 6 services', 'service bus messages between services', 'code reviews for a team of 8'),
            job('.NET Developer', 'July 2013', 'January 2018', 'C#, ASP.NET MVC, SQL Server, jQuery',
                'ASP.NET MVC screens for gate passes; stored procedures for shift reports; jQuery form checks',
                'ASP.NET MVC screens for gate passes', 'stored procedures behind the shift reports')], [])},
    'Frontend Developer': {
        'junior': ('detailed', 2, 'React.js, JavaScript, CSS, Git', [
            job('Frontend Developer', 'June 2024', NOW, 'React.js, JavaScript, CSS, Git, Redux, Jest, Webpack',
                'seat picker for a bus booking site in React with loading and error states; responsive CSS grid; keyboard support for the date picker; Jest tests '
                'for price rules; cut the bundle with lazy loaded routes',
                'seat picker for bus booking site', 'keyboard support for the date picker', 'lazy loaded routes')], []),
        'mid': ('incomplete', 5, 'Angular, TypeScript, RxJS, SCSS', [
            job('Software Engineer - UI', 'August 2020', NOW, 'Angular, TypeScript, RxJS, SCSS, NgRx, Jasmine, Git, Storybook',
                'claims intake wizard in Angular with reactive forms and step guards; shared table component used by three teams; RxJS streams with retry; '
                'Storybook pages for shared components',
                'claims intake wizard with step guards', 'shared table component used by 3 teams')], [])},
    'Full Stack Developer': {
        'fresher': ('minimal', 0, 'Python, Django, React.js', [], [
            project('Borewell Service Diary', 'Django, React.js', 'Python, PostgreSQL, Git, Bootstrap',
                    'mechanics record each borewell visit with parts used; owners see past visits; Django REST endpoints; PostgreSQL tables for wells, visits and '
                    'parts; form validation')]),
        'senior': ('incomplete', 9, 'Java, Spring Boot, React.js, AWS', [
            job('Lead Engineer', 'May 2019', NOW, 'Java, Spring Boot, React.js, AWS, PostgreSQL, Redis, Docker, Jenkins, Git, JUnit',
                'owns the vendor payout portal end to end; Spring Boot APIs with idempotency keys; React approval screens with role checks; Redis locks for payout '
                'runs; interviews candidates; Jenkins stages for tests and image builds',
                'vendor payout portal', 'redis locks for payout runs', 'interviewing candidates'),
            job('Software Engineer', 'June 2016', 'April 2019', 'Java, Struts, Oracle, JavaScript',
                'screens for duty rosters in Struts; Oracle queries; fixed production defects',
                'duty roster screens in Struts', 'fixing production defects')], [])},
    'Java Developer': {
        'junior': ('detailed', 2, 'Java, Spring Boot, MySQL', [
            job('Junior Java Developer', 'July 2024', NOW, 'Java, Spring Boot, MySQL, Hibernate, Git, JUnit, Postman, Maven',
                'endpoints for gas cylinder refills with request validation; Hibernate entities; scheduled job that closes stale orders; JUnit tests with Mockito',
                'endpoints for gas cylinder refills', 'a scheduled job closes stale orders', 'junit tests for the refill rules')], []),
        'mid': ('incomplete', 6, 'Java, Spring Boot, Kafka, Docker', [
            job('Senior Software Engineer', 'January 2020', NOW, 'Java, Spring Boot, Kafka, Docker, PostgreSQL, Redis, Git, JUnit, Kubernetes',
                'freight quote engine in Spring Boot with cached rate cards in Redis; Kafka events with retry topics; versioned migrations; Docker images; '
                'supports the pricing team with rate questions',
                'freight quote engine with cached rate cards', 'kafka events with retry topics')], [])},
    'MERN Stack Developer': {
        'fresher': ('incomplete', 0, 'React.js, Node.js, MongoDB, Express.js', [], [
            project('Flatmate Expense Splitter', 'React.js, Express.js, MongoDB', 'Node.js, JWT, Git, Axios',
                    'flatmates add a bill and split it by share; shows who owes whom; JWT login; MongoDB collections for bills and members; validates amounts',
                    'Splits bills between flatmates and shows who owes whom')]),
        'junior': ('minimal', 2, 'Node.js, React.js, MongoDB', [
            job('Associate Developer', 'August 2024', NOW, 'Node.js, React.js, MongoDB, Express.js, Socket.IO, Git, Jest',
                'chat between plumbers and customers with Socket.IO; Express routes with input checks; job photo upload with size limits; MongoDB indexes')], [])},
    'Python Backend Developer': {
        'mid': ('detailed', 6, 'Python, Django, Celery, PostgreSQL', [
            job('Backend Engineer', 'February 2020', NOW, 'Python, Django, Celery, PostgreSQL, Redis, Docker, Git, Pytest, AWS',
                'invoice matching service for a textile exporter in Django; Celery tasks with retry limits and scheduled runs; query tuning with indexed columns; '
                'exports to S3; Pytest fixtures; code walkthroughs for two new joiners',
                'invoice matching service for a textile exporter', 'nightly celery tasks for exports to S3', 'code walkthroughs for two new joiners')], []),
        'senior': ('minimal', 10, 'Python, FastAPI, Kubernetes, PostgreSQL', [
            job('Staff Engineer', 'June 2018', NOW, 'Python, FastAPI, Kubernetes, PostgreSQL, Kafka, Redis, Docker, Terraform, Pytest, Git',
                'designed the fleet fuel card APIs in FastAPI with token expiry checks and rate limits; Kafka consumers with message schemas; mentors three engineers; '
                'Kubernetes probes and resource limits; design documents for new services'),
            job('Python Developer', 'August 2014', 'May 2018', 'Python, Django, MySQL, Linux, Git',
                'Django admin screens for hostel allotment; MySQL reports; cron jobs for data cleanup')], [])},
}


if __name__ == '__main__':
    # The fourth set's writer adds the truth of every job and project (``did``) to the files of the first set's writer.
    fourth.write_people(HERE, PEOPLE, ('Zoya', 'Arjit', 'Bela', 'Chetan'), 'unseen7', 7)
