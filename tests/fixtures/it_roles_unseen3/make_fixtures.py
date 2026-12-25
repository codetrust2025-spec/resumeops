"""A third set of 52 fictional IT candidates, never used to develop ResumeOps: 13 designations at four levels each.

The first two sets showed defects that were then fixed, so they are no longer unseen. These people were written and committed
after the last of those fixes and before any run on them (25 December 2026). The format and rules are the first set's: the
truth is kept per job and per project, some people only assisted with a task, and some carry a "Lead" title without having
led anyone. Some write in the present tense, in noun phrases or with product names inside a line, as real candidates do. All
people, employers and contacts are invented. Run again after editing."""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('unseen_first', HERE.parent / 'it_roles_unseen' / 'make_fixtures.py')
first = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(first)
job, project, NOW = first.job, first.project, first.NOW

# role: {level: (input tier, years, skills typed in the form, [jobs], [projects])}
PEOPLE = {
    'Android Developer': {
        'fresher': ('minimal', 0, 'Kotlin, Android Studio, SQLite', [], [
            project('Bus Timings App', 'Kotlin, SQLite', 'Android Studio, Git, RecyclerView, Material Design'),
            project('Expense Diary', 'Kotlin, Room', 'Jetpack Compose, Git, ViewModel')]),
        'junior': ('incomplete', 1, 'Kotlin, Firebase, Retrofit', [
            job('Android Developer', 'April 2025', NOW, 'Kotlin, Firebase, Retrofit, Git, Android Studio, Coroutines, Figma',
                'Developed login and profile screens in Kotlin.',
                'Assisted with crash fixes reported in Firebase.')], []),
        'mid': ('detailed', 4, 'Kotlin, Room, WorkManager, Dagger', [
            job('Android Engineer', 'June 2022', NOW, 'Kotlin, Room, WorkManager, Dagger, Retrofit, Git, JUnit, Espresso, Android '
                'Studio, Bitbucket',
                'Built the tyre inspection forms in Kotlin with offline drafts in Room.',
                'Scheduled photo uploads with WorkManager.',
                'Wrote Espresso tests for the inspection flow.',
                'Helped the backend team test the sync API.')], []),
        'senior': ('incomplete', 9, 'Kotlin, Java, Jetpack Compose, Firebase', [
            job('Senior Android Developer', 'May 2021', NOW, 'Kotlin, Java, Jetpack Compose, Firebase, Hilt, Coroutines, Git, '
                'GitHub Actions, MVVM',
                'Moved the ticket booking app from Java to Kotlin.',
                'Set up GitHub Actions builds and release signing.'),
            job('Android Developer', 'August 2017', 'April 2021', 'Java, SQLite, Volley, Git, Android Studio',
                'Developed delivery and tracking screens for a courier app.')], [])},
    'Automation Tester': {
        'fresher': ('detailed', 0, 'Java, Selenium, TestNG', [], [
            project('Railway Enquiry Tests', 'Java, Selenium, TestNG', 'Maven, Git, ChromeDriver, Page Object Model',
                    'Automated search and booking checks on a demo railway site.',
                    'Ran the tests in groups with TestNG.')]),
        'junior': ('incomplete', 2, 'JavaScript, Cypress, Postman', [
            job('QA Engineer', 'August 2024', NOW, 'JavaScript, Cypress, Postman, Git, Jira, GitHub Actions, HTML',
                'Wrote Cypress tests for the login and billing pages.',
                'Helped the team triage failed nightly runs.')], []),
        'mid': ('minimal', 5, 'Python, Pytest, Selenium, Jenkins', [
            job('SDET', 'March 2021', NOW, 'Python, Pytest, Selenium, Jenkins, Git, Docker, Requests, Allure, Jira, SQL')], []),
        'senior': ('minimal', 9, 'Java, Selenium, Rest Assured, Cucumber', [
            job('Test Lead', 'January 2022', NOW, 'Java, Selenium, Rest Assured, Cucumber, Jenkins, Maven, Git, Jira, TestNG, SQL'),
            job('Software Tester', 'July 2017', 'December 2021', 'Selenium, Java, SQL, Jira, Excel, SoapUI')], [])},
    'AWS Cloud Engineer': {
        'fresher': ('incomplete', 0, 'AWS, Python, Linux', [], [
            project('Photo Thumbnail Service', 'AWS Lambda, S3, Python', 'IAM, CloudWatch, Git, Pillow',
                    'Created thumbnails with a Lambda function when a photo reaches S3.')]),
        'junior': ('detailed', 1, 'AWS, Terraform, Bash', [
            job('Junior Cloud Engineer', 'March 2025', NOW, 'AWS, Terraform, Bash, EC2, S3, VPC, IAM, Git, CloudWatch, Linux',
                'Created VPC subnets and routing tables with Terraform.',
                'Wrote Bash scripts that rotate logs to S3.',
                'Assisted with the EC2 patching schedule.')], []),
        'mid': ('minimal', 4, 'AWS, CDK, TypeScript, Lambda', [
            job('Cloud Engineer', 'July 2022', NOW, 'AWS, CDK, AWS CDK, TypeScript, Lambda, API Gateway, DynamoDB, SQS, CloudWatch, '
                'IAM, Git, Node.js')], []),
        'senior': ('detailed', 12, 'AWS, Terraform, EKS, Python, Linux', [
            job('Lead Cloud Engineer', 'February 2020', NOW, 'AWS, Terraform, EKS, Python, Kubernetes, Helm, IAM, CloudTrail, '
                'S3, RDS, Git, Jenkins',
                'Designed the EKS platform for the lending products.',
                'Wrote Terraform modules for RDS, S3 and IAM.',
                'Mentored three engineers on Terraform reviews.',
                'Contributed to the audit of CloudTrail logs.'),
            job('Linux System Administrator', 'June 2014', 'January 2020', 'Linux, Bash, Apache, MySQL, Nagios, Postfix',
                'Managed Linux mail and web servers.',
                'Automated backups and reporting with Bash.')], [])},
    'Data Analyst': {
        'fresher': ('incomplete', 0, 'Python, Pandas, Excel', [], [
            project('Rainfall Trends', 'Python, Pandas', 'Matplotlib, Jupyter Notebook, Excel, NumPy',
                    'Analysed thirty years of district rainfall data.', 'Report charts in Matplotlib.')]),
        'junior': ('minimal', 2, 'SQL, Power BI, Excel', [
            job('Junior Data Analyst', 'May 2024', NOW, 'SQL, Power BI, Excel, DAX, SQL Server, Power Query, SharePoint')], []),
        'mid': ('detailed', 5, 'SQL, Python, Looker, BigQuery', [
            job('Product Analyst', 'April 2021', NOW, 'SQL, Python, Looker, BigQuery, LookML, Pandas, Git, Google Sheets',
                'Built Looker dashboards for the subscriptions team.',
                'Modelled events in LookML on BigQuery.',
                'Wrote Python notebooks for churn and retention studies.',
                'Supported the marketing team with campaign numbers.')], []),
        'senior': ('incomplete', 8, 'SQL, Tableau, Snowflake, Python', [
            job('Senior Data Analyst', 'October 2021', NOW, 'SQL, Tableau, Snowflake, Python, dbt, Pandas, Git, Jira',
                'Own the freight cost dashboards in Tableau.',
                'Write SQL models on Snowflake for the finance and planning teams.'),
            job('Data Analyst', 'June 2018', 'September 2021', 'SQL, Excel, Tableau, MySQL, VBA',
                'Report generation in Excel for the sales offices.')], [])},
    'Data Engineer': {
        'fresher': ('minimal', 0, 'Python, SQL, Kafka', [], [
            project('Traffic Sensor Stream', 'Python, Kafka, PostgreSQL', 'Docker, Git, SQL'),
            project('Library Data Mart', 'SQL, Python', 'PostgreSQL, Pandas, Airflow, Git')]),
        'junior': ('detailed', 2, 'Python, SQL, Azure Data Factory', [
            job('Associate Data Engineer', 'June 2024', NOW, 'Python, SQL, Azure Data Factory, Azure, Azure Data Lake Storage, '
                'Databricks, Git, SQL Server, PySpark',
                'Built Azure Data Factory pipelines that copy branch files to the data lake.',
                'Wrote PySpark notebooks for cleaning and joining policy tables.',
                'Assisted with load failures in the morning shift.')], []),
        'mid': ('incomplete', 5, 'Python, Airflow, dbt, Redshift', [
            job('Data Engineer', 'February 2021', NOW, 'Python, Airflow, dbt, Redshift, Amazon Redshift, AWS, S3, SQL, Git, Docker, '
                'Great Expectations',
                'Developed dbt models for the claims mart on Redshift.',
                'Monitored Airflow DAGs and fixed failed loads.')], []),
        'senior': ('minimal', 11, 'Python, Spark, Databricks, Azure, SQL', [
            job('Lead Data Engineer', 'April 2021', NOW, 'Python, Spark, PySpark, Databricks, Azure, Delta Lake, Azure Data Factory, '
                'Azure Synapse, SQL, Git, Azure DevOps'),
            job('ETL Developer', 'August 2015', 'March 2021', 'SSIS, SQL Server, T-SQL, SQL, Excel, SSRS')], [])},
    'Data Scientist': {
        'fresher': ('incomplete', 0, 'Python, TensorFlow, OpenCV', [], [
            project('Leaf Disease Detector', 'Python, TensorFlow', 'Keras, OpenCV, NumPy, Google Colab, Matplotlib',
                    'Trained an image classifier on leaf photos.')]),
        'junior': ('detailed', 2, 'Python, Scikit-learn, SQL', [
            job('Junior Data Scientist', 'July 2024', NOW, 'Python, Scikit-learn, SQL, Pandas, NumPy, Flask, Git, PostgreSQL, '
                'Matplotlib',
                'Trained late payment models in Scikit-learn.',
                'Served the model through a Flask API.',
                'Helped with feature and training data checks.')], []),
        'mid': ('incomplete', 4, 'Python, XGBoost, Airflow, SQL', [
            job('Data Scientist', 'August 2022', NOW, 'Python, XGBoost, Airflow, SQL, Pandas, MLflow, Docker, Git, Snowflake, '
                'LightGBM',
                'Built demand forecasts for spare parts with XGBoost.',
                'Scheduled model scoring in Airflow.')], []),
        'senior': ('minimal', 10, 'Python, PyTorch, LangChain, SQL, Azure', [
            job('Principal Data Scientist', 'March 2021', NOW, 'Python, PyTorch, LangChain, SQL, Azure, Azure Machine Learning, '
                'MLflow, FastAPI, Docker, Git, Hugging Face'),
            job('Data Scientist', 'July 2016', 'February 2021', 'Python, R, Scikit-learn, SQL, Tableau, Pandas')], [])},
    'DevOps Engineer': {
        'fresher': ('minimal', 0, 'Docker, Jenkins, Linux', [], [
            project('Campus Site Pipeline', 'Jenkins, Docker', 'Linux, Git, Nginx, Bash'),
            project('Log Watcher', 'Bash, Linux', 'Cron, Git, Python')]),
        'junior': ('minimal', 2, 'AWS, Docker, Jenkins, Linux', [
            job('DevOps Engineer', 'April 2024', NOW, 'AWS, Docker, Jenkins, Linux, Git, Bash, EC2, Terraform, CloudWatch')], []),
        'mid': ('detailed', 5, 'Azure, Kubernetes, Terraform, Azure DevOps', [
            job('DevOps Engineer', 'May 2021', NOW, 'Azure, Kubernetes, AKS, Terraform, Azure DevOps, Helm, Docker, PowerShell, Git, '
                'Grafana, Prometheus',
                'Deployed twelve services to AKS with Helm charts.',
                'Built Azure DevOps pipelines with approval and testing stages.',
                'Set up Prometheus alerts and monitoring dashboards in Grafana.',
                'Assisted with the Terraform state migration.')], []),
        'senior': ('incomplete', 10, 'GCP, Kubernetes, Terraform, ArgoCD, Python', [
            job('Staff DevOps Engineer', 'January 2021', NOW, 'GCP, GKE, Kubernetes, Terraform, ArgoCD, Argo CD, Python, Helm, Vault, '
                'Git, GitHub Actions, Istio',
                'Introduced ArgoCD deployments for the trading services.',
                'Wrote runbooks and troubleshooting guides for on-call engineers.'),
            job('Build Engineer', 'June 2016', 'December 2020', 'Jenkins, Maven, Git, SVN, Linux, Nexus, Groovy',
                'Maintained Jenkins build jobs for Java products.')], [])},
    '.NET Developer': {
        'fresher': ('minimal', 0, 'C#, .NET, SQL Server', [], [
            project('Gym Membership Desk', '.NET, SQL Server', 'C#, WinForms, Visual Studio, Git'),
            project('Recipe Box API', 'ASP.NET Core, SQLite', 'C#, Entity Framework Core, Swagger, Git')]),
        'junior': ('incomplete', 1, 'C#, .NET, Angular, SQL Server', [
            job('Associate Software Engineer', 'June 2025', NOW, 'C#, .NET, ASP.NET Core, Angular, SQL Server, TypeScript, Git, '
                'Azure DevOps, HTML',
                'Developed APIs using .NET and C# for the hostel fee module.',
                'Helped write unit tests in xUnit.')], []),
        'mid': ('detailed', 6, 'C#, ASP.NET Core, SQL Server, Azure', [
            job('Software Engineer', 'March 2020', NOW, 'C#, ASP.NET Core, .NET, SQL Server, Azure, Azure Functions, Service Bus, '
                'Entity Framework Core, Git, xUnit, Docker',
                'Developed ASP.NET Core APIs for lab test orders.',
                'Moved nightly jobs to Azure Functions.',
                'Tuned slow SQL Server queries and reporting views.',
                'Supported the release team during monthly deployments.')], []),
        'senior': ('minimal', 13, 'C#, .NET, Azure, Microservices, SQL Server', [
            job('Solution Architect', 'June 2019', NOW, 'C#, .NET, ASP.NET Core, Azure, Microservices, SQL Server, Docker, '
                'Kubernetes, Azure Service Bus, Redis, Git, REST APIs'),
            job('Senior Software Engineer', 'April 2013', 'May 2019', 'C#, ASP.NET MVC, .NET Framework, .NET, SQL Server, WCF, '
                'jQuery, TFS')], [])},
    'Frontend Developer': {
        'fresher': ('incomplete', 0, 'HTML, CSS, JavaScript, React.js', [], [
            project('Trek Planner', 'React.js, CSS', 'JavaScript, HTML, React Router, Leaflet, Git',
                    'Users plan a trek and see the route on a map.')]),
        'junior': ('detailed', 2, 'React.js, TypeScript, Tailwind CSS', [
            job('Frontend Developer', 'June 2024', NOW, 'React.js, TypeScript, Tailwind CSS, JavaScript, HTML, CSS, Git, Vite, Axios',
                'Built booking and pricing pages in React.js and TypeScript.',
                'Styled shared components with Tailwind CSS.',
                'Assisted with browser testing before releases.')], []),
        'mid': ('minimal', 4, 'Vue.js, JavaScript, Nuxt.js, SCSS', [
            job('Vue Developer', 'July 2022', NOW, 'Vue.js, JavaScript, Nuxt.js, SCSS, Pinia, TypeScript, Vitest, Git, HTML, CSS, '
                'REST APIs')], []),
        'senior': ('incomplete', 10, 'Angular, TypeScript, NgRx, HTML', [
            job('Lead UI Engineer', 'November 2020', NOW, 'Angular, TypeScript, NgRx, RxJS, HTML, SCSS, Jest, Git, Nx, Storybook',
                'Split the policy portal into Nx libraries.',
                'Led four developers on the Angular upgrade.'),
            job('UI Developer', 'May 2016', 'October 2020', 'HTML, CSS, JavaScript, jQuery, AngularJS, Bootstrap, Git',
                'Developed claim entry forms in AngularJS.')], [])},
    'Full Stack Developer': {
        'fresher': ('minimal', 0, 'Python, Flask, JavaScript, MySQL', [], [
            project('Carpool Finder', 'Flask, MySQL, JavaScript', 'Python, HTML, CSS, Git, Bootstrap'),
            project('Notice Board', 'Node.js, MongoDB', 'Express.js, JavaScript, HTML, Git')]),
        'junior': ('minimal', 2, 'JavaScript, React.js, Node.js, MySQL', [
            job('Full Stack Developer', 'May 2024', NOW, 'JavaScript, React.js, Node.js, Express.js, MySQL, Git, HTML, CSS, REST APIs, '
                'Postman')], []),
        'mid': ('incomplete', 4, 'PHP, Laravel, Vue.js, MySQL', [
            job('Web Application Developer', 'April 2022', NOW, 'PHP, Laravel, Vue.js, MySQL, JavaScript, Redis, Docker, Git, HTML, '
                'CSS, PHPUnit',
                'Design and develop Laravel modules for the tender portal, write unit tests, and prepare release notes.',
                'Assist with server moves to Docker.')], []),
        'senior': ('detailed', 9, 'Java, Spring Boot, React.js, AWS', [
            job('Lead Full Stack Developer', 'August 2020', NOW, 'Java, Spring Boot, React.js, AWS, PostgreSQL, TypeScript, Docker, '
                'Kafka, Git, Jenkins, JUnit, REST APIs, ECS',
                'Designed the merchant onboarding services in Spring Boot.',
                'Built the settlement and reporting screens in React.js.',
                'Published settlement events to Kafka.',
                'Worked with the security team on access reviews.'),
            job('Java Web Developer', 'June 2017', 'July 2020', 'Java, JSP, Spring MVC, MySQL, JavaScript, jQuery, Tomcat, SVN',
                'Developed Spring MVC pages for exam registration.',
                'Fixed defects raised by the support desk.')], [])},
    'Java Backend Developer': {
        'fresher': ('incomplete', 0, 'Java, Spring Boot, PostgreSQL', [], [
            project('Canteen Token Service', 'Java, Spring Boot, PostgreSQL', 'Spring Data JPA, Maven, Git, JUnit, REST APIs',
                    'Students order a token and the kitchen marks it ready.')]),
        'junior': ('minimal', 2, 'Java, Spring Boot, MySQL', [
            job('Associate Java Developer', 'August 2024', NOW, 'Java, Spring Boot, MySQL, Hibernate, Maven, Git, JUnit, REST APIs, '
                'Postman, Jira')], []),
        'mid': ('detailed', 6, 'Java, Spring Boot, MongoDB, RabbitMQ', [
            job('Software Engineer', 'February 2020', NOW, 'Java, Spring Boot, MongoDB, RabbitMQ, Docker, Git, Gradle, JUnit, Mockito, '
                'REST APIs, Jenkins, Swagger',
                'Developed parcel tracking APIs in Spring Boot and MongoDB.',
                'Sent status messages through RabbitMQ.',
                'Documented the APIs in Swagger.',
                'Assisted with building and testing the Docker images.')], []),
        'senior': ('incomplete', 12, 'Java, Quarkus, Kafka, PostgreSQL, OpenShift', [
            job('Principal Engineer', 'May 2020', NOW, 'Java, Quarkus, Kafka, PostgreSQL, OpenShift, Docker, Git, Tekton, Microservices, '
                'REST APIs, Redis',
                'Designed the card limits services in Quarkus.',
                'Supported four product teams with Kafka topic design.'),
            job('Senior Java Developer', 'July 2013', 'April 2020', 'Java, Spring, Hibernate, Oracle, WebLogic, SVN, Maven, SOAP',
                'Developed loan servicing modules in Spring and Hibernate.')], [])},
    'MERN Stack Developer': {
        'fresher': ('detailed', 0, 'MongoDB, Express.js, React.js, Node.js', [], [
            project('Tutor Match', 'MongoDB, Express.js, React.js, Node.js', 'JavaScript, JWT, Git, HTML, CSS, REST APIs',
                    'Built search and filtering for tutors by subject and area.',
                    'Added login with JWT.')]),
        'junior': ('incomplete', 2, 'React.js, Node.js, Express.js, MongoDB', [
            job('MERN Developer', 'July 2024', NOW, 'React.js, Node.js, Express.js, MongoDB, JavaScript, Git, HTML, CSS, REST APIs, '
                'Redux, Postman',
                'Developed the event ticket pages in React.js.',
                'Assisted with Express.js routes for payments.')], []),
        'mid': ('minimal', 5, 'React.js, Node.js, MongoDB, AWS', [
            job('Full Stack JavaScript Developer', 'January 2021', NOW, 'React.js, Node.js, MongoDB, AWS, Express.js, TypeScript, '
                'Redux, Docker, S3, EC2, Git, Jest, REST APIs')], []),
        'senior': ('detailed', 9, 'Node.js, React.js, MongoDB, Redis, Kubernetes', [
            job('Senior MERN Developer', 'September 2020', NOW, 'Node.js, React.js, MongoDB, Redis, Kubernetes, Docker, TypeScript, '
                'Express.js, Git, GitHub Actions, REST APIs, JavaScript, Socket.IO',
                'Built the live auction service with Node.js and Socket.IO.',
                'Cached lot details in Redis.',
                'Moved the services to Kubernetes with GitHub Actions deployments.',
                'Helped junior developers with code reviews.'),
            job('Web Developer', 'June 2017', 'August 2020', 'JavaScript, PHP, MySQL, jQuery, HTML, CSS, Git',
                'Developed booking pages for travel agents in PHP.')], [])},
    'Python Backend Developer': {
        'fresher': ('incomplete', 0, 'Python, FastAPI, PostgreSQL', [], [
            project('Clinic Queue API', 'FastAPI, PostgreSQL', 'Python, SQLAlchemy, Docker, Git, Pytest',
                    'Patients take a queue number and see the waiting time.')]),
        'junior': ('minimal', 2, 'Python, Django, MySQL', [
            job('Python Developer', 'July 2024', NOW, 'Python, Django, MySQL, Django REST Framework, Git, Linux, Pytest, REST APIs, '
                'Postman')], []),
        'mid': ('detailed', 5, 'Python, FastAPI, PostgreSQL, Celery', [
            job('Backend Developer', 'June 2021', NOW, 'Python, FastAPI, PostgreSQL, Celery, Redis, Docker, Git, Pytest, REST APIs, '
                'GitLab CI, SQLAlchemy',
                'Developed FastAPI services for storing and searching legal documents.',
                'Moved document conversion to Celery workers.',
                'Wrote Pytest suites that run in GitLab CI.',
                'Assisted with PostgreSQL index and query tuning.')], []),
        'senior': ('minimal', 11, 'Python, Django, AWS, Kafka, PostgreSQL', [
            job('Backend Lead', 'October 2020', NOW, 'Python, Django, AWS, Kafka, PostgreSQL, Docker, Redis, Celery, ECS, Git, Terraform, '
                'REST APIs, Microservices'),
            job('Python Developer', 'June 2015', 'September 2020', 'Python, Flask, MySQL, Linux, Git, RabbitMQ, JavaScript')], [])},
}

if __name__ == '__main__':
    first.write(HERE, PEOPLE, ('Ishaan', 'Jaya', 'Kabir', 'Lata'), 'unseen3', 7)
