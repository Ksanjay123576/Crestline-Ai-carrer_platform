from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from interviews.models import InterviewQuestion


class SeedInterviewQuestionsTests(TestCase):

    def test_seed_command_loads_a_usable_question_bank(self):
        out = StringIO()

        call_command("seed_interview_questions", stdout=out)

        questions = InterviewQuestion.objects.all()
        self.assertGreaterEqual(questions.count(), 100)
        self.assertTrue(questions.filter(is_active=False).count() == 0)
        for category in ("technical", "hr", "behavioral"):
            self.assertGreaterEqual(
                questions.filter(category=category).count(),
                25,
                category,
            )

        for question in questions:
            self.assertTrue(question.question_text.strip())
            self.assertTrue(question.skill.strip())
            self.assertIn(question.difficulty, ("Easy", "Medium", "Hard"))

    def test_seed_command_is_safe_to_run_again(self):
        call_command("seed_interview_questions", stdout=StringIO())
        total = InterviewQuestion.objects.count()

        first = InterviewQuestion.objects.order_by("id").first()
        original = first.difficulty
        changed = "Easy" if original != "Easy" else "Hard"
        first.difficulty = changed
        first.save(update_fields=["difficulty"])

        out = StringIO()
        call_command("seed_interview_questions", stdout=out)

        self.assertEqual(InterviewQuestion.objects.count(), total)
        first.refresh_from_db()
        self.assertEqual(first.difficulty, original)
        self.assertTrue(InterviewQuestion.objects.filter(pk=first.pk).exists())
        self.assertIn("questions available", out.getvalue())
