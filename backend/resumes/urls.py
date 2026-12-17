
from django.urls import path

from .views import (
    ResumeListCreateView,
    ResumeDetailView,
    ResumeDownloadView,
    SetPrimaryResumeView,
    SkillGapAnalysisView
)

urlpatterns = [
    path('', ResumeListCreateView.as_view(), name='resume-list-create'),

    path('<int:pk>/', ResumeDetailView.as_view(), name='resume-detail'),

    path(
        '<int:pk>/download/',
        ResumeDownloadView.as_view(),
        name='resume-download'
    ),

    path(
        '<int:pk>/set-primary/',
        SetPrimaryResumeView.as_view(),
        name='set-primary-resume'
    ),

    path(
        'skill-gap/',
        SkillGapAnalysisView.as_view(),
        name='skill-gap-analysis'
    ),
]
