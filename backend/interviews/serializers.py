
from rest_framework import serializers

from .models import (
    InterviewQuestion,
    InterviewSession,
    InterviewResponse
)


class InterviewQuestionSerializer(serializers.ModelSerializer):

    class Meta:
        model = InterviewQuestion
        fields = [
            "id",
            "question_text",
            "category",
            "skill",
            "difficulty"
        ]


class InterviewResponseSerializer(serializers.ModelSerializer):

    category = serializers.SerializerMethodField()
    skill = serializers.SerializerMethodField()
    difficulty = serializers.SerializerMethodField()

    class Meta:
        model = InterviewResponse
        fields = [
            "id",
            "question",
            "question_text",
            "category",
            "skill",
            "difficulty",
            "user_answer",
            "score",
            "feedback",
            "strengths",
            "improvements",
            "suggested_answer",
            "evaluation_status",
            "evaluated_at",
            "created_at"
        ]

        read_only_fields = [
            "id",
            "question",
            "question_text",
            "category",
            "skill",
            "difficulty",
            "score",
            "feedback",
            "strengths",
            "improvements",
            "suggested_answer",
            "evaluation_status",
            "evaluated_at",
            "created_at"
        ]

    def get_category(self, obj):
        return obj.question.category if obj.question else None

    def get_skill(self, obj):
        return obj.question.skill if obj.question else None

    def get_difficulty(self, obj):
        return obj.question.difficulty if obj.question else None


class InterviewSessionCreateSerializer(serializers.ModelSerializer):

    class Meta:
        model = InterviewSession
        fields = ["job_role"]


class InterviewSessionSerializer(serializers.ModelSerializer):

    response_count = serializers.SerializerMethodField()

    class Meta:
        model = InterviewSession
        fields = [
            "id",
            "job_role",
            "status",
            "started_at",
            "completed_at",
            "overall_score",
            "overall_feedback",
            "overall_strengths",
            "overall_improvements",
            "evaluation_status",
            "evaluated_at",
            "created_at",
            "response_count"
        ]

        read_only_fields = fields

    def get_response_count(self, obj):
        return obj.responses.count()


class InterviewSessionDetailSerializer(serializers.ModelSerializer):

    responses = InterviewResponseSerializer(
        many=True,
        read_only=True
    )

    class Meta:
        model = InterviewSession
        fields = [
            "id",
            "job_role",
            "status",
            "started_at",
            "completed_at",
            "overall_score",
            "overall_feedback",
            "overall_strengths",
            "overall_improvements",
            "evaluation_status",
            "evaluated_at",
            "created_at",
            "responses"
        ]

        read_only_fields = fields
