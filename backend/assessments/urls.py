
from django.urls import path

from .views import (
    AssessmentListView,
    AssessmentDetailView,
    StartAssessmentView,
    SubmitAssessmentView,
    AssessmentAttemptListView,
    AssessmentAttemptResultView,
    PerformanceView
)


urlpatterns = [

    path(
        "",
        AssessmentListView.as_view(),
        name="assessment-list"
    ),

    path(
        "performance/",
        PerformanceView.as_view(),
        name="assessment-performance"
    ),

    path(
        "attempts/",
        AssessmentAttemptListView.as_view(),
        name="assessment-attempt-list"
    ),

    path(
        "attempts/<int:pk>/submit/",
        SubmitAssessmentView.as_view(),
        name="assessment-submit"
    ),

    path(
        "attempts/<int:pk>/result/",
        AssessmentAttemptResultView.as_view(),
        name="assessment-result"
    ),

    path(
        "<int:pk>/start/",
        StartAssessmentView.as_view(),
        name="assessment-start"
    ),

    path(
        "<int:pk>/",
        AssessmentDetailView.as_view(),
        name="assessment-detail"
    ),
]
