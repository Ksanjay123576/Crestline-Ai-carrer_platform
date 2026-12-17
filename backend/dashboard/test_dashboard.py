from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from applications.models import Application
from jobs.models import Job
from resumes.models import Resume

User = get_user_model()


class DashboardTestCase(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="alice", email="a@example.com", password="Str0ng-Pass!42"
        )
        self.client.force_authenticate(self.user)
        self.url = reverse("dashboard")

    def make_job(self, external_id, title, description, days_old=1, **extra):
        return Job.objects.create(
            source="jooble", external_id=external_id, title=title,
            description=description, apply_url=f"https://example.com/{external_id}",
            posted_at=timezone.now() - timedelta(days=days_old),
            experience_level="fresher", **extra,
        )

    def make_resume(self, skills, user=None):
        user = user or self.user
        return Resume.objects.create(
            user=user, title="cv", file=f"resumes/{user.id}/cv.pdf",
            extracted_skills=skills, is_primary=True,
        )

    def get(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        return response.data

    def action_keys(self, data):
        return [item["key"] for item in data["next_actions"]]


class BasicTests(DashboardTestCase):

    def test_requires_login(self):
        self.client.force_authenticate(None)

        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_brand_new_user_is_guided_to_upload_a_resume(self):
        data = self.get()

        self.assertTrue(data["needs_resume"])
        self.assertEqual(data["recommended_jobs"], [])
        self.assertEqual(data["applications"]["total"], 0)
        self.assertEqual(self.action_keys(data)[0], "upload_resume")

    def test_all_numbers_come_from_the_database(self):
        # With no data nothing is invented.
        data = self.get()

        self.assertEqual(data["resume"]["count"], 0)
        self.assertEqual(data["practice"]["assessments"]["attempts"], 0)
        self.assertIsNone(data["practice"]["assessments"]["average_score"])
        self.assertEqual(data["skill_gaps"]["skills"], [])


class ProfileCompletionTests(DashboardTestCase):

    def test_completion_grows_as_the_profile_is_filled(self):
        empty = self.get()["profile"]["completion"]

        self.user.first_name = "Alice"
        self.user.phone = "9876543210"
        self.user.location = "Chennai"
        self.user.save()
        partial = self.get()["profile"]["completion"]

        self.user.education = "B.Tech"
        self.user.target_roles = ["Support Engineer"]
        self.user.preferred_locations = ["Chennai"]
        self.user.save()
        self.make_resume(["Python"])
        full = self.get()["profile"]

        self.assertEqual(empty, 0)
        self.assertGreater(partial, empty)
        self.assertEqual(full["completion"], 100)
        self.assertEqual(full["missing"], [])

    def test_missing_items_are_listed(self):
        keys = [item["key"] for item in self.get()["profile"]["missing"]]

        self.assertIn("resume", keys)
        self.assertIn("education", keys)


class RecommendationTests(DashboardTestCase):

    def setUp(self):
        super().setUp()
        self.make_resume(["Python", "SQL", "Troubleshooting"])

    def titles(self, data):
        return [job["title"] for job in data["recommended_jobs"]]

    def test_best_matching_jobs_come_first(self):
        self.make_job("1", "Python Developer", "Python and SQL")
        self.make_job("2", "Chef", "Cooking")
        self.make_job("3", "Java Developer", "Java Spring Boot Hibernate")

        data = self.get()

        self.assertEqual(self.titles(data)[0], "Python Developer")
        scores = [job["score"] for job in data["recommended_jobs"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_jobs_without_comparable_skills_are_left_out(self):
        self.make_job("1", "Sales Executive", "Meet monthly targets.")

        self.assertEqual(self.get()["recommended_jobs"], [])

    def test_tracked_jobs_are_not_recommended_again(self):
        job = self.make_job("1", "Python Developer", "Python and SQL")
        Application.objects.create(user=self.user, job=job, company_name="C", job_title="T")

        self.assertEqual(self.get()["recommended_jobs"], [])

    def test_inactive_and_stale_jobs_are_left_out(self):
        self.make_job("1", "Python Developer", "Python and SQL", is_active=False)
        self.make_job("2", "Python Engineer", "Python and SQL", days_old=400)

        self.assertEqual(self.get()["recommended_jobs"], [])

    def test_at_most_five_jobs_are_returned(self):
        for number in range(8):
            self.make_job(str(number), f"Python Developer {number}", "Python and SQL")

        self.assertEqual(len(self.get()["recommended_jobs"]), 5)

    def test_other_users_data_does_not_leak(self):
        other = User.objects.create_user(username="bob", email="b@example.com", password="Str0ng-Pass!42")
        job = self.make_job("1", "Python Developer", "Python and SQL")
        Application.objects.create(user=other, job=job, company_name="C", job_title="T")

        self.assertEqual(self.titles(self.get()), ["Python Developer"])

    def test_target_roles_bring_matching_jobs_into_consideration(self):
        # More than 60 recent jobs would hide an older one without this.
        for number in range(65):
            self.make_job(f"r{number}", f"Python Developer {number}", "Python and SQL", days_old=1)
        self.make_job("old", "Technical Support Engineer", "Troubleshooting and SQL", days_old=50)
        self.user.target_roles = ["Technical Support Engineer"]
        self.user.save()

        titles = self.titles(self.get())

        self.assertIn("Technical Support Engineer", titles)

    def test_target_role_jobs_rank_first_even_with_a_lower_score(self):
        self.make_job("1", "Python Developer", "Python and SQL")
        self.make_job("2", "Technical Support Engineer", "Troubleshooting, Linux and Jira")
        self.user.target_roles = ["Technical Support Engineer"]
        self.user.save()

        data = self.get()

        self.assertEqual(self.titles(data)[0], "Technical Support Engineer")
        self.assertGreater(
            data["recommended_jobs"][1]["score"], data["recommended_jobs"][0]["score"]
        )

    def test_a_poor_target_role_match_does_not_jump_the_queue(self):
        self.make_job("1", "Python Developer", "Python and SQL")
        self.make_job("2", "Network Support Engineer", "Cisco CCNA firewall routing VPN Linux Jira AWS Docker")
        self.user.target_roles = ["Network Support Engineer"]
        self.user.save()

        data = self.get()

        self.assertEqual(self.titles(data)[0], "Python Developer")

    def test_experience_level_in_profile_changes_scores(self):
        self.make_job("1", "Python Developer", "Python and SQL")
        fresher = self.get()["recommended_jobs"][0]["score"]

        self.user.experience_level = "senior"
        self.user.save()
        senior = self.get()["recommended_jobs"][0]["score"]

        self.assertNotEqual(fresher, senior)


class SkillGapAndActionTests(DashboardTestCase):

    def test_skill_gaps_count_how_many_jobs_miss_each_skill(self):
        self.make_resume(["Python"])
        self.make_job("1", "Python Developer", "Python, Docker and AWS")
        self.make_job("2", "Python Engineer", "Python and Docker")

        gaps = self.get()["skill_gaps"]

        by_skill = {item["skill"]: item for item in gaps["skills"]}
        self.assertEqual(by_skill["Docker"]["jobs_count"], 2)
        self.assertEqual(by_skill["AWS"]["jobs_count"], 1)
        self.assertEqual(gaps["skills"][0]["skill"], "Docker")
        self.assertTrue(by_skill["Docker"]["topics"])

    def test_next_actions_reflect_the_users_situation(self):
        self.make_resume(["Python", "SQL"])
        self.make_job("1", "Python Developer", "Python and SQL")

        keys = self.action_keys(self.get())

        self.assertNotIn("upload_resume", keys)
        self.assertIn("review_matches", keys)

    def test_upcoming_interview_is_prioritised(self):
        self.make_resume(["Python"])
        Application.objects.create(
            user=self.user, company_name="Zoho", job_title="Support",
            status="interview", interview_date=timezone.now() + timedelta(days=2),
        )

        data = self.get()

        self.assertIn("prepare_interview", self.action_keys(data))
        self.assertEqual(len(data["applications"]["upcoming_interviews"]), 1)

    def test_old_saved_jobs_trigger_a_reminder(self):
        self.make_resume(["Python"])
        application = Application.objects.create(
            user=self.user, company_name="C", job_title="T", status="saved"
        )
        Application.objects.filter(pk=application.pk).update(
            created_at=timezone.now() - timedelta(days=10)
        )

        self.assertIn("apply_saved", self.action_keys(self.get()))

    def test_at_most_five_actions(self):
        self.assertLessEqual(len(self.get()["next_actions"]), 5)


class PracticeTests(DashboardTestCase):

    def test_assessment_and_interview_summaries(self):
        from assessments.models import Assessment, AssessmentAttempt
        from interviews.models import InterviewSession

        assessment = Assessment.objects.create(title="Python", skill="Python")
        for percentage in (60, 80):
            AssessmentAttempt.objects.create(
                user=self.user, assessment=assessment, status="completed",
                percentage=percentage,
            )
        AssessmentAttempt.objects.create(
            user=self.user, assessment=assessment, status="in_progress", percentage=0
        )
        InterviewSession.objects.create(
            user=self.user, job_role="Support", status="completed", overall_score=7.5
        )

        practice = self.get()["practice"]

        self.assertEqual(practice["assessments"]["attempts"], 2)
        self.assertEqual(practice["assessments"]["average_score"], 70.0)
        self.assertEqual(practice["assessments"]["best_score"], 80.0)
        self.assertEqual(practice["interviews"]["sessions"], 1)
        self.assertEqual(practice["interviews"]["average_score"], 7.5)


class PracticeSuggestionTests(DashboardTestCase):

    def test_a_user_who_never_practised_is_pointed_to_a_test(self):
        self.make_resume(["Python"])

        keys = self.action_keys(self.get())

        self.assertIn("take_practice_test", keys)

    def test_no_suggestion_without_a_resume_or_after_practising(self):
        self.assertNotIn("take_practice_test", self.action_keys(self.get()))

        from assessments.models import Assessment, AssessmentAttempt

        self.make_resume(["Python"])
        assessment = Assessment.objects.create(title="T", skill="Python")
        AssessmentAttempt.objects.create(
            user=self.user, assessment=assessment, status="completed", percentage=50
        )

        self.assertNotIn("take_practice_test", self.action_keys(self.get()))

