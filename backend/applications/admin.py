
from django.contrib import admin

from .models import Application, ApplicationStatusHistory


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):

    list_display = [
        "job_title",
        "company_name",
        "user",
        "status",
        "applied_date",
        "updated_at"
    ]

    list_filter = ["status", "created_at"]

    search_fields = [
        "job_title",
        "company_name",
        "user__username"
    ]


@admin.register(ApplicationStatusHistory)
class ApplicationStatusHistoryAdmin(admin.ModelAdmin):

    list_display = [
        "application",
        "previous_status",
        "new_status",
        "changed_at"
    ]

    list_filter = ["new_status"]

