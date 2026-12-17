
import re


SKILL_ALIASES = {

    # 1. Programming Languages
    "Python": ["python", "python3"],
    "Java": ["java"],
    "JavaScript": ["javascript", "js"],
    "TypeScript": ["typescript", "ts"],
    "C": ["c programming"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "c sharp"],
    "PHP": ["php"],
    "Ruby": ["ruby"],
    "Go": ["golang"],
    "Kotlin": ["kotlin"],
    "Swift": ["swift"],
    "R": ["r programming"],
    "Dart": ["dart"],

    # 2. Backend Development
    "Django": ["django"],
    "Django REST Framework": ["django rest framework", "drf"],
    "Flask": ["flask"],
    "FastAPI": ["fastapi", "fast api"],
    "Spring Boot": ["spring boot"],
    "Spring Framework": ["spring framework"],
    "Hibernate": ["hibernate"],
    "ASP.NET Core": ["asp.net core", "asp net core"],
    ".NET": [".net", "dotnet"],
    "Node.js": ["node.js", "nodejs"],
    "Express.js": ["express.js", "expressjs"],
    "Laravel": ["laravel"],
    "Ruby on Rails": ["ruby on rails", "rails"],

    # 3. Frontend Development
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3"],
    "React": ["react", "reactjs", "react.js"],
    "Angular": ["angular"],
    "Vue.js": ["vue.js", "vuejs"],
    "Bootstrap": ["bootstrap"],
    "Tailwind CSS": ["tailwind css"],
    "Redux": ["redux"],
    "Next.js": ["next.js", "nextjs"],
    "SASS": ["sass", "scss"],
    "jQuery": ["jquery"],

    # 4. Databases
    "SQL": ["sql"],
    "MySQL": ["mysql"],
    "PostgreSQL": ["postgresql", "postgres"],
    "SQL Server": ["sql server", "microsoft sql server"],
    "SQLite": ["sqlite"],
    "MongoDB": ["mongodb", "mongo db"],
    "Oracle Database": ["oracle database", "oracle db"],
    "Redis": ["redis"],
    "MariaDB": ["mariadb"],
    "Firebase": ["firebase"],
    "DynamoDB": ["dynamodb"],

    # 5. Data Analytics
    "Excel": ["excel", "microsoft excel"],
    "Advanced Excel": ["advanced excel"],
    "Power BI": ["power bi"],
    "Tableau": ["tableau"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Matplotlib": ["matplotlib"],
    "Seaborn": ["seaborn"],
    "Data Analysis": ["data analysis", "data analytics"],
    "Data Visualization": ["data visualization"],
    "Statistics": ["statistics"],
    "ETL": ["etl", "extract transform load"],

    # 6. AI and Machine Learning
    "Machine Learning": ["machine learning"],
    "Deep Learning": ["deep learning"],
    "Generative AI": ["generative ai", "gen ai"],
    "Natural Language Processing": [
        "natural language processing", "nlp"
    ],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "Large Language Models": [
        "large language models", "large language model", "llm", "llms"
    ],
    "LangChain": ["langchain"],
    "RAG": ["retrieval augmented generation"],
    "Prompt Engineering": ["prompt engineering"],

    # 7. APIs and Development Tools
    "REST API": ["rest api", "restful api", "rest apis"],
    "GraphQL": ["graphql"],
    "JSON": ["json"],
    "XML": ["xml"],
    "Git": ["git"],
    "GitHub": ["github"],
    "GitLab": ["gitlab"],
    "Postman": ["postman"],
    "VS Code": ["vs code", "visual studio code"],
    "Swagger": ["swagger"],
    "WebSockets": ["websockets", "web socket"],

    # 8. Cloud and DevOps
    "AWS": ["aws", "amazon web services"],
    "Microsoft Azure": ["microsoft azure", "azure"],
    "Google Cloud": ["google cloud", "gcp"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Jenkins": ["jenkins"],
    "Linux": ["linux"],
    "CI/CD": ["ci/cd"],
    "Terraform": ["terraform"],
    "Ansible": ["ansible"],

    # 9. Software Testing
    "Selenium": ["selenium"],
    "Pytest": ["pytest"],
    "JUnit": ["junit"],
    "Unit Testing": ["unit testing"],
    "Automation Testing": ["automation testing"],
    "Manual Testing": ["manual testing"],
    "API Testing": ["api testing"],
    "Cypress": ["cypress"],
    "Playwright": ["playwright"],
    "TestNG": ["testng"],

    # 10. Core Computer Science
    "Data Structures": ["data structures", "dsa"],
    "Algorithms": ["algorithms"],
    "OOP": ["oops", "object oriented programming"],
    "DBMS": ["dbms", "database management system"],
    "Operating Systems": ["operating systems"],
    "Computer Networks": ["computer networks"],
    "Software Engineering": ["software engineering"],
    "System Design": ["system design"],
    "Design Patterns": ["design patterns"],

    # 11. IT Support and Service Desk
    "Windows": ["windows", "windows operating system"],
    "Active Directory": ["active directory"],
    "Networking": ["networking", "computer networking"],
    "ITIL": ["itil"],
    "Troubleshooting": ["troubleshooting"],
    "Technical Support": ["technical support"],
    "Service Desk": ["service desk", "help desk"],
    "Microsoft 365": ["microsoft 365", "office 365"],
    "Windows Server": ["windows server"],
    "TCP/IP": ["tcp/ip"],
    "DNS": ["dns"],
    "DHCP": ["dhcp"],
    "VPN": ["vpn"],
    "Remote Desktop": ["remote desktop", "rdp"],

    # 12. Support engineering and tools
    "Debugging": ["debugging", "debug"],
    "Root Cause Analysis": [
        "root cause analysis", "root-cause analysis", "root cause",
        "root-cause",
    ],
    "Customer Support": [
        "customer support", "customer service", "client support",
    ],
    "Application Support": ["application support", "production support"],
    "Incident Management": ["incident management"],
    "Ticketing Systems": [
        "ticketing", "ticketing system", "ticketing tool",
    ],
    "Jira": ["jira"],
    "ServiceNow": ["servicenow"],
    "Zendesk": ["zendesk"],
    "Freshdesk": ["freshdesk"],
    "Linux": ["linux"],
    "Shell Scripting": ["shell scripting", "bash scripting", "bash"],
    "Postman": ["postman"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "XGBoost": ["xgboost"],
}


def extract_skills(text):

    if not text:
        return []

    text = text.lower()

    found_skills = []

    for skill, aliases in SKILL_ALIASES.items():

        for alias in aliases:

            pattern = re.escape(alias)
            pattern = pattern.replace(r"\ ", r"\s+")

            regex = rf"(?<!\w){pattern}(?!\w)"

            if re.search(regex, text):

                found_skills.append(skill)
                break

    return found_skills
