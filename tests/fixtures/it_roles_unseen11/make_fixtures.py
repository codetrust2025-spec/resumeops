"""An eleventh set: 26 fictional IT candidates, 13 designations at two levels each, never used to develop ResumeOps.

Written and committed before the first run on them (26 December 2026), after two joined words ("build and scan jobs"), things named
after people ("friend requests") and typed lines that end with a number were closed as sources of a wrong meaning; the tenth set had
shown them. ``did`` is everything the person really did; what they type is what people type: notes, small letters, "&", a missing
full stop. The simulated person ticks no line with a particular they never told (claim_judge.untold). All people, employers and
contacts are invented. Do not tune the product on them. Run again after editing."""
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
        'mid': ('incomplete', 5, 'Kotlin, Compose, Room, Retrofit', [
            job('Android Engineer', 'June 2021', NOW, 'Kotlin, Jetpack Compose, Room, Retrofit, Hilt, WorkManager, Git, Firebase',
                'electricity bill app for a state board: meter photo upload, bill history, complaint form, pay through UPI; moved old XML screens to Compose; WorkManager for late uploads; '
                'Crashlytics checks each morning',
                'meter photo upload', 'old xml screens moved to Compose', 'late uploads with WorkManager')], []),
        'fresher': ('detailed', 0, 'Java, SQLite, XML', [], [
            project('Hostel Laundry Slots', 'Java, SQLite, XML', 'Git, Android Studio',
                    'students pick a washing machine slot; warden sees the day list; reminder ten minutes before; SQLite storage; simple XML screens',
                    'pick a free machine and time', 'day list for the warden', 'reminder ten minutes before the slot')])},
    'Automation Tester': {
        'junior': ('incomplete', 2, 'Selenium, Python, Pytest', [
            job('QA Engineer', 'May 2024', NOW, 'Selenium, Python, Pytest, Postman, Jenkins, Git, Jira',
                'checks of a hospital billing site: claims, discounts, receipts; Pytest with fixtures; Jenkins run every night; bug notes with screenshots; helped the manual testers',
                'claims and discounts checks', 'nightly run in Jenkins')], []),
        'senior': ('detailed', 9, 'Java, Selenium, REST Assured, Kubernetes', [
            job('Test Architect', 'March 2019', NOW, 'Java, Selenium, REST Assured, Kubernetes, Jenkins, Docker, Git, TestNG, Grafana',
                'test approach for a stock broking firm; Selenium grid on Kubernetes; API pack in REST Assured; flaky test board in Grafana; hiring talks; training of new testers',
                'selenium grid on Kubernetes', 'API pack in REST Assured', 'flaky test board in Grafana', 'training of new testers', 'test approach for trading screens'),
            job('Software Tester', 'July 2016', 'February 2019', 'Manual Testing, SQL, Jira',
                'manual tests of a railway catering site; SQL checks of orders',
                'manual tests for railway catering')], [])},
    'AWS Cloud Engineer': {
        'mid': ('detailed', 6, 'AWS, CloudFormation, Python, Linux', [
            job('Cloud Engineer', 'August 2020', NOW, 'AWS, CloudFormation, Python, Linux, EC2, RDS, S3, CloudWatch, IAM, Git',
                'runs AWS for a chain of diagnostic labs; report images in S3 with lifecycle to Glacier; RDS restores tested each quarter; CloudFormation for lab sites; access reviews; '
                'cost talks with finance; on call',
                'lab report images in S3 with lifecycle rules', 'RDS restores tested each quarter', 'new lab sites by CloudFormation', 'access reviews twice a year',
                'monthly cost talks with finance')], []),
        'fresher': ('minimal', 0, 'AWS, Python, Linux', [], [
            project('Lost and Found Board', 'AWS, Python, Lambda', 'S3, DynamoDB, Git',
                    'college lost and found page on S3; Lambda API in Python; DynamoDB items with expiry; photo upload')])},
    'Data Analyst': {
        'junior': ('detailed', 2, 'SQL, Power BI, Excel', [
            job('Data Analyst', 'June 2024', NOW, 'SQL, Power BI, Excel, Python, SharePoint, DAX',
                'numbers for a gym chain: member renewals, trainer hours, class attendance; Power BI pages per branch; removal of double entries; short notes for branch heads',
                'member renewals by branch', 'trainer hours vs classes held', 'double entries removed from member lists', 'short notes for branch heads')], []),
        'senior': ('incomplete', 10, 'SQL, Tableau, R, Snowflake', [
            job('Principal Analyst', 'January 2019', NOW, 'SQL, Tableau, R, Snowflake, dbt, Git, Python',
                'pricing and stock analysis for a paint maker; Tableau workbooks for dealers; R forecasts of paint demand; metric definitions; guides 3 analysts; dealer survey',
                'paint demand forecasts in R', 'dealer workbooks in Tableau', 'one list of metric definitions'),
            job('Reporting Analyst', 'July 2015', 'December 2018', 'Excel, SQL, VBA',
                'monthly reports of a courier firm with Excel macros; late delivery lists',
                'late delivery lists')], [])},
    'Data Engineer': {
        'junior': ('incomplete', 2, 'Python, SQL, Azure Data Factory', [
            job('Data Engineer', 'July 2024', NOW, 'Python, SQL, Azure Data Factory, Azure SQL, Databricks, Git',
                'copies of sales files from 60 petrol pumps by Data Factory; Databricks notebooks for clean up; row counts; mails on failed copies; documentation of columns',
                'daily file copies from 60 petrol pumps', 'row counts after each load')], []),
        'senior': ('detailed', 11, 'Scala, Spark, Kafka, AWS', [
            job('Data Platform Lead', 'May 2018', NOW, 'Scala, Spark, Kafka, AWS, EMR, Glue, Terraform, Airflow, Git, Python',
                'platform for a toll road operator: toll events from Kafka to S3 in Spark; Glue catalog; replay after outages; cluster sizing; rules for private data; leads five engineers',
                'toll events from Kafka to S3', 'replay after outages', 'cluster sizing for holiday traffic', 'masking rules for number plates', 'leading 5 engineers'),
            job('ETL Developer', 'June 2014', 'April 2018', 'Informatica, Oracle, SQL, Unix',
                'Informatica maps for a bank ledger; Unix wrapper scripts',
                'informatica maps for ledgers')], [])},
    'Data Scientist': {
        'mid': ('detailed', 5, 'Python, PyTorch, OpenCV, Docker', [
            job('Computer Vision Engineer', 'April 2021', NOW, 'Python, PyTorch, OpenCV, Docker, FastAPI, Git, MLflow, NumPy',
                'finds cracks in tile photos on a factory line; labels with two people; training in PyTorch; MLflow runs; FastAPI endpoint; false alarm review with the floor team',
                'crack detection on tile photos', 'label checks by two people', 'runs logged in MLflow', 'false alarm reviews with the floor team')], []),
        'junior': ('minimal', 2, 'Python, Scikit-learn, SQL', [
            job('Junior Data Scientist', 'August 2024', NOW, 'Python, Scikit-learn, SQL, Pandas, Jupyter, Git',
                'late payment scores for a school fee firm; SQL pulls; features on past delays; logistic regression; weekly file for the calls team')], [])},
    'DevOps Engineer': {
        'fresher': ('detailed', 0, 'Docker, GitHub Actions, Linux', [], [
            project('Home Lab Status', 'Docker, GitHub Actions, Linux', 'Prometheus, Grafana, Nginx, Git',
                    'small server at home with Docker; GitHub Actions builds images; Prometheus and Grafana for disk and heat; Nginx in front; restore test of backups',
                    'images built by GitHub Actions', 'disk and heat graphs in Grafana', 'backup restore test')]),
        'senior': ('incomplete', 10, 'Kubernetes, Terraform, AWS, Python', [
            job('Platform Lead', 'June 2018', NOW, 'Kubernetes, Terraform, AWS, Python, ArgoCD, Vault, Prometheus, Git, Helm',
                'Kubernetes platform for a news site; Argo CD; Vault; election night load plan; cost split per team; leads on call; mentors four; incident notes',
                'load plan for election night', 'cost split per team', 'short lived secrets with Vault'),
            job('System Administrator', 'July 2014', 'May 2018', 'Linux, Bash, Nagios, VMware',
                'servers of a textile firm; Nagios checks; VMware hosts; patch nights',
                'patch nights & Nagios checks')], [])},
    '.NET Developer': {
        'mid': ('detailed', 6, 'C#, ASP.NET Core, SQL Server, Azure', [
            job('Software Engineer', 'September 2020', NOW, 'C#, ASP.NET Core, SQL Server, Azure, Entity Framework, xUnit, Azure DevOps, Git, SignalR',
                'token queue system of a passport office; ASP.NET Core APIs; SignalR for the hall display; SQL Server reports of waiting time; xUnit tests; Azure release steps',
                'token queue for a passport office', 'hall display with SignalR', 'waiting time reports from SQL Server', 'release steps in Azure DevOps')], []),
        'fresher': ('incomplete', 0, 'C#, ASP.NET MVC, SQL Server', [], [
            project('Village Seed Store', 'C#, ASP.NET MVC, SQL Server', 'Bootstrap, Git, HTML',
                    'stock of seeds and sales on credit for a village shop; MVC pages; SQL Server tables; due list; print of bill',
                    'sales on credit with a due list')])},
    'Frontend Developer': {
        'junior': ('incomplete', 2, 'Vue.js, JavaScript, SCSS', [
            job('Frontend Developer', 'July 2024', NOW, 'Vue.js, JavaScript, SCSS, Pinia, Vite, Git, Figma, Axios',
                'cinema snack order pages in Vue: menu, basket, pick up time; Pinia store; loading and error views; small phone layout; Axios calls',
                'snack menu and basket pages', 'pick up time chooser')], []),
        'senior': ('detailed', 9, 'React.js, TypeScript, Next.js, Webpack', [
            job('Frontend Lead', 'March 2019', NOW, 'React.js, TypeScript, Next.js, Webpack, Jest, Cypress, Git, Storybook, Figma',
                'web pages of a furniture brand: room planner, product pages in Next.js; shared parts for 3 teams; keyboard use; build time from 9 to 3 minutes; reviews; guides four',
                'room planner in React', 'product pages in Next.js', 'shared component kit for 3 teams', 'build time from 9 to 3 minutes', 'guiding four developers'),
            job('Web Developer', 'June 2016', 'February 2019', 'HTML, CSS, jQuery, PHP',
                'pages for wedding planners with jQuery; PHP mail forms',
                'pages for wedding planners')], [])},
    'Full Stack Developer': {
        'mid': ('incomplete', 5, 'Python, Django, Vue.js, PostgreSQL', [
            job('Full Stack Developer', 'June 2021', NOW, 'Python, Django, Vue.js, PostgreSQL, Celery, Redis, Docker, Git, Pytest',
                'equipment rental site: search by date, deposit refunds, damage photos; Django APIs; Vue pages; Celery mails; PostgreSQL date range checks; Pytest',
                'rental calendar without double bookings', 'deposit refunds', 'damage photos on return')], []),
        'fresher': ('detailed', 0, 'Node.js, React.js, MySQL', [], [
            project('Class Notes Exchange', 'Node.js, React.js, MySQL', 'Express.js, Git, CSS',
                    'students upload notes and rate them; Express routes; React list with subject filter; MySQL tables; report of bad files',
                    'upload and rate notes', 'subject filter', 'report button for bad files')])},
    'Java Developer': {
        'junior': ('incomplete', 2, 'Java, Spring Boot, MySQL', [
            job('Software Developer', 'June 2024', NOW, 'Java, Spring Boot, MySQL, Hibernate, JUnit, Git, Maven',
                'parts of a pension system: nominee changes, life certificate by video, letters in PDF; Spring Boot APIs; Hibernate; JUnit; fixes from the help desk',
                'nominee change requests', 'pension letters in PDF')], []),
        'mid': ('detailed', 6, 'Java, Spring Boot, Kafka, Docker', [
            job('Backend Developer', 'October 2020', NOW, 'Java, Spring Boot, Kafka, Docker, PostgreSQL, Redis, JUnit, Jenkins, Git',
                'seat and coach service of a bus company; Kafka seat events; Redis holds for ten minutes; clash checks; load runs before festivals; reviews for two juniors',
                'seat holds in Redis for ten minutes', 'seat change events over Kafka', 'load runs before festivals', 'code reviews for two juniors')], [])},
    'MERN Stack Developer': {
        'fresher': ('detailed', 0, 'MongoDB, Express.js, React.js, Node.js', [], [
            project('Street Food Map', 'MongoDB, Express.js, React.js, Node.js', 'Leaflet, JWT, Git',
                    'map of street food stalls added by users; Leaflet map; reviews with photos; JWT login; MongoDB location index; admin hides spam',
                    'map of food stalls near you', 'reviews with photos', 'admin can hide spam')]),
        'mid': ('incomplete', 5, 'React.js, Node.js, MongoDB, AWS', [
            job('MERN Developer', 'March 2021', NOW, 'React.js, Node.js, MongoDB, AWS, Express.js, Redux, Docker, Git, Jest',
                'site for pet clinics: appointment board, vaccine reminders, bills; Node APIs; Redux; S3 for x-ray images; Docker images; Jest tests',
                'vaccine reminders', 'x-ray images in S3', 'appointment board for vets')], [])},
    'Python Backend Developer': {
        'junior': ('detailed', 2, 'Python, Flask, PostgreSQL', [
            job('Python Developer', 'June 2024', NOW, 'Python, Flask, PostgreSQL, SQLAlchemy, Pytest, Git, Docker',
                'stock counts for a uniform maker: Flask APIs for cutting, stitching and packing; SQLAlchemy; barcode scan endpoint; Pytest; CSV out for accounts; small fixes in old scripts',
                'APIs for cutting & packing counts', 'barcode scan endpoint', 'csv for the accounts team', 'small fixes in old scripts')], []),
        'senior': ('incomplete', 9, 'Python, FastAPI, Kafka, AWS', [
            job('Lead Backend Engineer', 'April 2019', NOW, 'Python, FastAPI, Kafka, AWS, PostgreSQL, Redis, Docker, Terraform, Git, Pytest',
                'ambulance dispatch backend; FastAPI services; Kafka position events; nearest vehicle query; PostgreSQL partitions by month; failover drills; leads four',
                'nearest ambulance lookup', 'failover drills every quarter', 'split of trip tables by month'),
            job('Python Developer', 'June 2016', 'March 2019', 'Python, Django, MySQL, Celery',
                'library site of a city in Django; fine mails with Celery',
                'late fine mails with Celery')], [])},
}


if __name__ == '__main__':
    # The fourth set's writer adds the truth of every job and project (``did``) to the files of the first set's writer.
    fourth.write_people(HERE, PEOPLE, ('Farhan', 'Lakshmi', 'Peter', 'Sunita'), 'unseen11', 2)
