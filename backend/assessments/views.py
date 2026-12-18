
import random

from django.db import transaction
from django.db.models import Count, Max, Q
from django.utils import timezone

from rest_framework import generics, permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    PRACTICE_QUESTION_COUNT,
    Assessment,
    AssessmentAttempt,
    AssessmentAnswer,
    Question,
)

from .serializers import (
    AssessmentSerializer,
    AssessmentDetailSerializer,
    QuestionSerializer,
    AssessmentAnswerSubmissionSerializer,
    AssessmentAttemptSerializer,
    AttemptResultSerializer,
    topic_breakdown
)


def _balanced_sample(questions, total):
    """Sample `total` questions, rotating through every difficulty level."""
    if total <= 0:
        return []

    pools = {}

    for question in questions:
        level = question.difficulty or Question.Difficulty.MEDIUM
        pools.setdefault(level, []).append(question)

    levels = [
        level
        for level in Assessment.Difficulty.values
        if pools.get(level)
    ]
    levels += [level for level in pools if level not in levels]

    for pool in pools.values():
        random.shuffle(pool)

    selected = []

    while len(selected) < total and any(pools[level] for level in levels):
        for level in levels:
            if len(selected) >= total:
                break

            if pools[level]:
                selected.append(pools[level].pop())

    return selected


def select_practice_questions(
    questions,
    total=PRACTICE_QUESTION_COUNT,
    previous_ids=None,
):
    """
    Draw a fresh set for one attempt.

    Questions from the previous attempt are avoided first, so with a
    two-set bank every level retake is a completely new set of questions.
    When the bank is smaller than two sets, the available unseen questions
    are included and the rest are filled from the remaining bank. Larger
    mixed banks are sampled with a balanced mix of difficulty levels.
    """
    questions = list(questions)
    previous = set(previous_ids or [])

    if len(questions) <= total:
        return questions

    fresh = [question for question in questions if question.id not in previous]

    if len(fresh) >= total:
        selected = _balanced_sample(fresh, total)
    else:
        selected = list(fresh)
        random.shuffle(selected)
        remaining = [
            question for question in questions
            if question.id in previous
        ]
        selected.extend(_balanced_sample(remaining, total - len(selected)))

    random.shuffle(selected)
    return selected


class AssessmentListView(generics.ListAPIView):

    serializer_class = AssessmentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):

        user = self.request.user

        finished = Q(
            attempts__user=user,
            attempts__status=AssessmentAttempt.Status.COMPLETED
        )

        queryset = (
            Assessment.objects
            .filter(is_active=True)
            .annotate(
                my_attempts=Count("attempts", filter=finished, distinct=True),
                my_best_percentage=Max("attempts__percentage", filter=finished),
                bank_question_count=Count("questions", distinct=True),
                easy_count=Count(
                    "questions",
                    filter=Q(questions__difficulty=Question.Difficulty.EASY),
                    distinct=True,
                ),
                medium_count=Count(
                    "questions",
                    filter=Q(questions__difficulty=Question.Difficulty.MEDIUM),
                    distinct=True,
                ),
                hard_count=Count(
                    "questions",
                    filter=Q(questions__difficulty=Question.Difficulty.HARD),
                    distinct=True,
                ),
            )
            .order_by("category", "difficulty", "title")
        )

        category = self.request.query_params.get("category")
        difficulty = self.request.query_params.get("difficulty")

        if category:
            queryset = queryset.filter(category=category)

        if difficulty:
            queryset = queryset.filter(difficulty=difficulty)

        return queryset


class AssessmentDetailView(generics.RetrieveAPIView):

    serializer_class = AssessmentDetailSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):

        return Assessment.objects.filter(is_active=True)


class StartAssessmentView(APIView):
    """
    Start a test. If this user already has an unfinished attempt that is
    still within its time, that attempt is returned instead of a new one, so
    refreshing the page never loses the clock or creates a second attempt.
    """

    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):

        assessment = (
            Assessment.objects
            .select_for_update()
            .filter(pk=pk, is_active=True)
            .first()
        )

        if not assessment:
            return Response(
                {"detail": "Assessment not found or inactive."},
                status=status.HTTP_404_NOT_FOUND
            )

        data = request.data if isinstance(request.data, dict) else {}
        raw_difficulty = data.get("difficulty")
        requested_difficulty = None

        if raw_difficulty not in (None, ""):
            if not isinstance(raw_difficulty, str):
                raise ValidationError(
                    {"difficulty": "Choose easy, medium or hard."}
                )

            requested_difficulty = raw_difficulty.strip().lower()

            if requested_difficulty not in Assessment.Difficulty.values:
                raise ValidationError(
                    {"difficulty": "Choose easy, medium or hard."}
                )

        questions = list(assessment.questions.all())

        if not questions:
            raise ValidationError(
                {"detail": "This assessment has no questions yet."}
            )

        eligible_questions = questions

        if requested_difficulty:
            eligible_questions = [
                question
                for question in questions
                if (
                    question.difficulty or Question.Difficulty.MEDIUM
                ) == requested_difficulty
            ]

            if not eligible_questions:
                raise ValidationError(
                    {
                        "difficulty": (
                            f"No {requested_difficulty} questions are "
                            "available for this assessment."
                        )
                    }
                )

        now = timezone.now()
        active = []

        unfinished = AssessmentAttempt.objects.filter(
            user=request.user,
            assessment=assessment,
            status=AssessmentAttempt.Status.IN_PROGRESS
        ).order_by("-started_at")

        for attempt in unfinished:
            if attempt.is_past_grace(now):
                attempt.status = AssessmentAttempt.Status.EXPIRED
                attempt.completed_at = now
                attempt.save(update_fields=["status", "completed_at"])
            else:
                active.append(attempt)

        current = active[0] if active else None

        # Choosing a different level (including switching between a level
        # test and a mixed test) replaces any still-running attempt for this
        # test, so the old clock cannot keep running alongside the new one.
        attempt_level = requested_difficulty or ""

        if current is not None and current.difficulty != attempt_level:
            for attempt in active:
                attempt.status = AssessmentAttempt.Status.EXPIRED
                attempt.completed_at = now
                attempt.save(update_fields=["status", "completed_at"])
            current = None

        resumed = current is not None

        if current is None:
            # Avoid repeating questions from the last attempt at the same
            # level (including legacy mixed attempts when difficulty is "").
            previous = (
                AssessmentAttempt.objects
                .filter(
                    user=request.user,
                    assessment=assessment,
                    difficulty=attempt_level,
                )
                .order_by("-started_at")
                .only("question_ids")
                .first()
            )

            selected = select_practice_questions(
                eligible_questions,
                previous_ids=previous.question_ids if previous else None,
            )

            current = AssessmentAttempt.objects.create(
                user=request.user,
                assessment=assessment,
                difficulty=attempt_level,
                total_points=sum(question.points for question in selected),
                question_ids=[question.id for question in selected],
            )
        else:
            selected = current.selected_questions()

        order_map = {
            question.id: position
            for position, question in enumerate(selected, start=1)
        }

        return Response(
            {
                "message": (
                    "Assessment resumed." if resumed
                    else "Assessment started successfully."
                ),
                "resumed": resumed,
                "attempt_id": current.id,
                "assessment_title": assessment.title,
                "difficulty": current.difficulty,
                "duration_minutes": assessment.duration_minutes,
                "started_at": current.started_at,
                "ends_at": current.deadline,
                "remaining_seconds": current.remaining_seconds(now),
                "questions": QuestionSerializer(
                    selected,
                    many=True,
                    context={"order_map": order_map},
                ).data
            },
            status=(
                status.HTTP_200_OK if resumed else status.HTTP_201_CREATED
            )
        )


class SubmitAssessmentView(APIView):

    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):

        attempt = (
            AssessmentAttempt.objects
            .select_for_update()
            .filter(
                pk=pk,
                user=request.user
            )
            .first()
        )

        if not attempt:
            return Response(
                {"detail": "Assessment attempt not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if attempt.status != AssessmentAttempt.Status.IN_PROGRESS:
            raise ValidationError(
                {"detail": "This attempt is no longer active."}
            )

        # Enforce the timer on the backend. A short grace period covers the
        # browser's automatic submit at 00:00 and network delay.
        if attempt.is_past_grace(timezone.now()):

            attempt.status = AssessmentAttempt.Status.EXPIRED
            attempt.completed_at = timezone.now()

            attempt.save(
                update_fields=["status", "completed_at"]
            )

            return Response(
                {
                    "detail": "Time limit exceeded. This attempt has expired."
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        submitted_answers = request.data.get("answers")

        if not isinstance(submitted_answers, list):
            raise ValidationError(
                {"answers": "Submit answers as a list."}
            )

        answer_serializer = (
            AssessmentAnswerSubmissionSerializer(
                data=submitted_answers,
                many=True
            )
        )

        answer_serializer.is_valid(raise_exception=True)

        answers_data = answer_serializer.validated_data

        question_ids = [
            answer["question_id"]
            for answer in answers_data
        ]

        if len(question_ids) != len(set(question_ids)):
            raise ValidationError(
                {"answers": "Duplicate question IDs are not allowed."}
            )

        allowed_questions = {
            question.id: question
            for question in attempt.selected_questions()
        }

        questions = {
            question_id: question
            for question_id, question in allowed_questions.items()
            if question_id in question_ids
        }

        if len(questions) != len(question_ids):
            raise ValidationError(
                {
                    "answers": (
                        "One or more questions do not belong "
                        "to this assessment attempt."
                    )
                }
            )

        score = 0

        for answer_data in answers_data:

            question = questions[answer_data["question_id"]]

            selected_answer = answer_data["selected_answer"].strip()

            # Validate the selected option.
            options = question.options

            valid_options = (
                list(options.values())
                if isinstance(options, dict)
                else options
            )

            if selected_answer not in valid_options:
                raise ValidationError(
                    {
                        "answers": (
                            f"Invalid option submitted for question "
                            f"{question.id}."
                        )
                    }
                )

            is_correct = (
                selected_answer.casefold()
                == question.correct_answer.strip().casefold()
            )

            points_awarded = (
                question.points if is_correct else 0
            )

            score += points_awarded

            AssessmentAnswer.objects.create(
                attempt=attempt,
                question=question,
                selected_answer=selected_answer,
                is_correct=is_correct,
                points_awarded=points_awarded
            )

        attempt.score = score

        attempt.percentage = (
            round(score / attempt.total_points * 100, 2)
            if attempt.total_points
            else 0
        )

        attempt.status = AssessmentAttempt.Status.COMPLETED
        attempt.completed_at = timezone.now()

        attempt.save(
            update_fields=[
                "score",
                "percentage",
                "status",
                "completed_at"
            ]
        )

        return Response(
            AttemptResultSerializer(attempt).data,
            status=status.HTTP_200_OK
        )


class AssessmentAttemptListView(generics.ListAPIView):

    serializer_class = AssessmentAttemptSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):

        return (
            AssessmentAttempt.objects
            .filter(
                user=self.request.user,
                status__in=[
                    AssessmentAttempt.Status.COMPLETED,
                    AssessmentAttempt.Status.EXPIRED
                ]
            )
            .select_related("assessment")
            .prefetch_related("answers__question", "assessment__questions")
        )


class AssessmentAttemptResultView(generics.RetrieveAPIView):

    serializer_class = AttemptResultSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):

        return (
            AssessmentAttempt.objects
            .filter(
                user=self.request.user,
                status__in=[
                    AssessmentAttempt.Status.COMPLETED,
                    AssessmentAttempt.Status.EXPIRED
                ]
            )
            .select_related("assessment")
            .prefetch_related("answers", "assessment__questions")
        )


class PerformanceView(APIView):
    """
    How the signed-in user is doing overall: accuracy per topic (weakest
    first), results per test, and the most recent attempts. Unanswered
    questions count as wrong.
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):

        attempts = list(
            AssessmentAttempt.objects
            .filter(
                user=request.user,
                status=AssessmentAttempt.Status.COMPLETED
            )
            .select_related("assessment")
            .prefetch_related("answers", "assessment__questions")
            .order_by("-completed_at")[:200]
        )

        topics = {}
        per_test = {}

        for attempt in attempts:
            answers = {a.question_id: a for a in attempt.answers.all()}

            for row in topic_breakdown(attempt.selected_questions(), answers):
                entry = topics.setdefault(
                    row["topic"], {"topic": row["topic"], "correct": 0, "total": 0}
                )
                entry["correct"] += row["correct"]
                entry["total"] += row["total"]

            entry = per_test.setdefault(attempt.assessment_id, {
                "assessment_id": attempt.assessment_id,
                "title": attempt.assessment.title,
                "attempts": 0,
                "best_percentage": 0.0,
                "_sum": 0.0,
                "last_percentage": float(attempt.percentage),
            })
            entry["attempts"] += 1
            entry["best_percentage"] = max(entry["best_percentage"], float(attempt.percentage))
            entry["_sum"] += float(attempt.percentage)

        topic_rows = []

        for entry in topics.values():
            entry["percentage"] = round(entry["correct"] / entry["total"] * 100, 1)
            topic_rows.append(entry)

        topic_rows.sort(key=lambda row: (row["percentage"], row["topic"]))

        tests = []

        for entry in per_test.values():
            entry["average_percentage"] = round(entry.pop("_sum") / entry["attempts"], 1)
            tests.append(entry)

        tests.sort(key=lambda row: row["title"])

        percentages = [float(attempt.percentage) for attempt in attempts]

        return Response({
            "attempts_completed": len(attempts),
            "average_percentage": (
                round(sum(percentages) / len(percentages), 1) if percentages else None
            ),
            "best_percentage": max(percentages) if percentages else None,
            "topics": topic_rows,
            "tests": tests,
            "recent": [
                {
                    "attempt_id": attempt.id,
                    "assessment_title": attempt.assessment.title,
                    "percentage": float(attempt.percentage),
                    "completed_at": attempt.completed_at,
                }
                for attempt in attempts[:10]
            ],
        })
