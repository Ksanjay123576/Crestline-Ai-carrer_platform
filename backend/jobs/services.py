
from resumes.skill_extraction import extract_skills


SKILL_LEARNING_PATHS = {

    # Programming Languages
    "Python": {
        "topics": ["Syntax", "OOP", "File Handling", "Exception Handling"],
        "project": "Build a Python-based expense tracker."
    },
    "Java": {
        "topics": ["Core Java", "OOP", "Collections", "Exception Handling"],
        "project": "Build a Java-based employee management system."
    },
    "JavaScript": {
        "topics": ["ES6+", "DOM", "Promises", "Async/Await"],
        "project": "Build an interactive task management application."
    },
    "C#": {
        "topics": ["C# Fundamentals", "OOP", "LINQ", "Exception Handling"],
        "project": "Build a C# inventory management application."
    },

    # Backend Development
    "Django": {
        "topics": ["Models", "Views", "Templates", "ORM"],
        "project": "Build a Django-based job portal."
    },
    "Spring Boot": {
        "topics": ["Spring Core", "Dependency Injection", "Spring MVC", "JPA"],
        "project": "Build a Spring Boot REST API."
    },
    "ASP.NET Core": {
        "topics": ["MVC", "Dependency Injection", "Middleware", "Web API"],
        "project": "Build an ASP.NET Core employee management API."
    },
    "Node.js": {
        "topics": ["Event Loop", "Modules", "Async Programming", "Express"],
        "project": "Build a Node.js REST API."
    },

    # Frontend Development
    "React": {
        "topics": ["Components", "Props", "Hooks", "React Router"],
        "project": "Build a React job search dashboard."
    },
    "Angular": {
        "topics": ["Components", "Services", "Routing", "Dependency Injection"],
        "project": "Build an Angular task management application."
    },
    "HTML": {
        "topics": ["Semantic HTML", "Forms", "Accessibility"],
        "project": "Build a responsive portfolio website."
    },
    "CSS": {
        "topics": ["Flexbox", "Grid", "Responsive Design", "Animations"],
        "project": "Build a responsive landing page."
    },

    # Databases
    "SQL": {
        "topics": ["Joins", "Subqueries", "Grouping", "Window Functions"],
        "project": "Build a database-backed employee reporting system."
    },
    "MySQL": {
        "topics": ["Joins", "Indexes", "Constraints", "Transactions"],
        "project": "Build a relational database for an e-commerce system."
    },
    "PostgreSQL": {
        "topics": ["Joins", "Indexes", "JSONB", "Transactions"],
        "project": "Build a PostgreSQL-backed application."
    },
    "MongoDB": {
        "topics": ["Documents", "Collections", "Aggregation", "Indexes"],
        "project": "Build a MongoDB-backed product catalogue."
    },

    # Data Analytics
    "Excel": {
        "topics": ["Formulas", "Pivot Tables", "Lookup Functions", "Charts"],
        "project": "Create an interactive sales analysis workbook."
    },
    "Power BI": {
        "topics": ["Power Query", "Data Modeling", "DAX", "Dashboards"],
        "project": "Build a business sales dashboard."
    },
    "Tableau": {
        "topics": ["Data Connections", "Calculated Fields", "Filters", "Dashboards"],
        "project": "Create an interactive business analytics dashboard."
    },
    "Pandas": {
        "topics": ["DataFrames", "Filtering", "Grouping", "Data Cleaning"],
        "project": "Analyze a real-world sales dataset."
    },

    # AI and Machine Learning
    "Machine Learning": {
        "topics": ["Regression", "Classification", "Clustering", "Model Evaluation"],
        "project": "Build a machine learning prediction model."
    },
    "Generative AI": {
        "topics": ["LLMs", "Prompt Engineering", "Embeddings", "RAG"],
        "project": "Build an AI-powered document question-answering system."
    },
    "TensorFlow": {
        "topics": ["Tensors", "Neural Networks", "Model Training", "Evaluation"],
        "project": "Build an image classification model."
    },

    # Cloud and DevOps
    "AWS": {
        "topics": ["EC2", "S3", "IAM", "Deployment"],
        "project": "Deploy a web application on AWS."
    },
    "Microsoft Azure": {
        "topics": ["App Services", "Azure Storage", "Identity", "Deployment"],
        "project": "Deploy a web application using Azure."
    },
    "Docker": {
        "topics": ["Images", "Containers", "Dockerfile", "Compose"],
        "project": "Containerize a full-stack application."
    },
    "Kubernetes": {
        "topics": ["Pods", "Deployments", "Services", "ConfigMaps"],
        "project": "Deploy a containerized application on Kubernetes."
    },

    # Software Testing
    "Selenium": {
        "topics": ["Locators", "WebDriver", "Waits", "Test Frameworks"],
        "project": "Automate a website login and checkout workflow."
    },
    "Pytest": {
        "topics": ["Fixtures", "Assertions", "Parametrization", "Mocking"],
        "project": "Create an automated API testing suite."
    },
    "Automation Testing": {
        "topics": ["Test Cases", "Test Scripts", "Assertions", "Reporting"],
        "project": "Build an automated regression test suite."
    },

    # IT Support
    "Networking": {
        "topics": ["TCP/IP", "DNS", "DHCP", "Subnetting"],
        "project": "Create and document a small office network."
    },
    "Active Directory": {
        "topics": ["Users", "Groups", "Organizational Units", "Group Policy"],
        "project": "Create a simulated user and access management setup."
    },
    "Windows": {
        "topics": ["User Management", "Services", "Event Viewer", "Troubleshooting"],
        "project": "Create a Windows troubleshooting guide."
    },
    "ITIL": {
        "topics": ["Incident Management", "Problem Management", "Change Management"],
        "project": "Create a sample IT service desk incident workflow."
    },

    # Support engineering
    "Debugging": {
        "topics": ["Reading Stack Traces", "Logging", "Breakpoints", "Reproducing Bugs"],
        "project": "Fix three bugs in an open-source project and write up each root cause."
    },
    "Root Cause Analysis": {
        "topics": ["5 Whys", "Timeline Analysis", "Log Analysis", "Writing Post-mortems"],
        "project": "Write a post-mortem for a bug you fixed in one of your projects."
    },
    "Customer Support": {
        "topics": ["Clear Written Replies", "Ticket Triage", "De-escalation", "Knowledge Base Articles"],
        "project": "Write a small help-centre with 10 troubleshooting articles for one of your projects."
    },
    "Application Support": {
        "topics": ["Log Reading", "SQL for Support", "Incident Handling", "Runbooks"],
        "project": "Create a runbook for deploying and troubleshooting a Django app."
    },
    "Linux": {
        "topics": ["File System", "Permissions", "Processes", "Shell Basics"],
        "project": "Deploy a small app on a Linux virtual machine and document every command."
    },
    "Jira": {
        "topics": ["Issues", "Workflows", "Boards", "Filters"],
        "project": "Track one of your projects in a free Jira board with realistic tickets."
    },
    "Postman": {
        "topics": ["Collections", "Environments", "Tests", "Authentication"],
        "project": "Build a Postman collection that tests every endpoint of a REST API."
    },
}


def extract_job_skills(job_description):

    if not job_description:
        return []

    return extract_skills(job_description)


def analyze_skill_gap(resume_skills, job_description):

    required_skills = extract_job_skills(job_description)

    candidate_skills = {
        skill.casefold()
        for skill in resume_skills
    }

    matched_skills = [
        skill
        for skill in required_skills
        if skill.casefold() in candidate_skills
    ]

    missing_skills = [
        skill
        for skill in required_skills
        if skill.casefold() not in candidate_skills
    ]

    required_skill_set = {
        skill.casefold()
        for skill in required_skills
    }

    additional_skills = [
        skill
        for skill in resume_skills
        if skill.casefold() not in required_skill_set
    ]

    total_required = len(required_skills)

    match_percentage = (
        round(len(matched_skills) / total_required * 100, 2)
        if total_required
        else 0.0
    )

    learning_recommendations = []

    for skill in missing_skills:

        learning_path = SKILL_LEARNING_PATHS.get(skill, {})

        learning_recommendations.append({
            "skill": skill,
            "priority": "High",
            "topics": learning_path.get(
                "topics",
                ["Fundamentals", "Practical applications"]
            ),
            "project": learning_path.get(
                "project",
                f"Build a practical project using {skill}."
            )
        })

    return {
        "required_skills": required_skills,
        "total_required_skills": total_required,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "additional_skills": additional_skills,
        "match_percentage": match_percentage,
        "learning_recommendations": learning_recommendations
    }
