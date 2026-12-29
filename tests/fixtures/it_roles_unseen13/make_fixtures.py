"""A thirteenth set: 26 fictional IT candidates, 13 designations at two levels each, never used to develop ResumeOps.

Written and committed before the first run on them (29 December 2026), and before the fixes of the same pull request.
``did`` is everything the person really did; what they type is what people type: notes, small letters, tool names in lower
case. All people, employers and contacts are invented. Do not tune the product on them. Run again after editing."""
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
        'fresher': ('incomplete', 0, 'Kotlin, Jetpack Compose, Room', [], [
            project('Hostel Laundry Tracker', 'Kotlin, Room', 'Jetpack Compose, Android Studio, Git',
                    'hostel students log clothes given to the laundry; pending items list; Room database; reminder on the return day',
                    'pending items list', 'saved entries in room database')]),
        'mid': ('detailed', 5, 'Kotlin, Java, Retrofit, Hilt', [
            job('Android Developer', 'April 2021', NOW, 'Kotlin, Java, Retrofit, Hilt, Coroutines, Firebase, Git, JUnit',
                'driver app of a school bus operator: stop list, attendance of children by tap, late alerts to parents through Firebase; '
                'Retrofit calls; moved old Java screens to Kotlin; JUnit tests',
                'Built the stop list screen for school bus drivers', 'attendance by tap', 'moved old java screens to kotlin',
                'late alerts with firebase')], [])},
    'Automation Tester': {
        'junior': ('incomplete', 2, 'Java, Selenium, Cucumber', [
            job('QA Engineer', 'February 2024', NOW, 'Java, Selenium, Cucumber, Jenkins, Git, Jira',
                'tests of a gas cylinder booking site; Cucumber scenarios; Selenium scripts for payment pages; bug reports in Jira',
                'cucumber scenarios for bookings', 'selenium scripts for payment pages')], []),
        'senior': ('detailed', 9, 'Python, Playwright, Pytest, GitHub Actions', [
            job('Senior SDET', 'August 2020', NOW, 'Python, Playwright, Pytest, GitHub Actions, Docker, Git',
                'test framework for a blood bank network in Playwright and Pytest; runs in GitHub Actions; flaky test clean-up; reviewed '
                'test code of 3 juniors',
                'Wrote a Playwright and Pytest framework for blood bank screens.', 'test runs in github actions', 'flaky test cleanup'),
            job('Test Engineer', 'June 2017', 'July 2020', 'Selenium, Java, TestNG',
                'regression tests of a cement dealer portal',
                'regression tests for dealer portal')], [])},
    'AWS Cloud Engineer': {
        'fresher': ('minimal', 0, 'AWS, Terraform, Linux', [], [
            project('Village Library Hosting', 'AWS, Terraform', 'EC2, S3, Linux, Git',
                    'hosted a library catalogue on EC2 with Terraform; nightly database copies to S3',
                    'ec2 setup in terraform')]),
        'mid': ('incomplete', 6, 'AWS, Terraform, Lambda, Python', [
            job('Cloud Engineer', 'January 2021', NOW, 'AWS, Terraform, Lambda, Python, CloudWatch, IAM, VPC, Git',
                'AWS accounts of a flower exporter; vm moves to EC2; Terraform for VPCs; Lambda that stops idle servers; IAM clean-up',
                'moved vms to aws ec2', 'terraform for vpcs', 'lambda to stop idle servers')], [])},
    'Data Analyst': {
        'junior': ('detailed', 2, 'SQL, Power BI, Excel', [
            job('Data Analyst', 'March 2024', NOW, 'SQL, Power BI, Excel, Google Analytics',
                'visitor and sales numbers of an online toy shop: google analytics reports, Power BI page for returns, SQL checks of orders',
                'google analytics reports for site visits', 'power bi page for returns', 'sql checks on orders')], []),
        'mid': ('minimal', 5, 'SQL, Tableau, Python', [
            job('Senior Analyst', 'May 2021', NOW, 'SQL, Tableau, Python, Pandas, Git',
                'claim delays of a crop insurer; Tableau dashboard for district offices; Python scripts to clean claim sheets')], [])},
    'Data Engineer': {
        'junior': ('incomplete', 2, 'Python, Airflow, dbt, BigQuery', [
            job('Data Engineer', 'June 2024', NOW, 'Python, Airflow, dbt, BigQuery, SQL, Git',
                'daily loads of a movie ticket seller; Airflow dags; dbt models for seat occupancy; failed load alerts',
                'airflow dags for daily loads', 'dbt models for seat occupancy')], []),
        'senior': ('detailed', 10, 'Python, Spark, Kafka, Azure Databricks', [
            job('Senior Data Engineer', 'September 2019', NOW, 'Python, Spark, Kafka, Azure Databricks, Delta Lake, SQL, Git',
                'smart meter data of a power utility: Kafka streams of readings, Spark jobs in Databricks, Delta tables, late reading rules; '
                'helped the platform team with cluster policies',
                'Built Spark jobs in Azure Databricks for smart meter readings.', 'kafka intake of meter readings',
                'rules for late readings', 'helped platform team with cluster policies'),
            job('ETL Developer', 'June 2016', 'August 2019', 'Informatica, Oracle, SQL',
                'Informatica mappings for a tyre maker',
                'informatica mappings for sales data')], [])},
    'Data Scientist': {
        'fresher': ('incomplete', 0, 'Python, Scikit-learn, Pandas', [], [
            project('Monsoon Onion Prices', 'Python, Scikit-learn', 'Pandas, Matplotlib, Jupyter Notebook',
                    'collected mandi prices; compared linear regression and random forest; plots of price swings',
                    'compared linear regression and random forest', 'plots of price swings')]),
        'senior': ('incomplete', 9, 'Python, XGBoost, SQL, MLflow', [
            job('Lead Data Scientist', 'February 2020', NOW, 'Python, XGBoost, SQL, MLflow, Docker, Git',
                'no-show scores for a dental clinic chain; XGBoost model; MLflow tracking; leads 3 scientists; monthly talks to clinic heads',
                'no show scores for appointments', 'model tracking in mlflow', 'leading 3 scientists'),
            job('Statistical Analyst', 'June 2017', 'January 2020', 'R, SQL, Excel',
                'survey weighting for a poll agency in R',
                'survey weighting in r')], [])},
    'DevOps Engineer': {
        'junior': ('minimal', 2, 'Docker, Jenkins, Linux', [
            job('Junior DevOps Engineer', 'January 2025', NOW, 'Docker, Jenkins, Linux, Bash, Git',
                'ci/cd pipeline in Jenkins for a seed company site; Docker images; log rotation scripts',
                'ci/cd pipeline for the site')], []),
        'mid': ('detailed', 5, 'Kubernetes, Argo CD, Terraform, AWS', [
            job('DevOps Engineer', 'October 2021', NOW, 'Kubernetes, Argo CD, Terraform, AWS, Helm, Prometheus, Grafana, Git',
                'platform of a hotel booking firm: argo cd rollouts, Helm charts, Terraform for EKS, Grafana dashboards, on-call',
                'argo cd rollouts for booking services', 'Created Helm charts for booking services.', 'terraform for eks clusters',
                'grafana dashboards for slos')], [])},
    '.NET Developer': {
        'mid': ('incomplete', 6, 'C#, ASP.NET Core, SQL Server, Angular', [
            job('Software Engineer', 'March 2020', NOW, 'C#, ASP.NET Core, SQL Server, Angular, Entity Framework Core, Git',
                'tender portal of a road builder: bid upload, deadline lock, bid comparison sheet; REST APIs; SQL tuning',
                'bid upload page', 'deadline lock for bids', 'tuned sql queries')], []),
        'fresher': ('detailed', 0, 'C#, ASP.NET Core, SQL Server', [], [
            project('Temple Donation Register', 'C#, ASP.NET Core, SQL Server', 'Entity Framework Core, Bootstrap, Git',
                    'records donations; prints a receipt; monthly total page; login for two clerks',
                    'Recorded donations with donor details.', 'receipt printing', 'monthly totals page')])},
    'Frontend Developer': {
        'junior': ('incomplete', 2, 'React.js, JavaScript, Tailwind CSS', [
            job('Frontend Developer', 'July 2024', NOW, 'React.js, JavaScript, Tailwind CSS, Git, Figma',
                'pages for a yoga class booking site; class calendar; Tailwind styles from Figma; form checks',
                'class calendar page', 'form checks on booking page')], []),
        'mid': ('detailed', 5, 'Vue.js, TypeScript, Vite, Cypress', [
            job('UI Engineer', 'November 2021', NOW, 'Vue.js, TypeScript, Vite, Cypress, Pinia, Git',
                'seller screens for a used tractor market: photo upload, price history chart, Cypress tests, Vite build move from Webpack',
                'photo upload for tractor listings', 'price history chart', 'cypress tests for seller screens',
                'moved the build from webpack to vite')], [])},
    'Full Stack Developer': {
        'fresher': ('incomplete', 0, 'React.js, Node.js, PostgreSQL', [], [
            project('Lost Pet Board', 'React.js, Node.js, PostgreSQL', 'Express.js, Git, Render',
                    'people post lost pets with a photo; search by area; node.js api; email to the owner when somebody replies',
                    'search by area', 'node.js api for posts', 'email to owner on reply')]),
        'senior': ('detailed', 9, 'Python, Django, React.js, AWS', [
            job('Senior Full Stack Developer', 'June 2019', NOW, 'Python, Django, React.js, AWS, PostgreSQL, Docker, Redis, Git',
                'court fee payment portal: Django APIs, React case search, Redis cache of case lists, Docker images on AWS; code reviews',
                'Developed Django APIs for court fee payments.', 'case search in react', 'redis cache for case lists', 'code reviews'),
            job('Web Developer', 'June 2017', 'May 2019', 'PHP, Laravel, MySQL',
                'Laravel site of a marriage hall',
                'hall booking pages in laravel')], [])},
    'Java Backend Developer': {
        'junior': ('detailed', 2, 'Java, Spring Boot, MySQL', [
            job('Backend Developer', 'May 2024', NOW, 'Java, Spring Boot, MySQL, JUnit, Git, Postman',
                'rest api of a parking lot operator: slot booking, exit charges, JUnit tests; assisted with the refund module',
                'rest api for slot booking', 'exit charge calculation', 'Assisted with the refund module.')], []),
        'mid': ('incomplete', 6, 'Java, Spring Boot, Kafka, Redis', [
            job('Senior Software Engineer', 'August 2020', NOW, 'Java, Spring Boot, Kafka, Redis, PostgreSQL, Docker, Git',
                'seat allocation service of an exam body; Kafka events for results; Redis locks; batch letters',
                'seat allocation service', 'kafka events for results', 'redis locks')], [])},
    'MERN Stack Developer': {
        'fresher': ('minimal', 0, 'MongoDB, Express.js, React.js, Node.js', [], [
            project('Plant Swap', 'MongoDB, Express.js, React.js, Node.js', 'Mongoose, JWT, Git',
                    'neighbours list plants to swap; swap requests; JWT login',
                    'swap requests between neighbours')]),
        'mid': ('incomplete', 4, 'React.js, Node.js, MongoDB, Socket.IO', [
            job('Full Stack Developer', 'September 2022', NOW, 'React.js, Node.js, MongoDB, Socket.IO, Express.js, Docker, Git',
                'live auction site for old coins: bid updates over Socket.IO, seller pages, bid history; fixed slow queries',
                'live bid updates with socket.io', 'bid history page', 'fixed slow queries')], [])},
    'Python Backend Developer': {
        'junior': ('minimal', 1, 'Python, FastAPI, PostgreSQL', [
            job('Python Developer', 'October 2025', NOW, 'Python, FastAPI, PostgreSQL, Git',
                'APIs for a tailoring shop chain: measurements, order dates',
                'order date apis')], []),
        'mid': ('detailed', 5, 'Python, Flask, Celery, RabbitMQ', [
            job('Backend Engineer', 'December 2021', NOW, 'Python, Flask, Celery, RabbitMQ, PostgreSQL, Docker, Git',
                'marks upload backend of a university: csv upload, Celery jobs for grade sheets, RabbitMQ queue, pdf mark sheets',
                'csv upload of marks', 'Implemented Celery jobs for grade sheets.', 'pdf mark sheets', 'rabbitmq queue setup')], [])},
}


if __name__ == '__main__':
    fourth.write_people(HERE, PEOPLE, ('Asha', 'Kabir', 'Leela', 'Farhan'), 'unseen13', 5)
