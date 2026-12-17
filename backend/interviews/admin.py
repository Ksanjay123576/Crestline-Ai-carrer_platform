from django.contrib import admin

from .models import InterviewQuestion, InterviewResponse, InterviewSession


@admin.register(InterviewQuestion)
class InterviewQuestionAdmin(admin.ModelAdmin):
    list_display = (
        "question_text",
        "category",
        "skill",
        "difficulty",
        "is_active",
    )
    list_filter = ("category", "difficulty", "is_active")
    search_fields = ("question_text", "skill")


class InterviewResponseInline(admin.TabularInline):
    model = InterviewResponse
    extra = 0
    readonly_fields = (
        "question",
        "question_text",
        "user_answer",
        "score",
        "feedback",
        "evaluation_status",
    )
    can_delete = False


@admin.register(InterviewSession)
class InterviewSessionAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "job_role",
        "status",
        "evaluation_status",
        "overall_score",
        "created_at",
    )
    list_filter = ("status", "evaluation_status")
    search_fields = ("user__username", "job_role")
    readonly_fields = (
        "user",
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
    )
    inlines = [InterviewResponseInline]
