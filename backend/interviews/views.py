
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

from .services import evaluate_interview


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

        selected_questions = list(
            questions.order_by("?")[:10]
        )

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
