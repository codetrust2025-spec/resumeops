"""Writes the fictional IT applications used by quality_benchmark.py (one JSON file per designation).

Every person, company, phone, email and project here is invented. Each application is shaped like the public form
(dashboard/intake.py, resume_bot/ai_first.py) and reproduces, in its own words, the input patterns behind the content
defects found on 10 Dec 2026: one-sentence projects that list tools and then features or a purpose, degrees whose
specialization restates the degree ("&" for "and", MPC/PCM, "General"), institution acronyms typed in lower case, a
credential typed under both Certifications and Achievements, short skills lists, freshers and experienced candidates.
Run it again after editing to regenerate the JSON files."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def person(n, name):
    slug = name.lower().replace(' ', '.')
    return {'full_name': name, 'email': f'{slug}@example.com', 'phone': f'+91 90000 1{n:04d}',
            'location': 'Hyderabad, Telangana', 'current_company': '', 'linkedin': '', 'github': '', 'portfolio': ''}


def school(degree, specialization, university, year, cgpa=''):
    return {'degree': degree, 'specialization': specialization, 'university': university,
            'graduation_year': year, 'cgpa': cgpa}


def job(company, position, start, end, lines):
    return {'company': company, 'position': position, 'start': start, 'end': end, 'location': '',
            'responsibilities': '\n'.join(lines)}


def project(name, stack, description):
    return {'name': name, 'stack': stack, 'description': description}


APPLICATIONS = {
    'fullstack_fresher': {
        'role': 'Full Stack Developer', 'years_of_experience': 0, **person(1, 'Ravi Example'),
        'work_experience': [],
        'education': [school('B.Tech – Computer Science & Engineering', 'Computer Science and Engineering ',
                             'jntu anantapur', '2024', '7.9'),
                      school('Intermediate – MPC', 'PCM', 'Example Junior College', '2020'),
                      school('SSC', 'General ', 'Example High School', '2018')],
        'projects': [
            project('Bus Ticket Booking Website', 'HTML, CSS, JavaScript',
                    'Developed a bus ticket booking website using HTML, CSS, and JavaScript with route search, '
                    'seat selection, and booking confirmation functionality.'),
            project('Loan Default Prediction', 'Python, Scikit-learn, Pandas',
                    'Built a machine learning model using Python, Scikit-learn, and Pandas to predict loan defaults '
                    'from applicant data.'),
            project('Student Notes Portal', 'React.js, Node.js, Express.js, MySQL',
                    'Created a notes sharing portal with React.js frontend and Node.js, Express.js backend, '
                    'stored notes in MySQL, and added user login.')],
        'coding_platforms': [],
        'skills': 'HTML&CSS, React.js , Javascript, SQL , Node.js, Express.js , Java, Python and DSA.',
        'certifications': 'AICTE Virtual Internship on Web Development (Example Foundation)',
        'achievements': 'Completed the AICTE Virtual Internship on Web Development (Example Foundation)',
    },
    'frontend_experienced': {
        'role': 'Frontend Developer', 'years_of_experience': 2, **person(2, 'Meera Sample'),
        'work_experience': [job('Pixelcraft Labs (fictional)', 'Frontend Developer', 'June 2023', 'Present', [
            '- Built responsive pages with React.js and Tailwind CSS for a customer portal.',
            '- Fixed layout bugs reported by the QA team.',
            '- Wrote unit tests with Jest for form components.'])],
        'education': [school('B.E', 'Information Technology', 'osmania university', '2023', '8.4')],
        'projects': [project('Recipe Finder', 'React.js, REST API',
                             'Recipe search app using React.js and a public REST API with filters, favourites, '
                             'and a dark mode.')],
        'coding_platforms': [],
        'skills': 'React.js, JavaScript, HTML5, CSS3, Tailwind CSS, Jest, Git',
        'certifications': '', 'achievements': '',
    },
    'java_backend_experienced': {
        'role': 'Java Backend Developer', 'years_of_experience': 3, **person(3, 'Arjun Testcase'),
        'work_experience': [job('Ledgerline Software (fictional)', 'Software Engineer', 'July 2022', 'Present', [
            'Developed REST APIs using Java 17 and Spring Boot for an order management system.',
            'Wrote SQL queries and stored procedures in PostgreSQL.',
            'Added unit tests with JUnit 5 and Mockito.',
            'Reduced API response time from 900 ms to 300 ms by adding indexes.'])],
        'education': [school('B.Tech', 'CSE', 'vnit nagpur', '2022', '8.1')],
        'projects': [project('Library Management API', 'Java, Spring Boot, MySQL',
                             'Built a library management REST API using Java, Spring Boot, and MySQL with book '
                             'search, member registration, and loan tracking.')],
        'coding_platforms': [{'platform': 'LeetCode', 'url': 'https://leetcode.com/arjun-testcase'}],
        'skills': 'Java, Spring Boot, PostgreSQL, MySQL, JUnit, Mockito, Git, Maven',
        'certifications': 'Oracle Certified Associate, Java SE 8 Programmer', 'achievements': '',
    },
    'python_backend_fresher': {
        'role': 'Python Backend Developer', 'years_of_experience': 0, **person(4, 'Sana Placeholder'),
        'work_experience': [],
        'education': [school('B.Sc', 'Computer Science', 'example degree college', '2025', '8.6'),
                      school('Intermediate', 'MPC', 'Example Junior College', '2022')],
        'projects': [
            project('Expense Tracker API', 'Python, Flask, SQLite',
                    'Developed an expense tracker API using Python, Flask, and SQLite with category reports and '
                    'monthly summaries.'),
            project('URL Shortener', 'Python, Django',
                    'Built a URL shortener in Django to create short links and count visits.')],
        'coding_platforms': [],
        'skills': 'Python, Flask, Django, SQLite, Git',
        'certifications': 'Python for Everybody (Coursera)',
        'achievements': 'Python for Everybody - Coursera certificate',
    },
    'mern_fresher': {
        'role': 'MERN Stack Developer', 'years_of_experience': 0, **person(5, 'Kiran Fixture'),
        'work_experience': [],
        'education': [school('B.Tech – Information Technology', 'Information Technology', 'cbit hyderabad', '2024', '7.6')],
        'projects': [
            project('Event Booking Platform', 'MongoDB, Express.js, React.js, Node.js',
                    'Developed an event booking platform using MongoDB, Express.js, React.js, and Node.js with '
                    'event listings, ticket booking, and an admin dashboard.'),
            project('Chat App', 'Socket.io, React.js, Node.js',
                    'Real-time chat app using Socket.io with private rooms and typing indicators.')],
        'coding_platforms': [],
        'skills': 'MongoDB, Express.js, React.js, Node.js, JavaScript',
        'certifications': '', 'achievements': 'Finalist, Example College Hackathon 2023',
    },
    'dotnet_experienced': {
        'role': '.NET Developer', 'years_of_experience': 4, **person(6, 'Priya Dummy'),
        'work_experience': [job('Northwind Example Systems (fictional)', '.NET Developer', 'March 2021', 'Present', [
            '- Developed ASP.NET Core Web APIs in C# for a claims processing application.',
            '- Used Entity Framework Core with SQL Server for data access.',
            '- Migrated two legacy WebForms modules to ASP.NET Core MVC.',
            '- Reviewed pull requests and mentored two junior developers.'])],
        'education': [school('MCA', 'Computer Applications', 'andhra university', '2020', '7.2'),
                      school('B.Sc', 'MPCs', 'Example Degree College', '2017')],
        'projects': [],
        'coding_platforms': [],
        'skills': 'C#, ASP.NET Core, Entity Framework Core, SQL Server, Azure DevOps',
        'certifications': 'Microsoft Certified: Azure Fundamentals (AZ-900)',
        'achievements': 'Microsoft Certified Azure Fundamentals AZ-900',
    },
    'devops_experienced': {
        'role': 'DevOps Engineer', 'years_of_experience': 3, **person(7, 'Vikram Stub'),
        'work_experience': [job('Cloudnest Example Pvt Ltd (fictional)', 'DevOps Engineer', 'January 2023', 'Present', [
            'Maintained Jenkins pipelines for 12 microservices.',
            'Wrote Terraform modules for AWS VPC, EC2 and S3.',
            'Containerized services with Docker and deployed them to Kubernetes.',
            'Set up Prometheus and Grafana dashboards for service health.']),
                            job('Example Hosting (fictional)', 'System Administrator', 'June 2021', 'December 2022', [
            'Managed Linux servers and wrote Bash scripts for backups.'])],
        'education': [school('B.Tech', 'Electronics & Communication Engineering', 'kl university', '2021', '7.4')],
        'projects': [],
        'coding_platforms': [],
        'skills': 'Jenkins, Terraform, AWS, Docker, Kubernetes, Linux, Bash, Prometheus, Grafana',
        'certifications': 'AWS Certified Cloud Practitioner', 'achievements': '',
    },
    'aws_cloud_fresher': {
        'role': 'AWS Cloud Engineer', 'years_of_experience': 0, **person(8, 'Neha Mock'),
        'work_experience': [job('Example Cloud Academy (fictional)', 'Cloud Intern', 'January 2025', 'June 2025', [
            'Launched EC2 instances and configured security groups.',
            'Created S3 buckets with lifecycle rules.'])],
        'education': [school('B.Tech', 'Computer Science and Engineering', 'gitam university', '2025', '8.0')],
        'projects': [project('Static Website Hosting', 'AWS S3, CloudFront, Route 53',
                             'Hosted a static portfolio website on AWS S3 with CloudFront and Route 53, and enabled '
                             'HTTPS.')],
        'coding_platforms': [],
        'skills': 'AWS EC2, S3, IAM, CloudFront, Linux',
        'certifications': 'AWS Certified Cloud Practitioner',
        'achievements': 'AWS Certified Cloud Practitioner',
    },
    'data_engineer_experienced': {
        'role': 'Data Engineer', 'years_of_experience': 2, **person(9, 'Rahul Sample'),
        'work_experience': [job('Datasphere Example (fictional)', 'Data Engineer', 'August 2023', 'Present', [
            '- Built batch pipelines in PySpark that load sales data into a Snowflake warehouse.',
            '- Scheduled the pipelines with Apache Airflow.',
            '- Wrote SQL transformations and data quality checks.'])],
        'education': [school('B.Tech', 'Information Technology', 'jntu hyderabad', '2023', '7.7')],
        'projects': [project('Weather Data Pipeline', 'Python, Apache Airflow, PostgreSQL',
                             'Built a pipeline using Python, Apache Airflow, and PostgreSQL to collect daily weather '
                             'data and store it for reporting.')],
        'coding_platforms': [],
        'skills': 'Python, PySpark, SQL, Snowflake, Apache Airflow, PostgreSQL',
        'certifications': '', 'achievements': '',
    },
    'data_analyst_fresher': {
        'role': 'Data Analyst', 'years_of_experience': 0, **person(10, 'Anjali Example'),
        'work_experience': [],
        'education': [school('B.Com', 'Computers', 'osmania university', '2024', '8.8'),
                      school('Intermediate', 'CEC', 'Example Junior College', '2021')],
        'projects': [
            project('Sales Dashboard', 'Power BI, Excel',
                    'Created a sales dashboard in Power BI from Excel data with region filters, monthly trends, and '
                    'top product charts.'),
            project('Customer Churn Analysis', 'Python, Pandas, Matplotlib',
                    'Analysed customer churn data using Python, Pandas, and Matplotlib to find the main churn '
                    'factors.')],
        'coding_platforms': [],
        'skills': 'Excel, Power BI, SQL, Python, Pandas',
        'certifications': 'Google Data Analytics Certificate (Coursera)',
        'achievements': 'Completed Google Data Analytics Certificate on Coursera',
    },
    'data_scientist_experienced': {
        'role': 'Data Scientist', 'years_of_experience': 2, **person(11, 'Farhan Fixture'),
        'work_experience': [job('Insightloop Analytics (fictional)', 'Junior Data Scientist', 'May 2024', 'Present', [
            'Trained classification models with Scikit-learn to flag late payments.',
            'Prepared features with Pandas and NumPy.',
            'Presented model results to the finance team.'])],
        'education': [school('M.Sc', 'Statistics', 'university of hyderabad', '2024', '8.2'),
                      school('B.Sc', 'MSCs', 'Example Degree College', '2022')],
        'projects': [project('Fraud Detection Model', 'Python, Scikit-learn, Pandas',
                             'Developed a fraud detection model using Python, Scikit-learn, and Pandas to identify '
                             'suspicious financial transactions.')],
        'coding_platforms': [{'platform': 'Kaggle', 'url': 'https://www.kaggle.com/farhan-fixture'}],
        'skills': 'Python, Scikit-learn, Pandas, NumPy, SQL, Matplotlib',
        'certifications': '', 'achievements': '',
    },
    'automation_tester_experienced': {
        'role': 'Automation Tester', 'years_of_experience': 3, **person(12, 'Lakshmi Stub'),
        'work_experience': [job('Qualitypath Example (fictional)', 'QA Engineer', 'September 2022', 'Present', [
            '- Automated regression tests for a banking web app with Selenium WebDriver and Java.',
            '- Built a TestNG framework with page objects.',
            '- Ran the suites in Jenkins on every build.',
            '- Logged defects in Jira and retested fixes.'])],
        'education': [school('B.Tech', 'Electrical & Electronics Engineering', 'jntu kakinada', '2022', '7.1')],
        'projects': [],
        'coding_platforms': [],
        'skills': 'Selenium WebDriver, Java, TestNG, Jenkins, Jira',
        'certifications': 'ISTQB Certified Tester Foundation Level',
        'achievements': 'ISTQB Foundation Level certified',
    },
    'android_fresher': {
        'role': 'Android Developer', 'years_of_experience': 0, **person(13, 'Sameer Mock'),
        'work_experience': [],
        'education': [school('B.Tech', 'CSE', 'srm university', '2025', '8.3')],
        'projects': [
            project('Habit Tracker App', 'Kotlin, Room, Jetpack Compose',
                    'Developed a habit tracker Android app using Kotlin, Room, and Jetpack Compose with daily '
                    'reminders, streak counts, and a weekly summary screen.'),
            project('Campus News App', 'Java, Retrofit, Firebase',
                    'Built a campus news app in Java that loads articles with Retrofit and sends alerts with '
                    'Firebase Cloud Messaging.')],
        'coding_platforms': [],
        'skills': 'Kotlin, Java, Android Studio, Jetpack Compose, Room, Firebase',
        'certifications': '', 'achievements': '',
    },
}


if __name__ == '__main__':
    for name, application in APPLICATIONS.items():
        (HERE / f'{name}.json').write_text(json.dumps(application, indent=1, ensure_ascii=False) + '\n',
                                           encoding='utf-8')
    print(len(APPLICATIONS), 'applications written')
