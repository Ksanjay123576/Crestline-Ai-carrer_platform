
import os
import uuid

from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator

ALLOWED_RESUME_EXTENSIONS = (".pdf", ".docx")


def resume_upload_path(instance, filename):
    """
    Store every resume under a random name in a per-user folder.
    The original name is kept in `original_filename` for display only.
    """
    extension = os.path.splitext(filename)[1].lower()

    if extension not in ALLOWED_RESUME_EXTENSIONS:
        extension = ""

    return f"resumes/{instance.user_id}/{uuid.uuid4().hex}{extension}"


class Resume(models.Model):

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='resumes'
    )

    title = models.CharField(max_length=255)

    file = models.FileField(upload_to=resume_upload_path)

    original_filename = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    extracted_text = models.TextField(blank=True)

    extracted_skills = models.JSONField(default=list, blank=True)

    # True when the text came from OCR (a scanned or image-only PDF).
    used_ocr = models.BooleanField(default=False)

    is_primary = models.BooleanField(default=False)

    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.title} - {self.user.username}"


class ResumeAnalysis(models.Model):
    """The latest review of a resume (built-in rules or Gemini)."""

    PROVIDER_CHOICES = [
        ("mock", "Built-in review"),
        ("gemini", "Gemini AI"),
    ]

    resume = models.OneToOneField(
        Resume,
        on_delete=models.CASCADE,
        related_name="analysis",
    )

    provider = models.CharField(
        max_length=20,
        choices=PROVIDER_CHOICES,
        default="mock",
    )

    overall_score = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )

    summary = models.TextField()

    strengths = models.JSONField(default=list, blank=True)
    improvements = models.JSONField(default=list, blank=True)
    suggested_roles = models.JSONField(default=list, blank=True)
    missing_keywords = models.JSONField(default=list, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.resume.title} - {self.overall_score}/100"


class SkillGapAnalysis(models.Model):

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="skill_gap_analyses"
    )

    resume = models.ForeignKey(
        Resume,
        on_delete=models.CASCADE,
        related_name="skill_gap_analyses"
    )

    job = models.ForeignKey(
        "jobs.Job",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="skill_gap_analyses"
    )

    target_title = models.CharField(max_length=255, blank=True)
    job_description = models.TextField()

    required_skills = models.JSONField(default=list)
    matched_skills = models.JSONField(default=list)
    missing_skills = models.JSONField(default=list)
    additional_skills = models.JSONField(default=list)

    match_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0
    )

    learning_recommendations = models.JSONField(default=list)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username} - {self.target_title}"


class StoredFile(models.Model):
    """File contents when FILE_STORAGE=database (see resumes/storage.py)."""

    name = models.CharField(max_length=255, unique=True)
    content = models.BinaryField()
    size = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
