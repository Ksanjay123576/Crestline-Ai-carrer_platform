"""
Everything the dashboard shows is computed from the user's own data:
profile, resumes, tracker, job matches and finished practice sessions.
Nothing here is hardcoded or random.
"""

from datetime import timedelta

from django.db.models import Avg, Count, Max, Q
from django.utils import timezone

from applications.models import Application
from applications.stats import application_stats
from assessments.models import AssessmentAttempt
from interviews.models import InterviewSession
from jobs.views import get_candidate_jobs_queryset
from resumes.matching import PRIORITY_RANK, score_match
from resumes.models import Resume

CANDIDATE_JOBS = 60       # recent jobs scored for recommendations
RECOMMENDED_COUNT = 5     # jobs shown on the dashboard
GAP_SAMPLE = 20           # best-matching jobs used to find skill gaps
GAP_COUNT = 6             # skills shown
STRONG_MATCH = 60         # score from which a job counts as a strong match
ROLE_MATCH_MIN_SCORE = 30  # target-role jobs rank first from this score up
STALE_SAVED_DAYS = 7

PROFILE_FIELDS = [
    ("name", "your name"),
    ("phone", "your phone number"),
    ("location", "your location"),
    ("education", "your education"),
    ("target_roles", "your target roles"),
    ("preferred_locations", "your preferred locations"),
    ("resume", "a resume"),
]


def primary_resume(user):
    resumes = Resume.objects.filter(user=user)

    return (
        resumes.filter(is_primary=True).first()
        or resumes.order_by("-uploaded_at").first()
    )


def profile_summary(user, has_resume):
    done = {
        "name": bool(user.first_name.strip()),
        "phone": bool(user.phone),
        "location": bool(user.location),
        "education": bool(user.education),
        "target_roles": bool(user.target_roles),
        "preferred_locations": bool(user.preferred_locations),
        "resume": has_resume,
    }

    missing = [
        {"key": key, "label": label}
        for key, label in PROFILE_FIELDS
        if not done[key]
    ]

    completion = round(100 * (len(PROFILE_FIELDS) - len(missing)) / len(PROFILE_FIELDS))

    return {
        "completion": completion,
        "missing": missing,
        "experience_level": user.experience_level,
        "target_roles": user.target_roles,
    }


def resume_summary(user, resume):
    return {
        "count": Resume.objects.filter(user=user).count(),
        "primary": None if resume is None else {
            "id": resume.id,
            "title": resume.title,
            "skills_count": len(resume.extracted_skills or []),
            "uploaded_at": resume.uploaded_at,
        },
        "skills": (resume.extracted_skills or [])[:12] if resume else [],
    }


def candidate_jobs(user):
    """Recent open jobs the user has not tracked, target-role matches first."""

    tracked_ids = Application.objects.filter(
        user=user, job__isnull=False
    ).values_list("job_id", flat=True)

    base = (
        get_candidate_jobs_queryset()
        .exclude(pk__in=list(tracked_ids))
        .order_by("-posted_at", "-created_at")
    )

    role_jobs = []

    if user.target_roles:
        query = Q()

        for role in user.target_roles:
            query |= Q(title__icontains=role)

        role_jobs = list(base.filter(query)[:CANDIDATE_JOBS])

    others_needed = CANDIDATE_JOBS - len(role_jobs)
    others = []

    if others_needed > 0:
        others = list(
            base.exclude(pk__in=[job.pk for job in role_jobs])[:others_needed]
        )

    role_ids = {job.pk for job in role_jobs}

    return role_jobs + others, role_ids


def scored_jobs(user, resume):
    """[(job, match result, matches_target_role)] best first."""

    jobs, role_ids = candidate_jobs(user)
    scored = []

    for job in jobs:
        result = score_match(
            resume_skills=resume.extracted_skills or [],
            job_title=job.title,
            job_description=job.description,
            job_level=job.experience_level,
            candidate_level=user.experience_level,
            source=job.source,
        )

        if result["score"] is not None:
            scored.append((job, result, job.pk in role_ids))

    # Jobs whose title matches one of the user's target roles come first
    # (as long as they are a reasonable match), then everything else by
    # score, newest first.
    scored.sort(
        key=lambda row: (
            row[2] and row[1]["score"] >= ROLE_MATCH_MIN_SCORE,
            row[1]["score"],
            row[0].posted_at.timestamp() if row[0].posted_at else 0,
        ),
        reverse=True,
    )

    return scored


def recommended_jobs(scored):
    return [
        {
            "id": job.id,
            "title": job.title,
            "company_name": job.company_name,
            "location": job.location,
            "source": job.source,
            "posted_at": job.posted_at,
            "score": result["score"],
            "confidence": result["confidence"],
            "matched_count": len(result["matched_skills"]),
            "missing_skills": [
                item["skill"] for item in result["missing_skills"][:3]
            ],
        }
        for job, result, _ in scored[:RECOMMENDED_COUNT]
    ]


def skill_gaps(scored):
    """Skills most often missing in the jobs that fit the user best."""

    sample = scored[:GAP_SAMPLE]
    gaps = {}

    for _, result, _ in sample:
        recommendation = {
            item["skill"]: item for item in result["recommendations"]
        }

        for item in result["missing_skills"]:
            entry = gaps.setdefault(item["skill"], {
                "skill": item["skill"],
                "jobs_count": 0,
                "priority": item["priority"],
                "topics": recommendation[item["skill"]]["topics"][:3],
                "project": recommendation[item["skill"]]["project"],
            })

            entry["jobs_count"] += 1

            if PRIORITY_RANK[item["priority"]] < PRIORITY_RANK[entry["priority"]]:
                entry["priority"] = item["priority"]

    ordered = sorted(
        gaps.values(),
        key=lambda entry: (
            -entry["jobs_count"],
            PRIORITY_RANK[entry["priority"]],
            entry["skill"],
        ),
    )

    return {"based_on_jobs": len(sample), "skills": ordered[:GAP_COUNT]}


def practice_summary(user):
    assessments = AssessmentAttempt.objects.filter(
        user=user, status=AssessmentAttempt.Status.COMPLETED
    ).aggregate(
        attempts=Count("id"),
        average=Avg("percentage"),
        best=Max("percentage"),
    )

    interviews = InterviewSession.objects.filter(
        user=user, status="completed"
    ).aggregate(
        sessions=Count("id"),
        average=Avg("overall_score"),
    )

    def number(value):
        return None if value is None else round(float(value), 1)

    return {
        "assessments": {
            "attempts": assessments["attempts"],
            "average_score": number(assessments["average"]),
            "best_score": number(assessments["best"]),
        },
        "interviews": {
            "sessions": interviews["sessions"],
            "average_score": number(interviews["average"]),
        },
    }


def next_actions(user, profile, resume_info, stats, scored, gaps, practice):
    """A short, ordered to-do list based on what is actually missing."""

    actions = []

    def add(rank, key, title, description, link):
        actions.append({
            "rank": rank, "key": key, "title": title,
            "description": description, "link": link,
        })

    if resume_info["primary"] is None:
        add(1, "upload_resume", "Upload your resume",
            "Your resume unlocks job match scores and skill-gap insights.",
            "/resumes")

    if stats["upcoming_interviews"]:
        item = stats["upcoming_interviews"][0]
        add(2, "prepare_interview",
            f"Prepare for your interview at {item['company_name'] or item['job_title']}",
            "Review the job description and your notes.",
            "/job-tracking")

    if stats["follow_ups_due"]:
        item = stats["follow_ups_due"][0]
        add(3, "follow_up",
            f"Follow up on {item['job_title']}",
            "A follow-up reminder is due soon.",
            "/job-tracking")

    strong = [row for row in scored if row[1]["score"] >= STRONG_MATCH]

    if strong:
        add(4, "review_matches",
            f"Review {len(strong)} strong job match{'es' if len(strong) != 1 else ''}",
            "These recent jobs fit your resume well and are not tracked yet.",
            "/jobs")

    if profile["completion"] < 100 and profile["missing"]:
        labels = [item["label"] for item in profile["missing"][:3]]
        add(5, "complete_profile", "Complete your profile",
            "Add " + ", ".join(labels) + ".", "/profile")

    saved_cutoff = timezone.now() - timedelta(days=STALE_SAVED_DAYS)
    stale_saved = Application.objects.filter(
        user=user,
        status=Application.Status.SAVED,
        created_at__lte=saved_cutoff,
    ).count()

    if stale_saved:
        add(6, "apply_saved",
            f"You saved {stale_saved} job{'s' if stale_saved != 1 else ''} over a week ago",
            "Apply, or remove the ones you are no longer interested in.",
            "/job-tracking")

    if gaps["skills"]:
        top = gaps["skills"][0]
        add(7, "learn_skill", f"Learn {top['skill']}",
            f"It is missing in {top['jobs_count']} of your {gaps['based_on_jobs']} "
            "best-matching jobs.", "/jobs")

    if resume_info["primary"] is not None and stats["total"] == 0:
        add(8, "first_application", "Track your first application",
            "Save a job you like to start tracking your progress.", "/jobs")

    if (
        resume_info["primary"] is not None
        and practice["assessments"]["attempts"] == 0
    ):
        add(9, "take_practice_test", "Take a practice test",
            "Check your Python, SQL or support basics and see which topics "
            "need work.", "/assessments")

    actions.sort(key=lambda item: item["rank"])

    return actions[:5]


def build_dashboard(user):
    resume = primary_resume(user)
    has_resume = resume is not None

    profile = profile_summary(user, has_resume)
    resume_info = resume_summary(user, resume)
    stats = application_stats(user)

    scored = scored_jobs(user, resume) if has_resume else []
    gaps = skill_gaps(scored)
    practice = practice_summary(user)

    return {
        "profile": profile,
        "resume": resume_info,
        "needs_resume": not has_resume,
        "applications": stats,
        "recommended_jobs": recommended_jobs(scored),
        "skill_gaps": gaps,
        "practice": practice,
        "next_actions": next_actions(
            user, profile, resume_info, stats, scored, gaps, practice
        ),
    }
