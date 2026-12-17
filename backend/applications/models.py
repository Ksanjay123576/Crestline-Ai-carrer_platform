
from django.db import models
from django.conf import settings


class Application(models.Model):

    class Status(models.TextChoices):
        SAVED = "saved", "Saved"
        APPLIED = "applied", "Applied"
        ASSESSMENT = "assessment", "Assessment"
        INTERVIEW = "interview", "Interview"
        SELECTED = "selected", "Selected"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="applications"
    )

    # Optional link to a job listed inside Crestline.
    # External job applications can leave this empty.
    job = models.ForeignKey(
        "jobs.Job",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="applications"
    )

    company_name = models.CharField(max_length=255)
    job_title = models.CharField(max_length=255)
    job_url = models.URLField(max_length=1000, blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SAVED
    )

    applied_date = models.DateField(null=True, blank=True)
    deadline = models.DateField(null=True, blank=True)

    interview_date = models.DateTimeField(
        null=True,
        blank=True
    )

    next_follow_up = models.DateTimeField(
        null=True,
        blank=True
    )

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

        constraints = [
            # One application per user per Crestline job. Applications
            # without a linked job (job is NULL) are unlimited, because
            # NULL values never count as duplicates.
            models.UniqueConstraint(
                fields=["user", "job"],
                name="unique_application_per_user_job",
            ),
        ]

    def __str__(self):
        return f"{self.job_title} - {self.company_name}"


class ApplicationStatusHistory(models.Model):

    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="status_history"
    )

    previous_status = models.CharField(
        max_length=20,
        choices=Application.Status.choices,
        blank=True
    )

    new_status = models.CharField(
        max_length=20,
        choices=Application.Status.choices
    )

    note = models.CharField(max_length=500, blank=True)

    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-changed_at"]

    def __str__(self):
        return (
            f"{self.application.job_title}: "
            f"{self.previous_status} → {self.new_status}"
        )
