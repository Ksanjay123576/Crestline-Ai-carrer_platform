
from urllib.parse import urlparse

from django.utils import timezone
from rest_framework import serializers

from jobs.models import Job

from .models import Application, ApplicationStatusHistory


class JobBriefSerializer(serializers.ModelSerializer):
    """The few job details the tracker shows next to an application."""

    class Meta:
        model = Job
        fields = [
            "id",
            "location",
            "source",
            "source_site",
            "salary_min",
            "salary_max",
            "currency",
            "salary_is_estimated",
            "experience_level",
            "employment_type",
            "posted_at",
            "is_active",
        ]
        read_only_fields = fields


class ApplicationStatusHistorySerializer(serializers.ModelSerializer):

    class Meta:
        model = ApplicationStatusHistory
        fields = [
            "id",
            "previous_status",
            "new_status",
            "note",
            "changed_at"
        ]
        read_only_fields = fields


class ApplicationSerializer(serializers.ModelSerializer):

    status_history = ApplicationStatusHistorySerializer(
        many=True,
        read_only=True
    )

    job_details = JobBriefSerializer(source="job", read_only=True)

    class Meta:
        model = Application

        fields = [
            "id",
            "user",
            "job",
            "job_details",
            "company_name",
            "job_title",
            "job_url",
            "status",
            "applied_date",
            "deadline",
            "interview_date",
            "next_follow_up",
            "notes",
            "status_history",
            "created_at",
            "updated_at"
        ]

        read_only_fields = [
            "id",
            "user",
            "status_history",
            "created_at",
            "updated_at"
        ]

        extra_kwargs = {
            "company_name": {"required": False},
            "job_title": {"required": False}
        }

    def validate_job_url(self, value):
        if value and urlparse(value).scheme not in ("http", "https"):
            raise serializers.ValidationError(
                "Only http and https links are allowed."
            )

        return value

    def validate(self, attrs):

        job = attrs.get("job")

        if job:
            request = self.context.get("request")
            user = getattr(request, "user", None)

            duplicates = Application.objects.filter(user=user, job=job)

            if self.instance is not None:
                duplicates = duplicates.exclude(pk=self.instance.pk)

            if user is not None and duplicates.exists():
                raise serializers.ValidationError({
                    "job": ["You are already tracking this job."]
                })

        if job:
            attrs.setdefault("company_name", job.company_name)
            attrs.setdefault("job_title", job.title)

            if not attrs.get("job_url"):
                attrs["job_url"] = job.apply_url

        company_name = attrs.get(
            "company_name",
            getattr(self.instance, "company_name", "")
        )

        job_title = attrs.get(
            "job_title",
            getattr(self.instance, "job_title", "")
        )

        if not company_name or not job_title:
            raise serializers.ValidationError(
                "Company name and job title are required "
                "when no internal job is selected."
            )

        # Marking something as applied records today's date, unless the
        # user gave one or the application already has one.
        if (
            attrs.get("status") == Application.Status.APPLIED
            and not attrs.get("applied_date")
            and not getattr(self.instance, "applied_date", None)
        ):
            attrs["applied_date"] = timezone.localdate()

        return attrs
