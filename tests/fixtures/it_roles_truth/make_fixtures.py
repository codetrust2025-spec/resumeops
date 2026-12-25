"""Fictional IT candidates with a predefined ground truth, for quality_benchmark.py --fixtures it_roles_truth.

Each of the 13 designations is one invented person whose real work is known here (``truth``): every technology they
used, what they did in each job and what each project does. The benchmark gives ResumeOps three views of the same
person and compares what it drafts with the truth:

* minimal: each job is only an employer, a designation and dates; each project only a name and its technologies;
  a short skills list (the way most candidates fill the form);
* incomplete: one or two short lines per job, a one-sentence project description, a few more skills;
* detailed: every line the person would write, the project details and the full skills list.

Experience runs from freshers to eight years (fresher, junior, mid-level and senior). The truth file
(truth/<name>.json) never reaches ResumeOps: the benchmark's reviewer uses it to accept only the drafted lines that are
true for the person (every technology named is one they used, and the work is a kind they did), so a suggestion's
precision and the truth it recovers can be measured. Every person, company, phone and email is invented.
Run it again after editing."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def person(n, name):
    slug = name.lower().replace(' ', '.')
    return {'full_name': name, 'email': f'{slug}@example.com', 'phone': f'+91 90000 3{n:04d}',
            'location': 'Pune, Maharashtra', 'current_company': '', 'linkedin': '', 'github': '', 'portfolio': ''}


def school(degree, specialization, university, year, cgpa=''):
    return {'degree': degree, 'specialization': specialization, 'university': university,
            'graduation_year': year, 'cgpa': cgpa}


def job(company, position, start, end, lines, themes):
    return {'company': company, 'position': position, 'start': start, 'end': end, 'lines': lines, 'themes': themes}


def project(name, stack, details, themes):
    return {'name': name, 'stack': stack, 'details': details, 'themes': themes}


BTECH = school('B.Tech', 'Computer Science and Engineering', 'Example Institute of Technology', '2024', '8.0')

# skills: (minimal, incomplete additions, detailed additions); tools: everything the person used (truth only).
PEOPLE = {
    'android_fresher': dict(
        role='Android Developer', years=0, who=person(1, 'Nila Truth'), education=[BTECH],
        skills=(['Kotlin', 'Java', 'Android Studio'], ['Jetpack Compose', 'Room'], ['Retrofit', 'Coroutines', 'Git',
                                                                                    'MVVM', 'Firebase']),
        tools=['Kotlin', 'Java', 'Android Studio', 'Jetpack Compose', 'Room', 'Retrofit', 'Coroutines', 'Git', 'MVVM',
               'Firebase', 'Firebase Cloud Messaging', 'ViewModel', 'Gradle', 'JUnit', 'Material Design', 'StateFlow',
               'WorkManager', 'GitHub'],
        jobs=[],
        projects=[
            project('Habit Tracker App', 'Kotlin, Jetpack Compose, Room', [
                'Built a habit tracker in Kotlin with Jetpack Compose screens for creating habits and marking daily '
                'check-ins.',
                'Stored habits and check-in history in a Room database with DAOs and a repository layer.',
                'Used ViewModel with StateFlow so the Compose screens update when a habit is checked in.',
                'Scheduled daily reminder notifications with WorkManager.',
                'Wrote JUnit tests for the streak calculation logic.'],
                ['interface', 'storage', 'state', 'notifications', 'testing']),
            project('Campus News App', 'Java, Retrofit, Firebase', [
                'Developed a campus news reader in Java that fetches articles from a REST API with Retrofit.',
                'Sent new-article alerts with Firebase Cloud Messaging.',
                'Cached the latest articles so the feed opens without a network connection.'],
                ['api', 'notifications', 'storage'])]),
    'automation_tester_experienced': dict(
        role='Automation Tester', years=3, who=person(2, 'Varun Truth'),
        education=[school('B.E', 'Electronics and Communication', 'Example Engineering College', '2022', '7.4')],
        skills=(['Selenium', 'Java', 'TestNG'], ['Jenkins', 'Jira'], ['Rest Assured', 'Maven', 'Postman', 'SQL', 'Git',
                                                                      'Cucumber']),
        tools=['Selenium', 'Selenium WebDriver', 'Java', 'TestNG', 'Jenkins', 'Jira', 'Rest Assured', 'Maven',
               'Postman', 'SQL', 'Git', 'Cucumber', 'Page Object Model', 'Extent Reports', 'GitHub', 'MySQL',
               'REST APIs', 'Regression Testing', 'Smoke Testing', 'Cross-Browser Testing', 'BDD', 'Agile'],
        jobs=[job('Testwise Example Labs (fictional)', 'QA Engineer', 'August 2022', 'Present', [
            'Built a Selenium WebDriver framework in Java with the Page Object Model for the loan application '
            'portal.',
            'Organised regression and smoke suites in TestNG groups and ran them in parallel across Chrome and '
            'Firefox.',
            'Automated REST API checks for the account services with Rest Assured, validating status codes and '
            'response fields.',
            'Wrote Cucumber feature files with business analysts for the loan approval flows.',
            'Ran the suites nightly from a Jenkins job and published Extent Reports for the team.',
            'Verified test data in MySQL with SQL queries before and after each run.',
            'Logged and tracked defects in Jira with steps to reproduce and screenshots.'],
            ['framework', 'testing', 'api', 'bdd', 'deployment', 'quality', 'reporting', 'defects'])],
        projects=[]),
    'aws_cloud_fresher': dict(
        role='AWS Cloud Engineer', years=1, who=person(3, 'Ishaan Truth'), education=[BTECH],
        skills=(['AWS', 'Linux', 'Python'], ['EC2', 'S3', 'IAM'], ['Lambda', 'CloudWatch', 'Terraform', 'VPC', 'Git']),
        tools=['AWS', 'Amazon Web Services', 'Linux', 'Python', 'EC2', 'Amazon EC2', 'S3', 'Amazon S3', 'IAM', 'Lambda',
               'AWS Lambda', 'CloudWatch', 'Amazon CloudWatch', 'Terraform', 'VPC', 'Amazon VPC', 'Git', 'API Gateway',
               'Bash', 'Security Groups', 'Auto Scaling', 'Elastic Load Balancing', 'Boto3', 'GitHub', 'SNS'],
        jobs=[job('Skyrise Example Cloud (fictional)', 'Associate Cloud Engineer', 'September 2024', 'Present', [
            'Provisioned EC2 instances, security groups and IAM roles for development environments with Terraform.',
            'Set up a VPC with public and private subnets and NAT for the internal web application.',
            'Configured CloudWatch alarms on CPU and disk usage that notify the team through SNS.',
            'Wrote Python scripts with Boto3 to stop idle development instances outside office hours.',
            'Configured S3 bucket policies and lifecycle rules for application logs.',
            'Maintained Linux servers, applying patches and managing users with Bash scripts.'],
            ['infrastructure', 'networking', 'monitoring', 'automation', 'storage', 'security', 'operations'])],
        projects=[project('Serverless Image Resizer', 'AWS Lambda, S3, API Gateway', [
            'Built an image resizing service where uploads to an S3 bucket trigger a Python AWS Lambda function.',
            'Exposed an upload endpoint through API Gateway that returns a pre-signed S3 URL.',
            'Granted the Lambda function least-privilege IAM permissions for the two buckets it uses.'],
            ['serverless', 'api', 'security', 'storage'])]),
    'data_analyst_fresher': dict(
        role='Data Analyst', years=0, who=person(4, 'Diya Truth'),
        education=[school('B.Com', 'Computer Applications', 'Example Degree College', '2025', '8.2')],
        skills=(['Excel', 'SQL', 'Power BI', 'Python'], ['Pandas'], ['Matplotlib', 'DAX', 'MySQL']),
        tools=['Excel', 'SQL', 'Power BI', 'Python', 'Pandas', 'Matplotlib', 'DAX', 'MySQL', 'Power Query',
               'Pivot Tables', 'Data Cleaning', 'Data Visualization', 'Seaborn', 'Jupyter Notebook', 'NumPy'],
        jobs=[],
        projects=[
            project('Retail Sales Dashboard', 'Power BI, SQL', [
                'Wrote SQL queries in MySQL to combine orders, products and store tables into a monthly sales view.',
                'Cleaned the extracted data in Power Query, fixing date formats and removing duplicate orders.',
                'Built a Power BI dashboard with DAX measures for revenue by region, category and month.',
                'Added slicers for store and date range so managers can filter the report themselves.'],
                ['data', 'cleaning', 'reporting', 'analysis']),
            project('Customer Churn Analysis', 'Python, Pandas', [
                'Analysed a public telecom churn dataset in Python with Pandas to compare churned and retained '
                'customers.',
                'Plotted churn by contract type and tenure with Matplotlib and Seaborn.',
                'Summarised the drivers of churn in a Jupyter Notebook report.'],
                ['analysis', 'visualization', 'reporting'])]),
    'data_engineer_experienced': dict(
        role='Data Engineer', years=6, who=person(5, 'Farhan Truth'),
        education=[school('B.Tech', 'Information Technology', 'Example Institute of Technology', '2019', '7.8')],
        skills=(['Python', 'SQL', 'PySpark', 'Apache Airflow', 'Snowflake'], ['AWS', 'Amazon S3'],
                ['dbt', 'Docker', 'Git', 'Apache Kafka', 'PostgreSQL']),
        tools=['Python', 'SQL', 'PySpark', 'Apache Spark', 'Apache Airflow', 'Snowflake', 'AWS', 'Amazon Web Services',
               'Amazon S3', 'S3', 'dbt', 'Docker', 'Git', 'Apache Kafka', 'Kafka', 'PostgreSQL', 'Amazon EMR',
               'Delta Lake', 'Parquet', 'Great Expectations', 'GitHub', 'Jenkins', 'Star Schema', 'Data Modeling',
               'ETL', 'ELT', 'CI/CD', 'Spark SQL', 'Data Quality'],
        jobs=[
            job('Streamhouse Example Data (fictional)', 'Senior Data Engineer', 'April 2022', 'Present', [
                'Designed the Airflow DAG structure and naming standards for the team\'s ingestion and transformation '
                'pipelines.',
                'Built PySpark jobs on Amazon EMR that read clickstream Parquet files from S3 and load sessionised '
                'tables into Snowflake.',
                'Modelled sales and customer data in Snowflake as a star schema with dbt models and tests.',
                'Consumed order events from Apache Kafka into staging tables for near-real-time reporting.',
                'Added Great Expectations checks to the pipelines and routed failures to the on-call channel.',
                'Reviewed pull requests for pipeline code and paired with junior engineers on Spark tuning.',
                'Packaged pipeline dependencies in Docker images built by Jenkins.'],
                ['orchestration', 'transformation', 'modeling', 'streaming', 'quality', 'review', 'deployment',
                 'ingestion', 'mentoring']),
            job('Example Analytics Services (fictional)', 'Data Engineer', 'July 2019', 'March 2022', [
                'Built Python ETL jobs that moved CRM and billing extracts from PostgreSQL into Snowflake.',
                'Scheduled the daily loads as Apache Airflow DAGs with retries and SLA alerts.',
                'Wrote SQL transformations for finance reporting tables and reconciled totals with the source.',
                'Migrated cron-based shell scripts to Airflow tasks.'],
                ['ingestion', 'orchestration', 'transformation', 'quality', 'migration'])],
        projects=[]),
    'data_scientist_experienced': dict(
        role='Data Scientist', years=2, who=person(6, 'Riya Truth'),
        education=[school('M.Sc', 'Statistics', 'Example University', '2023', '8.5')],
        skills=(['Python', 'Scikit-learn', 'Pandas', 'SQL'], ['NumPy'], ['XGBoost', 'Matplotlib', 'Jupyter Notebook',
                                                                       'Git']),
        tools=['Python', 'Scikit-learn', 'Pandas', 'SQL', 'NumPy', 'XGBoost', 'Matplotlib', 'Jupyter Notebook', 'Git',
               'Seaborn', 'Feature Engineering', 'Machine Learning', 'Statistics', 'A/B Testing', 'Flask',
               'PostgreSQL', 'GitHub', 'Logistic Regression', 'Hyperparameter Tuning', 'Cross-Validation'],
        jobs=[job('Example Insight Labs (fictional)', 'Data Scientist', 'June 2023', 'Present', [
            'Built customer churn models with Scikit-learn and XGBoost from subscription and support data.',
            'Engineered features from usage logs in Pandas and validated them with cross-validation.',
            'Wrote SQL queries in PostgreSQL to assemble training datasets.',
            'Analysed A/B test results for pricing experiments and presented findings to product managers.',
            'Served the scoring model behind a small Flask API for the retention team.'],
            ['modeling', 'features', 'data', 'analysis', 'deployment'])],
        projects=[project('Loan Default Prediction', 'Python, Scikit-learn, Pandas', [
            'Trained logistic regression and gradient boosting models to predict loan default on a public dataset.',
            'Handled class imbalance with class weights and compared models with ROC AUC.',
            'Explained the main risk factors with feature importance plots in Matplotlib.'],
            ['modeling', 'evaluation', 'analysis'])]),
    'devops_experienced': dict(
        role='DevOps Engineer', years=8, who=person(7, 'Karthik Truth'),
        education=[school('B.E', 'Computer Science', 'Example Engineering College', '2017', '7.2')],
        skills=(['AWS', 'Docker', 'Kubernetes', 'Terraform', 'Jenkins', 'Linux'], ['Ansible', 'Prometheus'],
                ['Grafana', 'Helm', 'Bash', 'Python', 'Git', 'Nginx']),
        tools=['AWS', 'Amazon Web Services', 'Docker', 'Kubernetes', 'Terraform', 'Jenkins', 'Linux', 'Ansible',
               'Prometheus', 'Grafana', 'Helm', 'Bash', 'Python', 'Git', 'Nginx', 'Amazon EKS', 'EKS', 'EC2', 'IAM',
               'VPC', 'CloudWatch', 'Argo CD', 'GitHub', 'Shell Scripting', 'CI/CD', 'Infrastructure as Code',
               'Amazon S3', 'S3', 'Apache', 'Alertmanager', 'Trivy'],
        jobs=[
            job('Example Platform Works (fictional)', 'Senior DevOps Engineer', 'February 2021', 'Present', [
                'Designed reusable Terraform modules for VPC, EKS and IAM used by every product team.',
                'Built Jenkins shared libraries for build, test and Docker image publishing across services.',
                'Moved deployments to Helm charts released through Argo CD with a pull-request approval step.',
                'Set up Prometheus, Alertmanager and Grafana dashboards for cluster and service health.',
                'Led incident reviews and wrote runbooks for the on-call rotation.',
                'Added Trivy image scanning to the pipelines and blocked images with critical findings.',
                'Mentored two junior engineers on Kubernetes troubleshooting and Terraform reviews.'],
                ['infrastructure', 'deployment', 'monitoring', 'security', 'incident', 'mentoring', 'review']),
            job('Example Hosting Services (fictional)', 'System Administrator', 'June 2017', 'January 2021', [
                'Administered Linux web servers running Nginx and Apache for hosted customer sites.',
                'Automated server setup and patching with Ansible playbooks.',
                'Wrote Bash scripts for log rotation and nightly backups to S3.',
                'Containerised internal tools with Docker.'],
                ['operations', 'automation', 'backup', 'deployment'])],
        projects=[]),
    'dotnet_experienced': dict(
        role='.NET Developer', years=5, who=person(8, 'Sneha Truth'),
        education=[school('MCA', 'Computer Applications', 'Example University', '2019', '8.1')],
        skills=(['C#', 'ASP.NET Core', 'SQL Server'], ['Entity Framework Core', 'Azure DevOps'],
                ['xUnit', 'LINQ', 'Git', 'Microsoft Azure', 'Angular']),
        tools=['C#', 'ASP.NET Core', 'SQL Server', 'Entity Framework Core', 'Azure DevOps', 'xUnit', 'LINQ', 'Git',
               'Microsoft Azure', 'Azure', 'Angular', 'Azure App Service', 'Moq', 'REST APIs', 'Swagger', 'JWT',
               'Web API', '.NET', 'Dependency Injection', 'Azure Service Bus', 'T-SQL', 'Stored Procedures'],
        jobs=[job('Example Ledger Systems (fictional)', 'Software Engineer', 'January 2020', 'Present', [
            'Developed ASP.NET Core Web APIs in C# for invoice creation, approval and payment status.',
            'Designed the SQL Server schema and wrote stored procedures for month-end reconciliation.',
            'Used Entity Framework Core with LINQ for data access and migrations.',
            'Secured the APIs with JWT bearer authentication and role-based policies.',
            'Wrote unit tests with xUnit and Moq for the approval rules.',
            'Built Azure DevOps pipelines that deploy the APIs to Azure App Service.',
            'Published invoice events to Azure Service Bus for the reporting service.',
            'Reviewed pull requests and documented API contracts in Swagger.'],
            ['api', 'database', 'security', 'testing', 'deployment', 'messaging', 'review', 'documentation'])],
        projects=[]),
    'frontend_experienced': dict(
        role='Frontend Developer', years=2, who=person(9, 'Aarav Truth'), education=[BTECH],
        skills=(['React.js', 'JavaScript', 'HTML', 'CSS'], ['TypeScript', 'Redux'], ['Jest', 'Tailwind CSS', 'Git',
                                                                                    'React Testing Library']),
        tools=['React.js', 'JavaScript', 'HTML', 'CSS', 'TypeScript', 'Redux', 'Redux Toolkit', 'Jest', 'Tailwind CSS',
               'Git', 'React Testing Library', 'REST APIs', 'Axios', 'React Router', 'Responsive Design', 'Vite',
               'GitHub', 'Figma', 'Accessibility', 'localStorage'],
        jobs=[job('Example Webcraft Studio (fictional)', 'Frontend Developer', 'May 2023', 'Present', [
            'Built React.js components in TypeScript for the customer booking portal from Figma designs.',
            'Managed booking and user state with Redux Toolkit slices.',
            'Connected forms to REST APIs with Axios and showed validation errors from the server.',
            'Made the pages responsive with Tailwind CSS and fixed keyboard accessibility issues.',
            'Wrote unit tests with Jest and React Testing Library for form components.'],
            ['interface', 'state', 'api', 'responsive', 'testing'])],
        projects=[project('Movie Watchlist App', 'React.js, TypeScript', [
            'Built a movie watchlist in React.js and TypeScript that searches a public movie API.',
            'Saved the watchlist in localStorage so it survives a page reload.',
            'Added React Router pages for search results and movie details.'],
            ['interface', 'api', 'storage'])]),
    'fullstack_fresher': dict(
        role='Full Stack Developer', years=0, who=person(10, 'Tara Truth'), education=[BTECH],
        skills=(['JavaScript', 'React.js', 'Node.js', 'MongoDB'], ['Express.js'], ['HTML', 'CSS', 'Git', 'JWT']),
        tools=['JavaScript', 'React.js', 'Node.js', 'MongoDB', 'Express.js', 'HTML', 'CSS', 'Git', 'JWT', 'Mongoose',
               'REST APIs', 'bcrypt', 'GitHub', 'Postman', 'localStorage', 'Bootstrap'],
        jobs=[],
        projects=[
            project('Online Bookstore', 'React.js, Node.js, Express.js, MongoDB', [
                'Built a bookstore with a React.js catalogue, cart and checkout pages.',
                'Wrote Express.js REST APIs for books, carts and orders with Mongoose models in MongoDB.',
                'Added sign-up and login with JWT tokens and bcrypt password hashing.',
                'Tested the APIs with Postman collections.'],
                ['interface', 'api', 'database', 'security', 'testing']),
            project('Task Manager', 'JavaScript, HTML, CSS', [
                'Built a task manager in plain JavaScript with add, edit, complete and delete actions.',
                'Persisted tasks in localStorage and filtered them by status.'],
                ['interface', 'storage'])]),
    'java_backend_experienced': dict(
        role='Java Backend Developer', years=4, who=person(11, 'Rohan Truth'),
        education=[school('B.Tech', 'Computer Science', 'Example Institute of Technology', '2021', '7.9')],
        skills=(['Java', 'Spring Boot', 'MySQL'], ['Hibernate', 'JUnit'], ['Mockito', 'Maven', 'Docker', 'Git',
                                                                           'Apache Kafka']),
        tools=['Java', 'Spring Boot', 'MySQL', 'Hibernate', 'JUnit', 'Mockito', 'Maven', 'Docker', 'Git', 'Apache Kafka',
               'Kafka', 'Spring Data JPA', 'Spring Security', 'REST APIs', 'Microservices', 'Postman', 'Swagger',
               'Redis', 'Jenkins', 'GitHub', 'JWT', 'Flyway', 'Spring MVC'],
        jobs=[job('Example Payments Tech (fictional)', 'Software Engineer', 'June 2021', 'Present', [
            'Developed Spring Boot REST APIs for merchant onboarding and payment refunds.',
            'Mapped the payments schema in MySQL with Spring Data JPA and Hibernate, using Flyway migrations.',
            'Published refund events to Apache Kafka and consumed settlement events from the ledger service.',
            'Cached merchant configuration in Redis to cut repeated database reads.',
            'Secured the APIs with Spring Security and JWT.',
            'Wrote JUnit and Mockito tests for the refund rules and integration tests for the repositories.',
            'Built Docker images with Maven and deployed them through Jenkins.',
            'Documented the APIs with Swagger and reviewed teammates\' pull requests.'],
            ['api', 'database', 'messaging', 'caching', 'security', 'testing', 'deployment', 'documentation',
             'review'])],
        projects=[]),
    'mern_fresher': dict(
        role='MERN Stack Developer', years=0, who=person(12, 'Meghana Truth'), education=[BTECH],
        skills=(['MongoDB', 'Express.js', 'React.js', 'Node.js'], ['JavaScript'], ['Redux', 'JWT', 'Git',
                                                                                  'Tailwind CSS']),
        tools=['MongoDB', 'Express.js', 'React.js', 'Node.js', 'JavaScript', 'Redux', 'JWT', 'Git', 'Tailwind CSS',
               'Mongoose', 'REST APIs', 'Socket.IO', 'GitHub', 'Postman', 'Stripe', 'bcrypt'],
        jobs=[],
        projects=[project('Food Delivery App', 'MongoDB, Express.js, React.js, Node.js', [
            'Built a food ordering app with a React.js menu, cart and order tracking pages.',
            'Designed Mongoose schemas for restaurants, menu items and orders in MongoDB.',
            'Wrote Express.js REST APIs with JWT authentication for customers and restaurant owners.',
            'Pushed order status updates to customers with Socket.IO.',
            'Managed the cart in Redux and styled the pages with Tailwind CSS.'],
            ['interface', 'database', 'api', 'security', 'realtime', 'state'])]),
    'python_backend_fresher': dict(
        role='Python Backend Developer', years=1, who=person(13, 'Kabir Truth'), education=[BTECH],
        skills=(['Python', 'Django', 'SQL'], ['PostgreSQL', 'Git'], ['Django REST Framework', 'Docker', 'pytest']),
        tools=['Python', 'Django', 'SQL', 'PostgreSQL', 'Git', 'Django REST Framework', 'Docker', 'pytest',
               'REST APIs', 'Django ORM', 'GitHub', 'Postman', 'JWT', 'Swagger', 'Celery', 'Redis'],
        jobs=[job('Example Apps Studio (fictional)', 'Python Developer Intern', 'January 2025', 'June 2025', [
            'Built Django REST Framework endpoints for the appointment booking module.',
            'Wrote Django ORM queries and PostgreSQL migrations for appointments and doctors.',
            'Added pytest tests for the booking rules.',
            'Fixed bugs reported by QA and documented the endpoints in Swagger.'],
            ['api', 'database', 'testing', 'documentation'])],
        projects=[project('Blog API', 'Python, Django, PostgreSQL', [
            'Built a blog REST API with Django REST Framework for posts, comments and tags.',
            'Added JWT login and permissions so only authors can edit their posts.',
            'Ran the API and PostgreSQL in Docker containers for local development.'],
            ['api', 'security', 'deployment'])]),
}


def application(spec, tier):
    minimal, more, rest = spec['skills']
    skills = {'minimal': minimal, 'incomplete': minimal + more, 'detailed': minimal + more + rest}[tier]
    jobs = []
    for item in spec['jobs']:
        lines = {'minimal': [], 'incomplete': item['lines'][:2], 'detailed': item['lines']}[tier]
        jobs.append({'company': item['company'], 'position': item['position'], 'start': item['start'],
                     'end': item['end'], 'location': '', 'responsibilities': '\n'.join(lines)})
    projects = []
    for item in spec['projects']:
        details = {'minimal': [], 'incomplete': item['details'][:1], 'detailed': item['details']}[tier]
        projects.append({'name': item['name'], 'stack': item['stack'], 'description': '\n'.join(details)})
    return {'role': spec['role'], 'years_of_experience': spec['years'], **spec['who'], 'work_experience': jobs,
            'education': spec['education'], 'projects': projects, 'coding_platforms': [],
            'skills': ', '.join(skills), 'certifications': '', 'achievements': ''}


def truth(spec):
    level = ('fresher' if spec['years'] < 1 else 'junior' if spec['years'] < 3 else 'mid' if spec['years'] < 6
             else 'senior')
    return {'role': spec['role'], 'years': spec['years'], 'level': level, 'tools': spec['tools'],
            'jobs': [{'position': j['position'], 'lines': j['lines'], 'themes': j['themes']} for j in spec['jobs']],
            'projects': {p['name']: {'stack': p['stack'], 'details': p['details'], 'themes': p['themes']}
                         for p in spec['projects']}}


if __name__ == '__main__':
    (HERE / 'truth').mkdir(exist_ok=True)
    for tier in ('minimal', 'incomplete', 'detailed'):
        (HERE / tier).mkdir(exist_ok=True)
        for name, spec in PEOPLE.items():
            (HERE / tier / f'{name}.json').write_text(
                json.dumps(application(spec, tier), indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    for name, spec in PEOPLE.items():
        (HERE / 'truth' / f'{name}.json').write_text(json.dumps(truth(spec), indent=1, ensure_ascii=False) + '\n',
                                                     encoding='utf-8')
