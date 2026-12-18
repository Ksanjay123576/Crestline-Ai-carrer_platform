
from decimal import Decimal, InvalidOperation
from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import generics, permissions
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from resumes.matching import EXPERIENCE_LEVELS, score_match
from resumes.models import Resume

from .models import Job
from .serializers import JobSerializer


def get_candidate_jobs_queryset():
    cutoff_date = timezone.now() - timedelta(days=settings.JOB_MAX_AGE_DAYS)

    return Job.objects.filter(
        is_active=True
    ).filter(
        Q(posted_at__gte=cutoff_date) |
        Q(posted_at__isnull=True)
    )


class JobPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


class JobListView(generics.ListAPIView):
    # Job browsing is intentionally public.
    permission_classes = [permissions.AllowAny]
    serializer_class = JobSerializer
    pagination_class = JobPagination

    filter_backends = [SearchFilter, OrderingFilter]

    search_fields = [
        "title",
        "company_name",
        "location",
        "description",
        "employment_type",
    ]

    ordering_fields = [
        "posted_at",
        "salary_min",
        "salary_max",
        "created_at",
    ]

    # Newest posted first; created_at breaks ties and orders jobs
    # whose provider gave no posted date.
    ordering = ["-posted_at", "-created_at"]

    def get_queryset(self):
        queryset = get_candidate_jobs_queryset()

        params = self.request.query_params

        # 1. Filter by provider
        source = params.get("source")
        if source:
            valid_sources = dict(Job.SOURCE_CHOICES)

            if source not in valid_sources:
                raise ValidationError({
                    "source": "Choose adzuna, jooble or jobicy."
                })

            queryset = queryset.filter(source=source)

        # 2. Filter by location
        location = params.get("location")
        if location:
            queryset = queryset.filter(
                location__icontains=location
            )

        # 3. Filter by employment type
        employment_type = params.get("employment_type")
        if employment_type:
            queryset = queryset.filter(
                employment_type__icontains=employment_type
            )

        # 4. Filter by experience level
        experience_level = params.get("experience_level")

        if experience_level:
            valid_experience_levels = dict(
                Job.EXPERIENCE_LEVEL_CHOICES
            )

            if experience_level not in valid_experience_levels:
                raise ValidationError({
                    "experience_level": (
                        "Choose fresher, entry, mid, senior, "
                        "or not_specified."
                    )
                })

            queryset = queryset.filter(
                experience_level=experience_level
            )

        # 5. Filter by salary range
        minimum = self.parse_salary(params.get("min_salary"))
        maximum = self.parse_salary(params.get("max_salary"))

        if minimum is not None and maximum is not None:
            if minimum > maximum:
                raise ValidationError({
                    "salary": "min_salary cannot exceed max_salary."
                })

        if minimum is not None:
            queryset = queryset.filter(
                Q(salary_max__gte=minimum)
                | Q(salary_max__isnull=True, salary_min__gte=minimum)
            )

        if maximum is not None:
            queryset = queryset.filter(
                Q(salary_min__lte=maximum)
                | Q(salary_min__isnull=True, salary_max__lte=maximum)
            )

        return queryset

    @staticmethod
    def parse_salary(value):
        if value is None or value.strip() == "":
            return None

        try:
            amount = Decimal(value)

            if not amount.is_finite() or amount < 0:
                raise InvalidOperation

            return amount

        except (InvalidOperation, ValueError):
            raise ValidationError({
                "salary": "Salary filters must be valid non-negative numbers."
            })


class JobDetailView(generics.RetrieveAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = JobSerializer

    def get_queryset(self):
        # Evaluated per request so the age cutoff is always current.
        return get_candidate_jobs_queryset()


MAX_MATCH_IDS = 50


def resolve_match_inputs(request):
    """
    Work out which resume and experience level to score with.
    Resume: ?resume=<id> (must be yours), else your primary resume,
    else your newest one. Level: ?experience_level=, default: the one in your profile.
    """
    level = request.query_params.get(
        "experience_level", request.user.experience_level
    ).lower()

    if level not in EXPERIENCE_LEVELS:
        raise ValidationError({
            "experience_level": [
                f"Choose one of: {', '.join(EXPERIENCE_LEVELS)}."
            ]
        })

    resumes = Resume.objects.filter(user=request.user)
    resume_id = request.query_params.get("resume")

    if resume_id:
        if not resume_id.isdigit():
            raise ValidationError({"resume": ["Resume id must be a number."]})

        resume = resumes.filter(pk=int(resume_id)).first()

        if resume is None:
            raise NotFound("Resume not found.")
    else:
        resume = (
            resumes.filter(is_primary=True).first()
            or resumes.order_by("-uploaded_at").first()
        )

    if resume is None:
        raise ValidationError({
            "detail": "Upload a resume to see how well you match this job.",
            "code": "no_resume",
        })

    return resume, level


def match_for_job(job, resume, level):
    return score_match(
        resume_skills=resume.extracted_skills or [],
        job_title=job.title,
        job_description=job.description,
        job_level=job.experience_level,
        candidate_level=level,
        source=job.source,
    )


class JobMatchView(APIView):
    """GET /api/jobs/<id>/match/ - full match breakdown for one job."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        job = get_object_or_404(get_candidate_jobs_queryset(), pk=pk)
        resume, level = resolve_match_inputs(request)

        result = match_for_job(job, resume, level)
        result["job_id"] = job.pk
        result["resume_id"] = resume.pk

        return Response(result)


class JobMatchListView(APIView):
    """GET /api/jobs/matches/?ids=1,2,3 - short scores for a page of jobs."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        raw_ids = request.query_params.get("ids", "")
        parts = [part.strip() for part in raw_ids.split(",") if part.strip()]

        if not parts or not all(part.isdigit() for part in parts):
            raise ValidationError({"ids": ["Provide job ids like ?ids=1,2,3."]})

        if len(parts) > MAX_MATCH_IDS:
            raise ValidationError({
                "ids": [f"You can request at most {MAX_MATCH_IDS} jobs at once."]
            })

        resume, level = resolve_match_inputs(request)

        jobs = get_candidate_jobs_queryset().filter(
            pk__in=[int(part) for part in parts]
        )

        results = []

        for job in jobs:
            result = match_for_job(job, resume, level)
            results.append({
                "job_id": job.pk,
                "score": result["score"],
                "confidence": result["confidence"],
            })

        return Response({"resume_id": resume.pk, "results": results})
