from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from jobs.models import Job

from .models import Application

User = get_user_model()

URL = "/api/applications/"


class TrackerTestCase(APITestCase):

    def setUp(self):
        self.alice = User.objects.create_user(
            username="alice", email="a@example.com", password="Str0ng-Pass!42"
        )
        self.bob = User.objects.create_user(
            username="bob", email="b@example.com", password="Str0ng-Pass!42"
        )
        self.client.force_authenticate(self.alice)

        self.job = self.make_job("1", "Python Developer", "Acme", "Chennai")
        self.job2 = self.make_job("2", "Support Engineer", "Beta", "Pune")

    @staticmethod
    def make_job(external_id, title, company, location):
        return Job.objects.create(
            source="jooble", external_id=external_id, title=title,
            company_name=company, location=location,
            apply_url=f"https://example.com/{external_id}",
            salary_min=300000, salary_max=500000, experience_level="fresher",
        )

    def track(self, **data):
        return self.client.post(URL, data, format="json")


class DuplicateRuleTests(TrackerTestCase):

    def test_same_job_cannot_be_tracked_twice(self):
        self.assertEqual(self.track(job=self.job.pk).status_code, 201)

        response = self.track(job=self.job.pk)

        self.assertEqual(response.status_code, 400)
        self.assertIn("already tracking", str(response.data["job"]))
        self.assertEqual(Application.objects.filter(user=self.alice).count(), 1)

    def test_two_users_can_track_the_same_job(self):
        self.track(job=self.job.pk)
        self.client.force_authenticate(self.bob)

        self.assertEqual(self.track(job=self.job.pk).status_code, 201)

    def test_external_applications_are_not_limited(self):
        for _ in range(2):
            response = self.track(company_name="Zoho", job_title="Support")
            self.assertEqual(response.status_code, 201)

    def test_moving_an_application_to_a_tracked_job_is_rejected(self):
        first = self.track(job=self.job.pk).data["id"]
        self.track(job=self.job2.pk)

        response = self.client.patch(f"{URL}{first}/", {"job": self.job2.pk}, format="json")

        self.assertEqual(response.status_code, 400)

    def test_resaving_the_same_application_is_allowed(self):
        first = self.track(job=self.job.pk).data["id"]

        response = self.client.patch(f"{URL}{first}/", {"job": self.job.pk, "notes": "x"}, format="json")

        self.assertEqual(response.status_code, 200)


class StatusTests(TrackerTestCase):

    def test_all_required_statuses_are_accepted(self):
        for value in ("saved", "applied", "assessment", "interview",
                      "selected", "rejected", "withdrawn"):
            with self.subTest(status=value):
                response = self.track(
                    company_name="C", job_title=f"T {value}", status=value
                )
                self.assertEqual(response.status_code, 201)

    def test_old_offer_status_is_rejected(self):
        response = self.track(company_name="C", job_title="T", status="offer")

        self.assertEqual(response.status_code, 400)

    def test_applied_sets_todays_date(self):
        response = self.track(job=self.job.pk, status="applied")

        self.assertEqual(response.data["applied_date"], str(timezone.localdate()))

    def test_explicit_applied_date_is_kept(self):
        response = self.track(
            job=self.job.pk, status="applied", applied_date="2026-11-20"
        )

        self.assertEqual(response.data["applied_date"], "2026-11-20")

    def test_later_status_change_does_not_overwrite_applied_date(self):
        created = self.track(
            job=self.job.pk, status="applied", applied_date="2026-11-20"
        )

        response = self.client.patch(
            f"{URL}{created.data['id']}/", {"status": "interview"}, format="json"
        )

        self.assertEqual(response.data["applied_date"], "2026-11-20")

    def test_saved_to_applied_via_patch_sets_date(self):
        created = self.track(job=self.job.pk)

        response = self.client.patch(
            f"{URL}{created.data['id']}/", {"status": "applied"}, format="json"
        )

        self.assertEqual(response.data["applied_date"], str(timezone.localdate()))

    def test_history_records_each_change(self):
        created = self.track(job=self.job.pk)
        self.client.patch(f"{URL}{created.data['id']}/", {"status": "applied"}, format="json")
        response = self.client.patch(
            f"{URL}{created.data['id']}/", {"status": "interview"}, format="json"
        )

        moves = [(h["previous_status"], h["new_status"]) for h in response.data["status_history"]]
        self.assertEqual(
            sorted(moves),
            sorted([("", "saved"), ("saved", "applied"), ("applied", "interview")]),
        )


class FieldTests(TrackerTestCase):

    def test_linked_job_copies_details_and_exposes_job_details(self):
        response = self.track(job=self.job.pk)

        self.assertEqual(response.data["job_title"], "Python Developer")
        self.assertEqual(response.data["company_name"], "Acme")
        self.assertEqual(response.data["job_url"], "https://example.com/1")
        self.assertEqual(response.data["job_details"]["location"], "Chennai")
        self.assertEqual(response.data["job_details"]["source"], "jooble")

    def test_external_application_has_no_job_details(self):
        response = self.track(company_name="Zoho", job_title="Support")

        self.assertIsNone(response.data["job_details"])

    def test_interview_date_and_follow_up_are_stored(self):
        when = (timezone.now() + timedelta(days=3)).replace(microsecond=0)

        response = self.track(
            company_name="Zoho", job_title="Support", status="interview",
            interview_date=when.isoformat(), next_follow_up=when.isoformat(),
        )

        self.assertEqual(response.status_code, 201)
        self.assertIsNotNone(response.data["interview_date"])
        self.assertIsNotNone(response.data["next_follow_up"])

    def test_only_http_links_are_allowed(self):
        for url in ("ftp://example.com/x", "javascript:alert(1)"):
            with self.subTest(url=url):
                response = self.track(company_name="C", job_title="T", job_url=url)
                self.assertEqual(response.status_code, 400)

    def test_requires_login(self):
        self.client.force_authenticate(None)

        self.assertEqual(self.client.get(URL).status_code, 401)
        self.assertEqual(self.client.get(URL + "stats/").status_code, 401)


class FilterSearchOrderTests(TrackerTestCase):

    def setUp(self):
        super().setUp()
        self.track(job=self.job.pk, status="applied")
        self.track(job=self.job2.pk, status="interview", notes="Call HR on Monday")
        self.track(company_name="Zoho", job_title="Tech Support", status="saved")
        self.client.force_authenticate(self.bob)
        self.track(company_name="Secret Corp", job_title="Spy", status="applied")
        self.client.force_authenticate(self.alice)

    def titles(self, **params):
        response = self.client.get(URL, params)
        self.assertEqual(response.status_code, 200)
        return sorted(item["job_title"] for item in response.data)

    def test_only_own_applications_are_listed(self):
        self.assertNotIn("Spy", self.titles())
        self.assertEqual(len(self.titles()), 3)

    def test_filter_by_one_status(self):
        self.assertEqual(self.titles(status="applied"), ["Python Developer"])

    def test_filter_by_several_statuses(self):
        self.assertEqual(
            self.titles(status="applied,interview"),
            ["Python Developer", "Support Engineer"],
        )

    def test_invalid_status_filter_is_rejected(self):
        self.assertEqual(self.client.get(URL, {"status": "offer"}).status_code, 400)

    def test_filter_by_job_and_jobs(self):
        self.assertEqual(self.titles(job=self.job.pk), ["Python Developer"])
        self.assertEqual(
            self.titles(jobs=f"{self.job.pk},{self.job2.pk}"),
            ["Python Developer", "Support Engineer"],
        )

    def test_bad_job_ids_are_rejected(self):
        self.assertEqual(self.client.get(URL, {"jobs": "1,x"}).status_code, 400)

    def test_search_matches_company_title_and_notes(self):
        self.assertEqual(self.titles(search="zoho"), ["Tech Support"])
        self.assertEqual(self.titles(search="python"), ["Python Developer"])
        self.assertEqual(self.titles(search="monday"), ["Support Engineer"])

    def test_ordering_by_company(self):
        response = self.client.get(URL, {"ordering": "company_name"})

        companies = [item["company_name"] for item in response.data]
        self.assertEqual(companies, sorted(companies))

    def test_detail_still_works_when_list_filters_are_present(self):
        mine = Application.objects.filter(user=self.alice).first()

        response = self.client.get(f"{URL}{mine.pk}/", {"status": "nonsense"})

        self.assertEqual(response.status_code, 200)


class StatsTests(TrackerTestCase):

    def test_empty_stats(self):
        response = self.client.get(URL + "stats/")

        self.assertEqual(response.data["total"], 0)
        self.assertEqual(response.data["active"], 0)
        self.assertEqual(response.data["by_status"]["selected"], 0)
        self.assertEqual(response.data["upcoming_interviews"], [])

    def test_counts_by_status_and_active_total(self):
        self.track(company_name="A", job_title="1", status="applied")
        self.track(company_name="B", job_title="2", status="interview")
        self.track(company_name="C", job_title="3", status="assessment")
        self.track(company_name="D", job_title="4", status="saved")
        self.track(company_name="E", job_title="5", status="selected")

        data = self.client.get(URL + "stats/").data

        self.assertEqual(data["total"], 5)
        self.assertEqual(data["active"], 3)
        self.assertEqual(data["by_status"]["saved"], 1)
        self.assertEqual(data["by_status"]["selected"], 1)

    def test_upcoming_interviews_are_future_sorted_and_own(self):
        soon = timezone.now() + timedelta(days=2)
        later = timezone.now() + timedelta(days=9)
        past = timezone.now() - timedelta(days=2)

        self.track(company_name="Later", job_title="L", status="interview", interview_date=later.isoformat())
        self.track(company_name="Soon", job_title="S", status="interview", interview_date=soon.isoformat())
        self.track(company_name="Past", job_title="P", status="interview", interview_date=past.isoformat())
        self.client.force_authenticate(self.bob)
        self.track(company_name="Bobs", job_title="B", status="interview", interview_date=soon.isoformat())
        self.client.force_authenticate(self.alice)

        upcoming = self.client.get(URL + "stats/").data["upcoming_interviews"]

        self.assertEqual([item["company_name"] for item in upcoming], ["Soon", "Later"])

    def test_follow_ups_due_skip_finished_applications(self):
        due = (timezone.now() + timedelta(days=1)).isoformat()
        far = (timezone.now() + timedelta(days=30)).isoformat()

        self.track(company_name="Due", job_title="1", status="applied", next_follow_up=due)
        self.track(company_name="Far", job_title="2", status="applied", next_follow_up=far)
        self.track(company_name="Done", job_title="3", status="rejected", next_follow_up=due)

        due_list = self.client.get(URL + "stats/").data["follow_ups_due"]

        self.assertEqual([item["company_name"] for item in due_list], ["Due"])


class MigrationHelperTests(TrackerTestCase):

    def test_offer_rows_are_renamed_by_the_migration_function(self):
        import importlib

        from django.apps import apps

        migration = importlib.import_module(
            "applications.migrations.0003_tracker_rules"
        )
        application = Application.objects.create(
            user=self.alice, company_name="C", job_title="T", status="offer"
        )

        migration.offer_to_selected(apps, None)

        application.refresh_from_db()
        self.assertEqual(application.status, "selected")
