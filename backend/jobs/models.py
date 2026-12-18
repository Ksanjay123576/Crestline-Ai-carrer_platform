
from django.db import models


class Job(models.Model):

    SOURCE_CHOICES = [
        ("adzuna", "Adzuna"),
        ("jooble", "Jooble"),
        ("jobicy", "Jobicy"),
    ]

    EXPERIENCE_LEVEL_CHOICES = [
        ("fresher", "Fresher (0 years)"),
        ("entry", "Entry Level (1-2 years)"),
        ("mid", "Mid Level (3-4 years)"),
        ("senior", "Senior (5+ years)"),
        ("not_specified", "Not Specified"),
    ]

    source = models.CharField(
        max_length=20,
        choices=SOURCE_CHOICES,
    )

    external_id = models.CharField(max_length=255)

    title = models.CharField(max_length=255)
    company_name = models.CharField(max_length=255, blank=True)
    location = models.CharField(max_length=255, blank=True)

    description = models.TextField(blank=True)
    apply_url = models.URLField(max_length=1000)

    salary_min = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )

    salary_max = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )

    currency = models.CharField(max_length=10, default="INR")
    employment_type = models.CharField(max_length=100, blank=True)

    # True when the provider says the salary is a prediction, not the
    # employer's stated pay (Adzuna's salary_is_predicted flag).
    salary_is_estimated = models.BooleanField(default=False)

    # Original site name when the provider reports one (Jooble "source").
    source_site = models.CharField(max_length=150, blank=True)

    experience_level = models.CharField(
        max_length=20,
        choices=EXPERIENCE_LEVEL_CHOICES,
        default="not_specified",
    )

    posted_at = models.DateTimeField(null=True, blank=True)

    # Tracks the last successful observation of this job.
    last_seen_at = models.DateTimeField(null=True, blank=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source", "external_id"],
                name="unique_job_per_source",
            )
        ]

    def __str__(self):
        return f"{self.title} - {self.company_name}"


class JobSyncRun(models.Model):

    STATUS_CHOICES = [
        ("running", "Running"),
        ("success", "Success"),
        ("partial", "Partial"),
        ("failed", "Failed"),
    ]

    provider = models.CharField(max_length=20)

    keyword = models.CharField(max_length=255)
    location = models.CharField(max_length=255)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="running",
    )

    fetched_count = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    updated_count = models.PositiveIntegerField(default=0)

    error_message = models.TextField(blank=True)

    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return (
            f"{self.provider} - "
            f"{self.keyword} - "
            f"{self.status}"
        )
