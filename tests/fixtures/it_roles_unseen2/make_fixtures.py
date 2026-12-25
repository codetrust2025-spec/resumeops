"""A second set of 52 fictional IT candidates, never used to develop ResumeOps: 13 designations at four levels each.

The first set (it_roles_unseen) showed two kinds of unsupported claim that were then fixed, so it is no longer unseen.
These people were written and committed before that fix (25 December 2026). The format and rules are the first set's: the
truth is kept per job and per project, and some people only assisted with a task or carry a "Lead" title without having
led anyone. All people, employers and contacts are invented. Run again after editing."""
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
        'fresher': ('incomplete', 0, 'Java, XML, Firebase', [], [
            project('Blood Donor Finder', 'Java, Firebase, Google Maps API', 'Firebase Authentication, Android Studio, Git',
                    'Showed nearby donors on a map.', 'Sent requests with Firebase Cloud Messaging.')]),
        'junior': ('detailed', 2, 'Kotlin, Java, Room, Git', [
            job('Junior Android Developer', 'October 2024', NOW, 'Kotlin, Java, Room, Git, Retrofit, ViewModel, LiveData, '
                'Android Studio, Jira, Glide',
                'Developed the grocery cart and address screens in Kotlin.',
                'Cached product lists with Room for offline browsing.',
                'Supported the QA team with test builds before each release.')], []),
        'mid': ('minimal', 5, 'Kotlin, Jetpack Compose, Hilt, GraphQL', [
            job('Android Developer', 'February 2021', NOW, 'Kotlin, Jetpack Compose, Hilt, GraphQL, Apollo, Coroutines, Room, '
                'Git, Bitrise, MockK, Android Studio, Firebase')], []),
        'senior': ('minimal', 8, 'Kotlin, Java, Gradle, Bluetooth', [
            job('Lead Android Developer', 'August 2022', NOW, 'Kotlin, Java, Gradle, Bluetooth, Coroutines, Dagger, Git, Jenkins, '
                'Espresso, Android Studio, MVVM'),
            job('Mobile Developer', 'June 2018', 'July 2022', 'Java, SQLite, Retrofit, Git, Android Studio, Firebase')], [])},
    'Automation Tester': {
        'fresher': ('incomplete', 0, 'Python, Selenium, HTML', [], [
            project('Bookshop Checkout Tests', 'Python, Selenium, Pytest', 'ChromeDriver, Git, Page Object Model',
                    'Automated the checkout steps of a demo bookshop.')]),
        'junior': ('minimal', 1, 'Java, Selenium, TestNG', [
            job('Test Engineer Trainee', 'April 2025', NOW, 'Java, Selenium, TestNG, Maven, Jira, Git, Excel, SQL')], []),
        'mid': ('incomplete', 4, 'Java, Rest Assured, Postman, Jenkins', [
            job('API Test Engineer', 'July 2022', NOW, 'Java, Rest Assured, Postman, Jenkins, Git, TestNG, Swagger, MySQL, Jira',
                'Automated the loan API checks with Rest Assured.',
                'Worked on Jenkins jobs that run the suite every night.')], []),
        'senior': ('detailed', 10, 'Selenium, Java, Appium, JMeter, SQL, Jenkins', [
            job('Senior QA Engineer', 'March 2020', NOW, 'Selenium, Java, Appium, JMeter, SQL, Jenkins, Git, Cucumber, Jira, '
                'BrowserStack, Docker',
                'Designed the Selenium and Cucumber regression suite for the hospital portal.',
                'Automated Android app checks with Appium on BrowserStack.',
                'Planned load tests in JMeter for the appointment service.',
                'Assisted with the move of nightly runs into Docker containers.'),
            job('QA Analyst', 'May 2016', 'February 2020', 'SQL, HP ALM, Excel, Selenium, Jira',
                'Tested insurance claim screens and logged defects in HP ALM.',
                'Checked claim totals with SQL queries.')], [])},
    'AWS Cloud Engineer': {
        'fresher': ('minimal', 0, 'AWS, Linux, Terraform', [], [
            project('Three Tier VPC Lab', 'AWS, Terraform', 'EC2, VPC, RDS, Git, IAM'),
            project('Serverless Contact Form', 'AWS Lambda, API Gateway, DynamoDB', 'Python, SES, S3')]),
        'junior': ('minimal', 2, 'AWS, Python, CloudWatch, Linux', [
            job('Cloud Engineer', 'September 2024', NOW, 'AWS, Python, CloudWatch, Linux, EC2, S3, IAM, Lambda, Boto3, Git, '
                'Bash')], []),
        'mid': ('detailed', 5, 'AWS, Terraform, ECS, Python, GitHub Actions', [
            job('Cloud Engineer', 'May 2021', NOW, 'AWS, Terraform, ECS, Python, GitHub Actions, Docker, IAM, VPC, CloudWatch, '
                'ALB, RDS, S3, Git',
                'Wrote Terraform modules for ECS services and their load balancers.',
                'Built GitHub Actions workflows that deploy container images to ECS.',
                'Set up CloudWatch dashboards for the order services.',
                'Helped the security team review IAM policies.')], []),
        'senior': ('incomplete', 11, 'AWS, CloudFormation, Python, Networking', [
            job('Principal Cloud Engineer', 'January 2021', NOW, 'AWS, CloudFormation, Python, Transit Gateway, VPC, Route 53, '
                'Direct Connect, IAM, CloudTrail, Lambda, S3, EC2, Git',
                'Designed the multi-account AWS network with Transit Gateway.',
                'Reviewed CloudFormation templates written by the project teams.'),
            job('Network Administrator', 'July 2015', 'December 2020', 'Cisco, Linux, Nagios, Bash, DNS, VPN',
                'Maintained branch office routers and VPN links.')], [])},
    'Data Analyst': {
        'fresher': ('minimal', 0, 'Excel, SQL, Power BI', [], [
            project('Movie Ratings Report', 'Power BI, Excel', 'DAX, Power Query, CSV'),
            project('Cricket Scores Study', 'SQL, Python', 'Pandas, Matplotlib, MySQL, Jupyter Notebook')]),
        'junior': ('detailed', 2, 'SQL, Tableau, Excel, Python', [
            job('Data Analyst', 'August 2024', NOW, 'SQL, Tableau, Excel, Python, Pandas, PostgreSQL, Google Sheets',
                'Built Tableau dashboards for the store operations team.',
                'Wrote SQL queries on PostgreSQL for weekly stock reports.',
                'Assisted in cleaning supplier price lists with Python.')], []),
        'mid': ('incomplete', 4, 'SQL, Power BI, Azure Synapse, Excel', [
            job('Business Intelligence Analyst', 'March 2022', NOW, 'SQL, Power BI, Azure Synapse, Excel, DAX, Power Query, '
                'SQL Server, Git, SharePoint',
                'Modelled sales data in Power BI with DAX measures.',
                'Contributed to the move of reports from Excel to Power BI.')], []),
        'senior': ('minimal', 9, 'SQL, Python, Tableau, Redshift', [
            job('Lead Data Analyst', 'June 2021', NOW, 'SQL, Python, Tableau, Redshift, Amazon Redshift, Airflow, Pandas, Git, '
                'Jira, S3'),
            job('Reporting Analyst', 'April 2017', 'May 2021', 'SQL, Excel, SSRS, SQL Server, VBA')], [])},
    'Data Engineer': {
        'fresher': ('incomplete', 0, 'Python, SQL, Apache Spark', [], [
            project('Taxi Trips Lakehouse', 'PySpark, Delta Lake', 'Python, SQL, Databricks, Git',
                    'Loaded trip files into bronze, silver and gold tables.')]),
        'junior': ('incomplete', 2, 'Python, SQL, Airflow, Snowflake', [
            job('Data Engineer', 'July 2024', NOW, 'Python, SQL, Airflow, Snowflake, dbt, Git, AWS, S3, Docker',
                'Wrote Airflow DAGs that load supplier files into Snowflake.',
                'Helped write dbt tests for the finance models.')], []),
        'mid': ('minimal', 5, 'Python, Spark, Kafka, AWS', [
            job('Data Engineer', 'December 2020', NOW, 'Python, Spark, Kafka, AWS, PySpark, EMR, S3, Glue, AWS Glue, Athena, SQL, '
                'Airflow, Git, Parquet')], []),
        'senior': ('detailed', 10, 'Scala, Spark, Hadoop, Hive, Python, Airflow, GCP', [
            job('Senior Data Engineer', 'February 2020', NOW, 'Scala, Spark, Python, Airflow, GCP, BigQuery, Dataproc, Pub/Sub, '
                'Git, SQL, Terraform, Google Cloud Storage',
                'Rewrote the clickstream jobs in Scala Spark on Dataproc.',
                'Streamed device events from Pub/Sub into BigQuery.',
                'Scheduled the daily marts with Airflow.',
                'Assisted with Terraform code for the data project.'),
            job('Hadoop Developer', 'June 2016', 'January 2020', 'Hadoop, Hive, Sqoop, Oozie, Java, Linux, Oracle, SQL',
                'Developed Hive tables for telecom call records.',
                'Imported Oracle tables with Sqoop.')], [])},
    'Data Scientist': {
        'fresher': ('detailed', 0, 'Python, Scikit-learn, Pandas', [], [
            project('Crop Yield Prediction', 'Python, Scikit-learn', 'Pandas, NumPy, Matplotlib, Jupyter Notebook',
                    'Predicted district crop yield with a random forest.',
                    'Compared the model with linear regression by mean absolute error.'),
            project('News Topic Classifier', 'Python, NLTK', 'Scikit-learn, Pandas, TF-IDF, Flask',
                    'Classified headlines into topics with TF-IDF and logistic regression.')]),
        'junior': ('minimal', 2, 'Python, TensorFlow, SQL', [
            job('Data Scientist', 'June 2024', NOW, 'Python, TensorFlow, SQL, Keras, Pandas, NumPy, Docker, Git, PostgreSQL, '
                'Jupyter Notebook')], []),
        'mid': ('minimal', 5, 'Python, PyTorch, Transformers, AWS', [
            job('NLP Engineer', 'April 2021', NOW, 'Python, PyTorch, Transformers, Hugging Face, AWS, SageMaker, S3, Docker, '
                'FastAPI, Git, spaCy, MLflow')], []),
        'senior': ('incomplete', 9, 'Python, R, XGBoost, Spark, SQL', [
            job('Lead Data Scientist', 'May 2021', NOW, 'Python, XGBoost, Spark, SQL, Databricks, MLflow, Pandas, Git, SHAP',
                'Built credit risk models with XGBoost.',
                'Supported the audit team with SHAP explanations.'),
            job('Statistical Analyst', 'July 2017', 'April 2021', 'R, SAS, SQL, Excel, ggplot2',
                'Analysed clinical survey data in R.')], [])},
    'DevOps Engineer': {
        'fresher': ('detailed', 0, 'Linux, Docker, GitHub Actions', [], [
            project('Portfolio Deployment Pipeline', 'Docker, GitHub Actions', 'Linux, Nginx, Bash, Git, AWS, EC2',
                    'Built a Docker image for a portfolio site.',
                    'Deployed the image to an EC2 server with GitHub Actions.')]),
        'junior': ('incomplete', 1, 'Azure DevOps, Docker, PowerShell', [
            job('DevOps Trainee', 'May 2025', NOW, 'Azure DevOps, Docker, PowerShell, Azure, Git, YAML, Windows Server, IIS',
                'Wrote YAML build pipelines in Azure DevOps.',
                'Assisted with IIS server patching.')], []),
        'mid': ('minimal', 4, 'Kubernetes, Helm, GitLab CI, Prometheus', [
            job('Site Reliability Engineer', 'August 2022', NOW, 'Kubernetes, Helm, GitLab CI, GitLab, Prometheus, Grafana, Go, '
                'Linux, Terraform, GCP, GKE, Git, Loki')], []),
        'senior': ('minimal', 11, 'AWS, Terraform, Jenkins, Ansible, Python', [
            job('DevOps Lead', 'March 2021', NOW, 'AWS, Terraform, Jenkins, Ansible, Python, Docker, Kubernetes, EKS, Vault, '
                'HashiCorp Vault, Git, Linux, Datadog'),
            job('Linux Administrator', 'June 2015', 'February 2021', 'Linux, Bash, Ansible, Nagios, VMware, MySQL, Apache')], [])},
    '.NET Developer': {
        'fresher': ('incomplete', 0, 'C#, ASP.NET Core, SQL Server', [], [
            project('Clinic Appointment Portal', 'ASP.NET Core, SQL Server', 'C#, Entity Framework Core, Razor Pages, Bootstrap, '
                    'Git, Visual Studio', 'Let patients book and cancel appointments.')]),
        'junior': ('detailed', 2, 'C#, ASP.NET MVC, SQL Server, jQuery', [
            job('.NET Developer', 'September 2024', NOW, 'C#, ASP.NET MVC, SQL Server, jQuery, Entity Framework, Git, IIS, '
                'Visual Studio, Bootstrap, .NET, .NET Framework',
                'Developed leave request pages in ASP.NET MVC.',
                'Wrote stored procedures in SQL Server for payroll reports.',
                'Helped fix defects in the attendance module.')], []),
        'mid': ('minimal', 5, 'C#, .NET, Azure, Angular', [
            job('Full Stack .NET Developer', 'January 2021', NOW, 'C#, .NET, Azure, Angular, ASP.NET Core, Azure DevOps, '
                'Azure App Service, SQL Server, Entity Framework Core, TypeScript, Git, REST APIs')], []),
        'senior': ('incomplete', 12, 'C#, .NET, RabbitMQ, SQL Server, Docker', [
            job('Technical Lead', 'April 2020', NOW, 'C#, .NET, ASP.NET Core, RabbitMQ, SQL Server, Docker, Redis, Git, Jenkins, '
                'Microservices, xUnit, REST APIs',
                'Split the billing system into ASP.NET Core services that talk over RabbitMQ.',
                'Reviewed code and coached four developers.'),
            job('Software Developer', 'July 2014', 'March 2020', 'C#, WPF, WinForms, SQL Server, TFS, .NET Framework, .NET',
                'Worked on WPF screens for the warehouse application.')], [])},
    'Frontend Developer': {
        'fresher': ('minimal', 0, 'HTML, CSS, JavaScript, Vue.js', [], [
            project('Plant Care Tracker', 'Vue.js, CSS', 'JavaScript, HTML, Vite, Git, Local Storage'),
            project('Quiz Night', 'JavaScript, HTML', 'CSS, Git, GitHub Pages')]),
        'junior': ('minimal', 2, 'React.js, JavaScript, SCSS', [
            job('UI Developer', 'October 2024', NOW, 'React.js, JavaScript, SCSS, HTML, CSS, Git, Figma, Axios, Jest, Webpack')], []),
        'mid': ('detailed', 5, 'Angular, TypeScript, RxJS, SCSS', [
            job('Frontend Engineer', 'February 2021', NOW, 'Angular, TypeScript, RxJS, SCSS, NgRx, Jasmine, Karma, Git, HTML, '
                'Storybook, Azure DevOps',
                'Built the shipment tracking dashboard in Angular with NgRx.',
                'Wrote reusable form components and documented them in Storybook.',
                'Tested components with Jasmine and Karma.',
                'Supported the design team with accessibility checks.')], []),
        'senior': ('minimal', 9, 'React.js, TypeScript, Next.js, GraphQL', [
            job('Frontend Lead', 'July 2021', NOW, 'React.js, TypeScript, Next.js, GraphQL, Apollo, Tailwind CSS, Cypress, Git, '
                'Vercel, Node.js, HTML, CSS, JavaScript'),
            job('Web Developer', 'June 2017', 'June 2021', 'JavaScript, jQuery, HTML, CSS, Bootstrap, PHP, WordPress, Git')], [])},
    'Full Stack Developer': {
        'fresher': ('detailed', 0, 'JavaScript, Node.js, React.js, PostgreSQL', [], [
            project('Hostel Mess Planner', 'React.js, Node.js, PostgreSQL', 'JavaScript, Express.js, HTML, CSS, Git, REST APIs',
                    'Students vote for the weekly menu on a React.js page.',
                    'Stored votes in PostgreSQL through an Express.js API.')]),
        'junior': ('incomplete', 2, 'Python, Django, React.js, MySQL', [
            job('Software Developer', 'August 2024', NOW, 'Python, Django, React.js, MySQL, JavaScript, Git, REST APIs, HTML, CSS, '
                'Docker',
                'Developed Django views for the visitor pass system.',
                'Assisted in building React.js forms.')], []),
        'mid': ('minimal', 5, 'Java, Spring Boot, Angular, MySQL', [
            job('Full Stack Engineer', 'March 2021', NOW, 'Java, Spring Boot, Angular, MySQL, TypeScript, Hibernate, Docker, '
                'Jenkins, Git, REST APIs, JUnit')], []),
        'senior': ('detailed', 10, 'TypeScript, Node.js, React.js, AWS, PostgreSQL', [
            job('Senior Full Stack Developer', 'May 2020', NOW, 'TypeScript, Node.js, React.js, AWS, PostgreSQL, NestJS, Docker, '
                'Lambda, S3, Git, Redis, Jest, REST APIs, JavaScript',
                'Built the vendor onboarding module with NestJS and React.js.',
                'Stored contract files in S3 with signed URLs.',
                'Added Redis caching to the catalogue API.',
                'Helped the platform team move two services to Lambda.'),
            job('PHP Developer', 'June 2016', 'April 2020', 'PHP, Laravel, MySQL, jQuery, HTML, CSS, Git',
                'Developed Laravel modules for school fee collection.')], [])},
    'Java Backend Developer': {
        'fresher': ('minimal', 0, 'Java, Spring Boot, MySQL', [], [
            project('Parking Slot Service', 'Java, Spring Boot, MySQL', 'Spring Data JPA, Maven, Postman, Git, REST APIs')]),
        'junior': ('detailed', 2, 'Java, Spring Boot, PostgreSQL, JUnit', [
            job('Java Developer', 'July 2024', NOW, 'Java, Spring Boot, PostgreSQL, JUnit, Mockito, Maven, Git, REST APIs, '
                'IntelliJ IDEA, Flyway',
                'Developed REST APIs for travel claims with Spring Boot.',
                'Wrote JUnit and Mockito tests for the approval rules.',
                'Supported the migration of old tables with Flyway scripts.')], []),
        'mid': ('incomplete', 5, 'Java, Spring Boot, Kafka, Oracle', [
            job('Backend Developer', 'January 2021', NOW, 'Java, Spring Boot, Kafka, Apache Kafka, Oracle, Hibernate, Docker, '
                'Jenkins, Git, REST APIs, Kibana, JUnit',
                'Consumed payment events from Kafka in Spring Boot services.',
                'Assisted with Oracle index tuning.')], []),
        'senior': ('minimal', 11, 'Java, Spring Boot, AWS, Redis, Kubernetes', [
            job('Staff Software Engineer', 'June 2020', NOW, 'Java, Spring Boot, AWS, Redis, Kubernetes, Docker, PostgreSQL, Kafka, '
                'Git, Gradle, Microservices, REST APIs, SQS, New Relic'),
            job('Java Developer', 'July 2015', 'May 2020', 'Java, Struts, JSP, Oracle, Ant, SVN, Tomcat, JDBC')], [])},
    'MERN Stack Developer': {
        'fresher': ('incomplete', 0, 'MongoDB, Express.js, React.js, Node.js', [], [
            project('Second Hand Books', 'MongoDB, Express.js, React.js, Node.js', 'JWT, Cloudinary, Git, JavaScript, REST APIs',
                    'Sellers upload book photos to Cloudinary.', 'Buyers search books by title and college.')]),
        'junior': ('minimal', 1, 'React.js, Node.js, MongoDB', [
            job('Web Developer', 'June 2025', NOW, 'React.js, Node.js, MongoDB, Express.js, JavaScript, HTML, CSS, Git, Postman, '
                'Material UI, REST APIs')], []),
        'mid': ('detailed', 4, 'React.js, Node.js, MongoDB, TypeScript, Docker', [
            job('MERN Stack Developer', 'April 2022', NOW, 'React.js, Node.js, MongoDB, TypeScript, Docker, Express.js, Redux, Jest, '
                'Git, REST APIs, JavaScript, AWS, EC2',
                'Built the driver payout screens in React.js with Redux.',
                'Wrote Express.js APIs that total daily trips from MongoDB.',
                'Packed the services as Docker images.',
                'Assisted with the EC2 server setup.')], []),
        'senior': ('minimal', 8, 'Node.js, React.js, MongoDB, Kafka, AWS', [
            job('Engineering Lead', 'August 2021', NOW, 'Node.js, React.js, MongoDB, Kafka, AWS, TypeScript, Docker, ECS, Redis, '
                'Git, GitHub Actions, JavaScript, REST APIs'),
            job('JavaScript Developer', 'July 2018', 'July 2021', 'JavaScript, Node.js, Express.js, MySQL, jQuery, HTML, CSS, '
                'Git')], [])},
    'Python Backend Developer': {
        'fresher': ('detailed', 0, 'Python, Django, SQLite', [], [
            project('Lost and Found Board', 'Python, Django', 'SQLite, Bootstrap, HTML, Git',
                    'Developed a Django site where students post lost items.',
                    'Added image upload and search by item type.')]),
        'junior': ('incomplete', 2, 'Python, Flask, MongoDB, Docker', [
            job('Python Developer', 'September 2024', NOW, 'Python, Flask, MongoDB, Docker, Git, Pytest, REST APIs, Postman, Linux',
                'Wrote Flask APIs for the delivery slots page.',
                'Helped with Docker setup for local development.')], []),
        'mid': ('minimal', 4, 'Python, Django, PostgreSQL, AWS', [
            job('Backend Engineer', 'May 2022', NOW, 'Python, Django, PostgreSQL, AWS, Django REST Framework, Celery, Redis, '
                'S3, EC2, Docker, Git, Pytest, REST APIs')], []),
        'senior': ('incomplete', 10, 'Python, FastAPI, PostgreSQL, GCP, Kubernetes', [
            job('Lead Python Engineer', 'February 2021', NOW, 'Python, FastAPI, PostgreSQL, GCP, Kubernetes, GKE, Docker, Pub/Sub, '
                'Terraform, Git, Pytest, REST APIs, SQLAlchemy',
                'Designed FastAPI services for the insurance quote engine.',
                'Supported the cloud team with the move to GKE.'),
            job('Software Engineer', 'June 2016', 'January 2021', 'Python, Django, MySQL, jQuery, Linux, Git, Jenkins',
                'Developed Django modules for hotel inventory.')], [])},
}

if __name__ == '__main__':
    first.write(HERE, PEOPLE, ('Esha', 'Farhan', 'Gauri', 'Harish'), 'unseen2', 6)
