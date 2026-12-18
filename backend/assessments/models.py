
from datetime import timedelta

from django.db import models
from django.conf import settings

# A submission may arrive a few seconds after the deadline (network delay,
# the browser's automatic submit at 00:00). Later than this the attempt expires.
SUBMIT_GRACE_SECONDS = 30

# Every attempt asks this many questions, drawn fresh from the test's bank.
PRACTICE_QUESTION_COUNT = 25


class Assessment(models.Model):

    class Difficulty(models.TextChoices):
        EASY = "easy", "Easy"
        MEDIUM = "medium", "Medium"
        HARD = "hard", "Hard"

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    skill = models.CharField(max_length=100)
    category = models.CharField(
        max_length=50,
        default="General"
    )

    difficulty = models.CharField(
        max_length=10,
        choices=Difficulty.choices,
        default=Difficulty.MEDIUM
    )

    duration_minutes = models.PositiveIntegerField(default=30)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class Question(models.Model):

    Difficulty = Assessment.Difficulty

    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name="questions"
    )

    question_text = models.TextField()

    topic = models.CharField(max_length=100, blank=True)

    difficulty = models.CharField(
        max_length=10,
        choices=Assessment.Difficulty.choices,
        default=Assessment.Difficulty.MEDIUM,
    )

    options = models.JSONField()

    correct_answer = models.CharField(max_length=255)

    explanation = models.TextField(blank=True)

    points = models.PositiveIntegerField(default=1)

    order = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.assessment.title} - Question {self.order}"

    class Meta:
        ordering = ["order"]


class AssessmentAttempt(models.Model):

    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"
        EXPIRED = "expired", "Expired"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="assessment_attempts"
    )

    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name="attempts"
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_PROGRESS
    )

    started_at = models.DateTimeField(auto_now_add=True)

    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    score = models.PositiveIntegerField(default=0)

    total_points = models.PositiveIntegerField(default=0)

    percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0
    )

    # The exact questions chosen for this attempt, in the order shown.
    # Older attempts have an empty list and fall back to every question.
    question_ids = models.JSONField(default=list, blank=True)

    # The level chosen when starting this attempt (easy, medium or hard).
    # Blank means the mixed test, where all levels are sampled together.
    difficulty = models.CharField(
        max_length=10,
        choices=Assessment.Difficulty.choices,
        blank=True,
        default="",
    )

    class Meta:
        ordering = ["-started_at"]

    def selected_questions(self):
        """The questions for this attempt, in the order the candidate saw."""
        questions = list(self.assessment.questions.all())
        ids = self.question_ids or []

        if not ids:
            return questions

        by_id = {question.id: question for question in questions}

        return [
            by_id[question_id]
            for question_id in ids
            if question_id in by_id
        ]

    @property
    def deadline(self):
        return self.started_at + timedelta(
            minutes=self.assessment.duration_minutes
        )

    def remaining_seconds(self, now):
        """Whole seconds left on the clock (never negative)."""
        return max(0, int((self.deadline - now).total_seconds()))

    def is_past_grace(self, now):
        return now > self.deadline + timedelta(seconds=SUBMIT_GRACE_SECONDS)

    def __str__(self):
        return f"{self.user.username} - {self.assessment.title}"


class AssessmentAnswer(models.Model):

    attempt = models.ForeignKey(
        AssessmentAttempt,
        on_delete=models.CASCADE,
        related_name="answers"
    )

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="attempt_answers"
    )

    selected_answer = models.CharField(
        max_length=255,
        blank=True
    )

    is_correct = models.BooleanField(default=False)

    points_awarded = models.PositiveIntegerField(default=0)

    answered_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "question"],
                name="unique_answer_per_attempt_question"
            )
        ]

    def __str__(self):
        return f"Answer for {self.question}"
