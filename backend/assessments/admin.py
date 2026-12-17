from django.contrib import admin

from .models import Assessment, AssessmentAttempt, Question


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 0
    fields = ("order", "topic", "question_text", "options", "correct_answer", "points")


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "difficulty", "duration_minutes", "is_active")
    list_filter = ("category", "difficulty", "is_active")
    search_fields = ("title", "skill")
    inlines = [QuestionInline]


@admin.register(AssessmentAttempt)
class AssessmentAttemptAdmin(admin.ModelAdmin):
    list_display = ("user", "assessment", "status", "percentage", "started_at")
    list_filter = ("status", "assessment")
    readonly_fields = ("started_at", "completed_at")
