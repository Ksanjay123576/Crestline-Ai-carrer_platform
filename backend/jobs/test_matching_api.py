from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from jobs.models import Job
from resumes.models import Resume

User = get_user_model()


class MatchAPITestCase(APITestCase):

    def setUp(self):
        self.alice = User.objects.create_user(
            username="alice", email="a@example.com", password="Str0ng-Pass!42"
        )
        self.bob = User.objects.create_user(
            username="bob", email="b@example.com", password="Str0ng-Pass!42"
        )
        self.client.force_authenticate(self.alice)

        self.job = Job.objects.create(
            source="jooble", external_id="1", title="Python Developer",
            description="Django, MySQL and Git. Docker is a plus.",
            apply_url="https://example.com/1", experience_level="entry",
        )

    def make_resume(self, user, skills, primary=True, name="cv"):
        return Resume.objects.create(
            user=user, title=name, file=f"resumes/{user.id}/{name}.pdf",
            extracted_skills=skills, is_primary=primary,
        )


class JobMatchTests(MatchAPITestCase):

    def url(self, job=None):
        return reverse("job-match", args=[(job or self.job).pk])

    def test_requires_login(self):
        self.client.force_authenticate(None)

        self.assertEqual(self.client.get(self.url()).status_code, 401)

    def test_user_without_resume_gets_clear_error(self):
        response = self.client.get(self.url())

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "no_resume")

    def test_scores_with_primary_resume_by_default(self):
        self.make_resume(self.alice, ["Python", "Django", "Git"], primary=True)
        self.make_resume(self.alice, [], primary=False, name="other")

        response = self.client.get(self.url())

        self.assertEqual(response.status_code, 200)
        self.assertGreater(response.data["score"], 70)
        self.assertEqual(response.data["job_id"], self.job.pk)
        self.assertTrue(response.data["based_on_preview"])
        self.assertIn("disclaimer", response.data)

    def test_can_choose_one_of_your_resumes(self):
        self.make_resume(self.alice, ["Python", "Django", "Git"], primary=True)
        weak = self.make_resume(self.alice, [], primary=False, name="weak")

        response = self.client.get(self.url(), {"resume": weak.pk})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["resume_id"], weak.pk)
        self.assertLess(response.data["score"], 50)

    def test_cannot_score_with_another_users_resume(self):
        theirs = self.make_resume(self.bob, ["Python"], name="theirs")

        response = self.client.get(self.url(), {"resume": theirs.pk})

        self.assertEqual(response.status_code, 404)

    def test_experience_level_changes_the_score(self):
        self.make_resume(self.alice, ["Python", "Django", "MySQL", "Git"])

        fresher = self.client.get(self.url(), {"experience_level": "fresher"})
        senior = self.client.get(self.url(), {"experience_level": "senior"})

        self.assertEqual(fresher.status_code, 200)
        self.assertEqual(senior.data["experience"]["your_level"], "senior")
        self.assertNotEqual(fresher.data["score"], senior.data["score"])

    def test_invalid_experience_level_is_rejected(self):
        self.make_resume(self.alice, ["Python"])

        response = self.client.get(self.url(), {"experience_level": "wizard"})

        self.assertEqual(response.status_code, 400)

    def test_invalid_resume_id_is_rejected(self):
        self.make_resume(self.alice, ["Python"])

        response = self.client.get(self.url(), {"resume": "abc"})

        self.assertEqual(response.status_code, 400)

    def test_inactive_job_returns_404(self):
        self.make_resume(self.alice, ["Python"])
        self.job.is_active = False
        self.job.save()

        self.assertEqual(self.client.get(self.url()).status_code, 404)

    def test_missing_skills_come_with_recommendations(self):
        self.make_resume(self.alice, ["Python"])

        response = self.client.get(self.url())

        missing = [item["skill"] for item in response.data["missing_skills"]]
        self.assertIn("Django", missing)
        recommended = [item["skill"] for item in response.data["recommendations"]]
        self.assertEqual(missing, recommended)


class ProfileLevelTests(MatchAPITestCase):

    def test_match_uses_the_experience_level_from_the_profile(self):
        self.make_resume(self.alice, ["Python", "Django", "MySQL", "Git"])
        self.alice.experience_level = "senior"
        self.alice.save()

        response = self.client.get(reverse("job-match", args=[self.job.pk]))

        self.assertEqual(response.data["experience"]["your_level"], "senior")

    def test_query_parameter_overrides_the_profile(self):
        self.make_resume(self.alice, ["Python"])
        self.alice.experience_level = "senior"
        self.alice.save()

        response = self.client.get(
            reverse("job-match", args=[self.job.pk]), {"experience_level": "fresher"}
        )

        self.assertEqual(response.data["experience"]["your_level"], "fresher")


class JobMatchListTests(MatchAPITestCase):

    def setUp(self):
        super().setUp()
        self.second = Job.objects.create(
            source="adzuna", external_id="2", title="Data Analyst",
            description="Excel and SQL.", apply_url="https://example.com/2",
        )
        self.make_resume(self.alice, ["Python", "Django", "MySQL"])

    def get(self, ids):
        return self.client.get(reverse("job-match-list"), {"ids": ids})

    def test_requires_login(self):
        self.client.force_authenticate(None)

        self.assertEqual(self.get("1").status_code, 401)

    def test_returns_a_short_score_per_job(self):
        response = self.get(f"{self.job.pk},{self.second.pk}")

        self.assertEqual(response.status_code, 200)
        by_job = {row["job_id"]: row for row in response.data["results"]}
        self.assertEqual(set(by_job), {self.job.pk, self.second.pk})
        self.assertEqual(set(by_job[self.job.pk]), {"job_id", "score", "confidence"})

    def test_unknown_and_inactive_jobs_are_left_out(self):
        self.second.is_active = False
        self.second.save()

        response = self.get(f"{self.job.pk},{self.second.pk},99999")

        self.assertEqual([r["job_id"] for r in response.data["results"]], [self.job.pk])

    def test_bad_ids_are_rejected(self):
        for ids in ("", "abc", "1,x", "1;2"):
            with self.subTest(ids=ids):
                self.assertEqual(self.get(ids).status_code, 400)

    def test_too_many_ids_are_rejected(self):
        ids = ",".join(str(number) for number in range(1, 52))

        self.assertEqual(self.get(ids).status_code, 400)

    def test_no_resume_gives_clear_error(self):
        Resume.objects.all().delete()

        response = self.get(str(self.job.pk))

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "no_resume")
