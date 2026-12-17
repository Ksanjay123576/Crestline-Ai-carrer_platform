from django.contrib import admin

from .models import ResumeAnalysis


@admin.register(ResumeAnalysis)
class ResumeAnalysisAdmin(admin.ModelAdmin):
    list_display = (
        "resume",
        "provider",
        "overall_score",
        "updated_at",
    )
    list_filter = ("provider",)
    search_fields = ("resume__title", "resume__user__username")
    readonly_fields = (
        "resume",
        "provider",
        "overall_score",
        "summary",
        "strengths",
        "improvements",
        "suggested_roles",
        "missing_keywords",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        # Analyses are created by the review endpoint only.
        return False
