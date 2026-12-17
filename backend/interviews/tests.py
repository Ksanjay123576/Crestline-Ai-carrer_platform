
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from .models import (
    InterviewQuestion,
    InterviewSession,
    InterviewResponse
)

from .services import (
    evaluate_answer,
    validate_evaluation,
    generate_overall_report,
    evaluate_interview
)


User = get_user_model()


# =========================================================
# INTERVIEW API TESTS
# =========================================================

class InterviewModuleTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="interview_user",
            email="interview@example.com",
            password="Test@12345"
        )

        self.other_user = User.objects.create_user(
            username="other_user",
            email="other@example.com",
            password="Test@12345"
        )

        self.client.force_authenticate(user=self.user)

        self.question1 = InterviewQuestion.objects.create(
            question_text="What is Python?",
            category="technical",
            skill="Python",
            difficulty="Easy"
        )

        self.question2 = InterviewQuestion.objects.create(
            question_text="Explain Django.",
            category="technical",
            skill="Django",
            difficulty="Medium"
        )

    def create_session(self):
        return InterviewSession.objects.create(
            user=self.user,
            job_role="Python Developer"
        )

    def test_list_interview_questions(self):
        url = reverse("interview-question-list")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_filter_questions_by_category(self):
        url = reverse("interview-question-list")
        response = self.client.get(
            url,
            {"category": "technical"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_create_interview_session(self):
        url = reverse("interview-session-create")

        response = self.client.post(
            url,
            {"job_role": "Python Developer"},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertTrue(
            InterviewSession.objects.filter(
                user=self.user,
                job_role="Python Developer"
            ).exists()
        )

    def test_create_session_without_job_role(self):
        url = reverse("interview-session-create")
        response = self.client.post(url, {}, format="json")

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_start_interview_session(self):
        session = self.create_session()

        url = reverse(
            "interview-session-start",
            kwargs={"pk": session.id}
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        session.refresh_from_db()

        self.assertEqual(session.status, "in_progress")
        self.assertEqual(session.responses.count(), 2)

    def test_submit_interview_answer(self):
        session = self.create_session()

        response_record = InterviewResponse.objects.create(
            session=session,
            question=self.question1,
            question_text=self.question1.question_text
        )

        session.status = "in_progress"
        session.save()

        url = reverse(
            "interview-answer-submit",
            kwargs={
                "pk": session.id,
                "response_id": response_record.id
            }
        )

        response = self.client.post(
            url,
            {
                "answer": "Python is a high-level programming language."
            },
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        response_record.refresh_from_db()

        self.assertEqual(
            response_record.user_answer,
            "Python is a high-level programming language."
        )

    def test_cannot_submit_answer_twice(self):
        session = self.create_session()
        session.status = "in_progress"
        session.save()

        response_record = InterviewResponse.objects.create(
            session=session,
            question=self.question1,
            question_text=self.question1.question_text,
            user_answer="Already answered"
        )

        url = reverse(
            "interview-answer-submit",
            kwargs={
                "pk": session.id,
                "response_id": response_record.id
            }
        )

        response = self.client.post(
            url,
            {"answer": "Another answer"},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_complete_interview_session(self):
        session = self.create_session()
        session.status = "in_progress"
        session.save()

        url = reverse(
            "interview-session-complete",
            kwargs={"pk": session.id}
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        session.refresh_from_db()

        self.assertEqual(session.status, "completed")
        self.assertIsNotNone(session.completed_at)

    def test_user_cannot_access_other_users_session(self):
        other_session = InterviewSession.objects.create(
            user=self.other_user,
            job_role="Java Developer"
        )

        url = reverse(
            "interview-session-detail",
            kwargs={"pk": other_session.id}
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_interview_history_only_shows_own_sessions(self):
        self.create_session()

        InterviewSession.objects.create(
            user=self.other_user,
            job_role="Java Developer"
        )

        url = reverse("interview-session-list")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_session_detail_includes_question_metadata(self):
        session = self.create_session()
        session.status = "in_progress"
        session.save()

        InterviewResponse.objects.create(
            session=session,
            question=self.question1,
            question_text=self.question1.question_text,
        )

        url = reverse(
            "interview-session-detail",
            kwargs={"pk": session.id},
        )
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        item = response.data["responses"][0]
        self.assertEqual(item["category"], "technical")
        self.assertEqual(item["skill"], "Python")
        self.assertEqual(item["difficulty"], "Easy")

    def test_start_selects_50_questions_and_changes_each_time(self):
        InterviewQuestion.objects.all().delete()

        created = []
        for index in range(45):
            created.append(
                InterviewQuestion(
                    question_text=f"Technical question {index}",
                    category="technical",
                    skill="Python",
                    difficulty="Easy",
                )
            )
        for index in range(30):
            created.append(
                InterviewQuestion(
                    question_text=f"HR question {index}",
                    category="hr",
                    skill="Communication",
                    difficulty="Easy",
                )
            )
        for index in range(25):
            created.append(
                InterviewQuestion(
                    question_text=f"Behavioral question {index}",
                    category="behavioral",
                    skill="Teamwork",
                    difficulty="Medium",
                )
            )
        InterviewQuestion.objects.bulk_create(created)

        first_session = self.create_session()
        second_session = self.create_session()

        first = self.client.post(
            reverse("interview-session-start", kwargs={"pk": first_session.id})
        )
        second = self.client.post(
            reverse("interview-session-start", kwargs={"pk": second_session.id})
        )

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(len(first.data["questions"]), 50)
        self.assertEqual(len(second.data["questions"]), 50)

        first_texts = {item["question"] for item in first.data["questions"]}
        second_texts = {item["question"] for item in second.data["questions"]}

        self.assertEqual(len(first_texts), 50)
        self.assertEqual(len(second_texts), 50)
        self.assertNotEqual(first_texts, second_texts)

        first_responses = InterviewResponse.objects.filter(
            session=first_session
        ).select_related("question")
        categories = {
            response.question.category for response in first_responses
        }
        self.assertEqual(categories, {"technical", "hr", "behavioral"})


# =========================================================
# INTERVIEW EVALUATION SERVICE TESTS
# =========================================================

class InterviewEvaluationServiceTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="evaluation_user",
            email="evaluation@example.com",
            password="Test@12345"
        )

        self.session = InterviewSession.objects.create(
            user=self.user,
            job_role="Python Developer",
            status="completed"
        )

        self.response = InterviewResponse.objects.create(
            session=self.session,
            question_text="What is Python?",
            user_answer=(
                "Python is a high-level programming language "
                "used for web development and automation."
            )
        )

    def test_evaluate_single_answer(self):
        result = evaluate_answer(self.response)

        self.assertEqual(result.evaluation_status, "completed")
        self.assertIsNotNone(result.score)
        self.assertTrue(result.feedback)
        self.assertTrue(result.suggested_answer)
        self.assertIsInstance(result.strengths, list)
        self.assertIsInstance(result.improvements, list)
        self.assertIsNotNone(result.evaluated_at)

    def test_invalid_evaluation_score_is_rejected(self):
        invalid_result = {
            "score": 15,
            "feedback": "Good answer.",
            "strengths": ["Clear explanation"],
            "improvements": ["Add examples"],
            "suggested_answer": "A better answer."
        }

        with self.assertRaises(ValueError):
            validate_evaluation(invalid_result)

    def test_negative_evaluation_score_is_rejected(self):
        invalid_result = {
            "score": -2,
            "feedback": "Good answer.",
            "strengths": ["Clear explanation"],
            "improvements": ["Add examples"],
            "suggested_answer": "A better answer."
        }

        with self.assertRaises(ValueError):
            validate_evaluation(invalid_result)

    def test_missing_evaluation_field_is_rejected(self):
        invalid_result = {
            "score": 8,
            "feedback": "Good answer.",
            "strengths": ["Clear explanation"]
        }

        with self.assertRaises(ValueError):
            validate_evaluation(invalid_result)

    def test_generate_overall_report(self):
        evaluate_answer(self.response)

        report = generate_overall_report(self.session)

        self.assertEqual(report.evaluation_status, "completed")
        self.assertIsNotNone(report.overall_score)
        self.assertTrue(report.overall_feedback)
        self.assertIsInstance(report.overall_strengths, list)
        self.assertIsInstance(report.overall_improvements, list)
        self.assertIsNotNone(report.evaluated_at)

    def test_report_rejects_unevaluated_answers(self):
        with self.assertRaises(ValueError):
            generate_overall_report(self.session)

    def test_evaluate_completed_interview(self):
        result = evaluate_interview(self.session)

        self.assertEqual(result.evaluation_status, "completed")
        self.assertIsNotNone(result.overall_score)

        self.response.refresh_from_db()

        self.assertEqual(
            self.response.evaluation_status,
            "completed"
        )

    def test_evaluation_rejects_in_progress_interview(self):
        self.session.status = "in_progress"
        self.session.save()

        with self.assertRaises(ValueError):
            evaluate_interview(self.session)

    def test_evaluation_rejects_empty_answer(self):
        self.response.user_answer = ""
        self.response.save()

        with self.assertRaises(ValueError):
            evaluate_interview(self.session)

    def test_completed_evaluation_is_not_repeated(self):
        first_result = evaluate_interview(self.session)
        original_score = first_result.overall_score

        second_result = evaluate_interview(self.session)

        self.assertEqual(
            second_result.evaluation_status,
            "completed"
        )

        self.assertEqual(
            second_result.overall_score,
            original_score
        )

    def test_report_score_is_within_valid_range(self):
        evaluate_interview(self.session)
        self.session.refresh_from_db()

        self.assertGreaterEqual(
            self.session.overall_score,
            Decimal("0")
        )

        self.assertLessEqual(
            self.session.overall_score,
            Decimal("10")
        )

class InterviewEvaluationAPITests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="evaluation_api_user",
            email="evaluation_api@example.com",
            password="Test@12345"
        )

        self.other_user = User.objects.create_user(
            username="evaluation_api_other",
            email="evaluation_api_other@example.com",
            password="Test@12345"
        )

        self.client.force_authenticate(user=self.user)

        self.session = InterviewSession.objects.create(
            user=self.user,
            job_role="Python Developer",
            status="completed"
        )

        self.response_record = InterviewResponse.objects.create(
            session=self.session,
            question_text="What is Python?",
            user_answer=(
                "Python is a high-level programming language "
                "used for automation and web development."
            )
        )

    def test_evaluate_completed_interview_api(self):
        url = reverse(
            "interview-session-evaluate",
            kwargs={"pk": self.session.id}
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertIn("report", response.data)

        self.session.refresh_from_db()

        self.assertEqual(
            self.session.evaluation_status,
            "completed"
        )

        self.assertIsNotNone(self.session.overall_score)

    def test_cannot_evaluate_in_progress_interview(self):
        self.session.status = "in_progress"
        self.session.save()

        url = reverse(
            "interview-session-evaluate",
            kwargs={"pk": self.session.id}
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_cannot_evaluate_another_users_interview(self):
        other_session = InterviewSession.objects.create(
            user=self.other_user,
            job_role="Java Developer",
            status="completed"
        )

        url = reverse(
            "interview-session-evaluate",
            kwargs={"pk": other_session.id}
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_evaluation_api_rejects_empty_answers(self):
        self.response_record.user_answer = ""
        self.response_record.save()

        url = reverse(
            "interview-session-evaluate",
            kwargs={"pk": self.session.id}
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_evaluation_api_can_return_existing_report(self):
        url = reverse(
            "interview-session-evaluate",
            kwargs={"pk": self.session.id}
        )

        first_response = self.client.post(url)
        second_response = self.client.post(url)

        self.assertEqual(
            first_response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            second_response.data["report"]["evaluation_status"],
            "completed"
        )

    def test_evaluation_provider_failure_returns_503_and_marks_failed(self):
        from unittest.mock import patch

        from .services import EvaluationServiceError

        url = reverse(
            "interview-session-evaluate",
            kwargs={"pk": self.session.id}
        )

        with patch(
            "interviews.services.get_interview_evaluator",
            side_effect=EvaluationServiceError(
                "Gemini API key is missing."
            )
        ):
            response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE
        )
        self.assertIn("missing", response.data["detail"])

        self.session.refresh_from_db()

        self.assertEqual(
            self.session.evaluation_status,
            "failed"
        )
