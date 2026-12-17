
from django.urls import path

from .views import (
    InterviewQuestionListView,
    CreateInterviewSessionView,
    StartInterviewSessionView,
    SubmitInterviewAnswerView,
    TranscribeVoiceAnswerView,
    CompleteInterviewSessionView,
    EvaluateInterviewSessionView,
    InterviewSessionListView,
    InterviewSessionDetailView
)


urlpatterns = [

    path(
        "questions/",
        InterviewQuestionListView.as_view(),
        name="interview-question-list"
    ),

    path(
        "sessions/create/",
        CreateInterviewSessionView.as_view(),
        name="interview-session-create"
    ),

    path(
        "sessions/",
        InterviewSessionListView.as_view(),
        name="interview-session-list"
    ),

    path(
        "sessions/<int:pk>/start/",
        StartInterviewSessionView.as_view(),
        name="interview-session-start"
    ),

    path(
        "sessions/<int:pk>/responses/<int:response_id>/submit/",
        SubmitInterviewAnswerView.as_view(),
        name="interview-answer-submit"
    ),

    path(
        "sessions/<int:pk>/responses/<int:response_id>/transcribe/",
        TranscribeVoiceAnswerView.as_view(),
        name="interview-voice-transcribe"
    ),

    path(
        "sessions/<int:pk>/complete/",
        CompleteInterviewSessionView.as_view(),
        name="interview-session-complete"
    ),

    path(
        "sessions/<int:pk>/evaluate/",
        EvaluateInterviewSessionView.as_view(),
        name="interview-session-evaluate"
    ),

    path(
        "sessions/<int:pk>/",
        InterviewSessionDetailView.as_view(),
        name="interview-session-detail"
    ),

]
