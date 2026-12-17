
from django.urls import path

from .views import (
    ResumeAnalysisView,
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
        '<int:pk>/analyze/',
        ResumeAnalysisView.as_view(),
        name='resume-analyze'
    ),

    path(
        '<int:pk>/analysis/',
        ResumeAnalysisView.as_view(),
        name='resume-analysis'
    ),

    path(
        'skill-gap/',
        SkillGapAnalysisView.as_view(),
        name='skill-gap-analysis'
    ),
]
