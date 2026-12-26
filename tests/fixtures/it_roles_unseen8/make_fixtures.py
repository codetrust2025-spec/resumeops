"""An eighth set: 26 fictional IT candidates, 13 designations at the two levels the seventh set left out, never used to develop ResumeOps.

Written and committed before the first run on them (26 December 2026), because the resumes of the seventh set were read and the
reading of a note's first word was rebuilt after that. ``did`` is everything the person really did; what they type is what people
type: notes, small letters, "&", a missing full stop. The simulated person ticks no line with a particular they never told
(claim_judge.untold). All people, employers and contacts are invented. Its resumes were read on
26 December 2026 and the rule for words that are both a verb and a name was turned round after that, so this set is no longer
unseen; the ninth is. Run again after editing."""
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
        'junior': ('incomplete', 2, 'Kotlin, Jetpack Compose, Room', [
            job('Android Developer', 'July 2024', NOW, 'Kotlin, Jetpack Compose, Room, Retrofit, Hilt, Git, Firebase',
                'builds a school van tracking app; map screen with stops; pickup list kept in Room so it opens without network; Retrofit calls with error '
                'states; fixes crashes seen in Crashlytics; view models tested with JUnit',
                'pickup list that works without network', 'crash fixes from Crashlytics')], []),
        'mid': ('detailed', 6, 'Kotlin, Java, MVVM, Dagger', [
            job('Senior Android Developer', 'March 2021', NOW, 'Kotlin, Java, MVVM, Dagger, Room, Coroutines, Git, Bitrise, Espresso',
                'moved the loan agent app from Java to Kotlin screen by screen; Dagger modules per feature; document capture with compression before upload; '
                'Bitrise builds for testers; reviews code of two juniors',
                'Kotlin migration of the loan agent app', 'document capture with compression before upload', 'test builds for the QA team in Bitrise'),
            job('Android Developer', 'August 2019', 'February 2021', 'Java, SQLite, Retrofit, Git',
                'meter reading app in Java; readings kept in SQLite and sent when online',
                'meter reading app for field staff')], [])},
    'Automation Tester': {
        'fresher': ('incomplete', 0, 'Selenium, Python, Pytest', [], [
            project('Web Store Test Suite', 'Selenium, Python, Pytest', 'Git, HTML, GitHub Actions',
                    'tests the cart and login of a public demo store with page classes; pytest fixtures open the browser; screenshots on failure; runs on each push '
                    'in GitHub Actions',
                    'Cart and login tests for a demo store')]),
        'mid': ('minimal', 5, 'Selenium, Java, Rest Assured, Jenkins', [
            job('Senior QA Engineer', 'May 2020', NOW, 'Selenium, Java, Rest Assured, Jenkins, TestNG, Maven, Git, SQL, Jira',
                'automates claim settlement flows for a health insurer; Rest Assured checks of response schemas; nightly Jenkins suites with reports; SQL checks of '
                'claim status; retries for unstable environments')], [])},
    'AWS Cloud Engineer': {
        'junior': ('detailed', 2, 'AWS, Terraform, Linux', [
            job('Cloud Support Engineer', 'September 2024', NOW, 'AWS, Terraform, Linux, EC2, S3, IAM, CloudWatch, Bash, Git',
                'keeps EC2 servers of a ticketing site patched; IAM groups and roles for new staff; S3 lifecycle rules; Terraform variables for test stacks; Bash script '
                'that lists unused volumes; answers cloud tickets',
                'patch rounds on EC2 servers', 'user access requests for new staff', 'cleanup of unused volumes with a bash script')], []),
        'senior': ('incomplete', 10, 'AWS, Terraform, Kubernetes, Python', [
            job('Lead Cloud Engineer', 'June 2019', NOW, 'AWS, Terraform, Kubernetes, Python, EKS, RDS, Lambda, CloudWatch, IAM, Git, Jenkins',
                'designed the multi-account setup of an exam board; Terraform modules reviewed by pull request; EKS clusters across zones with pod limits; cross-region '
                'database replicas; incident reviews; leads four engineers',
                'account setup for the exam board', 'failover drills twice a year', 'leads four engineers'),
            job('Systems Engineer', 'July 2015', 'May 2019', 'Linux, Bash, AWS, Nagios',
                'looked after Linux servers of a bus depot network; Nagios checks; moved file shares to S3',
                'server monitoring in Nagios')], [])},
    'Data Analyst': {
        'mid': ('detailed', 5, 'SQL, Power BI, Python, Excel', [
            job('Senior Data Analyst', 'February 2021', NOW, 'SQL, Power BI, Python, Excel, DAX, Pandas, Jira',
                'call centre wait time reports in Power BI with DAX measures; Python script that joins roster and call files; ad hoc SQL for operations heads; checks '
                'numbers against the phone system',
                'call centre wait time reports', 'query requests from operations heads', 'python script to join roster & call files')], []),
        'senior': ('incomplete', 9, 'SQL, Tableau, Python, Snowflake', [
            job('Analytics Manager', 'January 2020', NOW, 'SQL, Tableau, Python, Snowflake, dbt, Excel, Git',
                'owns the store performance dashboards of a grocery chain; metric definitions agreed with finance; Snowflake views; price test analysis; reviews work of '
                'three analysts',
                'store performance dashboards in Tableau', 'metric definitions with the finance team', 'price test analysis'),
            job('Data Analyst', 'April 2016', 'December 2019', 'SQL, Excel, VBA',
                'monthly claim ratio sheets in Excel with VBA macros; SQL extracts',
                'monthly claim ratio sheets')], [])},
    'Data Engineer': {
        'fresher': ('minimal', 0, 'Python, SQL, PostgreSQL', [], [
            project('Bus Punctuality Pipeline', 'Python, PostgreSQL, SQL', 'Pandas, Git, Docker',
                    'downloads a public bus timing feed each day; cleans it in Pandas; loads PostgreSQL tables; SQL views of late buses by route; runs in Docker')]),
        'mid': ('incomplete', 5, 'Python, Spark, Airflow, AWS', [
            job('Data Engineer', 'December 2020', NOW, 'Python, Spark, Airflow, AWS, S3, Glue, Athena, SQL, Git, Docker',
                'batch pipelines for pharmacy sales in PySpark on Glue; Airflow DAGs with alerts; partitioned Parquet files on S3; duplicate checks; cuts reruns by '
                'loading only changed files',
                'batch pipelines for pharmacy sales', 'load failure alerts in Airflow')], [])},
    'Data Scientist': {
        'junior': ('detailed', 2, 'Python, Scikit-learn, SQL', [
            job('Junior Data Scientist', 'June 2024', NOW, 'Python, Scikit-learn, SQL, Pandas, XGBoost, Jupyter, Git, Flask',
                'model that predicts missed clinic appointments with XGBoost; features from visit history; compares models by precision and recall; Flask endpoint for scores; '
                'charts for doctors',
                'missed appointment model in XGBoost', 'feature notes for the clinic team', 'score endpoint in Flask')], []),
        'senior': ('minimal', 9, 'Python, PyTorch, NLP, AWS', [
            job('Principal Data Scientist', 'August 2019', NOW, 'Python, PyTorch, NLP, AWS, Transformers, Docker, MLflow, SQL, Git',
                'complaint routing model for a power utility with fine-tuned transformers; labelling guide with domain experts; MLflow tracking; error analysis by '
                'language; mentors two data scientists; drift checks each month'),
            job('Data Scientist', 'May 2016', 'July 2019', 'Python, Scikit-learn, R, SQL',
                'demand forecasts for spare parts; customer segments with k-means')], [])},
    'DevOps Engineer': {
        'fresher': ('incomplete', 0, 'Docker, Jenkins, Linux, Git', [], [
            project('College Site Deployment', 'Docker, Jenkins, Linux', 'Git, Nginx, Bash',
                    'builds a Docker image of a college site on each commit in Jenkins; Nginx in front; Bash script that rolls back to the last image; health check after '
                    'deploy',
                    'builds and deploys the college site on each commit')]),
        'senior': ('detailed', 11, 'Kubernetes, Terraform, Jenkins, Azure', [
            job('DevOps Lead', 'October 2018', NOW, 'Kubernetes, Terraform, Jenkins, Azure, Helm, Prometheus, Grafana, Python, Git, Docker',
                'runs AKS clusters of a freight exchange; Helm charts with values per environment; shared Jenkins libraries; Prometheus alerts by service; secret rotation; '
                'leads a team of five; on-call rota',
                'AKS clusters for the freight exchange', 'secret rotation every 60 days', 'build time cut from 25 to 9 minutes', 'Leading a team of five'),
            job('Build Engineer', 'June 2014', 'September 2018', 'Jenkins, Maven, SVN, Linux',
                'Maven builds and release branches for a billing suite; moved code from SVN to Git',
                'release builds for the billing suite', 'moving code from SVN to Git')], [])},
    '.NET Developer': {
        'junior': ('incomplete', 2, 'C#, ASP.NET Core, SQL Server', [
            job('Software Developer', 'August 2024', NOW, 'C#, ASP.NET Core, SQL Server, Entity Framework Core, Git, JavaScript, xUnit',
                'leave approval module for a hospital; Web API endpoints with model validation; EF Core migrations; stored procedure for leave balance; xUnit tests; bug '
                'fixes from the help desk',
                'leave approval module', 'stored procedure for leave balance')], []),
        'mid': ('minimal', 6, 'C#, .NET, Azure, SQL Server', [
            job('Senior .NET Developer', 'April 2020', NOW, 'C#, .NET, Azure, SQL Server, ASP.NET Core, Entity Framework Core, Redis, Git, Azure DevOps',
                'tariff engine APIs for a water board; Azure Functions for bill runs; Redis cache for slabs; background queue with retries; Azure DevOps pipelines with '
                'approvals; pairs with two juniors')], [])},
    'Frontend Developer': {
        'fresher': ('detailed', 0, 'HTML, CSS, JavaScript, React.js', [], [
            project('Lost Pet Board', 'React.js, JavaScript', 'HTML, CSS, Git, Axios, Firebase',
                    'people post a lost pet with photo and area; filter by area and kind; photo preview before upload; form messages for missing fields; works on phones',
                    'post a lost pet with photo and area', 'filter by area & kind of pet')]),
        'senior': ('incomplete', 9, 'React.js, TypeScript, Next.js, Redux', [
            job('Lead Frontend Engineer', 'March 2020', NOW, 'React.js, TypeScript, Next.js, Redux, Jest, Cypress, Webpack, Git, Figma',
                'design system of a hotel booking group used by three apps; Next.js pages with server rendering; bundle split by route; accessibility reviews with keyboard '
                'tests; guides three developers',
                'design system for three booking apps', 'page speed work on the search page', 'guiding three developers'),
            job('UI Developer', 'July 2016', 'February 2020', 'JavaScript, Angular, CSS, HTML',
                'Angular screens for a toll operator; print layouts of receipts',
                'print layouts for toll receipts')], [])},
    'Full Stack Developer': {
        'junior': ('detailed', 2, 'React.js, Node.js, MySQL', [
            job('Full Stack Developer', 'May 2024', NOW, 'React.js, Node.js, MySQL, Express.js, Git, Jest, Docker',
                'spare parts request portal for tractor dealers; React forms with field checks; Express APIs with role checks; MySQL joins for stock; stock file import from '
                'CSV; Jest tests',
                'spare parts request portal', 'import of stock files from CSV', 'role checks on dealer APIs')], []),
        'mid': ('incomplete', 6, 'Angular, Spring Boot, PostgreSQL', [
            job('Senior Software Engineer', 'September 2019', NOW, 'Angular, Spring Boot, PostgreSQL, Java, Docker, Git, Jenkins, JUnit',
                'tender filing portal of a road department; Angular forms in steps with saved drafts; Spring Boot APIs with file checks; PostgreSQL audit tables; Jenkins jobs; '
                'demos to the department every month',
                'tender filing portal with saved drafts', 'monthly demos to the department')], [])},
    'Java Developer': {
        'fresher': ('detailed', 0, 'Java, Spring Boot, MySQL', [], [
            project('Seed Shop Ledger', 'Java, Spring Boot, MySQL', 'Hibernate, Maven, Git, Thymeleaf',
                    'a seed shop records credit sales and part payments; balance per farmer; Spring Boot with Thymeleaf pages; Hibernate entities; search by village',
                    'shopkeeper records credit sales and part payments', 'balance report for each farmer')]),
        'senior': ('incomplete', 12, 'Java, Spring Boot, Microservices, Kafka', [
            job('Technical Lead', 'July 2018', NOW, 'Java, Spring Boot, Microservices, Kafka, PostgreSQL, Redis, Docker, Kubernetes, Git, JUnit',
                'split the reservation system of a ferry operator into services; Kafka events with an outbox table; timeouts and circuit breakers; design reviews; trains new '
                'joiners; leads six developers',
                'split of the ferry reservation system into services', 'design reviews every sprint', 'Leads six developers'),
            job('Java Developer', 'June 2013', 'June 2018', 'Java, Spring, Oracle, SVN',
                'batch jobs for pension payouts in Spring; Oracle procedures; support on release nights',
                'batch jobs for pension payouts', 'support on release nights')], [])},
    'MERN Stack Developer': {
        'mid': ('detailed', 5, 'React.js, Node.js, MongoDB, Express.js', [
            job('Senior MERN Developer', 'January 2021', NOW, 'React.js, Node.js, MongoDB, Express.js, Redux, Socket.IO, Docker, Git, Jest, AWS',
                'auction site for used farm machines; live bids over Socket.IO; MongoDB aggregation for seller reports; Redux state for filters; JWT login with refresh; image '
                'uploads to S3',
                'live bids on the auction site', 'seller reports with MongoDB aggregation', 'storing machine photos in S3')], []),
        'senior': ('minimal', 9, 'Node.js, React.js, MongoDB, AWS', [
            job('Engineering Lead', 'November 2019', NOW, 'Node.js, React.js, MongoDB, AWS, Express.js, TypeScript, Redis, Docker, Jest, Git',
                'ticket resale platform with Node.js services in TypeScript; Redis locks on seats; MongoDB indexes for search; React admin with role checks; leads five '
                'developers; code reviews and release planning'),
            job('Web Developer', 'June 2016', 'October 2019', 'JavaScript, Node.js, MySQL, jQuery',
                'temple donation site with receipts by mail; jQuery forms; MySQL reports')], [])},
    'Python Backend Developer': {
        'fresher': ('incomplete', 0, 'Python, Flask, SQLite', [], [
            project('Tool Lending Shelf', 'Python, Flask, SQLite', 'Git, Jinja, Pytest',
                    'neighbours list tools they lend; a borrower asks for dates; clash check on dates; Flask routes with Jinja pages; SQLite tables; Pytest tests of the date check',
                    'lends tools between neighbours and checks for date clashes')]),
        'junior': ('detailed', 2, 'Python, FastAPI, PostgreSQL', [
            job('Backend Developer', 'June 2024', NOW, 'Python, FastAPI, PostgreSQL, SQLAlchemy, Redis, Git, Docker, Pytest',
                'APIs for a blood sample courier; pickup slots with overlap checks; SQLAlchemy models and migrations; Redis cache of route lists; background mail on status '
                'change; Pytest tests',
                'pickup slot APIs for a blood sample courier', 'status change mails from a background task', 'cache for route lists')], [])},
}


if __name__ == '__main__':
    # The fourth set's writer adds the truth of every job and project (``did``) to the files of the first set's writer.
    fourth.write_people(HERE, PEOPLE, ('Farida', 'Omkar', 'Lata', 'Vikram'), 'unseen8', 8)
