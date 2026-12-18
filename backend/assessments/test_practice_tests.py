import collections
from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import (
    PRACTICE_QUESTION_COUNT,
    SUBMIT_GRACE_SECONDS,
    Assessment,
    AssessmentAnswer,
    AssessmentAttempt,
    Question,
)
from .question_bank import ASSESSMENTS, prepared_assessments

User = get_user_model()

BASE = "/api/assessments/"

REQUIRED_CATEGORIES = {
    "Python",
    "SQL and DBMS",
    "Django and Backend",
    "JavaScript and React",
    "Data Structures and Algorithms",
    "Aptitude and Reasoning",
}


class QuestionBankTests(SimpleTestCase):

    def test_every_required_category_is_covered(self):
        categories = {item["category"] for item in ASSESSMENTS}

        self.assertTrue(REQUIRED_CATEGORIES <= categories)

    def test_titles_are_unique_and_sizes_are_sensible(self):
        titles = [item["title"] for item in ASSESSMENTS]

        self.assertEqual(len(titles), len(set(titles)))

        for item in ASSESSMENTS:
            self.assertGreater(
                len(item["questions"]),
                PRACTICE_QUESTION_COUNT,
                item["title"],
            )
            self.assertIn(item["difficulty"], ("easy", "medium", "hard"))
            self.assertGreater(item["duration_minutes"], 0)

    def test_every_question_is_well_formed(self):
        for definition, questions in prepared_assessments():
            for question in questions:
                label = f"{definition['title']} #{question['order']}"
                options = question["options"]

                self.assertEqual(len(options), 4, label)
                self.assertEqual(len(set(options)), 4, f"duplicate options: {label}")
                self.assertEqual(
                    options.count(question["correct_answer"]), 1,
                    f"correct answer must appear exactly once: {label}",
                )
                self.assertIn(
                    question["difficulty"], ("easy", "medium", "hard"), label
                )
                self.assertTrue(question["explanation"].strip(), label)
                self.assertTrue(question["topic"].strip(), label)
                self.assertTrue(question["text"].strip(), label)

    def test_every_assessment_has_easy_medium_and_hard_questions(self):
        for item in ASSESSMENTS:
            levels = collections.Counter(
                question["difficulty"] for question in item["questions"]
            )

            self.assertEqual(
                levels,
                collections.Counter({"easy": 50, "medium": 50, "hard": 50}),
                item["title"],
            )

    def test_question_texts_are_unique_across_the_whole_bank(self):
        texts = [
            question["text"]
            for item in ASSESSMENTS
            for question in item["questions"]
        ]
        duplicates = [
            text for text, count in collections.Counter(texts).items()
            if count > 1
        ]

        self.assertEqual(duplicates, [])

    def test_topics_are_broad_enough_to_mean_something(self):
        for item in ASSESSMENTS:
            counts = collections.Counter(q["topic"] for q in item["questions"])

            self.assertLessEqual(len(counts), 5, item["title"])
            for topic, count in counts.items():
                self.assertGreaterEqual(
                    count, 2, f"{item['title']}: topic '{topic}' has one question"
                )

    def test_the_correct_answer_is_not_always_in_the_same_place(self):
        positions = collections.Counter(
            question["options"].index(question["correct_answer"])
            for _, questions in prepared_assessments()
            for question in questions
        )
        total = sum(positions.values())

        self.assertEqual(set(positions), {0, 1, 2, 3})
        self.assertLess(max(positions.values()) / total, 0.40)

    def test_option_order_is_repeatable(self):
        first = [q["options"] for _, qs in prepared_assessments() for q in qs]
        second = [q["options"] for _, qs in prepared_assessments() for q in qs]

        self.assertEqual(first, second)

    def test_aptitude_answers_match_the_arithmetic(self):
        expected = {
            "₹800 to ₹920": f"{(920 - 800) / 800:.0%}",
            "180 km in 3 hours": f"{180 // 3} km/h",
            "₹1,200 is divided in the ratio 2 : 3": f"₹{1200 * 3 // 5}",
            "2, 6, 12, 20, 30": str(30 + 12),
            "10 days and B in 15 days": str(round(1 / (1 / 10 + 1 / 15))),
            "₹5,000 at 8%": f"₹{5000 * 8 * 2 // 100}",
            "3 km north and then 4 km east": f"{int((3 ** 2 + 4 ** 2) ** 0.5)} km",
            "average of 4 numbers is 15": str(4 * 15 - (10 + 12 + 18)),
        }
        aptitude = next(
            questions for definition, questions in prepared_assessments()
            if definition["category"] == "Aptitude and Reasoning"
        )

        for fragment, answer in expected.items():
            question = next(q for q in aptitude if fragment in q["text"])
            self.assertEqual(question["correct_answer"], answer, fragment)


class SeederTests(TestCase):

    def seed(self):
        out = StringIO()
        call_command("seed_assessments", stdout=out)
        return out.getvalue()

    def test_seeding_loads_the_whole_bank(self):
        self.seed()

        self.assertEqual(Assessment.objects.count(), len(ASSESSMENTS))
        self.assertEqual(
            Question.objects.count(),
            sum(len(item["questions"]) for item in ASSESSMENTS),
        )

    def test_seeding_twice_changes_nothing(self):
        self.seed()
        before = list(Question.objects.order_by("id").values_list("id", "options", "correct_answer"))

        self.seed()

        self.assertEqual(Assessment.objects.count(), len(ASSESSMENTS))
        self.assertEqual(
            before,
            list(Question.objects.order_by("id").values_list("id", "options", "correct_answer")),
        )

    def test_reseeding_keeps_attempt_history(self):
        self.seed()
        user = User.objects.create_user(username="a", email="a@x.com", password="Str0ng-Pass!42")
        assessment = Assessment.objects.first()
        attempt = AssessmentAttempt.objects.create(
            user=user, assessment=assessment, status="completed", percentage=50
        )
        question = assessment.questions.first()
        AssessmentAnswer.objects.create(
            attempt=attempt, question=question, selected_answer=question.options[0]
        )

        self.seed()

        self.assertTrue(AssessmentAttempt.objects.filter(pk=attempt.pk).exists())
        self.assertEqual(AssessmentAnswer.objects.count(), 1)


class PracticeTestCase(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(username="alice", email="a@x.com", password="Str0ng-Pass!42")
        self.other = User.objects.create_user(username="bob", email="b@x.com", password="Str0ng-Pass!42")
        self.client.force_authenticate(self.user)

        self.python = Assessment.objects.create(
            title="Python Quiz", skill="Python", category="Python",
            difficulty="easy", duration_minutes=10,
        )
        self.sql = Assessment.objects.create(
            title="SQL Quiz", skill="SQL", category="SQL and DBMS",
            difficulty="medium", duration_minutes=10,
        )
        self.questions = [
            self.question(self.python, 1, "Lists", "Q1?", ["a", "b"], "a"),
            self.question(self.python, 2, "Lists", "Q2?", ["a", "b"], "b"),
            self.question(self.python, 3, "Strings", "Q3?", ["a", "b"], "a"),
            self.question(self.python, 4, "Strings", "Q4?", ["a", "b"], "b"),
        ]
        self.question(self.sql, 1, "Joins", "S1?", ["a", "b"], "a")

    @staticmethod
    def question(assessment, order, topic, text, options, correct, difficulty="medium"):
        return Question.objects.create(
            assessment=assessment, order=order, topic=topic, question_text=text,
            difficulty=difficulty,
            options=options, correct_answer=correct, explanation=f"Because {correct}.",
        )

    def start(self, assessment=None):
        return self.client.post(f"{BASE}{(assessment or self.python).pk}/start/")

    def submit(self, attempt_id, answers):
        return self.client.post(
            f"{BASE}attempts/{attempt_id}/submit/", {"answers": answers}, format="json"
        )

    def answers(self, *choices):
        return [
            {"question_id": question.id, "selected_answer": choice}
            for question, choice in zip(self.questions, choices)
        ]

    def move_start_back(self, attempt_id, seconds):
        AssessmentAttempt.objects.filter(pk=attempt_id).update(
            started_at=timezone.now() - timedelta(seconds=seconds)
        )


class ListTests(PracticeTestCase):

    def test_list_shows_difficulty_and_counts(self):
        results = self.client.get(BASE).data
        by_title = {row["title"]: row for row in results}

        self.assertEqual(by_title["Python Quiz"]["difficulty"], "easy")
        self.assertEqual(by_title["Python Quiz"]["question_count"], 4)
        self.assertEqual(
            by_title["Python Quiz"]["difficulty_counts"],
            {"easy": 0, "medium": 4, "hard": 0},
        )
        self.assertEqual(by_title["Python Quiz"]["difficulty_levels"], ["medium"])
        self.assertEqual(by_title["Python Quiz"]["my_attempts"], 0)
        self.assertIsNone(by_title["Python Quiz"]["my_best_percentage"])

    def test_filters_by_category_and_difficulty(self):
        by_category = self.client.get(BASE, {"category": "SQL and DBMS"}).data
        by_difficulty = self.client.get(BASE, {"difficulty": "easy"}).data

        self.assertEqual([row["title"] for row in by_category], ["SQL Quiz"])
        self.assertEqual([row["title"] for row in by_difficulty], ["Python Quiz"])

    def test_my_best_score_counts_only_my_completed_attempts(self):
        for user, percentage in ((self.user, 50), (self.user, 75), (self.other, 100)):
            AssessmentAttempt.objects.create(
                user=user, assessment=self.python, status="completed", percentage=percentage
            )
        AssessmentAttempt.objects.create(
            user=self.user, assessment=self.python, status="in_progress", percentage=0
        )

        row = next(r for r in self.client.get(BASE).data if r["title"] == "Python Quiz")

        self.assertEqual(row["my_attempts"], 2)
        self.assertEqual(row["my_best_percentage"], 75.0)

    def test_questions_never_reveal_answers(self):
        data = self.start().data

        for question in data["questions"]:
            self.assertNotIn("correct_answer", question)
            self.assertNotIn("explanation", question)

    def test_requires_login(self):
        self.client.force_authenticate(None)

        self.assertEqual(self.client.get(BASE).status_code, 401)
        self.assertEqual(self.client.get(BASE + "performance/").status_code, 401)


class StartAndResumeTests(PracticeTestCase):

    def test_start_returns_the_clock(self):
        response = self.start()

        self.assertEqual(response.status_code, 201)
        self.assertFalse(response.data["resumed"])
        self.assertLessEqual(response.data["remaining_seconds"], 600)
        self.assertGreater(response.data["remaining_seconds"], 590)

    def test_starting_again_resumes_the_same_attempt(self):
        first = self.start().data
        self.move_start_back(first["attempt_id"], 120)

        second = self.start()

        self.assertEqual(second.status_code, 200)
        self.assertTrue(second.data["resumed"])
        self.assertEqual(second.data["attempt_id"], first["attempt_id"])
        self.assertLess(second.data["remaining_seconds"], 490)
        self.assertEqual(AssessmentAttempt.objects.count(), 1)

    def test_an_abandoned_attempt_expires_and_a_fresh_one_starts(self):
        first = self.start().data
        self.move_start_back(first["attempt_id"], 600 + SUBMIT_GRACE_SECONDS + 5)

        second = self.start()

        self.assertEqual(second.status_code, 201)
        self.assertNotEqual(second.data["attempt_id"], first["attempt_id"])
        self.assertEqual(
            AssessmentAttempt.objects.get(pk=first["attempt_id"]).status, "expired"
        )

    def test_different_users_do_not_share_attempts(self):
        mine = self.start().data["attempt_id"]
        self.client.force_authenticate(self.other)

        theirs = self.start().data["attempt_id"]

        self.assertNotEqual(mine, theirs)


class SubmitTests(PracticeTestCase):

    def test_partial_answers_are_scored_and_unanswered_count_as_wrong(self):
        attempt_id = self.start().data["attempt_id"]

        response = self.submit(attempt_id, self.answers("a", "b")[:2])

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["score"], 2)
        self.assertEqual(response.data["total_points"], 4)
        self.assertEqual(float(response.data["percentage"]), 50.0)
        self.assertEqual(response.data["correct_count"], 2)
        self.assertEqual(response.data["unanswered_count"], 2)
        self.assertEqual(response.data["question_count"], 4)

    def test_submitting_nothing_gives_zero(self):
        attempt_id = self.start().data["attempt_id"]

        response = self.submit(attempt_id, [])

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["score"], 0)
        self.assertEqual(response.data["unanswered_count"], 4)

    def test_review_lists_every_question_with_the_answer_and_explanation(self):
        attempt_id = self.start().data["attempt_id"]

        review = self.submit(attempt_id, self.answers("a", "a")[:2]).data["review"]

        self.assertEqual([item["order"] for item in review], [1, 2, 3, 4])
        self.assertTrue(review[0]["is_correct"])
        self.assertFalse(review[1]["is_correct"])
        self.assertEqual(review[1]["selected_answer"], "a")
        self.assertEqual(review[1]["correct_answer"], "b")
        self.assertFalse(review[2]["answered"])
        self.assertEqual(review[2]["selected_answer"], "")
        self.assertEqual(review[2]["explanation"], "Because a.")

    def test_topic_breakdown_puts_the_weakest_topic_first(self):
        attempt_id = self.start().data["attempt_id"]

        breakdown = self.submit(attempt_id, self.answers("a", "b")[:2]).data["topic_breakdown"]

        self.assertEqual(breakdown[0], {"topic": "Strings", "correct": 0, "total": 2, "percentage": 0.0})
        self.assertEqual(breakdown[1], {"topic": "Lists", "correct": 2, "total": 2, "percentage": 100.0})

    def test_a_submission_just_after_the_deadline_is_accepted(self):
        attempt_id = self.start().data["attempt_id"]
        self.move_start_back(attempt_id, 600 + SUBMIT_GRACE_SECONDS - 10)

        response = self.submit(attempt_id, self.answers("a")[:1])

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["score"], 1)

    def test_a_late_submission_expires_the_attempt_and_records_nothing(self):
        attempt_id = self.start().data["attempt_id"]
        self.move_start_back(attempt_id, 600 + SUBMIT_GRACE_SECONDS + 10)

        response = self.submit(attempt_id, self.answers("a")[:1])

        self.assertEqual(response.status_code, 400)
        self.assertEqual(AssessmentAttempt.objects.get(pk=attempt_id).status, "expired")
        self.assertEqual(AssessmentAnswer.objects.count(), 0)

    def test_an_attempt_cannot_be_submitted_twice(self):
        attempt_id = self.start().data["attempt_id"]
        self.submit(attempt_id, [])

        self.assertEqual(self.submit(attempt_id, []).status_code, 400)

    def test_a_finished_attempt_is_not_resumed(self):
        attempt_id = self.start().data["attempt_id"]
        self.submit(attempt_id, [])

        again = self.start()

        self.assertEqual(again.status_code, 201)
        self.assertNotEqual(again.data["attempt_id"], attempt_id)

    def test_result_endpoint_has_the_same_report(self):
        attempt_id = self.start().data["attempt_id"]
        self.submit(attempt_id, self.answers("a", "b", "a", "b"))

        result = self.client.get(f"{BASE}attempts/{attempt_id}/result/").data

        self.assertEqual(float(result["percentage"]), 100.0)
        self.assertEqual(len(result["review"]), 4)
        self.assertGreaterEqual(result["time_taken_seconds"], 0)
        self.assertEqual(result["duration_minutes"], 10)

    def test_other_users_cannot_read_a_result(self):
        attempt_id = self.start().data["attempt_id"]
        self.submit(attempt_id, [])
        self.client.force_authenticate(self.other)

        self.assertEqual(self.client.get(f"{BASE}attempts/{attempt_id}/result/").status_code, 404)

    def test_an_in_progress_attempt_has_no_result_yet(self):
        attempt_id = self.start().data["attempt_id"]

        self.assertEqual(self.client.get(f"{BASE}attempts/{attempt_id}/result/").status_code, 404)


class DifficultyMixTests(PracticeTestCase):

    def setUp(self):
        super().setUp()

        self.mixed = Assessment.objects.create(
            title="Mixed Quiz",
            skill="Python",
            category="Python",
            difficulty="medium",
            duration_minutes=20,
        )

        for order in range(1, 31):
            if order <= 10:
                level = "easy"
            elif order <= 20:
                level = "medium"
            else:
                level = "hard"

            self.question(
                self.mixed,
                order,
                "Mixed topics",
                f"Mixed question {order}?",
                ["a", "b"],
                "a",
                difficulty=level,
            )

    def test_an_attempt_includes_easy_medium_and_hard_questions(self):
        data = self.start(self.mixed).data
        levels = [question["difficulty"] for question in data["questions"]]
        counts = collections.Counter(levels)

        self.assertEqual(len(levels), PRACTICE_QUESTION_COUNT)
        self.assertEqual(set(levels), {"easy", "medium", "hard"})
        self.assertGreaterEqual(min(counts.values()), 8)

    def test_result_review_keeps_each_question_difficulty(self):
        attempt = self.start(self.mixed).data
        review = self.submit(attempt["attempt_id"], []).data["review"]

        self.assertEqual(
            {item["difficulty"] for item in review},
            {"easy", "medium", "hard"},
        )


class LevelSelectionTests(PracticeTestCase):

    def setUp(self):
        super().setUp()

        self.leveled = Assessment.objects.create(
            title="Leveled Quiz",
            skill="Python",
            category="Python",
            difficulty="medium",
            duration_minutes=20,
        )

        order = 1
        for level in ("easy", "medium", "hard"):
            for _ in range(PRACTICE_QUESTION_COUNT * 2):
                self.question(
                    self.leveled,
                    order,
                    "Level topic",
                    f"{level} question {order}?",
                    ["a", "b"],
                    "a",
                    difficulty=level,
                )
                order += 1

    def start_level(self, level):
        return self.client.post(
            f"{BASE}{self.leveled.pk}/start/", {"difficulty": level}
        )

    def test_start_selects_25_questions_of_the_requested_level(self):
        for level in ("easy", "medium", "hard"):
            with self.subTest(level=level):
                response = self.start_level(level)

                self.assertEqual(response.status_code, 201)
                self.assertEqual(len(response.data["questions"]), 25)
                self.assertEqual(response.data["difficulty"], level)
                self.assertEqual(
                    {question["difficulty"] for question in response.data["questions"]},
                    {level},
                )
                self.assertEqual(
                    len({question["id"] for question in response.data["questions"]}),
                    25,
                )
                self.assertEqual(
                    AssessmentAttempt.objects.get(pk=response.data["attempt_id"]).difficulty,
                    level,
                )

    def test_retaking_a_level_gives_a_completely_fresh_set(self):
        for level in ("easy", "medium", "hard"):
            with self.subTest(level=level):
                first = self.start_level(level)
                self.assertEqual(first.status_code, 201)
                self.submit(first.data["attempt_id"], [])

                second = self.start_level(level)
                self.assertEqual(second.status_code, 201)

                first_ids = {question["id"] for question in first.data["questions"]}
                second_ids = {question["id"] for question in second.data["questions"]}

                self.assertEqual(len(second_ids), 25)
                self.assertEqual(first_ids & second_ids, set())
                self.assertEqual(
                    {question["difficulty"] for question in second.data["questions"]},
                    {level},
                )

    def test_invalid_difficulty_is_rejected(self):
        response = self.start_level("impossible")

        self.assertEqual(response.status_code, 400)
        self.assertIn("difficulty", response.data)
        self.assertEqual(AssessmentAttempt.objects.filter(assessment=self.leveled).count(), 0)

    def test_resuming_the_same_level_returns_the_existing_attempt(self):
        first = self.start_level("easy").data
        second = self.start_level("easy")

        self.assertEqual(second.status_code, 200)
        self.assertTrue(second.data["resumed"])
        self.assertEqual(second.data["attempt_id"], first["attempt_id"])
        self.assertEqual(
            [question["id"] for question in second.data["questions"]],
            [question["id"] for question in first["questions"]],
        )

    def test_starting_a_different_level_expires_the_old_in_progress_attempt(self):
        first = self.start_level("easy").data
        second = self.start_level("hard")

        self.assertEqual(second.status_code, 201)
        self.assertNotEqual(second.data["attempt_id"], first["attempt_id"])
        self.assertEqual(
            AssessmentAttempt.objects.get(pk=first["attempt_id"]).status, "expired"
        )
        self.assertEqual(
            {question["difficulty"] for question in second.data["questions"]},
            {"hard"},
        )

    def test_starting_a_mixed_test_expires_an_in_progress_level_attempt(self):
        first = self.start_level("easy").data

        second = self.start(self.leveled)

        self.assertEqual(second.status_code, 201)
        self.assertNotEqual(second.data["attempt_id"], first["attempt_id"])
        self.assertEqual(second.data["difficulty"], "")
        self.assertEqual(
            AssessmentAttempt.objects.get(pk=first["attempt_id"]).status, "expired"
        )

    def test_level_with_no_questions_is_rejected(self):
        assessment = Assessment.objects.create(
            title="Empty Level Quiz", skill="Python", category="Python",
            difficulty="easy", duration_minutes=10,
        )
        self.question(assessment, 1, "Lists", "Only medium?", ["a", "b"], "a", difficulty="medium")

        response = self.client.post(
            f"{BASE}{assessment.pk}/start/", {"difficulty": "easy"}
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(AssessmentAttempt.objects.filter(assessment=assessment).count(), 0)

    def test_result_reports_the_attempt_level(self):
        attempt_id = self.start_level("medium").data["attempt_id"]

        result = self.submit(attempt_id, []).data

        self.assertEqual(result["difficulty"], "medium")
        self.assertEqual(
            {item["difficulty"] for item in result["review"]}, {"medium"}
        )


class FreshQuestionSetTests(PracticeTestCase):

    def setUp(self):
        super().setUp()

        for order in range(5, 31):
            self.question(
                self.python,
                order,
                "Lists",
                f"Extra question {order}?",
                ["a", "b"],
                "a",
            )

    def test_start_draws_25_questions_in_a_new_order(self):
        response = self.start()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.data["questions"]), 25)

        ids = [question["id"] for question in response.data["questions"]]
        self.assertEqual(len(set(ids)), 25)
        self.assertEqual(
            [question["order"] for question in response.data["questions"]],
            list(range(1, 26)),
        )

        attempt = AssessmentAttempt.objects.get(pk=response.data["attempt_id"])
        self.assertEqual(attempt.question_ids, ids)
        self.assertEqual(attempt.total_points, 25)

        review = self.submit(response.data["attempt_id"], []).data["review"]
        self.assertEqual([item["order"] for item in review], list(range(1, 26)))
        self.assertEqual([item["question_id"] for item in review], ids)

    def test_list_shows_the_attempt_size_not_the_whole_bank(self):
        row = next(
            item for item in self.client.get(BASE).data
            if item["title"] == "Python Quiz"
        )

        self.assertEqual(row["question_count"], PRACTICE_QUESTION_COUNT)

    def test_retaking_draws_a_different_set(self):
        first = self.start().data
        self.submit(first["attempt_id"], [])
        second = self.start().data

        first_ids = {question["id"] for question in first["questions"]}
        second_ids = {question["id"] for question in second["questions"]}

        self.assertEqual(len(second_ids), 25)
        self.assertNotEqual(first_ids, second_ids)

    def test_resumed_attempt_keeps_the_same_questions_and_order(self):
        first = self.start().data
        second = self.start()

        self.assertEqual(second.status_code, 200)
        self.assertTrue(second.data["resumed"])
        self.assertEqual(
            [question["id"] for question in first["questions"]],
            [question["id"] for question in second.data["questions"]],
        )

    def test_submitting_a_question_outside_the_attempt_is_rejected(self):
        attempt = self.start().data
        chosen_ids = {question["id"] for question in attempt["questions"]}
        outside = (
            Question.objects
            .filter(assessment=self.python)
            .exclude(id__in=chosen_ids)
            .first()
        )

        self.assertIsNotNone(outside)

        response = self.submit(
            attempt["attempt_id"],
            [{"question_id": outside.id, "selected_answer": outside.options[0]}],
        )

        self.assertEqual(response.status_code, 400)


class PerformanceTests(PracticeTestCase):

    def finish(self, assessment, choices):
        attempt_id = self.start(assessment).data["attempt_id"]
        self.submit(attempt_id, choices)
        return attempt_id

    def test_empty_when_nothing_has_been_taken(self):
        data = self.client.get(BASE + "performance/").data

        self.assertEqual(data["attempts_completed"], 0)
        self.assertIsNone(data["average_percentage"])
        self.assertEqual(data["topics"], [])
        self.assertEqual(data["recent"], [])

    def test_topics_combine_attempts_and_count_unanswered_as_wrong(self):
        self.finish(self.python, self.answers("a", "b", "a", "b"))   # 4/4
        self.finish(self.python, self.answers("a", "b")[:2])         # 2/4, Strings unanswered

        data = self.client.get(BASE + "performance/").data
        topics = {row["topic"]: row for row in data["topics"]}

        self.assertEqual(topics["Lists"]["percentage"], 100.0)
        self.assertEqual(topics["Strings"]["correct"], 2)
        self.assertEqual(topics["Strings"]["total"], 4)
        self.assertEqual(topics["Strings"]["percentage"], 50.0)
        self.assertEqual(data["topics"][0]["topic"], "Strings")

    def test_overall_numbers_and_per_test_summary(self):
        self.finish(self.python, self.answers("a", "b", "a", "b"))
        self.finish(self.python, self.answers("a", "b")[:2])

        data = self.client.get(BASE + "performance/").data

        self.assertEqual(data["attempts_completed"], 2)
        self.assertEqual(data["average_percentage"], 75.0)
        self.assertEqual(data["best_percentage"], 100.0)
        self.assertEqual(len(data["tests"]), 1)
        self.assertEqual(data["tests"][0]["attempts"], 2)
        self.assertEqual(data["tests"][0]["best_percentage"], 100.0)
        self.assertEqual(len(data["recent"]), 2)

    def test_other_users_data_is_never_included(self):
        self.client.force_authenticate(self.other)
        self.finish(self.python, self.answers("a", "b", "a", "b"))
        self.client.force_authenticate(self.user)

        self.assertEqual(self.client.get(BASE + "performance/").data["attempts_completed"], 0)

    def test_expired_attempts_are_not_counted(self):
        attempt_id = self.start().data["attempt_id"]
        self.move_start_back(attempt_id, 600 + SUBMIT_GRACE_SECONDS + 10)
        self.submit(attempt_id, [])

        self.assertEqual(self.client.get(BASE + "performance/").data["attempts_completed"], 0)
