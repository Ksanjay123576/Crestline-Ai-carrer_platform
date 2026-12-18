from django.test import TestCase

# Create your tests here.

from decimal import Decimal

from django.urls import reverse
from rest_framework.test import APITestCase

from .models import Job


class JobAPITests(APITestCase):

    def setUp(self):
        self.job1 = Job.objects.create(
            source="adzuna",
            external_id="test-001",
            title="Python Developer",
            company_name="ABC Technologies",
            location="Hyderabad",
            description="Python Django REST API development",
            apply_url="https://example.com/job1",
            salary_min=Decimal("300000"),
            salary_max=Decimal("600000"),
        )

        self.job2 = Job.objects.create(
            source="jooble",
            external_id="test-002",
            title="Java Developer",
            company_name="XYZ Technologies",
            location="Bangalore",
            description="Java backend development",
            apply_url="https://example.com/job2",
            salary_min=None,
            salary_max=None,
        )

    def test_job_list(self):
        response = self.client.get(reverse("job-list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)

    def test_search_python_jobs(self):
        response = self.client.get(
            reverse("job-list"),
            {"search": "Python"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    def test_filter_by_source(self):
        response = self.client.get(
            reverse("job-list"),
            {"source": "adzuna"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    def test_filter_by_jobicy_source(self):
        Job.objects.create(
            source="jobicy",
            external_id="test-003",
            title="Django Developer",
            company_name="Jobicy Co",
            location="Remote",
            description="Python Django remote role",
            apply_url="https://jobicy.com/jobs/test-003",
        )

        response = self.client.get(
            reverse("job-list"),
            {"source": "jobicy"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["title"], "Django Developer"
        )

    def test_filter_by_location(self):
        response = self.client.get(
            reverse("job-list"),
            {"location": "Hyderabad"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    def test_salary_filter(self):
        response = self.client.get(
            reverse("job-list"),
            {
                "min_salary": "300000",
                "max_salary": "600000",
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    def test_job_detail(self):
        response = self.client.get(
            reverse("job-detail", kwargs={"pk": self.job1.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "Python Developer")


class JobDetailVisibilityTests(APITestCase):

    def make_job(self, external_id, posted_days_ago, is_active=True):
        from datetime import timedelta
        from django.utils import timezone

        return Job.objects.create(
            source="adzuna",
            external_id=external_id,
            title="Python Developer",
            company_name="ABC Technologies",
            location="Chennai",
            description="Python Django",
            apply_url="https://example.com/job",
            posted_at=timezone.now() - timedelta(days=posted_days_ago),
            is_active=is_active,
        )

    def test_recent_job_detail_is_public(self):
        job = self.make_job("recent", posted_days_ago=5)

        response = self.client.get(reverse("job-detail", args=[job.pk]))

        self.assertEqual(response.status_code, 200)

    def test_stale_job_detail_returns_404(self):
        job = self.make_job("stale", posted_days_ago=90)

        response = self.client.get(reverse("job-detail", args=[job.pk]))

        self.assertEqual(response.status_code, 404)

    def test_inactive_job_detail_returns_404(self):
        job = self.make_job("inactive", posted_days_ago=1, is_active=False)

        response = self.client.get(reverse("job-detail", args=[job.pk]))

        self.assertEqual(response.status_code, 404)


class JobListOrderingTests(APITestCase):

    def make_job(self, external_id, posted_days_ago):
        from datetime import timedelta
        from django.utils import timezone

        return Job.objects.create(
            source="jooble",
            external_id=external_id,
            title=f"Job {external_id}",
            apply_url="https://example.com/job",
            posted_at=timezone.now() - timedelta(days=posted_days_ago),
        )

    def test_default_order_is_newest_posted_first(self):
        # Saved first but posted recently; saved last but posted long ago.
        recent = self.make_job("recent", posted_days_ago=2)
        older = self.make_job("older", posted_days_ago=30)

        response = self.client.get(reverse("job-list"))

        ids = [item["id"] for item in response.data["results"]]
        self.assertEqual(ids, [recent.pk, older.pk])

