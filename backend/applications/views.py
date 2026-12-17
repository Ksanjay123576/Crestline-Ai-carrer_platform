from django.db import IntegrityError, transaction

from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response

from .models import Application, ApplicationStatusHistory
from .serializers import ApplicationSerializer
from .stats import application_stats

def parse_ids(raw, field):
    parts = [part.strip() for part in raw.split(",") if part.strip()]

    if not parts or not all(part.isdigit() for part in parts):
        raise ValidationError({field: ["Provide ids like 1,2,3."]})

    return [int(part) for part in parts]


class ApplicationViewSet(viewsets.ModelViewSet):
    """
    The signed-in user's applications.

    Filters:  ?status=applied,interview  ?job=<id>  ?jobs=1,2,3
    Search:   ?search=text (company, title, notes)
    Ordering: ?ordering=-updated_at (also created_at, applied_date,
              interview_date, deadline, next_follow_up, company_name,
              job_title)
    """

    serializer_class = ApplicationSerializer
    permission_classes = [permissions.IsAuthenticated]

    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["company_name", "job_title", "notes"]
    ordering_fields = [
        "updated_at",
        "created_at",
        "applied_date",
        "interview_date",
        "deadline",
        "next_follow_up",
        "company_name",
        "job_title",
    ]
    ordering = ["-updated_at"]

    def get_queryset(self):

        queryset = (
            Application.objects
            .filter(user=self.request.user)
            .select_related("job")
            .prefetch_related("status_history")
        )

        # Only the list endpoint is filtered, so a detail URL always works.
        if self.action != "list":
            return queryset

        params = self.request.query_params

        status = params.get("status")

        if status:
            wanted = [item.strip() for item in status.split(",") if item.strip()]
            valid = set(Application.Status.values)

            if not wanted or not set(wanted) <= valid:
                raise ValidationError({
                    "status": [f"Choose from: {', '.join(sorted(valid))}."]
                })

            queryset = queryset.filter(status__in=wanted)

        job = params.get("job")

        if job:
            queryset = queryset.filter(job_id__in=parse_ids(job, "job"))

        jobs = params.get("jobs")

        if jobs:
            queryset = queryset.filter(job_id__in=parse_ids(jobs, "jobs"))

        return queryset

    @transaction.atomic
    def perform_create(self, serializer):

        try:
            with transaction.atomic():
                application = serializer.save(user=self.request.user)
        except IntegrityError:
            # Two requests for the same job arrived at the same moment.
            raise ValidationError({
                "job": ["You are already tracking this job."]
            }) from None

        ApplicationStatusHistory.objects.create(
            application=application,
            previous_status="",
            new_status=application.status,
            note="Application created."
        )

    @transaction.atomic
    def perform_update(self, serializer):

        previous_status = serializer.instance.status

        application = serializer.save()

        if previous_status != application.status:

            ApplicationStatusHistory.objects.create(
                application=application,
                previous_status=previous_status,
                new_status=application.status
            )

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Counts and upcoming dates for the dashboard and tracker."""

        return Response(application_stats(request.user))
