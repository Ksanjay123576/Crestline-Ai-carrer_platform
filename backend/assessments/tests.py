from django.test import TestCase

# Create your tests here.

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from .models import (
    Assessment,
    Question,
    AssessmentAttempt,
    AssessmentAnswer
)


User = get_user_model()


class AssessmentAPITests(APITestCase):

    def setUp(self):

        self.user = User.objects.create_user(
            username="assessment_user",
            email="assessment@example.com",
            password="TestPassword@123"
        )

        self.other_user = User.objects.create_user(
            username="other_assessment_user",
            email="otherassessment@example.com",
            password="TestPassword@123"
        )

        self.client.force_authenticate(user=self.user)

        self.assessment = Assessment.objects.create(
            title="Python Fundamentals",
            description="Basic Python knowledge test",
            skill="Python",
            category="Programming",
            duration_minutes=30
        )

        self.question1 = Question.objects.create(
            assessment=self.assessment,
            question_text="Which language is this test about?",
            options=["Python", "Java", "C++", "Ruby"],
            correct_answer="Python",
            explanation="This is a Python assessment.",
            points=2,
            order=1
        )

        self.question2 = Question.objects.create(
            assessment=self.assessment,
            question_text="Which keyword defines a function?",
            options=["class", "def", "return", "import"],
            correct_answer="def",
            explanation="The def keyword defines a function.",
            points=3,
            order=2
        )

        self.base_url = "/api/assessments/"

    def test_list_active_assessments(self):

        response = self.client.get(self.base_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

    def test_correct_answers_are_hidden(self):

        response = self.client.get(
            f"{self.base_url}{self.assessment.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        question = response.data["questions"][0]

        self.assertNotIn("correct_answer", question)
        self.assertNotIn("explanation", question)

    def test_start_assessment(self):

        response = self.client.post(
            f"{self.base_url}{self.assessment.id}/start/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        attempt = AssessmentAttempt.objects.get()

        self.assertEqual(attempt.user, self.user)
        self.assertEqual(attempt.status, "in_progress")
        self.assertEqual(attempt.total_points, 5)

    def test_submit_answers_and_calculate_score(self):

        start_response = self.client.post(
            f"{self.base_url}{self.assessment.id}/start/"
        )

        attempt_id = start_response.data["attempt_id"]

        response = self.client.post(
            f"{self.base_url}attempts/{attempt_id}/submit/",
            {
                "answers": [
                    {
                        "question_id": self.question1.id,
                        "selected_answer": "Python"
                    },
                    {
                        "question_id": self.question2.id,
                        "selected_answer": "class"
                    }
                ]
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        attempt = AssessmentAttempt.objects.get(id=attempt_id)

        self.assertEqual(attempt.score, 2)
        self.assertEqual(attempt.total_points, 5)
        self.assertEqual(float(attempt.percentage), 40.00)
        self.assertEqual(attempt.status, "completed")

        self.assertEqual(
            AssessmentAnswer.objects.filter(
                attempt=attempt
            ).count(),
            2
        )

    def test_completed_result_shows_correct_answers(self):

        attempt = AssessmentAttempt.objects.create(
            user=self.user,
            assessment=self.assessment,
            status="completed",
            score=2,
            total_points=5,
            percentage=40,
            completed_at=timezone.now()
        )

        AssessmentAnswer.objects.create(
            attempt=attempt,
            question=self.question1,
            selected_answer="Python",
            is_correct=True,
            points_awarded=2
        )

        response = self.client.get(
            f"{self.base_url}attempts/{attempt.id}/result/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            response.data["answers"][0]["correct_answer"],
            "Python"
        )

    def test_invalid_option_is_rejected(self):

        attempt = AssessmentAttempt.objects.create(
            user=self.user,
            assessment=self.assessment,
            total_points=5
        )

        response = self.client.post(
            f"{self.base_url}attempts/{attempt.id}/submit/",
            {
                "answers": [
                    {
                        "question_id": self.question1.id,
                        "selected_answer": "Invalid Option"
                    }
                ]
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            AssessmentAnswer.objects.filter(
                attempt=attempt
            ).count(),
            0
        )

    def test_duplicate_question_submission_is_rejected(self):

        attempt = AssessmentAttempt.objects.create(
            user=self.user,
            assessment=self.assessment,
            total_points=5
        )

        response = self.client.post(
            f"{self.base_url}attempts/{attempt.id}/submit/",
            {
                "answers": [
                    {
                        "question_id": self.question1.id,
                        "selected_answer": "Python"
                    },
                    {
                        "question_id": self.question1.id,
                        "selected_answer": "Java"
                    }
                ]
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_expired_attempt_is_saved(self):

        attempt = AssessmentAttempt.objects.create(
            user=self.user,
            assessment=self.assessment,
            total_points=5
        )

        AssessmentAttempt.objects.filter(
            id=attempt.id
        ).update(
            started_at=timezone.now() - timedelta(minutes=31)
        )

        response = self.client.post(
            f"{self.base_url}attempts/{attempt.id}/submit/",
            {"answers": []},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        attempt.refresh_from_db()

        self.assertEqual(attempt.status, "expired")
        self.assertIsNotNone(attempt.completed_at)

    def test_user_cannot_submit_another_users_attempt(self):

        attempt = AssessmentAttempt.objects.create(
            user=self.other_user,
            assessment=self.assessment,
            total_points=5
        )

        response = self.client.post(
            f"{self.base_url}attempts/{attempt.id}/submit/",
            {"answers": []},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_user_cannot_view_another_users_result(self):

        attempt = AssessmentAttempt.objects.create(
            user=self.other_user,
            assessment=self.assessment,
            status="completed",
            completed_at=timezone.now()
        )

        response = self.client.get(
            f"{self.base_url}attempts/{attempt.id}/result/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )


