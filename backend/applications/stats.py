from datetime import timedelta

from django.utils import timezone

from .models import Application

ACTIVE_STATUSES = (
    Application.Status.APPLIED,
    Application.Status.ASSESSMENT,
    Application.Status.INTERVIEW,
)

FINISHED_STATUSES = (
    Application.Status.SELECTED,
    Application.Status.REJECTED,
    Application.Status.WITHDRAWN,
)

FOLLOW_UP_WINDOW_DAYS = 2


def application_stats(user):
    """Counts and upcoming dates for one user's applications."""

    applications = Application.objects.filter(user=user)
    now = timezone.now()

    by_status = {status: 0 for status in Application.Status.values}

    for application in applications.only("status"):
        by_status[application.status] += 1

    def brief(application, date_field):
        return {
            "id": application.id,
            "job_title": application.job_title,
            "company_name": application.company_name,
            "status": application.status,
            date_field: getattr(application, date_field),
        }

    upcoming_interviews = [
        brief(application, "interview_date")
        for application in applications
        .filter(interview_date__gte=now)
        .order_by("interview_date")[:5]
    ]

    follow_up_cutoff = now + timedelta(days=FOLLOW_UP_WINDOW_DAYS)

    follow_ups_due = [
        brief(application, "next_follow_up")
        for application in applications
        .filter(
            next_follow_up__isnull=False,
            next_follow_up__lte=follow_up_cutoff,
        )
        .exclude(status__in=FINISHED_STATUSES)
        .order_by("next_follow_up")[:5]
    ]

    return {
        "total": sum(by_status.values()),
        "by_status": by_status,
        "active": sum(by_status[status] for status in ACTIVE_STATUSES),
        "upcoming_interviews": upcoming_interviews,
        "follow_ups_due": follow_ups_due,
    }
