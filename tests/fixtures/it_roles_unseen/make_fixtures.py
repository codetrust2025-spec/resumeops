"""52 fictional IT candidates never used to develop ResumeOps: the 13 designations at four levels each.

Written and committed before the changes they judge (December 2026: every claim stated or confirmed). Do not tune the
product on them: develop on it_roles_truth, and add new people here when these have been used to fix something.

Unlike it_roles_truth, the truth is kept per job and per project: a tool the person used in one job is not true of
another. ``applications/<name>.json`` is what ResumeOps receives, at one level of input per person (minimal: names, dates
and a few skills; incomplete: a line or two; detailed: every line); ``truth/<name>.json`` never reaches it. Some people
only assisted with a task, so a resume that says they built it is wrong. All people, employers and contacts are
invented. Run again after editing."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMPANIES = ('Example Orchid Systems', 'Example Banyan Labs', 'Example Monsoon Digital', 'Example Saffron Tech')
split = lambda text: [item.strip() for item in text.split(',') if item.strip()]  # noqa: E731


def job(position, start, end, used, *lines):
    return {'position': position, 'start': start, 'end': end, 'tools': split(used), 'lines': list(lines)}


def project(name, stack, used, *lines):
    return {'name': name, 'stack': stack, 'tools': split(stack + ', ' + used), 'lines': list(lines)}


NOW = 'Present'
# role: {level: (input tier, years, skills typed in the form, [jobs], [projects])}
PEOPLE = {
    'Android Developer': {
        'fresher': ('minimal', 0, 'Kotlin, XML, SQLite', [], [
            project('Bus Pass Reminder', 'Kotlin, SQLite', 'AlarmManager, Android Studio, Git, Material Design'),
            project('Recipe Box', 'Kotlin, Retrofit', 'Glide, RecyclerView, Android Studio, Git')]),
        'junior': ('minimal', 1, 'Kotlin, Jetpack Compose, Git', [
            job('Android Developer', 'March 2025', NOW, 'Kotlin, Jetpack Compose, Git, Hilt, Retrofit, Room, Coroutines, '
                'Android Studio, JUnit, Bitbucket')], []),
        'mid': ('incomplete', 4, 'Kotlin, Java, MVVM, Dagger', [
            job('Android Engineer', 'June 2022', NOW, 'Kotlin, Java, MVVM, Dagger, RxJava, Retrofit, Espresso, Gradle, Git, '
                'Firebase Crashlytics, Android Studio',
                'Built the ticket booking screens in Kotlin with MVVM.',
                'Assisted the release engineer with Gradle build flavours.')], []),
        'senior': ('detailed', 9, 'Kotlin, Java, Jetpack Compose, Coroutines, Hilt, Room, Gradle, Git', [
            job('Senior Android Developer', 'April 2021', NOW, 'Kotlin, Jetpack Compose, Coroutines, Hilt, Room, Gradle, Git, '
                'Flow, Detekt, Macrobenchmark, Android Studio, GitHub Actions',
                'Split the field service app into Gradle feature modules with Hilt.',
                'Moved the work order screens from XML layouts to Jetpack Compose.',
                'Built offline sync of work orders with Room, Coroutines and Flow.',
                'Reviewed pull requests and mentored two junior developers.',
                'Added Detekt rules to the GitHub Actions build.'),
            job('Android Developer', 'July 2017', 'March 2021', 'Java, Kotlin, SQLite, Volley, Git, Android Studio, JUnit',
                'Developed attendance and leave screens in Java.',
                'Stored attendance records in SQLite and synced them over REST APIs with Volley.',
                'Wrote JUnit tests for the leave balance rules.')], [])},
    'Automation Tester': {
        'fresher': ('minimal', 0, 'Java, Selenium, SQL', [], [
            project('Hotel Site Test Suite', 'Java, Selenium, TestNG', 'Maven, Git, Page Object Model')]),
        'junior': ('incomplete', 2, 'Python, Pytest, Playwright', [
            job('QA Engineer', 'January 2025', NOW, 'Python, Pytest, Playwright, Git, GitLab CI, Allure, Postman, Jira',
                'Wrote Playwright tests in Python for the claims portal.',
                'Helped the team triage nightly failures.')], []),
        'mid': ('detailed', 5, 'JavaScript, Cypress, Postman, Jira, Azure DevOps, Git', [
            job('SDET', 'August 2021', NOW, 'JavaScript, Cypress, Postman, Newman, Jira, Azure DevOps, Git, Cucumber, Docker',
                'Built a Cypress framework in JavaScript for the policy renewal site.',
                'Ran Postman collections with Newman in an Azure DevOps pipeline.',
                'Wrote Cucumber scenarios with the business analysts.',
                'Assisted in performance test planning.')], []),
        'senior': ('minimal', 8, 'Java, Selenium, Rest Assured, Jenkins, SQL', [
            job('Lead Automation Engineer', 'May 2022', NOW, 'Java, Selenium, Rest Assured, Jenkins, SQL, TestNG, Maven, '
                'Docker, Selenium Grid, Git, Jira, Oracle, Page Object Model'),
            job('Test Engineer', 'June 2018', 'April 2022', 'Selenium, Java, SQL, HP ALM, Jira, TestNG, Oracle')], [])},
    'AWS Cloud Engineer': {
        'fresher': ('incomplete', 0, 'AWS, Linux, Python', [
            job('Cloud Intern', 'January 2026', 'June 2026', 'AWS, EC2, S3, IAM, Linux, CloudWatch, Bash',
                'Helped set up EC2 instances and S3 buckets for a training environment.')], [
            project('Static Site Hosting', 'AWS, S3, CloudFront', 'Route 53, IAM, Git',
                    'Hosted a personal site on S3 behind CloudFront.')]),
        'junior': ('detailed', 2, 'AWS, Terraform, Linux, Python, Git', [
            job('Cloud Support Engineer', 'December 2024', NOW, 'AWS, Terraform, Linux, Python, Git, Lambda, CloudWatch, IAM, '
                'SNS, EC2, VPC, Systems Manager',
                'Wrote Lambda functions in Python that stop unused EC2 instances every evening.',
                'Created CloudWatch alarms that notify the team through SNS.',
                'Assisted with moving VPC settings into Terraform.',
                'Patched Linux servers with Systems Manager.')], []),
        'mid': ('minimal', 4, 'AWS, CloudFormation, Docker, Jenkins', [
            job('AWS Engineer', 'October 2022', NOW, 'AWS, CloudFormation, Docker, Jenkins, Amazon ECS, ECR, IAM, VPC, '
                'CloudWatch, Python, Linux, Git, EC2, S3')], []),
        'senior': ('minimal', 10, 'AWS, Terraform, Kubernetes, Python, Linux', [
            job('Senior Cloud Engineer', 'February 2021', NOW, 'AWS, Terraform, Kubernetes, Amazon EKS, EKS, Python, Linux, '
                'IAM, VPC, Helm, GitLab CI, GitLab, CloudWatch, S3, EC2, KMS, Git, Bash'),
            job('Systems Engineer', 'June 2016', 'January 2021', 'Linux, Bash, Nagios, VMware, Apache, AWS, EC2, Python')], [])},
    'Data Analyst': {
        'fresher': ('detailed', 0, 'Excel, SQL, Tableau, Python', [], [
            project('Rainfall Trends Dashboard', 'Tableau, Excel', 'CSV, Tableau Public',
                    'Cleaned ten years of district rainfall data in Excel.',
                    'Built a Tableau dashboard that compares monsoon rainfall by district and year.',
                    'Published the dashboard on Tableau Public.'),
            project('Library Loans Analysis', 'SQL, Python, Pandas', 'SQLite, Matplotlib, Jupyter Notebook, NumPy',
                    'Queried the loan records with SQL to find the most borrowed categories.',
                    'Plotted monthly loans with Pandas and Matplotlib.')]),
        'junior': ('minimal', 1, 'SQL, Power BI, Excel', [
            job('Junior Data Analyst', 'May 2025', NOW, 'SQL, Power BI, Excel, DAX, Power Query, SQL Server, SharePoint')], []),
        'mid': ('minimal', 5, 'SQL, Python, Looker, BigQuery', [
            job('Data Analyst', 'September 2021', NOW, 'SQL, Python, Looker, BigQuery, Pandas, Google Sheets, dbt, LookML, '
                'Git, Google Cloud Platform')], []),
        'senior': ('incomplete', 9, 'SQL, Tableau, Snowflake, Excel, Python', [
            job('Senior Data Analyst', 'March 2022', NOW, 'SQL, Tableau, Snowflake, Excel, Python, dbt, Git, Pandas, Jira',
                'Owned the churn and retention dashboards in Tableau.',
                'Defined the KPI glossary with finance and marketing.'),
            job('MIS Executive', 'June 2017', 'February 2022', 'Excel, VBA, SQL, MySQL, Power Query',
                'Prepared daily collection reports in Excel with VBA macros.')], [])},
    'Data Engineer': {
        'fresher': ('minimal', 0, 'Python, SQL, PostgreSQL', [], [
            project('Air Quality Pipeline', 'Python, PostgreSQL', 'Pandas, Docker, cron, Git, requests')]),
        'junior': ('minimal', 2, 'Python, SQL, Azure Data Factory', [
            job('Associate Data Engineer', 'November 2024', NOW, 'Python, SQL, Azure Data Factory, Azure Data Lake Storage, '
                'Azure SQL Database, Azure DevOps, Git, Microsoft Azure, T-SQL')], []),
        'mid': ('incomplete', 5, 'Python, SQL, BigQuery, Airflow', [
            job('Data Engineer', 'July 2021', NOW, 'Python, SQL, BigQuery, Airflow, Apache Airflow, Cloud Storage, Dataflow, '
                'Pub/Sub, Git, Google Cloud Platform, Cloud Composer, Terraform',
                'Built Airflow DAGs that load partner files into BigQuery.',
                'Supported the analytics team with SQL query tuning.')], []),
        'senior': ('detailed', 8, 'Scala, Spark, Kafka, Databricks, Python, SQL, Delta Lake', [
            job('Senior Data Engineer', 'January 2022', NOW, 'Scala, Spark, Apache Spark, Kafka, Apache Kafka, Databricks, '
                'Python, SQL, Delta Lake, Azure, Microsoft Azure, Git, Structured Streaming, Unity Catalog',
                'Built Spark Structured Streaming jobs in Scala that read meter events from Kafka into Delta Lake.',
                'Designed bronze, silver and gold tables in Databricks for billing.',
                'Set up Unity Catalog permissions with the security team.',
                'Mentored one junior engineer on Spark tuning.'),
            job('ETL Developer', 'June 2018', 'December 2021', 'Informatica PowerCenter, Oracle, SQL, PL/SQL, Unix, '
                'Control-M, Shell Scripting',
                'Developed Informatica PowerCenter mappings that load policy data into Oracle.',
                'Scheduled the nightly loads in Control-M.',
                'Assisted with the Oracle version upgrade.')], [])},
    'Data Scientist': {
        'fresher': ('minimal', 0, 'Python, Pandas, Scikit-learn', [], [
            project('Crop Yield Prediction', 'Python, Pandas, Scikit-learn', 'NumPy, Matplotlib, Jupyter Notebook, Random Forest'),
            project('Movie Review Sentiment', 'Python, NLTK', 'Scikit-learn, Pandas, TF-IDF, Jupyter Notebook')]),
        'junior': ('incomplete', 2, 'Python, SQL, XGBoost', [
            job('Junior Data Scientist', 'February 2025', NOW, 'Python, SQL, XGBoost, Pandas, Scikit-learn, MLflow, Git, '
                'PostgreSQL, Jupyter Notebook, SHAP',
                'Trained XGBoost models that rank overdue invoices by risk.',
                'Assisted a senior data scientist with feature selection.')], []),
        'mid': ('detailed', 5, 'Python, PyTorch, NLP, SQL, Docker, FastAPI', [
            job('Data Scientist', 'April 2021', NOW, 'Python, PyTorch, NLP, SQL, Docker, FastAPI, Hugging Face, Transformers, '
                'BERT, Git, spaCy, Weights & Biases',
                'Fine-tuned a BERT model in PyTorch to route support tickets.',
                'Served the model with FastAPI in a Docker container.',
                'Labelled training tickets with the support leads.',
                'Contributed to the annotation guidelines.')], []),
        'senior': ('minimal', 9, 'Python, R, SQL, Spark, TensorFlow', [
            job('Senior Data Scientist', 'August 2021', NOW, 'Python, SQL, Spark, PySpark, TensorFlow, Scikit-learn, Airflow, '
                'Pandas, Git, MLflow, Databricks, A/B Testing'),
            job('Statistical Analyst', 'June 2017', 'July 2021', 'R, SQL, SAS, Excel, ggplot2, Regression Analysis')], [])},
    'DevOps Engineer': {
        'fresher': ('incomplete', 0, 'Linux, Docker, Git', [], [
            project('Blog Deployment Pipeline', 'Docker, GitHub Actions, Nginx', 'Linux, Git, GitHub, DigitalOcean, Bash',
                    'Deployed a blog in Docker containers behind Nginx.')]),
        'junior': ('detailed', 1, 'Linux, Bash, Ansible, GitLab CI, Docker', [
            job('Junior DevOps Engineer', 'September 2025', NOW, 'Linux, Bash, Ansible, GitLab CI, GitLab, Docker, Git, '
                'Zabbix, Nginx',
                'Wrote Ansible playbooks that configure Nginx on new servers.',
                'Added Docker build stages to the GitLab CI pipelines.',
                'Assisted with on-call alerts from Zabbix.')], []),
        'mid': ('minimal', 4, 'Azure, Azure DevOps, Docker, Terraform', [
            job('DevOps Engineer', 'November 2022', NOW, 'Azure, Microsoft Azure, Azure DevOps, Docker, Terraform, AKS, '
                'Azure Kubernetes Service, Kubernetes, Helm, PowerShell, Git, Azure Monitor, YAML, Azure Key Vault, Linux')], []),
        'senior': ('minimal', 11, 'GCP, Kubernetes, Terraform, Python, Linux', [
            job('Lead DevOps Engineer', 'March 2021', NOW, 'GCP, Google Cloud Platform, Kubernetes, GKE, '
                'Google Kubernetes Engine, Terraform, Python, Linux, Argo CD, Prometheus, Grafana, Git, Helm, GitHub, '
                'GitHub Actions, Vault, HashiCorp Vault, Cloud Build'),
            job('Linux Administrator', 'June 2015', 'February 2021', 'Linux, Bash, Puppet, Nagios, Apache, MySQL, Red Hat, '
                'Shell Scripting')], [])},
    '.NET Developer': {
        'fresher': ('detailed', 0, 'C#, ASP.NET MVC, SQL Server, HTML, CSS', [], [
            project('Clinic Queue System', 'C#, ASP.NET MVC, SQL Server', 'Entity Framework, Bootstrap, HTML, CSS, '
                    'Visual Studio, Git, MVC, LINQ',
                    'Built a clinic queue site in ASP.NET MVC with token and doctor screens.',
                    'Stored patients and tokens in SQL Server through Entity Framework.',
                    'Styled the pages with Bootstrap.')]),
        'junior': ('minimal', 2, 'C#, .NET Core, SQL Server', [
            job('Software Developer', 'October 2024', NOW, 'C#, .NET Core, .NET, SQL Server, Entity Framework Core, Swagger, '
                'Git, xUnit, Visual Studio, REST APIs, ASP.NET Core, Web API, ASP.NET Core Web API')], []),
        'mid': ('minimal', 5, 'C#, ASP.NET Core, Blazor, PostgreSQL', [
            job('.NET Developer', 'December 2021', NOW, 'C#, .NET, ASP.NET Core, Blazor, PostgreSQL, Dapper, Docker, SignalR, Git, '
                'NUnit, RabbitMQ, REST APIs, GitHub Actions')], []),
        'senior': ('incomplete', 10, 'C#, .NET, Azure, SQL Server, Microservices', [
            job('Senior .NET Engineer', 'July 2021', NOW, 'C#, .NET, Azure, Microsoft Azure, SQL Server, Microservices, '
                'Azure Functions, Azure Service Bus, Entity Framework Core, Git, Azure DevOps, Docker, xUnit, REST APIs, '
                'ASP.NET Core, Application Insights',
                'Split the order module into .NET microservices.',
                'Designed Azure Service Bus topics for order events.'),
            job('Software Engineer', 'June 2016', 'June 2021', 'C#, ASP.NET, WCF, SQL Server, jQuery, TFS, ADO.NET, .NET, '
                'JavaScript, IIS, Stored Procedures',
                'Worked on WCF services for the dealer portal.')], [])},
    'Frontend Developer': {
        'fresher': ('minimal', 0, 'HTML, CSS, JavaScript', [], [
            project('Quiz Night', 'HTML, CSS, JavaScript', 'LocalStorage, Netlify, Git'),
            project('Weather Card', 'React.js, CSS', 'JavaScript, Axios, OpenWeather API, Vite, Git')]),
        'junior': ('minimal', 1, 'Vue.js, JavaScript, SCSS', [
            job('Frontend Developer', 'April 2025', NOW, 'Vue.js, JavaScript, SCSS, Pinia, Vite, Git, Figma, Axios, HTML, CSS, '
                'REST APIs, Vitest')], []),
        'mid': ('incomplete', 4, 'Angular, TypeScript, RxJS, HTML, CSS', [
            job('UI Developer', 'February 2023', NOW, 'Angular, TypeScript, RxJS, HTML, CSS, NgRx, Jasmine, Karma, Git, '
                'Angular Material, REST APIs, Jira',
                'Built the loan application wizard in Angular with reactive forms.',
                'Helped move shared components into a library.')], []),
        'senior': ('detailed', 8, 'React.js, TypeScript, Next.js, Redux, Jest, Webpack, CSS', [
            job('Senior Frontend Engineer', 'May 2021', NOW, 'React.js, TypeScript, Next.js, Redux, Redux Toolkit, Jest, '
                'Storybook, Cypress, CSS, Git, GitHub Actions, GraphQL, Apollo Client, Tailwind CSS',
                'Rebuilt the product catalogue in Next.js with server-side rendering.',
                'Created a Storybook component library in React.js and TypeScript.',
                'Fetched catalogue data with Apollo Client from a GraphQL API.',
                'Reviewed pull requests for a team of five.'),
            job('Web Developer', 'August 2018', 'April 2021', 'JavaScript, jQuery, HTML, CSS, Bootstrap, Webpack, PHP, Git',
                'Developed campaign pages in HTML, CSS and jQuery.',
                'Bundled scripts with Webpack.',
                'Assisted in the redesign of the careers site.')], [])},
    'Full Stack Developer': {
        'fresher': ('minimal', 0, 'JavaScript, Node.js, MySQL', [], [
            project('Hostel Mess Planner', 'React.js, Node.js, MySQL', 'Express.js, JavaScript, Bootstrap, Git, Postman'),
            project('Notes Share', 'PHP, MySQL', 'HTML, CSS, Bootstrap, XAMPP')]),
        'junior': ('incomplete', 1, 'React.js, Node.js, PostgreSQL', [
            job('Full Stack Developer', 'June 2025', NOW, 'React.js, Node.js, PostgreSQL, Express.js, Prisma, TypeScript, Git, '
                'Docker, REST APIs, JavaScript, Jest',
                'Built the vendor onboarding form in React.js with an Express.js API.',
                'Assisted with database migrations in Prisma.')], []),
        'mid': ('detailed', 5, 'Angular, Spring Boot, Java, MySQL, Docker', [
            job('Full Stack Engineer', 'October 2021', NOW, 'Angular, TypeScript, Spring Boot, Java, MySQL, Docker, Git, Jenkins, '
                'JUnit, REST APIs, Hibernate, Spring Security, Maven',
                'Built warehouse stock screens in Angular.',
                'Developed Spring Boot REST APIs for stock transfers backed by MySQL.',
                'Wrote JUnit tests for the transfer rules.',
                'Contributed to the Jenkins build pipeline.')], []),
        'senior': ('minimal', 9, 'React.js, Python, Django, AWS, PostgreSQL', [
            job('Senior Full Stack Developer', 'January 2022', NOW, 'React.js, Python, Django, AWS, PostgreSQL, TypeScript, '
                'Docker, Redis, Celery, S3, EC2, Git, Django REST Framework, GitHub Actions, REST APIs, JavaScript'),
            job('Web Developer', 'June 2017', 'December 2021', 'PHP, Laravel, MySQL, JavaScript, jQuery, Git, HTML, CSS, '
                'Bootstrap')], [])},
    'Java Backend Developer': {
        'fresher': ('incomplete', 0, 'Java, Spring Boot, MySQL', [], [
            project('Parking Slot API', 'Java, Spring Boot, MySQL', 'Hibernate, JPA, Spring Data JPA, Postman, Maven, Git, REST APIs',
                    'Built REST APIs in Spring Boot to book and release parking slots.')]),
        'junior': ('detailed', 2, 'Java, Spring Boot, PostgreSQL, Git, JUnit', [
            job('Java Developer', 'December 2024', NOW, 'Java, Spring Boot, PostgreSQL, Git, JUnit, Mockito, REST APIs, Maven, '
                'Flyway, Docker, Swagger',
                'Developed Spring Boot endpoints for school fee receipts.',
                'Added Flyway migrations for the receipts tables in PostgreSQL.',
                'Wrote JUnit and Mockito tests for the late fee rules.',
                'Assisted with API documentation in Swagger.')], []),
        'mid': ('minimal', 5, 'Java, Quarkus, Kafka, MongoDB', [
            job('Backend Engineer', 'August 2021', NOW, 'Java, Quarkus, Kafka, Apache Kafka, MongoDB, Docker, Kubernetes, Gradle, '
                'JUnit, Git, REST APIs, Testcontainers, Microservices')], []),
        'senior': ('minimal', 12, 'Java, Spring Boot, Oracle, Redis, Microservices', [
            job('Senior Java Engineer', 'May 2020', NOW, 'Java, Spring Boot, Oracle, Redis, Microservices, RabbitMQ, Docker, '
                'Jenkins, JUnit, Mockito, Git, Spring Security, Spring Cloud, REST APIs, Maven, SonarQube, Hibernate'),
            job('Java Developer', 'June 2014', 'April 2020', 'Java, JSP, Servlets, Struts, Oracle, Hibernate, Ant, SVN, SQL, '
                'Tomcat, PL/SQL')], [])},
    'MERN Stack Developer': {
        'fresher': ('detailed', 0, 'MongoDB, Express.js, React.js, Node.js, JavaScript', [], [
            project('Second Hand Books', 'MongoDB, Express.js, React.js, Node.js', 'Mongoose, JWT, Cloudinary, JavaScript, Git, '
                    'Multer, REST APIs',
                    'Built listing and search pages in React.js for used textbooks.',
                    'Wrote Express.js APIs with JWT login for sellers.',
                    'Uploaded book photos to Cloudinary with Multer.',
                    'Modelled books and sellers with Mongoose.')]),
        'junior': ('minimal', 2, 'React.js, Node.js, MongoDB', [
            job('MERN Developer', 'January 2025', NOW, 'React.js, Node.js, MongoDB, Express.js, Mongoose, Redux, JWT, Git, '
                'JavaScript, REST APIs, Tailwind CSS, Postman')], []),
        'mid': ('minimal', 4, 'MongoDB, Express.js, React.js, Node.js, TypeScript', [
            job('Software Engineer', 'March 2022', NOW, 'MongoDB, Express.js, React.js, Node.js, TypeScript, Redis, Socket.IO, '
                'Docker, Jest, Git, AWS, S3, REST APIs, JavaScript, Next.js')], []),
        'senior': ('incomplete', 8, 'React.js, Node.js, MongoDB, NestJS, AWS', [
            job('Senior MERN Developer', 'June 2021', NOW, 'React.js, Node.js, MongoDB, NestJS, AWS, TypeScript, Docker, Lambda, '
                'Git, Jest, GraphQL, GitHub Actions, S3, JavaScript, Redis',
                'Built the tutor scheduling service in NestJS with MongoDB.',
                'Mentored three developers through code reviews.'),
            job('Frontend Developer', 'July 2018', 'May 2021', 'JavaScript, React.js, Redux, HTML, CSS, SCSS, Git, Jest',
                'Developed student progress pages in React.js.')], [])},
    'Python Backend Developer': {
        'fresher': ('minimal', 0, 'Python, Flask, MySQL', [], [
            project('Event Tickets API', 'Python, Flask, MySQL', 'SQLAlchemy, JWT, Postman, Git, REST APIs'),
            project('PDF Merge Tool', 'Python', 'PyPDF2, Tkinter, Git')]),
        'junior': ('minimal', 1, 'Python, FastAPI, PostgreSQL', [
            job('Backend Developer', 'July 2025', NOW, 'Python, FastAPI, PostgreSQL, SQLAlchemy, Alembic, Pydantic, Docker, '
                'Pytest, Git, REST APIs, Swagger')], []),
        'mid': ('incomplete', 5, 'Python, Django, Celery, Redis, PostgreSQL', [
            job('Python Developer', 'May 2021', NOW, 'Python, Django, Celery, Redis, PostgreSQL, Django REST Framework, Docker, '
                'Pytest, Git, GitLab, GitLab CI, AWS, S3, REST APIs, Nginx, Gunicorn',
                'Built Django REST endpoints for courier bookings.',
                'Helped tune slow PostgreSQL queries.')], []),
        'senior': ('detailed', 9, 'Python, FastAPI, Kafka, AWS, PostgreSQL, Docker, Kubernetes', [
            job('Senior Backend Engineer', 'October 2021', NOW, 'Python, FastAPI, Kafka, Apache Kafka, AWS, PostgreSQL, Docker, '
                'Kubernetes, Git, Pytest, Asyncio, OpenTelemetry, Grafana, Amazon EKS, Terraform, REST APIs',
                'Designed asynchronous FastAPI services for the claims workflow.',
                'Published claim events to Kafka for the reporting service.',
                'Traced requests across services with OpenTelemetry.',
                'Assisted the platform team with the Kubernetes move.'),
            job('Python Developer', 'June 2017', 'September 2021', 'Python, Flask, MySQL, Celery, RabbitMQ, Jenkins, Git, Linux, '
                'REST APIs, SQLAlchemy',
                'Developed Flask APIs for supplier invoices.',
                'Queued invoice emails with Celery and RabbitMQ.')], [])},
}


def files(people=PEOPLE, names=("Asmi", "Bodhi", "Charvi", "Devaj"), mail='unseen', digit=5):
    for r, (role, levels) in enumerate(people.items()):
        for n, (level, (tier, years, skills, jobs, projects)) in enumerate(levels.items()):
            name = role.lower().replace('.net', 'dotnet').replace(' ', '_') + '_' + level
            lines = lambda item: {'minimal': [], 'incomplete': item['lines'][:2], 'detailed': item['lines']}[tier]  # noqa: E731
            person = f'{names[n]} Unseen'
            application = {
                'role': role, 'years_of_experience': years, 'full_name': person,
                'email': f'{mail}.{r}.{n}@example.com', 'phone': f'+91 90000 {digit}{r:02d}{n:02d}', 'location': 'Kochi, Kerala',
                'current_company': '', 'linkedin': '', 'github': '', 'portfolio': '',
                'work_experience': [{'company': COMPANIES[(r + n + i) % 4] + ' (fictional)', 'position': j['position'],
                                     'start': j['start'], 'end': j['end'], 'location': '',
                                     'responsibilities': '\n'.join(lines(j))} for i, j in enumerate(jobs)],
                'education': [{'degree': ('B.Tech', 'BCA', 'B.E', 'B.Sc')[(r + n) % 4],
                               'specialization': ('Information Technology', 'Computer Applications', 'Computer Science',
                                                  'Computer Science')[(r + n) % 4],
                               'university': 'Example Coastal University', 'graduation_year': str(2026 - years),
                               'cgpa': ''}],
                'projects': [{'name': p['name'], 'stack': p['stack'], 'description': '\n'.join(lines(p))} for p in projects],
                'coding_platforms': [], 'skills': skills, 'certifications': '', 'achievements': ''}
            used = sorted({t for item in [*jobs, *projects] for t in item['tools']} | set(split(skills)))
            yield name, application, {
                'role': role, 'years': years, 'level': level, 'tier': tier, 'tools': used,
                'jobs': [{'position': j['position'], 'tools': j['tools'], 'lines': j['lines']} for j in jobs],
                'projects': {p['name']: {'stack': p['stack'], 'tools': p['tools'], 'details': p['lines']} for p in projects}}


def write(here, *people):
    for folder in ('applications', 'truth'):
        (here / folder).mkdir(exist_ok=True)
    for name, application, truth in files(*people):
        for folder, content in (('applications', application), ('truth', truth)):
            (here / folder / f'{name}.json').write_text(json.dumps(content, indent=1, ensure_ascii=False) + '\n',
                                                        encoding='utf-8')


if __name__ == '__main__':
    write(HERE)
