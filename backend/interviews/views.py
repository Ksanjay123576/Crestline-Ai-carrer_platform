
import random

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from rest_framework import generics, permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    InterviewQuestion,
    InterviewSession,
    InterviewResponse
)

from .serializers import (
    InterviewQuestionSerializer,
    InterviewResponseSerializer,
    InterviewSessionSerializer,
    InterviewSessionDetailSerializer
)

from .services import EvaluationServiceError, evaluate_interview
from .throttles import VoiceTranscribeRateThrottle
from .transcription import (
    EmptyTranscriptError,
    VoiceTranscriptionError,
    normalize_audio_mime,
    transcribe_audio,
)


INTERVIEW_QUESTION_COUNT = 50
INTERVIEW_CATEGORY_QUOTAS = (
    ("technical", 30),
    ("hr", 10),
    ("behavioral", 10),
)


def select_interview_questions(queryset, total=INTERVIEW_QUESTION_COUNT):
    """
    Pick a fresh set of questions for each interview.

    When the bank is large enough, keep a sensible mix of technical, HR and
    behavioral questions. Any shortfall is filled from the remaining pool, so
    small banks (and tests) still work.
    """
    questions = list(queryset)

    if len(questions) <= total:
        random.shuffle(questions)
        return questions

    selected = []
    chosen_ids = set()

    for category, quota in INTERVIEW_CATEGORY_QUOTAS:
        pool = [item for item in questions if item.category == category]
        if not pool or quota <= 0:
            continue
        picked = random.sample(pool, min(quota, len(pool)))
        selected.extend(picked)
        chosen_ids.update(item.pk for item in picked)

    remaining = [item for item in questions if item.pk not in chosen_ids]
    needed = total - len(selected)

    if needed > 0:
        selected.extend(random.sample(remaining, min(needed, len(remaining))))

    random.shuffle(selected)
    return selected[:total]


class InterviewQuestionListView(generics.ListAPIView):

    serializer_class = InterviewQuestionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):

        queryset = InterviewQuestion.objects.filter(
            is_active=True
        )

        category = self.request.query_params.get("category")
        skill = self.request.query_params.get("skill")
        difficulty = self.request.query_params.get("difficulty")

        if category:
            queryset = queryset.filter(category=category)

        if skill:
            queryset = queryset.filter(skill__icontains=skill)

        if difficulty:
            queryset = queryset.filter(
                difficulty__iexact=difficulty
            )

        return queryset.order_by("-created_at")


class CreateInterviewSessionView(APIView):

    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request):

        job_role = request.data.get("job_role", "")

        if not isinstance(job_role, str):
            raise ValidationError({
                "job_role": "Job role must be text."
            })

        job_role = job_role.strip()

        if not job_role:
            raise ValidationError({
                "job_role": "Job role is required."
            })

        if len(job_role) > 150:
            raise ValidationError({
                "job_role": "Job role cannot exceed 150 characters."
            })

        session = InterviewSession.objects.create(
            user=request.user,
            job_role=job_role,
            status="pending"
        )

        return Response(
            {
                "message": "Interview session created successfully.",
                "session": InterviewSessionSerializer(session).data
            },
            status=status.HTTP_201_CREATED
        )


class StartInterviewSessionView(APIView):

    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):

        session = (
            InterviewSession.objects
            .select_for_update()
            .filter(
                pk=pk,
                user=request.user
            )
            .first()
        )

        if not session:
            return Response(
                {"detail": "Interview session not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if session.status != "pending":
            raise ValidationError({
                "detail": "This interview session cannot be started."
            })

        questions = InterviewQuestion.objects.filter(
            is_active=True
        )

        if not questions.exists():
            raise ValidationError({
                "detail": "No interview questions are available."
            })

        selected_questions = select_interview_questions(questions)

        session.status = "in_progress"
        session.started_at = timezone.now()

        session.save(
            update_fields=["status", "started_at"]
        )

        for question in selected_questions:
            InterviewResponse.objects.create(
                session=session,
                question=question,
                question_text=question.question_text
            )

        return Response(
            {
                "message": "Interview started successfully.",
                "session_id": session.id,
                "job_role": session.job_role,
                "started_at": session.started_at,
                "questions": [
                    {
                        "id": response.id,
                        "question": response.question_text,
                        "category": response.question.category,
                        "skill": response.question.skill,
                        "difficulty": response.question.difficulty
                    }
                    for response in session.responses.select_related(
                        "question"
                    ).all()
                ]
            },
            status=status.HTTP_200_OK
        )


class SubmitInterviewAnswerView(APIView):

    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk, response_id):

        session = (
            InterviewSession.objects
            .select_for_update()
            .filter(
                pk=pk,
                user=request.user
            )
            .first()
        )

        if not session:
            return Response(
                {"detail": "Interview session not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if session.status != "in_progress":
            raise ValidationError({
                "detail": "This interview is not currently active."
            })

        interview_response = (
            InterviewResponse.objects
            .select_for_update()
            .filter(
                pk=response_id,
                session=session
            )
            .first()
        )

        if not interview_response:
            return Response(
                {"detail": "Interview question not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if interview_response.user_answer:
            raise ValidationError({
                "detail": "An answer has already been submitted."
            })

        answer = request.data.get("answer")

        if not isinstance(answer, str) or not answer.strip():
            raise ValidationError({
                "answer": "Please provide a valid answer."
            })

        interview_response.user_answer = answer.strip()

        interview_response.save(
            update_fields=["user_answer"]
        )

        return Response(
            {
                "message": "Answer submitted successfully.",
                "response": InterviewResponseSerializer(
                    interview_response
                ).data
            },
            status=status.HTTP_200_OK
        )


class TranscribeVoiceAnswerView(APIView):
    """
    Transcribe one recorded answer for an active interview question.

    The transcript is returned for the candidate to review and edit; it
    is not saved as their answer automatically. Audio is not stored.
    """

    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [VoiceTranscribeRateThrottle]

    def post(self, request, pk, response_id):

        session = InterviewSession.objects.filter(
            pk=pk,
            user=request.user,
        ).first()

        if not session:
            return Response(
                {"detail": "Interview session not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if session.status != "in_progress":
            raise ValidationError({
                "detail": "This interview is not currently active."
            })

        interview_response = InterviewResponse.objects.filter(
            pk=response_id,
            session=session,
        ).first()

        if not interview_response:
            return Response(
                {"detail": "Interview question not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if interview_response.user_answer:
            raise ValidationError({
                "detail": "An answer has already been submitted."
            })

        audio = request.FILES.get("audio")

        if not audio:
            raise ValidationError({
                "audio": ["Please record an answer first."]
            })

        max_bytes = settings.VOICE_MAX_AUDIO_BYTES

        if audio.size > max_bytes:
            limit_mb = max(1, round(max_bytes / (1024 * 1024)))
            raise ValidationError({
                "audio": [
                    f"Recording is too large. Keep voice answers under "
                    f"{limit_mb} MB."
                ]
            })

        try:
            mime_type = normalize_audio_mime(audio.content_type, audio.name)
        except ValueError as error:
            raise ValidationError({"audio": [str(error)]}) from None

        audio_bytes = audio.read()

        if not audio_bytes:
            raise ValidationError({
                "audio": ["The recording was empty. Please try again."]
            })

        try:
            transcript = transcribe_audio(audio_bytes, mime_type)
        except EmptyTranscriptError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except VoiceTranscriptionError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {
                "message": "Audio transcribed successfully.",
                "transcript": transcript,
            },
            status=status.HTTP_200_OK,
        )


class CompleteInterviewSessionView(APIView):

    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):

        session = (
            InterviewSession.objects
            .select_for_update()
            .filter(
                pk=pk,
                user=request.user
            )
            .first()
        )

        if not session:
            return Response(
                {"detail": "Interview session not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if session.status != "in_progress":
            raise ValidationError({
                "detail": "This interview cannot be completed."
            })

        session.status = "completed"
        session.completed_at = timezone.now()

        session.save(
            update_fields=["status", "completed_at"]
        )

        return Response(
            {
                "message": "Interview completed successfully.",
                "session": InterviewSessionDetailSerializer(
                    session
                ).data
            },
            status=status.HTTP_200_OK
        )


class EvaluateInterviewSessionView(APIView):

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):

        session = (
            InterviewSession.objects
            .filter(
                pk=pk,
                user=request.user
            )
            .first()
        )

        if not session:
            return Response(
                {"detail": "Interview session not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if session.status != "completed":
            raise ValidationError({
                "detail": "Only completed interviews can be evaluated."
            })

        try:
            evaluated_session = evaluate_interview(session)

        except ValueError as exc:
            raise ValidationError({
                "detail": str(exc)
            })

        except EvaluationServiceError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        evaluated_session.refresh_from_db()

        evaluated_session = (
            InterviewSession.objects
            .prefetch_related("responses")
            .get(pk=evaluated_session.pk)
        )

        return Response(
            {
                "message": "Interview evaluation completed successfully.",
                "report": InterviewSessionDetailSerializer(
                    evaluated_session
                ).data
            },
            status=status.HTTP_200_OK
        )


class InterviewSessionListView(generics.ListAPIView):

    serializer_class = InterviewSessionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):

        return (
            InterviewSession.objects
            .filter(user=self.request.user)
            .order_by("-created_at")
        )


class InterviewSessionDetailView(generics.RetrieveAPIView):

    serializer_class = InterviewSessionDetailSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):

        return (
            InterviewSession.objects
            .filter(user=self.request.user)
            .prefetch_related("responses")
        )
