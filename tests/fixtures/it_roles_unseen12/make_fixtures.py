"""A twelfth set: 39 fictional IT candidates, 13 designations at three levels each, never used to develop ResumeOps.

Written and committed before the first run on them (26 December 2026), for the redesign that reads short notes, writes a
Career Objective for the person and groups the confirmations. Every designation has a fresher; there are juniors, mid-level and
senior people, three career gaps of more than a year, a third of the people type nothing but employers, titles, dates or a
project's name and stack (``minimal``), a third type two short notes per job or project (``incomplete``), and many notes can be
read more than one way ("release nights", "lead to install time by region"). ``did`` is everything the person really did; what
they type is what people type: notes, small letters, "&", no full stop. All people, employers and contacts are invented. Do not
tune the product on them. Run again after editing."""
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
        'fresher': ('minimal', 0, 'Kotlin, Android Studio, Firebase', [], [
            project('Bus Pass Wallet', 'Kotlin, Firebase', 'Android Studio, Jetpack Compose, Git, Firebase Authentication',
                    'students keep a monthly bus pass as a QR code; phone OTP sign in with Firebase Authentication; reminder before the pass '
                    'expires; Compose screens; an offline copy of the pass',
                    'pass shown as qr code', 'expiry reminder', 'phone otp login')]),
        'junior': ('incomplete', 2, 'Kotlin, Retrofit, Room', [
            job('Android Developer', 'August 2024', NOW, 'Kotlin, Retrofit, Room, Coroutines, Git, Firebase Crashlytics',
                'field app of a dairy cooperative: milk collection entries per farmer with fat and SNF readings; offline save in Room and sync '
                'with Retrofit when online; crash fixes from Crashlytics reports',
                'milk collection entries per farmer', 'offline save & sync', 'crash fixes')], []),
        'senior': ('detailed', 9, 'Kotlin, Java, Jetpack Compose, Gradle', [
            job('Lead Android Engineer', 'January 2020', NOW, 'Kotlin, Jetpack Compose, Gradle, Hilt, Coroutines, Firebase, Git, Play Console',
                'metro rail ticketing app: QR tickets, smart card top-up, route planner; staged rollouts in Play Console; split the app into '
                'modules for faster builds; guides 4 developers',
                'qr tickets and card top-up', 'route planner screen', 'staged rollouts', 'module split of the app', 'guiding 4 developers'),
            job('Android Developer', 'May 2015', 'June 2019', 'Java, SQLite, Android SDK',
                'insurance agent app in Java; policy lookups; SQLite cache of policies',
                'policy lookup screens')], [])},
    'Automation Tester': {
        'fresher': ('incomplete', 0, 'Python, Selenium, Pytest', [], [
            project('Cinema Booking Checks', 'Python, Selenium, Pytest', 'Git, ChromeDriver, Page Object Model',
                    'automated seat selection and booking checks on a demo cinema site; page objects; explicit waits; negative cases for sold '
                    'seats; an HTML report of each run',
                    'seat selection checks', 'sold seat cases', 'html report of runs')]),
        'mid': ('minimal', 5, 'Java, Selenium, TestNG, Jenkins', [
            job('QA Automation Engineer', 'March 2021', NOW, 'Java, Selenium, TestNG, Jenkins, Maven, Git, Jira, Postman',
                'tests of an insurance claim portal; regression pack in TestNG; nightly Jenkins runs; API checks in Postman; defect triage '
                'with developers',
                'regression pack in testng', 'nightly jenkins runs', 'api checks in postman')], []),
        'senior': ('incomplete', 10, 'Java, Playwright, Rest Assured, Jenkins', [
            job('QA Lead', 'February 2022', NOW, 'Java, Playwright, Rest Assured, Jenkins, Docker, Git, Jira',
                'test plans for a pharmacy chain app; Playwright suite for orders; contract checks of the stock API in Rest Assured; release '
                'sign-off; leads 3 testers',
                'release sign off', 'playwright suite for orders', 'contract checks for stock api', 'leading 3 testers'),
            job('Senior Test Engineer', 'June 2014', 'September 2020', 'Selenium, Java, SQL, QTP',
                'bank teller screens; moved QTP scripts to Selenium; SQL checks of teller data',
                'qtp scripts moved to selenium', 'sql checks of teller data')], [])},
    'AWS Cloud Engineer': {
        'fresher': ('detailed', 0, 'AWS, Linux, Python', [], [
            project('Photo Contest Site', 'AWS, Python, Lambda', 'S3, API Gateway, DynamoDB, CloudWatch, Git',
                    'college photo contest: uploads to S3 with presigned URLs; votes stored in DynamoDB; Lambda in Python behind API Gateway; '
                    'CloudWatch logs; one vote per email',
                    'uploads to s3 with presigned urls', 'votes in dynamodb', 'one vote per email')]),
        'junior': ('minimal', 1, 'AWS, EC2, Linux', [
            job('Cloud Support Associate', 'September 2025', NOW, 'AWS, EC2, Linux, CloudWatch, IAM, Bash',
                'patching EC2 servers of a travel agency; CloudWatch alarms; IAM user requests; disk clean-ups',
                'ec2 patching', 'cloudwatch alarms')], []),
        'senior': ('incomplete', 12, 'AWS, Terraform, EKS, Python', [
            job('Cloud Architect', 'April 2019', NOW, 'AWS, Terraform, EKS, Python, IAM, VPC, CloudWatch, Git',
                'landing zone for a hospital group: one account per hospital unit; Terraform modules for VPCs; EKS for lab systems; cost '
                'reviews; reviews of the team\'s designs',
                'account per hospital unit', 'terraform modules for vpcs', 'eks for lab systems'),
            job('System Engineer', 'July 2013', 'March 2019', 'VMware, Linux, Bash',
                'VMware hosts of a textile mill; Linux patching',
                'vmware host upkeep')], [])},
    'Data Analyst': {
        'fresher': ('minimal', 0, 'Excel, SQL, Python', [], [
            project('Tea Estate Yield Study', 'Python, Pandas', 'Excel, Matplotlib, Jupyter Notebook',
                    'cleaned plucking records of a tea estate; yield per section per month; rainfall against yield charts; notes for the manager',
                    'yield per section', 'rainfall vs yield charts')]),
        'mid': ('incomplete', 4, 'SQL, Power BI, Excel', [
            job('Business Analyst', 'May 2022', NOW, 'SQL, Power BI, Excel, DAX, Python',
                'sales numbers of a solar installer; Power BI reports for regional heads; lead to install time by region; SQL views; monthly '
                'review deck',
                'lead to install time by region', 'regional heads reports', 'sql views for sales'),
            job('MIS Executive', 'June 2019', 'December 2020', 'Excel, VBA',
                'daily MIS sheets in Excel for a courier firm; VBA to merge branch sheets',
                'daily mis sheets', 'vba to merge branch sheets')], []),
        'senior': ('detailed', 9, 'SQL, Tableau, Python, Snowflake', [
            job('Analytics Manager', 'March 2020', NOW, 'SQL, Tableau, Python, Snowflake, Git',
                'pricing analysis for an online grocer; Tableau views of basket size; reads of A/B tests on offers; a metric glossary; guides '
                '2 analysts',
                'basket size views in tableau', 'a/b test reads for offers', 'metric glossary', 'guiding 2 analysts'),
            job('Data Analyst', 'July 2017', 'February 2020', 'SQL, Excel, R',
                'churn lists of a broadband firm in R',
                'churn lists in r')], [])},
    'Data Engineer': {
        'fresher': ('incomplete', 0, 'Python, SQL, Airflow', [], [
            project('Train Delay Pipeline', 'Python, Airflow, PostgreSQL', 'Docker, SQL, Pandas, Git',
                    'pulled train running status from an open feed every 15 minutes; Airflow DAG with retries; PostgreSQL tables; delay summary '
                    'per station',
                    'airflow dag every 15 minutes', 'delay summary per station', 'postgres tables for runs')]),
        'mid': ('detailed', 5, 'Python, Spark, Databricks, SQL', [
            job('Data Engineer', 'February 2021', NOW, 'Python, Spark, Databricks, Azure Data Lake Storage, SQL, Git',
                'pipelines of a crop insurance firm: claim files from banks into ADLS; Spark jobs in Databricks; de-duplication of farmer IDs; '
                'quality checks on claim rows; backfills',
                'claim files from banks into adls', 'spark jobs in databricks', 'dedupe of farmer ids', 'quality checks on claim rows',
                'backfills')], []),
        'senior': ('minimal', 10, 'Python, Kafka, Spark, AWS', [
            job('Lead Data Engineer', 'June 2018', NOW, 'Python, Kafka, Spark, AWS, EMR, Airflow, Terraform, Git',
                'streaming for an e-scooter fleet: ride events in Kafka; Spark on EMR; Airflow schedules; Terraform; leads 4 engineers',
                'ride events in kafka', 'spark on emr', 'leading 4 engineers'),
            job('BI Developer', 'May 2016', 'May 2018', 'SQL Server, SSIS, SSRS',
                'SSIS loads and SSRS reports for a pharma distributor',
                'ssis loads', 'ssrs reports')], [])},
    'Data Scientist': {
        'fresher': ('detailed', 0, 'Python, TensorFlow, OpenCV', [], [
            project('Leaf Disease Spotter', 'Python, TensorFlow', 'Keras, OpenCV, NumPy, Jupyter Notebook, Git, Streamlit',
                    'classified tomato leaf photos by disease; image augmentation; transfer learning from MobileNet; confusion matrix review; '
                    'a small Streamlit page',
                    'tomato leaf photos by disease', 'image augmentation', 'transfer learning from mobilenet')]),
        'junior': ('incomplete', 2, 'Python, Scikit-learn, SQL', [
            job('Data Scientist', 'June 2024', NOW, 'Python, Scikit-learn, Pandas, SQL, Git',
                'default scores for a farm lender: features from repayment history; model checks each month; notes for credit officers',
                'default scores for farm loans', 'monthly model checks', 'notes for credit officers')], []),
        'mid': ('minimal', 6, 'Python, PyTorch, Docker, MLflow', [
            job('ML Engineer', 'January 2020', NOW, 'Python, PyTorch, Docker, FastAPI, MLflow, AWS',
                'damage detection on parcel photos for a courier; training in PyTorch; FastAPI service in Docker; MLflow runs',
                'parcel damage model', 'fastapi service')], [])},
    'DevOps Engineer': {
        'fresher': ('minimal', 0, 'Docker, Linux, GitHub Actions', [], [
            project('Blog Deploy Pipeline', 'Docker, GitHub Actions, AWS', 'Nginx, Linux, Bash, Git, EC2',
                    'put a static blog in a container; GitHub Actions build and push; deploy to EC2 over SSH; Nginx config; HTTPS with certbot',
                    'github actions build and push', 'deploy to ec2')]),
        'mid': ('incomplete', 5, 'Kubernetes, Helm, Jenkins, AWS', [
            job('DevOps Engineer', 'July 2021', NOW, 'Kubernetes, Helm, Jenkins, AWS, Terraform, Prometheus, Grafana, Git',
                'clusters for a cinema chain booking site; Helm charts; Jenkins pipelines; Prometheus alerts; release nights; node upgrades',
                'helm charts for booking services', 'release nights', 'prometheus alerts')], []),
        'senior': ('detailed', 11, 'Kubernetes, AWS, Terraform, Python', [
            job('Principal SRE', 'March 2021', NOW, 'Kubernetes, AWS, Terraform, Argo CD, Prometheus, Python, Git',
                'SRE for a stock exchange price feed: SLOs; Argo CD rollouts; incident reviews; runbooks for on-call; leads 6 engineers',
                'slos for the price feed', 'argo cd rollouts', 'incident reviews', 'runbooks for on call', 'leading 6 engineers'),
            job('Build Engineer', 'June 2013', 'August 2019', 'Jenkins, Ant, Linux, Shell',
                'nightly builds of a telecom billing product; Jenkins jobs; shell scripts',
                'jenkins jobs for nightly builds')], [])},
    '.NET Developer': {
        'fresher': ('incomplete', 0, 'C#, ASP.NET Core, SQL Server', [], [
            project('Clinic Token System', 'C#, ASP.NET Core, SQL Server', 'Entity Framework Core, HTML, CSS, Git',
                    'patients get a token number; the doctor screen calls the next token; daily token reset; EF Core models',
                    'token number for patients', 'doctor screen calls next', 'daily token reset')]),
        'junior': ('detailed', 2, 'C#, ASP.NET Core, SQL Server', [
            job('.NET Developer', 'July 2024', NOW, 'C#, ASP.NET Core, SQL Server, Entity Framework Core, Git, Azure DevOps',
                'school fee portal: fee receipts as PDF, late fee rules, parent login; stored procedures for fee reports; bug fixes from support',
                'fee receipts as pdf', 'late fee rules', 'parent login', 'stored procedures for fee reports')], []),
        'senior': ('minimal', 10, 'C#, .NET 8, Azure, Microservices', [
            job('Technical Lead', 'August 2018', NOW, 'C#, .NET 8, Azure, Microservices, SQL Server, RabbitMQ, Docker',
                'claims platform of a health insurer split into microservices; RabbitMQ messages; Azure deployments; leads 5 developers',
                'claims microservices', 'rabbitmq messages'),
            job('Software Engineer', 'June 2015', 'July 2018', 'C#, ASP.NET MVC, SQL Server',
                'hotel booking back office in ASP.NET MVC',
                'back office screens')], [])},
    'Frontend Developer': {
        'fresher': ('detailed', 0, 'HTML, CSS, JavaScript, React.js', [], [
            project('Recipe Cost Calculator', 'React.js, JavaScript, CSS', 'HTML, Vite, Git',
                    'home cooks enter ingredients and prices; cost per serving; saved recipes in localStorage; responsive layout for phones',
                    'cost per serving', 'saved recipes', 'works on phones')]),
        'mid': ('minimal', 4, 'Angular, TypeScript, RxJS, SCSS', [
            job('Frontend Developer', 'October 2022', NOW, 'Angular, TypeScript, RxJS, SCSS, Jasmine, Git',
                'housekeeping board for a hotel chain: room status grid, shift handover notes, RxJS polling; unit tests in Jasmine',
                'room status grid', 'shift handover notes')], []),
        'senior': ('incomplete', 8, 'React.js, TypeScript, Next.js, Storybook', [
            job('Senior Frontend Engineer', 'May 2020', NOW, 'React.js, TypeScript, Next.js, Jest, Storybook, Git',
                'job portal for nurses: profile builder, search filters for shifts; Storybook kit; accessibility fixes; mentors two developers',
                'profile builder', 'search filters for shifts', 'accessibility fixes'),
            job('UI Developer', 'June 2018', 'April 2020', 'HTML, CSS, jQuery, Bootstrap',
                'landing pages of a travel agency',
                'landing pages')], [])},
    'Full Stack Developer': {
        'fresher': ('minimal', 0, 'React.js, Node.js, MongoDB', [], [
            project('Society Maintenance App', 'React.js, Node.js, MongoDB', 'Express.js, JWT, Git',
                    'flat owners see their dues and pay; the committee posts notices; JWT login; a monthly dues job',
                    'dues for each flat', 'notice board')]),
        'junior': ('incomplete', 1, 'Python, Django, React.js, PostgreSQL', [
            job('Software Engineer', 'November 2025', NOW, 'Python, Django, React.js, PostgreSQL, Docker, Git',
                'ticketing site for college fests: Django APIs; React checkout page; QR check-in at the gate',
                'qr check in at gate', 'checkout page', 'django apis for tickets')], []),
        'mid': ('detailed', 6, 'Java, Spring Boot, Angular, MySQL', [
            job('Full Stack Developer', 'April 2023', NOW, 'Java, Spring Boot, Angular, MySQL, Docker, Git',
                'warehouse slotting app for an online seller: bin suggestions for new stock, pick lists for packers, Angular screens for '
                'supervisors, Spring APIs, Excel export of slots',
                'bin suggestions for new stock', 'pick lists for packers', 'angular screens for supervisors', 'excel export of slots'),
            job('Junior Developer', 'July 2019', 'December 2021', 'PHP, MySQL, JavaScript',
                'PHP admin pages for a coaching centre',
                'php admin pages')], [])},
    'Java Backend Developer': {
        'fresher': ('incomplete', 0, 'Java, Spring Boot, MySQL', [], [
            project('Library Fine API', 'Java, Spring Boot, MySQL', 'Spring Data JPA, JUnit, Maven, Git',
                    'a fine for each late day; return and renew endpoints; JUnit tests for fines; JPA entities',
                    'fine per late day', 'return and renew endpoints', 'junit tests for fines')]),
        'junior': ('minimal', 2, 'Java, Spring Boot, PostgreSQL', [
            job('Java Developer', 'May 2024', NOW, 'Java, Spring Boot, PostgreSQL, JUnit, Git',
                'leave and attendance service of a call centre; Spring Boot APIs; JUnit tests',
                'leave apis', 'attendance service')], []),
        'senior': ('detailed', 11, 'Java, Spring Boot, Kafka, AWS', [
            job('Principal Engineer', 'July 2019', NOW, 'Java, Spring Boot, Kafka, AWS, PostgreSQL, Redis, Kubernetes, Git',
                'payment switch of a co-operative bank: UPI callbacks, retries with idempotency keys, nightly reconciliation; Kafka; design '
                'reviews; leads 5 engineers',
                'upi callback handling', 'retry with idempotency keys', 'nightly reconciliation', 'design reviews', 'leading 5 engineers'),
            job('Java Developer', 'June 2015', 'June 2019', 'Java, Spring, Oracle, Hibernate',
                'policy administration backend of an insurer',
                'policy admin services')], [])},
    'MERN Stack Developer': {
        'fresher': ('detailed', 0, 'MongoDB, Express.js, React.js, Node.js', [], [
            project('Tuition Finder', 'MongoDB, Express.js, React.js, Node.js', 'Mongoose, JWT, Git, Cloudinary',
                    'parents search tutors by subject and area; tutor profiles with photos; JWT login; reviews from parents',
                    'search tutors by subject and area', 'tutor profiles with photos', 'reviews from parents')]),
        'junior': ('incomplete', 2, 'React.js, Node.js, Express.js, MongoDB', [
            job('MERN Developer', 'March 2024', NOW, 'React.js, Node.js, Express.js, MongoDB, Redux, Git',
                'order tracking for a bakery chain; Redux store for the cart; Node APIs; status SMS to customers',
                'order status page', 'redux store for cart', 'status sms')], []),
        'mid': ('minimal', 5, 'React.js, Node.js, MongoDB, AWS', [
            job('Full Stack Developer', 'June 2021', NOW, 'React.js, Node.js, MongoDB, AWS, TypeScript, Docker',
                'fleet app for a cab company: driver shifts, trip logs, fuel claims; TypeScript; Docker images on AWS',
                'driver shifts', 'fuel claims')], [])},
    'Python Backend Developer': {
        'fresher': ('minimal', 0, 'Python, Flask, SQLite', [], [
            project('Ration Shop Queue', 'Python, Flask, SQLite', 'SQLAlchemy, Git, Postman',
                    'card holders take a queue slot by SMS; Flask APIs; slot limits per hour',
                    'queue slot by sms', 'slot limit per hour')]),
        'mid': ('detailed', 5, 'Python, Django, Celery, Redis', [
            job('Backend Developer', 'January 2022', NOW, 'Python, Django, Celery, Redis, PostgreSQL, Docker, Git',
                'billing of a water utility: meter reading uploads, bill runs with Celery, payment webhooks, Redis cache for bill lookups; on '
                'call',
                'meter reading uploads', 'bill runs in celery', 'payment webhooks', 'redis cache for bill lookups'),
            job('Python Developer', 'August 2019', 'December 2021', 'Python, Flask, MySQL',
                'Flask APIs of a ferry booking site',
                'ferry booking apis')], []),
        'senior': ('incomplete', 9, 'Python, FastAPI, PostgreSQL, Kafka', [
            job('Engineering Lead', 'March 2019', NOW, 'Python, FastAPI, PostgreSQL, Kafka, AWS, Docker, Git',
                'courier tracking platform: scan events from hubs, ETA service, partner APIs; guides 3 developers',
                'scan events from hubs', 'eta service', 'partner apis'),
            job('Software Engineer', 'June 2017', 'February 2019', 'Python, Django, MySQL',
                'Django CRM of a car dealer: lead pages',
                'crm pages for leads')], [])},
}


if __name__ == '__main__':
    # The fourth set's writer adds the truth of every job and project (``did``) to the files of the first set's writer.
    fourth.write_people(HERE, PEOPLE, ('Ishaan', 'Meera', 'Tanvi', 'Rohan'), 'unseen12', 3)
