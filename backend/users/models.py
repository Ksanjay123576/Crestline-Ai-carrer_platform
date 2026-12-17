from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):

    class ExperienceLevel(models.TextChoices):
        FRESHER = "fresher", "Fresher"
        ENTRY = "entry", "Entry level"
        MID = "mid", "Mid level"
        SENIOR = "senior", "Senior"

    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=15, blank=True)
    location = models.CharField(max_length=100, blank=True)

    # Career profile. experience_level feeds the job match score.
    education = models.CharField(max_length=255, blank=True)

    experience_level = models.CharField(
        max_length=10,
        choices=ExperienceLevel.choices,
        default=ExperienceLevel.FRESHER,
    )

    target_roles = models.JSONField(default=list, blank=True)
    preferred_locations = models.JSONField(default=list, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.username
