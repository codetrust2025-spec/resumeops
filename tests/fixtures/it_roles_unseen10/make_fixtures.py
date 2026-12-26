"""A tenth set: 26 fictional IT candidates, 13 designations at two levels each, never used to develop ResumeOps.

Written and committed before the first run on them (26 December 2026), because the first resumes of the ninth set showed that a noun
could still become a verb in two rules, which were then closed for every word. ``did`` is everything the person really did; what
they type is what people type: notes, small letters, "&", a missing full stop. The simulated person ticks no line with a
particular they never told (claim_judge.untold). All people, employers and contacts are invented. Its resumes were read on
26 December 2026 and what they showed was corrected, so this set is no longer unseen; the eleventh is. Run again after editing."""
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
        'junior': ('detailed', 2, 'Kotlin, Firebase, Retrofit', [
            job('App Developer', 'June 2024', NOW, 'Kotlin, Firebase, Retrofit, Room, Glide, Git, Jetpack Compose',
                'tea garden worker app: attendance by photo, weight of leaves per picker, wage slip view; works in fields without network and sends later; fixes from field '
                'visits; Firebase test releases for supervisors',
                'attendance by photo for tea garden workers', 'wage slip screen', 'offline entries that sync later', 'fixes after field visits')], []),
        'senior': ('incomplete', 9, 'Kotlin, Java, Compose, CI/CD', [
            job('Lead Android Developer', 'February 2020', NOW, 'Kotlin, Java, Jetpack Compose, Hilt, Coroutines, GitHub Actions, JUnit, Git, Room',
                'ferry and metro pass app; split of one big module into feature modules; release checklist and staged rollout; code reviews; helps two juniors; card reading '
                'over NFC',
                'split of one big module into 9', 'staged rollouts on Play Store', 'pass top up over NFC'),
            job('Android Developer', 'July 2016', 'January 2020', 'Java, SQLite, Volley, Git',
                'stock count app for a shoe chain in Java; barcode scans kept in SQLite; upload at night',
                'stock count app for a shoe chain')], [])},
    'Automation Tester': {
        'fresher': ('minimal', 0, 'Selenium, Java, TestNG', [], [
            project('Train Ticket Page Tests', 'Selenium, Java, TestNG', 'Git, Maven, HTML',
                    'tests of a practice ticket site: search, seat choice, wrong card numbers; page objects; TestNG groups; HTML report')]),
        'mid': ('detailed', 6, 'Playwright, TypeScript, Postman, Jenkins', [
            job('Senior QA Engineer', 'August 2020', NOW, 'Playwright, TypeScript, Postman, Jenkins, SQL, Docker, Git, Jira',
                'tests of an insurance renewal portal in Playwright; reset of test data by SQL before each run; Jenkins job on every merge; cut run time from 50 to 18 minutes by '
                'parallel runs; bug triage with product people',
                'renewal journeys in Playwright', 'test data reset before each run', 'run time down from 50 to 18 minutes', 'bug triage with product owners')], [])},
    'AWS Cloud Engineer': {
        'junior': ('incomplete', 2, 'AWS, Terraform, Python', [
            job('Junior Cloud Engineer', 'May 2024', NOW, 'AWS, Terraform, Python, Lambda, S3, CloudWatch, IAM, Git',
                'tags for all resources of a media firm; Lambda that stops test servers at night; Terraform changes under review; S3 access logs; alarms on full disks',
                'stopping test servers at night with Lambda', 'resource tags across accounts')], []),
        'senior': ('detailed', 11, 'AWS, Kubernetes, Terraform, Networking', [
            job('Cloud Architect', 'October 2018', NOW, 'AWS, Kubernetes, Terraform, EKS, Transit Gateway, Direct Connect, CloudTrail, IAM, Git, Python',
                'moved 70 apps of a steel maker to AWS in waves; hub network with Transit Gateway; landing zone rules; EKS platform; monthly design board; coached five engineers',
                'moved 70 apps to AWS in waves', 'hub network with Transit Gateway', 'guardrails for new accounts', 'monthly design board', 'coached five engineers'),
            job('Network Engineer', 'June 2014', 'September 2018', 'Cisco, Linux, VPN, Firewalls',
                'branch links and firewalls of a bank; VPN for ATMs; night change windows',
                'branch links & firewalls for a bank')], [])},
    'Data Analyst': {
        'fresher': ('incomplete', 0, 'Python, Pandas, Excel', [], [
            project('City Bus Delay Study', 'Python, Pandas, Excel', 'Matplotlib, Git, Jupyter',
                    'delay records of 40 bus stops written down by hand over a month; Pandas cleaning; average delay by hour and stop; Matplotlib charts; one page for the bus office',
                    'delay by hour and stop')]),
        'mid': ('minimal', 5, 'SQL, Tableau, Python, BigQuery', [
            job('Business Analyst', 'March 2021', NOW, 'SQL, Tableau, Python, BigQuery, Google Sheets, Git',
                'tracks repeat orders of a pet food seller; Tableau pages for buyers and stock; BigQuery scheduled queries; coupon test readouts; Python script for cohort '
                'tables')], [])},
    'Data Engineer': {
        'fresher': ('detailed', 0, 'Python, SQL, Airflow', [], [
            project('River Level Feed', 'Python, SQL, Airflow', 'PostgreSQL, Docker, Git',
                    'pulls river levels from a public site every hour; Airflow DAG with retries; checks for missing hours; PostgreSQL table per river; Docker Compose; simple page of '
                    'highest levels',
                    'hourly pull of river levels', 'missing hours are flagged', 'Airflow DAG with retries')]),
        'mid': ('incomplete', 6, 'Python, Spark, Snowflake, dbt', [
            job('Senior Data Engineer', 'January 2020', NOW, 'Python, Spark, Snowflake, dbt, Airflow, AWS, Git, SQL',
                'claims and policy feeds of a health insurer; Spark jobs on EMR; dbt models with tests and docs; masking of names; late file alerts; reload of a bad month',
                'claims & policy feeds into Snowflake', 'masking of patient names', 'late file alerts')], [])},
    'Data Scientist': {
        'fresher': ('incomplete', 0, 'Python, Scikit-learn, NLTK', [], [
            project('Complaint Sorter', 'Python, Scikit-learn, NLTK', 'Pandas, Flask, Git',
                    'sorts complaints to a housing society into plumbing, power, lifts and noise; labels by hand for 900 complaints; TF-IDF and logistic regression; Flask page to try it',
                    'sorts society complaints into four types')]),
        'senior': ('detailed', 9, 'Python, LightGBM, SQL, AWS', [
            job('Senior Data Scientist', 'June 2019', NOW, 'Python, LightGBM, SQL, AWS, SageMaker, Airflow, SHAP, Git, Pandas',
                'demand forecast for a dairy by route and day; price test design; SHAP notes for sales heads; weekly retrain in Airflow; reviews models of two colleagues',
                'milk demand forecast by route', 'price test design', 'SHAP notes for sales heads', 'weekly retrain in Airflow'),
            job('Data Analyst', 'July 2016', 'May 2019', 'SQL, R, Excel, Tableau',
                'survey analysis for a tourism board in R; Tableau maps',
                'survey analysis in R')], [])},
    'DevOps Engineer': {
        'junior': ('detailed', 2, 'Docker, Kubernetes, GitLab CI', [
            job('DevOps Engineer', 'July 2024', NOW, 'Docker, Kubernetes, GitLab CI, Helm, Grafana, Linux, Git, Bash',
                'smaller images for six services; GitLab CI jobs for build and scan; Helm values per environment; Grafana boards; answers build questions of developers; expired '
                'certificate alerts',
                'smaller docker images for 6 services', 'build and scan jobs in GitLab CI', 'certificate expiry alerts', 'help for developers on build issues')], []),
        'mid': ('incomplete', 5, 'Azure, Terraform, AKS, Python', [
            job('Cloud DevOps Engineer', 'April 2021', NOW, 'Azure, Terraform, AKS, Python, Azure DevOps, Key Vault, Prometheus, Git, Helm',
                'AKS clusters for a tax filing service; Terraform state per team; Key Vault secrets; load drills before filing season; Python clean up of old images; on call',
                'load drills before the filing season', 'secrets in Key Vault', 'clean up of old images')], [])},
    '.NET Developer': {
        'junior': ('minimal', 2, 'C#, ASP.NET Core, Angular', [
            job('Software Developer', 'June 2024', NOW, 'C#, ASP.NET Core, Angular, SQL Server, Entity Framework, Git',
                'gate pass module for a port office; Angular forms; Entity Framework queries; PDF passes with QR; bug fixes')], []),
        'senior': ('incomplete', 10, 'C#, .NET, Azure, Microservices', [
            job('Technical Lead', 'September 2018', NOW, 'C#, .NET, Azure, Service Bus, SQL Server, Docker, Redis, Azure DevOps, Git, xUnit',
                'claims handling platform of an insurer in .NET services; Service Bus messages; move from a single web app; API versioning; design and code reviews; leads six',
                'claims handling services in .NET', 'move away from one big web app', 'leading a team of 6'),
            job('Software Developer', 'June 2015', 'August 2018', 'C#, WPF, SQL Server',
                'billing desktop tool for clinics in WPF; print layouts; SQL Server backups',
                'billing desktop tool for clinics')], [])},
    'Frontend Developer': {
        'fresher': ('incomplete', 0, 'React.js, CSS, JavaScript', [], [
            project('Neighbourhood Garage Sale', 'React.js, CSS, JavaScript', 'Vite, Git, HTML',
                    'list of garage sales with filter by street; favourites kept in the browser; map link; mobile layout; form with checks',
                    'favourites stay after closing the browser')]),
        'mid': ('detailed', 5, 'Angular, TypeScript, SCSS, Jest', [
            job('Frontend Engineer', 'May 2021', NOW, 'Angular, TypeScript, SCSS, Jest, RxJS, Storybook, Git, Figma',
                'visitor desk screens of a hospital group; print of visitor tags; shared form controls; screen reader fixes; Jest tests; page weight cut from 3 MB to 900 KB',
                'visitor desk screens for hospitals', 'print of visitor tags', 'shared form controls in Storybook', 'page weight cut from 3 MB to 900 KB')], [])},
    'Full Stack Developer': {
        'junior': ('incomplete', 2, 'Node.js, React.js, MongoDB', [
            job('Full Stack Developer', 'April 2024', NOW, 'Node.js, React.js, MongoDB, Express.js, Redux, Git, Jest',
                'parts of a driving school site: slot booking, instructor notes, fee receipts by mail; Express routes; React forms; Jest tests of slot clashes',
                'slot booking for a driving school', 'fee receipts by mail')], []),
        'senior': ('detailed', 10, 'Java, Spring Boot, React.js, AWS', [
            job('Principal Engineer', 'December 2018', NOW, 'Java, Spring Boot, React.js, AWS, PostgreSQL, Kafka, Docker, Terraform, Git, JUnit',
                'grain auction platform; bid engine in Spring Boot with Kafka events; React screens for traders; PostgreSQL tuning before harvest; hires and guides developers; '
                'incident reviews',
                'bid engine with Kafka events', 'trader screens in React', 'postgres tuning before harvest', 'hiring and guiding developers', 'incident reviews'),
            job('Software Engineer', 'June 2015', 'November 2018', 'PHP, Laravel, MySQL, jQuery',
                'orders and returns of a book shop in Laravel; courier labels',
                'orders and returns for a book shop in Laravel')], [])},
    'Java Developer': {
        'fresher': ('minimal', 0, 'Java, Spring Boot, PostgreSQL', [], [
            project('Blood Bank Finder', 'Java, Spring Boot, PostgreSQL', 'Maven, Git, JUnit',
                    'finds blood banks with a group in stock near a pin code; Spring Boot REST; PostgreSQL tables; stock change log; JUnit tests')]),
        'senior': ('detailed', 11, 'Java, Spring Boot, Kafka, Oracle', [
            job('Solution Lead', 'May 2017', NOW, 'Java, Spring Boot, Kafka, Oracle, Redis, Docker, Jenkins, JUnit, Git',
                'cheque clearing system of a bank; Kafka between scan and clearing; Oracle batch windows shortened; retry rules; audits with the risk team; mentors three',
                'cheque clearing flow with Kafka', 'shorter batch windows on Oracle', 'retry rules for failed cheques', 'audits with the risk team', 'mentoring three juniors'),
            job('Java Developer', 'July 2013', 'April 2017', 'Java, Struts, Oracle, SVN',
                'locker and deposit screens of a cooperative bank in Struts; Oracle reports',
                'deposit screens in Struts')], [])},
    'MERN Stack Developer': {
        'junior': ('detailed', 2, 'React.js, Express.js, MongoDB', [
            job('Web Developer', 'May 2024', NOW, 'React.js, Express.js, MongoDB, Node.js, JWT, Git, Socket.IO',
                'catering order site: menu builder, order board with live status over Socket.IO, monthly bill per office; JWT roles; Mongo indexes',
                'menu builder for caterers', 'order board with live status', 'monthly bills per office')], []),
        'senior': ('incomplete', 8, 'Node.js, React.js, MongoDB, Kubernetes', [
            job('Lead Developer', 'July 2020', NOW, 'Node.js, React.js, MongoDB, Kubernetes, GraphQL, Redis, TypeScript, Docker, Git, Jest',
                'job board for nurses; GraphQL gateway; search with filters; Redis cache of listings; upgrade of Mongo across two major versions; reviews; hires',
                'GraphQL gateway for a nurse job board', 'mongo upgrade over two major versions'),
            job('Web Developer', 'June 2017', 'June 2020', 'JavaScript, Node.js, MySQL, Vue.js',
                'tour package site in Vue and Node; enquiry forms; MySQL queries',
                'tour package pages in Vue')], [])},
    'Python Backend Developer': {
        'fresher': ('detailed', 0, 'Python, FastAPI, SQLite', [], [
            project('Mess Bill Splitter', 'Python, FastAPI, SQLite', 'Pytest, Git, HTML',
                    'hostel friends add shared costs and see who owes whom; settles with fewest payments; FastAPI routes; SQLite tables; Pytest tests of the sums',
                    'who owes whom after each expense', 'settle up with the fewest payments', 'tests for the sums')]),
        'mid': ('incomplete', 5, 'Python, Django, Redis, PostgreSQL', [
            job('Senior Python Developer', 'February 2021', NOW, 'Python, Django, Redis, PostgreSQL, Celery, Docker, Pytest, Git, AWS',
                'parking permit system of a town; permit renewals with reminders by Celery; address checks against the town list; Redis locks on double payments; PostgreSQL '
                'reports; Pytest',
                'permit renewals with reminders', 'address checks against the town list', 'locks against double payments')], [])},
}


if __name__ == '__main__':
    # The fourth set's writer adds the truth of every job and project (``did``) to the files of the first set's writer.
    fourth.write_people(HERE, PEOPLE, ('Zoya', 'Harish', 'Mina', 'Joseph'), 'unseen10', 1)
