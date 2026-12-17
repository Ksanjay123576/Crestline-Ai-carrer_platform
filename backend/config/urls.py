"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.http import JsonResponse
from django.urls import path, include


def healthz(request):
    """Used by the host's health check and uptime pings. No database."""
    return JsonResponse({"status": "ok"})

urlpatterns = [
    path('healthz/', healthz, name='healthz'),
    path('admin/', admin.site.urls),
    path('api/users/', include('users.urls')),
    path('api/jobs/', include('jobs.urls')),
    path('api/resumes/', include('resumes.urls')),
    path("api/applications/", include("applications.urls")),
    path("api/assessments/", include("assessments.urls")),
    path("api/interviews/", include("interviews.urls")),
    path("api/dashboard/", include("dashboard.urls")),
]

# Uploaded resumes are private: they are served only by the authenticated
# /api/resumes/<id>/download/ endpoint, never from MEDIA_URL.

