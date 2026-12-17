"""
Job-resume match scoring.

This is a transparent, rule-based estimate (no AI, no randomness):

  overall = 80% skills score + 20% experience fit
            (if the job states no experience level, skills count 100%)

Skills score
  Each skill found in the job gets a weight:
      3.0  appears in the job title
      1.0  appears in the description
      0.5  appears only in "preferred / good to have / plus" sentences
  Each job skill is then credited from the resume:
      1.0  the resume lists it, or lists a skill that implies it
           (Django REST Framework -> Django + Python, MySQL -> SQL, ...)
      0.5  the resume lists a close alternative (PostgreSQL for MySQL)
      0.0  not found
  skills score = sum(weight * credit) / sum(weight) * 100

Experience fit
  The candidate's level is compared with the job's level using the table
  below. Unknown job levels are ignored, not guessed.

The result is an estimate based on the text we have, which for jobs from
Adzuna/Jooble is only a short preview. It is not a hiring prediction.
"""

import re

from jobs.services import SKILL_LEARNING_PATHS
from resumes.skill_extraction import extract_skills

TITLE_WEIGHT = 3.0
BODY_WEIGHT = 1.0
PREFERRED_WEIGHT = 0.5
SIMILAR_CREDIT = 0.5

SKILLS_SHARE = 0.8
EXPERIENCE_SHARE = 0.2

EXPERIENCE_LEVELS = ("fresher", "entry", "mid", "senior")

# EXPERIENCE_FIT[candidate level][job level]
EXPERIENCE_FIT = {
    "fresher": {"fresher": 1.0, "entry": 1.0, "mid": 0.5, "senior": 0.1},
    "entry": {"fresher": 1.0, "entry": 1.0, "mid": 0.8, "senior": 0.3},
    "mid": {"fresher": 0.9, "entry": 1.0, "mid": 1.0, "senior": 0.6},
    "senior": {"fresher": 0.7, "entry": 0.8, "mid": 1.0, "senior": 1.0},
}

# Knowing the key skill means you also know each listed skill.
IMPLIES = {
    "Django REST Framework": ["Django", "Python", "REST API"],
    "Django": ["Python"],
    "Flask": ["Python"],
    "FastAPI": ["Python"],
    "Pandas": ["Python"],
    "NumPy": ["Python"],
    "Scikit-learn": ["Python"],
    "Pytest": ["Python", "Unit Testing"],
    "React": ["JavaScript"],
    "Redux": ["React", "JavaScript"],
    "Next.js": ["React", "JavaScript"],
    "Node.js": ["JavaScript"],
    "Express.js": ["Node.js", "JavaScript"],
    "TypeScript": ["JavaScript"],
    "Vue.js": ["JavaScript"],
    "Angular": ["TypeScript", "JavaScript"],
    "jQuery": ["JavaScript"],
    "Spring Boot": ["Java", "Spring Framework"],
    "Spring Framework": ["Java"],
    "Hibernate": ["Java"],
    "JUnit": ["Java", "Unit Testing"],
    "ASP.NET Core": [".NET", "C#"],
    "Laravel": ["PHP"],
    "Ruby on Rails": ["Ruby"],
    "MySQL": ["SQL"],
    "PostgreSQL": ["SQL"],
    "SQL Server": ["SQL"],
    "SQLite": ["SQL"],
    "MariaDB": ["SQL"],
    "Oracle Database": ["SQL"],
    "Advanced Excel": ["Excel"],
    "Jira": ["Ticketing Systems"],
    "ServiceNow": ["Ticketing Systems"],
    "Zendesk": ["Ticketing Systems"],
    "Freshdesk": ["Ticketing Systems"],
    "Windows Server": ["Windows"],
    "GitHub": ["Git"],
}

# Close alternatives: partial credit when the resume has one of the group.
SIMILAR_GROUPS = [
    {"SQL", "MySQL", "PostgreSQL", "SQL Server", "SQLite", "MariaDB",
     "Oracle Database"},
    {"Django", "Flask", "FastAPI"},
    {"React", "Angular", "Vue.js"},
    {"AWS", "Microsoft Azure"},
    {"Selenium", "Cypress", "Playwright"},
    {"Power BI", "Tableau"},
    {"Jira", "ServiceNow", "Zendesk", "Freshdesk", "Ticketing Systems"},
    {"Technical Support", "Troubleshooting", "Customer Support",
     "Application Support", "Service Desk", "Help Desk",
     "Incident Management"},
    {"Spring Boot", "Django", "Flask", "FastAPI", "ASP.NET Core",
     "Express.js", "Laravel", "Ruby on Rails"},
]

PREFERRED_MARKERS = re.compile(
    r"\b(preferred|good to have|nice to have|added advantage|desirable"
    r"|bonus|a plus|is a plus|would be a plus)\b",
    re.IGNORECASE,
)

PRIORITY_BY_WEIGHT = {
    TITLE_WEIGHT: "High",
    BODY_WEIGHT: "Medium",
    PREFERRED_WEIGHT: "Low",
}
PRIORITY_RANK = {"High": 0, "Medium": 1, "Low": 2}

PREVIEW_SOURCES = {"adzuna", "jooble"}

DISCLAIMER = (
    "This score is an estimate based on the skills found in the job text "
    "and your resume. It is not a prediction of a hiring decision."
)

METHOD = (
    "80% skills (title skills count 3x, preferred skills 0.5x, related "
    "skills get credit) + 20% experience fit. If the job states no "
    "experience level, skills count 100%."
)


def weigh_job_skills(title, description):
    """Return {skill: weight} for every known skill in the job text."""
    title_skills = set(extract_skills(title or ""))

    required_skills = set()
    preferred_skills = set()

    segments = re.split(r"(?<=[.;!?])\s+|\n+|\u2022", description or "")

    for segment in segments:
        found = extract_skills(segment)

        if PREFERRED_MARKERS.search(segment):
            preferred_skills.update(found)
        else:
            required_skills.update(found)

    weights = {}

    for skill in extract_skills(f"{title or ''}\n{description or ''}"):
        if skill in title_skills:
            weights[skill] = TITLE_WEIGHT
        elif skill in required_skills:
            weights[skill] = BODY_WEIGHT
        else:
            weights[skill] = PREFERRED_WEIGHT

    return weights


def expand_resume_skills(resume_skills):
    """
    Return (known, implied_by): `known` is every skill the resume covers,
    and implied_by[skill] names the resume skill that implies it.
    """
    known = set(resume_skills)
    implied_by = {}

    pending = list(resume_skills)

    while pending:
        current = pending.pop()

        for implied in IMPLIES.get(current, []):
            if implied not in known:
                known.add(implied)
                implied_by[implied] = current
                pending.append(implied)

    return known, implied_by


def find_similar_skill(skill, known):
    for group in SIMILAR_GROUPS:
        if skill in group:
            for other in sorted(group):
                if other != skill and other in known:
                    return other

    return None


def confidence_for(skill_count):
    if skill_count == 0:
        return "none"
    if skill_count <= 2:
        return "low"
    if skill_count <= 5:
        return "medium"
    return "high"


def experience_fit(candidate_level, job_level):
    if candidate_level not in EXPERIENCE_FIT:
        raise ValueError(f"Unknown experience level: {candidate_level}")

    return EXPERIENCE_FIT[candidate_level].get(job_level)


def order_missing_skills(missing):
    """
    Learning order: highest priority first, but a skill that another
    missing skill builds on (Python before Django) comes before it.
    """
    names = {item["skill"] for item in missing}
    rank = {item["skill"]: PRIORITY_RANK[item["priority"]] for item in missing}

    dependents = {}
    for name in names:
        for prerequisite in IMPLIES.get(name, []):
            if prerequisite in names:
                dependents.setdefault(prerequisite, []).append(name)

    def key(item):
        name = item["skill"]
        effective = min(
            [rank[name]] + [rank[dep] for dep in dependents.get(name, [])]
        )
        return (effective, 0 if name in dependents else 1, rank[name], name)

    return sorted(missing, key=key)


def score_match(resume_skills, job_title, job_description,
                job_level="not_specified", candidate_level="fresher",
                source=""):
    weights = weigh_job_skills(job_title, job_description)
    known, implied_by = expand_resume_skills(resume_skills)

    matched, similar, missing = [], [], []
    earned = 0.0
    total = sum(weights.values())

    for skill, weight in weights.items():
        priority = PRIORITY_BY_WEIGHT[weight]

        if skill in known:
            earned += weight
            matched.append({
                "skill": skill,
                "weight": weight,
                "covered_by": implied_by.get(skill),
            })
            continue

        alternative = find_similar_skill(skill, known)

        if alternative:
            earned += weight * SIMILAR_CREDIT
            similar.append({
                "skill": skill,
                "weight": weight,
                "similar_to": alternative,
            })
            continue

        missing.append({"skill": skill, "weight": weight, "priority": priority})

    skills_score = round(earned / total * 100, 1) if total else None

    fit = experience_fit(candidate_level, job_level)
    experience_score = round(fit * 100, 1) if fit is not None else None

    if skills_score is None:
        overall = None
    elif experience_score is None:
        overall = skills_score
    else:
        overall = round(
            SKILLS_SHARE * skills_score
            + EXPERIENCE_SHARE * experience_score,
            1,
        )

    ordered_missing = order_missing_skills(missing)

    recommendations = []

    for item in ordered_missing:
        path = SKILL_LEARNING_PATHS.get(item["skill"], {})
        recommendations.append({
            "skill": item["skill"],
            "priority": item["priority"],
            "topics": path.get("topics", ["Fundamentals", "Practical applications"]),
            "project": path.get(
                "project", f"Build a practical project using {item['skill']}."
            ),
        })

    resume_set = set(resume_skills)
    job_set = set(weights)
    additional = [skill for skill in resume_skills if skill not in job_set]

    return {
        "score": overall,
        "confidence": confidence_for(len(weights)),
        "skills_score": skills_score,
        "experience_score": experience_score,
        "experience": {
            "your_level": candidate_level,
            "job_level": job_level,
            "fit": fit,
        },
        "required_skill_count": len(weights),
        "matched_skills": matched,
        "similar_skills": similar,
        "missing_skills": ordered_missing,
        "additional_skills": additional,
        "recommendations": recommendations,
        "based_on_preview": (source or "").lower() in PREVIEW_SOURCES,
        "method": METHOD,
        "disclaimer": DISCLAIMER,
    }
