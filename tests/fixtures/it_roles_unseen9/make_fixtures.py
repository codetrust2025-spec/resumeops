"""A ninth set: 26 fictional IT candidates, 13 designations at two levels each, never used to develop ResumeOps.

Written and committed before the first run on them (26 December 2026), because the resumes of the eighth set were read and the
rule for words that are both a verb and a name was turned round after that. ``did`` is everything the person really did; what
they type is what people type: notes, small letters, "&", a missing full stop. The simulated person ticks no line with a
particular they never told (claim_judge.untold). All people, employers and contacts are invented. Its resumes were read on
26 December 2026 and the wording rules were closed for every word that is also a noun, so this set is no longer unseen; the tenth is.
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
        'fresher': ('minimal', 0, 'Kotlin, Room, XML', [], [
            project('Plant Watering Diary', 'Kotlin, Room, XML', 'Git, WorkManager, Material Design',
                    'keeps a list of house plants with watering days; Room tables for plants and waterings; WorkManager reminder every morning; photo of each plant; dark theme')]),
        'mid': ('incomplete', 5, 'Kotlin, Jetpack Compose, Retrofit, Firebase', [
            job('Android Engineer', 'April 2021', NOW, 'Kotlin, Jetpack Compose, Retrofit, Firebase, Coroutines, Hilt, Room, Git, JUnit',
                'milk delivery app for customers and delivery staff; skip a day screen; route list for staff that works offline; push messages for changed orders; moved '
                'old XML screens to Compose; unit tests of view models',
                'skip a day screen for milk customers', 'delivery route list for staff', 'moving old screens to Compose')], [])},
    'Automation Tester': {
        'junior': ('detailed', 2, 'Cypress, JavaScript, Postman', [
            job('QA Engineer', 'March 2024', NOW, 'Cypress, JavaScript, Postman, Git, Jira, GitHub Actions',
                'Cypress tests of a hostel booking site; Postman collections for payment APIs; bug reports with steps and videos; suite runs in GitHub Actions at night; '
                'mocked payment failures',
                'booking and cancellation tests in Cypress', 'payment API collection in Postman', 'bug reports with steps & videos')], []),
        'senior': ('incomplete', 9, 'Selenium, Java, Appium, Jenkins', [
            job('Test Lead', 'July 2020', NOW, 'Selenium, Java, Appium, Jenkins, TestNG, Rest Assured, Docker, Git, SQL',
                'test automation of a pension portal and its phone app; Appium runs on a device farm; Selenium grid in Docker; release sign off; mentors four testers; '
                'SQL checks of pension figures',
                'device farm runs with Appium', 'release sign off for the pension portal', 'mentors 4 testers'),
            job('Test Engineer', 'June 2016', 'June 2020', 'Selenium, Java, TestNG, SQL',
                'regression suite of a courier tracking site in Selenium; test data scripts in SQL',
                'regression suite for courier tracking')], [])},
    'AWS Cloud Engineer': {
        'fresher': ('detailed', 0, 'AWS, Python, Docker', [], [
            project('College Notice Board', 'AWS, Python, Docker', 'EC2, S3, IAM, Git',
                    'notice board of a college on one EC2 server in Docker; PDFs of notices in S3; IAM role instead of keys; Python upload script; billing alarm',
                    'Runs in Docker on EC2', 'notices kept in S3', 'billing alarm at a set limit')]),
        'mid': ('minimal', 6, 'AWS, Terraform, EKS, Jenkins', [
            job('Cloud Engineer', 'February 2020', NOW, 'AWS, Terraform, EKS, Jenkins, CloudWatch, IAM, RDS, Helm, Git, Python',
                'runs the cloud side of a toll payment service; Terraform modules for networks and databases; EKS upgrades; Helm charts; alarms with runbooks; monthly cost '
                'review with finance')], [])},
    'Data Analyst': {
        'junior': ('incomplete', 1, 'Excel, SQL, Looker Studio', [
            job('MIS Executive', 'January 2025', NOW, 'Excel, SQL, Looker Studio, Google Sheets',
                'daily sheet of spare part sales for a tractor dealer; SQL pulls from the billing system; Looker Studio page for branch heads; cleans part codes',
                'daily sales sheet for branch heads', 'part code clean up')], []),
        'senior': ('detailed', 8, 'SQL, Power BI, Python, Azure', [
            job('Lead Data Analyst', 'October 2020', NOW, 'SQL, Power BI, Python, Azure, DAX, Azure Data Factory, Git, Excel',
                'fuel theft reports for a bus operator in Power BI; row level access per depot; Python checks of fuel sensor gaps; Data Factory loads; trains depot staff '
                'on the reports; two analysts report to them',
                'fuel theft reports per depot', 'access rules per depot in Power BI', 'training depot staff on reports', 'sensor gap checks in Python'),
            job('Data Analyst', 'May 2017', 'September 2020', 'SQL, Excel, Tableau',
                'exam result analysis for a test centre; Tableau charts; SQL queries for query requests',
                'exam result charts in Tableau')], [])},
    'Data Engineer': {
        'junior': ('minimal', 2, 'Python, SQL, Snowflake', [
            job('Data Engineer', 'August 2024', NOW, 'Python, SQL, Snowflake, dbt, Airflow, Git',
                'loads ferry ticket sales into Snowflake with Python; dbt models with tests; Airflow schedule; fixes failed loads')], []),
        'senior': ('incomplete', 10, 'Spark, Python, Kafka, Azure', [
            job('Principal Data Engineer', 'March 2019', NOW, 'Spark, Python, Kafka, Azure, Databricks, Delta Lake, Airflow, Git, Terraform',
                'meter event platform of a water board; Kafka topics per region; Spark jobs in Databricks; Delta tables with history; replay of lost events; design notes and '
                'reviews; leads three engineers',
                'water meter events with Kafka & Spark', 'replay of lost events', 'design notes for new feeds'),
            job('ETL Developer', 'June 2015', 'February 2019', 'SQL, Informatica, Oracle, Unix',
                'Informatica mappings for a seed company; Oracle procedures; Unix file checks',
                'informatica mappings for seed sales')], [])},
    'Data Scientist': {
        'junior': ('incomplete', 2, 'Python, Pandas, XGBoost', [
            job('Junior Data Scientist', 'May 2024', NOW, 'Python, Pandas, XGBoost, Scikit-learn, SQL, Matplotlib, Git',
                'late rent model for a flat rental firm; features from payment history; SHAP charts for managers; monthly score file; notebook reviews',
                'late rent model with XGBoost', 'monthly score file for the rent team')], []),
        'mid': ('detailed', 6, 'Python, TensorFlow, OpenCV, Docker', [
            job('Data Scientist', 'September 2020', NOW, 'Python, TensorFlow, OpenCV, Docker, FastAPI, Pandas, MLflow, Git',
                'grading of mango photos by size and spots; labelling guide for farm staff; model served with FastAPI in Docker; false grade review every week; MLflow runs',
                'mango grading from photos', 'labelling guide for farm staff', 'model API in Docker', 'weekly review of wrong grades')], [])},
    'DevOps Engineer': {
        'fresher': ('minimal', 0, 'Docker, GitHub Actions, Linux', [], [
            project('Blog on a Home Server', 'Docker, GitHub Actions, Linux', 'Nginx, Git, Bash',
                    'own blog on an old laptop with Linux; Docker Compose; GitHub Actions builds the image and deploys over SSH; Nginx with HTTPS; Bash backup script')]),
        'senior': ('detailed', 9, 'Kubernetes, AWS, Terraform, GitLab CI', [
            job('Platform Engineer', 'November 2019', NOW, 'Kubernetes, AWS, Terraform, GitLab CI, Helm, Prometheus, Grafana, Python, Git',
                'platform of a hotel booking group; GitLab CI templates used by 14 teams; Kubernetes upgrades; Prometheus alerts; on call rota; onboarding guide for '
                'new teams; reviews Terraform changes',
                'GitLab CI templates for 14 teams', 'cluster upgrades every quarter', 'on call rota & runbooks', 'onboarding guide for new teams'),
            job('Linux Administrator', 'July 2016', 'October 2019', 'Linux, Bash, Nagios, Apache',
                'patches and backups of 60 Linux servers; Apache sites; user accounts',
                'patching and backups for 60 Linux servers')], [])},
    '.NET Developer': {
        'fresher': ('detailed', 0, 'C#, ASP.NET Core, Entity Framework', [], [
            project('Library Seat Finder', 'C#, ASP.NET Core, Entity Framework', 'SQL Server, HTML, Git, Bootstrap',
                    'students see free seats and hold one for an hour; admin adds floors and seats; Entity Framework tables; login with roles; hold ends by itself',
                    'Students can hold a seat for one hour', 'admin page for floors & seats', 'login with roles')]),
        'mid': ('incomplete', 5, 'C#, .NET, React.js, SQL Server', [
            job('Software Engineer', 'January 2021', NOW, 'C#, .NET, React.js, SQL Server, Entity Framework, Azure DevOps, Git, xUnit',
                'warranty claim system of a fan maker; claim APIs in .NET; React screens for service centres; stored procedures tuned; xUnit tests; releases in Azure DevOps',
                'warranty claim APIs', 'service centre screens in React', 'tuning slow stored procedures')], [])},
    'Frontend Developer': {
        'junior': ('minimal', 2, 'Vue.js, JavaScript, CSS', [
            job('Frontend Developer', 'June 2024', NOW, 'Vue.js, JavaScript, CSS, Vuex, Git, Jest',
                'seat choice and payment pages of a cinema site in Vue; fixes layout on small phones; Jest tests of price sums')], []),
        'senior': ('detailed', 10, 'React.js, TypeScript, GraphQL, Webpack', [
            job('Lead Frontend Engineer', 'August 2019', NOW, 'React.js, TypeScript, GraphQL, Webpack, Storybook, Jest, Git, CSS',
                'trade desk screens for a grain exchange; shared component library in Storybook; bundle split by route; accessibility fixes after an audit; interviews and '
                'mentoring',
                'trade desk screens in React', 'component library in Storybook', 'bundle size cut by route splitting', 'accessibility fixes after an audit'),
            job('UI Developer', 'June 2015', 'July 2019', 'JavaScript, jQuery, HTML, CSS',
                'pages of a matrimony site with jQuery; mail templates; print styles',
                'search and profile pages for a matrimony site')], [])},
    'Full Stack Developer': {
        'fresher': ('incomplete', 0, 'React.js, Express.js, PostgreSQL', [], [
            project('Lost and Found Desk', 'React.js, Express.js, PostgreSQL', 'Node.js, Git, JWT, HTML',
                    'college desk where people post lost and found things with photos; Express routes; PostgreSQL tables; JWT login; claim request with a short proof',
                    'post lost and found items with photos')]),
        'mid': ('detailed', 5, 'React.js, Python, Django, PostgreSQL', [
            job('Full Stack Engineer', 'March 2021', NOW, 'React.js, Python, Django, PostgreSQL, Celery, Redis, Docker, Git, Pytest',
                'tender portal of a city office; bid upload with deadline lock; Django admin for officers; Celery mails; React tables with filters; moved nightly scripts to '
                'Celery; Pytest tests of the deadline lock',
                'bid upload with a deadline lock', 'tender search with filters', 'night scripts moved to Celery', 'mails on tender changes')], [])},
    'Java Developer': {
        'junior': ('incomplete', 2, 'Java, Spring Boot, Oracle', [
            job('Associate Software Engineer', 'July 2024', NOW, 'Java, Spring Boot, Oracle, JUnit, Maven, Git, Jenkins',
                'locker rent module of a bank; rent due job at night; receipts as PDF; JUnit tests; fixes from user testing',
                'locker rent module', 'rent due job every night', 'fixes from user testing')], []),
        'mid': ('minimal', 6, 'Java, Spring Boot, AWS, MySQL', [
            job('Senior Software Engineer', 'December 2020', NOW, 'Java, Spring Boot, AWS, MySQL, SQS, Redis, Docker, JUnit, Git',
                'refund service of a train food company; SQS queue for refund requests; idempotent calls to the bank; Redis for sessions; MySQL schema changes; JUnit and '
                'Mockito tests; on call one week a month')], [])},
    'MERN Stack Developer': {
        'fresher': ('detailed', 0, 'MongoDB, Express.js, React.js, Node.js', [], [
            project('Recipe Swap', 'MongoDB, Express.js, React.js, Node.js', 'Git, JWT, Bootstrap',
                    'people post recipes and save those of others; search by what is in the fridge; JWT login; MongoDB text index; React forms with checks',
                    'Search recipes by what is in the fridge', 'save recipes of others', 'JWT login')]),
        'mid': ('incomplete', 5, 'React.js, Node.js, MongoDB, TypeScript', [
            job('MERN Developer', 'May 2021', NOW, 'React.js, Node.js, MongoDB, TypeScript, Express.js, Redux, Jest, Git, Docker',
                'crew rota tool of an airline caterer; drag and drop board; clash warnings; MongoDB change streams for live updates; Jest tests; monthly export to Excel',
                'drag and drop rota board', 'clash warnings on the rota', 'monthly export to excel')], [])},
    'Python Backend Developer': {
        'junior': ('minimal', 2, 'Python, Django, MySQL', [
            job('Python Developer', 'April 2024', NOW, 'Python, Django, MySQL, Django REST Framework, Git, Celery',
                'donor and receipt APIs of a trust with Django REST Framework; Celery job that mails yearly receipts; MySQL report queries')], []),
        'senior': ('detailed', 9, 'Python, FastAPI, PostgreSQL, AWS', [
            job('Staff Engineer', 'February 2020', NOW, 'Python, FastAPI, PostgreSQL, AWS, Redis, Kafka, Docker, Pytest, Git, Terraform',
                'price quote engine of a freight broker in FastAPI; rate card import; quote cache in Redis; Kafka events for accepted quotes; load tests before peak season; '
                'design reviews; guides three developers',
                'quote engine for a freight broker', 'rate card import', 'load tests before peak season', 'guiding 3 developers'),
            job('Software Developer', 'June 2016', 'January 2020', 'Python, Flask, MySQL',
                'attendance APIs for a factory in Flask; shift reports; device sync over HTTP',
                'attendance APIs & shift reports for a factory')], [])},
}


if __name__ == '__main__':
    # The fourth set's writer adds the truth of every job and project (``did``) to the files of the first set's writer.
    fourth.write_people(HERE, PEOPLE, ('Nafisa', 'Gopal', 'Tara', 'Imran'), 'unseen9', 9)
