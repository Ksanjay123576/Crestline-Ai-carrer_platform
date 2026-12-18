import logging
import os

from django.conf import settings
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from rest_framework import generics, permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from jobs.models import Job
from jobs.services import analyze_skill_gap

from .analysis import ResumeAnalysisError, analyze_resume
from .models import Resume, ResumeAnalysis, SkillGapAnalysis
from .serializers import (
    ResumeAnalysisSerializer,
    ResumeSerializer,
    SkillGapAnalysisRequestSerializer,
    SkillGapAnalysisSerializer,
)
from .services import extract_resume
from .skill_extraction import extract_skills
from .throttles import ResumeAnalyzeRateThrottle

logger = logging.getLogger(__name__)


def run_resume_analysis(resume):
    """
    Generate and store the ATS review for a resume.

    Called automatically after an upload or replacement. A review failure
    (for example, a Gemini outage) must never discard the uploaded file, so
    errors are logged and the caller continues with no review attached.
    """
    try:
        analyze_resume(resume)
    except ResumeAnalysisError:
        logger.warning(
            "Automatic resume analysis failed for resume %s", resume.pk
        )
    finally:
        # Drop the related object cached on this instance so serializers
        # read the freshly saved review (or its absence).
        resume._state.fields_cache.pop("analysis", None)


CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": (
        "application/vnd.openxmlformats-officedocument."
        "wordprocessingml.document"
    ),
}


def prepare_resume_file(uploaded_file):
    """
    Read the uploaded file BEFORE anything is saved, so a bad file never
    leaves a database row or a stored file behind.
    """
    extension = os.path.splitext(uploaded_file.name)[1].lower()

    try:
        text, used_ocr = extract_resume(uploaded_file, extension)
    except ValueError as error:
        raise ValidationError({"file": [str(error)]}) from None

    return {
        "extracted_text": text,
        "extracted_skills": extract_skills(text),
        "used_ocr": used_ocr,
        "original_filename": os.path.basename(uploaded_file.name)[:255],
    }


class ResumeListCreateView(generics.ListCreateAPIView):

    serializer_class = ResumeSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Newest upload first, so a freshly uploaded resume is always on top.
        return (
            Resume.objects.filter(user=self.request.user)
            .select_related("analysis")
            .order_by("-uploaded_at", "-id")
        )

    def perform_create(self, serializer):

        user = self.request.user
        limit = settings.MAX_RESUMES_PER_USER

        if Resume.objects.filter(user=user).count() >= limit:
            raise ValidationError({
                "file": [
                    f"You can store up to {limit} resumes. "
                    "Delete one before uploading another."
                ]
            })

        extra = prepare_resume_file(serializer.validated_data["file"])

        title = (serializer.validated_data.get("title") or "").strip()

        if not title:
            title = os.path.splitext(extra["original_filename"])[0][:255]

        resume = serializer.save(
            user=user,
            title=title,
            # The first resume a user uploads becomes their primary one.
            is_primary=not Resume.objects.filter(user=user).exists(),
            **extra,
        )

        # Every new resume gets an ATS score and suggestions immediately.
        run_resume_analysis(resume)


class ResumeDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET: view metadata. PATCH: rename and/or replace the file.
    DELETE: remove the resume and its stored file.
    """

    serializer_class = ResumeSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return Resume.objects.filter(user=self.request.user).select_related(
            "analysis"
        )

    def perform_update(self, serializer):

        resume = serializer.instance
        validated = serializer.validated_data

        extra = {}
        old_file_name = None
        file_replaced = "file" in validated

        if file_replaced:
            extra = prepare_resume_file(validated["file"])
            old_file_name = resume.file.name

        if "title" in validated:
            extra["title"] = validated["title"].strip() or resume.title

        serializer.save(**extra)

        # A new file is a new resume, so the old review no longer applies.
        if file_replaced:
            ResumeAnalysis.objects.filter(resume=resume).delete()
            # Drop any relation cached while the serializer was built.
            resume._state.fields_cache.pop("analysis", None)

        # Remove the replaced file only after the new one is saved.
        if old_file_name and old_file_name != resume.file.name:
            resume.file.storage.delete(old_file_name)

        # A replaced file is a new resume, so generate a fresh ATS review
        # for it (the old review was removed above).
        if file_replaced:
            run_resume_analysis(resume)

    def perform_destroy(self, instance):

        file_name = instance.file.name
        storage = instance.file.storage

        with transaction.atomic():
            user = instance.user
            was_primary = instance.is_primary

            instance.delete()

            if was_primary:
                replacement = (
                    Resume.objects.filter(user=user)
                    .order_by("-uploaded_at")
                    .first()
                )

                if replacement:
                    replacement.is_primary = True
                    replacement.save(update_fields=["is_primary"])

        if file_name:
            storage.delete(file_name)


class ResumeDownloadView(APIView):
    """Only the owner can download their resume file."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):

        resume = get_object_or_404(
            Resume.objects.filter(user=request.user),
            pk=pk,
        )

        try:
            handle = resume.file.open("rb")
        except (FileNotFoundError, ValueError):
            raise Http404("Resume file not found.") from None

        extension = os.path.splitext(resume.file.name)[1].lower()

        response = FileResponse(
            handle,
            as_attachment=True,
            filename=(
                resume.original_filename
                or os.path.basename(resume.file.name)
            ),
            content_type=CONTENT_TYPES.get(
                extension, "application/octet-stream"
            ),
        )

        response["Cache-Control"] = "private, no-store"

        return response


class SetPrimaryResumeView(APIView):

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):

        with transaction.atomic():

            resumes = Resume.objects.select_for_update().filter(
                user=request.user
            )

            resume = resumes.filter(pk=pk).first()

            if not resume:
                return Response(
                    {"detail": "Resume not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            resumes.update(is_primary=False)

            resume.is_primary = True
            resume.save(update_fields=["is_primary"])

        return Response(
            {
                "message": "Primary resume updated successfully.",
                "resume_id": resume.id,
                "is_primary": resume.is_primary,
            },
            status=status.HTTP_200_OK,
        )


class ResumeAnalysisView(APIView):
    """
    GET: the latest saved review of a resume.
    POST: review (or re-review) a resume with the configured provider.
    """

    permission_classes = [permissions.IsAuthenticated]

    def get_throttles(self):
        # Only generating a review costs a provider call.
        if self.request.method == "POST":
            return [ResumeAnalyzeRateThrottle()]
        return []

    def get_resume(self, request, pk):
        return get_object_or_404(
            Resume.objects.filter(user=request.user),
            pk=pk,
        )

    def get(self, request, pk):

        resume = self.get_resume(request, pk)

        analysis = ResumeAnalysis.objects.filter(resume=resume).first()

        if not analysis:
            return Response(
                {"detail": "No analysis is available for this resume yet."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(ResumeAnalysisSerializer(analysis).data)

    def post(self, request, pk):

        resume = self.get_resume(request, pk)

        try:
            analysis = analyze_resume(resume)
        except ResumeAnalysisError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            ResumeAnalysisSerializer(analysis).data,
            status=status.HTTP_200_OK,
        )


class SkillGapAnalysisView(APIView):

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):

        analyses = SkillGapAnalysis.objects.filter(
            user=request.user
        )

        serializer = SkillGapAnalysisSerializer(
            analyses,
            many=True,
        )

        return Response(serializer.data)

    def post(self, request):

        request_serializer = SkillGapAnalysisRequestSerializer(
            data=request.data
        )

        request_serializer.is_valid(raise_exception=True)

        data = request_serializer.validated_data

        resume = Resume.objects.filter(
            id=data["resume_id"],
            user=request.user,
        ).first()

        if not resume:
            raise ValidationError({
                "resume_id": "Resume not found."
            })

        job = None
        job_description = data.get("job_description", "")
        target_title = data.get("target_title", "")

        if data.get("job_id"):

            job = Job.objects.filter(
                id=data["job_id"],
                is_active=True,
            ).first()

            if not job:
                raise ValidationError({
                    "job_id": "Job not found or inactive."
                })

            job_description = job.description
            target_title = job.title

        if not job_description.strip():
            raise ValidationError({
                "job_description": "Job description is empty."
            })

        # Compare the extracted resume skills with job requirements.
        result = analyze_skill_gap(
            resume.extracted_skills,
            job_description,
        )

        analysis = SkillGapAnalysis.objects.create(
            user=request.user,
            resume=resume,
            job=job,
            target_title=target_title,
            job_description=job_description,
            required_skills=result["required_skills"],
            matched_skills=result["matched_skills"],
            missing_skills=result["missing_skills"],
            additional_skills=result["additional_skills"],
            match_percentage=result["match_percentage"],
            learning_recommendations=result[
                "learning_recommendations"
            ],
        )

        serializer = SkillGapAnalysisSerializer(analysis)

        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
        )
