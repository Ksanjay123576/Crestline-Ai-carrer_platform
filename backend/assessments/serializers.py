
from django.db.models import Count
from rest_framework import serializers

from .models import (
    PRACTICE_QUESTION_COUNT,
    Assessment,
    Question,
    AssessmentAttempt,
    AssessmentAnswer
)


class QuestionSerializer(serializers.ModelSerializer):
    """
    Safe question serializer for candidates.
    Never exposes the correct answer.
    """

    order = serializers.SerializerMethodField()

    class Meta:
        model = Question

        fields = [
            "id",
            "question_text",
            "topic",
            "difficulty",
            "options",
            "points",
            "order"
        ]

        read_only_fields = fields

    def get_order(self, obj):
        order_map = self.context.get("order_map")

        if order_map is not None:
            return order_map.get(obj.id, obj.order)

        return obj.order


class AssessmentSerializer(serializers.ModelSerializer):

    question_count = serializers.SerializerMethodField()
    difficulty_counts = serializers.SerializerMethodField()
    difficulty_levels = serializers.SerializerMethodField()

    my_attempts = serializers.SerializerMethodField()
    my_best_percentage = serializers.SerializerMethodField()

    class Meta:
        model = Assessment

        fields = [
            "id",
            "title",
            "description",
            "skill",
            "category",
            "difficulty",
            "difficulty_counts",
            "difficulty_levels",
            "duration_minutes",
            "question_count",
            "my_attempts",
            "my_best_percentage"
        ]

        read_only_fields = fields

    # Filled from annotations added by the list view.
    def get_my_attempts(self, obj):
        return getattr(obj, "my_attempts", 0) or 0

    def get_question_count(self, obj):
        total = getattr(obj, "bank_question_count", None)

        if total is None:
            total = obj.questions.count()

        return min(total, PRACTICE_QUESTION_COUNT)

    def get_difficulty_counts(self, obj):
        levels = Assessment.Difficulty.values

        if all(
            hasattr(obj, f"{level}_count") for level in levels
        ):
            return {
                level: getattr(obj, f"{level}_count") or 0
                for level in levels
            }

        counts = {level: 0 for level in levels}

        for row in (
            obj.questions.exclude(difficulty="")
            .values("difficulty")
            .annotate(total=Count("id"))
        ):
            if row["difficulty"] in counts:
                counts[row["difficulty"]] = row["total"]

        return counts

    def get_difficulty_levels(self, obj):
        counts = self.get_difficulty_counts(obj)

        return [
            level for level in Assessment.Difficulty.values
            if counts.get(level)
        ]

    def get_my_best_percentage(self, obj):
        best = getattr(obj, "my_best_percentage", None)

        return None if best is None else float(best)


class AssessmentDetailSerializer(serializers.ModelSerializer):

    questions = QuestionSerializer(
        many=True,
        read_only=True
    )

    class Meta:
        model = Assessment

        fields = [
            "id",
            "title",
            "description",
            "skill",
            "category",
            "difficulty",
            "duration_minutes",
            "questions"
        ]

        read_only_fields = fields


class AssessmentAnswerSubmissionSerializer(serializers.Serializer):

    question_id = serializers.IntegerField()

    selected_answer = serializers.CharField(
        max_length=255,
        allow_blank=False
    )


class AssessmentAnswerResultSerializer(serializers.ModelSerializer):

    question_text = serializers.CharField(
        source="question.question_text",
        read_only=True
    )

    correct_answer = serializers.CharField(
        source="question.correct_answer",
        read_only=True
    )

    explanation = serializers.CharField(
        source="question.explanation",
        read_only=True
    )

    class Meta:
        model = AssessmentAnswer

        fields = [
            "question",
            "question_text",
            "selected_answer",
            "correct_answer",
            "is_correct",
            "points_awarded",
            "explanation"
        ]

        read_only_fields = fields


class AssessmentAttemptSerializer(serializers.ModelSerializer):

    assessment_title = serializers.CharField(
        source="assessment.title",
        read_only=True
    )

    answers = AssessmentAnswerResultSerializer(
        many=True,
        read_only=True
    )

    class Meta:
        model = AssessmentAttempt

        fields = [
            "id",
            "assessment",
            "assessment_title",
            "difficulty",
            "status",
            "started_at",
            "completed_at",
            "score",
            "total_points",
            "percentage",
            "answers"
        ]

        read_only_fields = fields


class AttemptResultSerializer(AssessmentAttemptSerializer):
    """
    The full report for one attempt: every question (answered or not),
    the correct answers with explanations, and the score by topic.
    """

    question_count = serializers.SerializerMethodField()
    correct_count = serializers.SerializerMethodField()
    unanswered_count = serializers.SerializerMethodField()
    duration_minutes = serializers.IntegerField(
        source="assessment.duration_minutes",
        read_only=True
    )
    time_taken_seconds = serializers.SerializerMethodField()
    review = serializers.SerializerMethodField()
    topic_breakdown = serializers.SerializerMethodField()

    class Meta(AssessmentAttemptSerializer.Meta):
        fields = AssessmentAttemptSerializer.Meta.fields + [
            "question_count",
            "correct_count",
            "unanswered_count",
            "duration_minutes",
            "time_taken_seconds",
            "review",
            "topic_breakdown"
        ]
        read_only_fields = fields

    def _questions(self, obj):
        return obj.selected_questions()

    def _answers(self, obj):
        return {answer.question_id: answer for answer in obj.answers.all()}

    def get_question_count(self, obj):
        return len(self._questions(obj))

    def get_correct_count(self, obj):
        return sum(1 for answer in obj.answers.all() if answer.is_correct)

    def get_unanswered_count(self, obj):
        answered = self._answers(obj)

        return sum(
            1 for question in self._questions(obj)
            if question.id not in answered
        )

    def get_time_taken_seconds(self, obj):
        if not obj.completed_at:
            return None

        return int((obj.completed_at - obj.started_at).total_seconds())

    def get_review(self, obj):
        answers = self._answers(obj)
        review = []

        for position, question in enumerate(self._questions(obj), start=1):
            answer = answers.get(question.id)

            review.append({
                "question_id": question.id,
                "order": position,
                "topic": question.topic,
                "difficulty": question.difficulty,
                "question_text": question.question_text,
                "options": question.options,
                "answered": answer is not None,
                "selected_answer": answer.selected_answer if answer else "",
                "correct_answer": question.correct_answer,
                "is_correct": bool(answer and answer.is_correct),
                "points": question.points,
                "points_awarded": answer.points_awarded if answer else 0,
                "explanation": question.explanation,
            })

        return review

    def get_topic_breakdown(self, obj):
        return topic_breakdown(self._questions(obj), self._answers(obj))


def topic_breakdown(questions, answers_by_question):
    """[{topic, correct, total, percentage}], weakest topic first."""
    totals = {}

    for question in questions:
        topic = question.topic or "General"
        entry = totals.setdefault(topic, {"topic": topic, "correct": 0, "total": 0})
        entry["total"] += 1

        answer = answers_by_question.get(question.id)

        if answer and answer.is_correct:
            entry["correct"] += 1

    rows = []

    for entry in totals.values():
        entry["percentage"] = round(entry["correct"] / entry["total"] * 100, 1)
        rows.append(entry)

    return sorted(rows, key=lambda row: (row["percentage"], row["topic"]))

