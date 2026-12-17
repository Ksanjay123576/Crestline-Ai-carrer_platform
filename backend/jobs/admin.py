from django.contrib import admin
from .models import Job


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):

    list_display = (
        'title',
        'company_name',
        'location',
        'source',
        'is_active'
    )

    list_filter = ('source', 'is_active')

    search_fields = ('title', 'company_name', 'location')