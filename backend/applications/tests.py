
from django.contrib.auth import get_user_model

from rest_framework import status
from rest_framework.test import APITestCase

from jobs.models import Job
from .models import Application, ApplicationStatusHistory


User = get_user_model()


class ApplicationAPITests(APITestCase):

    def setUp(self):

        self.user = User.objects.create_user(
            username="application_user",
            email="application@example.com",
            password="TestPassword@123"
        )

        self.other_user = User.objects.create_user(
            username="other_application_user",
            email="other@example.com",
            password="TestPassword@123"
        )

        self.client.force_authenticate(user=self.user)

        self.url = "/api/applications/"

        self.job = Job.objects.create(
            source="adzuna",
            external_id="application-test-001",
            title="Python Developer",
            company_name="Tech Solutions",
            location="Hyderabad",
            description="Python Django developer required.",
            apply_url="https://example.com/python-job",
            currency="INR",
            employment_type="Full-time"
        )

    def test_create_external_application(self):

        response = self.client.post(
            self.url,
            {
                "company_name": "Infosys",
                "job_title": "Java Developer",
                "job_url": "https://example.com/infosys",
                "status": "applied",
                "notes": "Applied through careers page."
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(Application.objects.count(), 1)

        application = Application.objects.get()

        self.assertEqual(application.user, self.user)
        self.assertEqual(application.company_name, "Infosys")

        self.assertEqual(
            application.status_history.count(),
            1
        )

        self.assertEqual(
            application.status_history.first().new_status,
            "applied"
        )

    def test_create_internal_job_application(self):

        response = self.client.post(
            self.url,
            {
                "job": self.job.id,
                "status": "saved"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        application = Application.objects.get()

        self.assertEqual(
            application.company_name,
            "Tech Solutions"
        )

        self.assertEqual(
            application.job_title,
            "Python Developer"
        )

        self.assertEqual(
            application.job_url,
            "https://example.com/python-job"
        )

    def test_update_application_status_creates_history(self):

        application = Application.objects.create(
            user=self.user,
            company_name="Infosys",
            job_title="Python Developer",
            status="applied"
        )

        response = self.client.patch(
            f"{self.url}{application.id}/",
            {"status": "interview"},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        application.refresh_from_db()

        self.assertEqual(application.status, "interview")

        self.assertEqual(
            application.status_history.count(),
            1
        )

        history = application.status_history.first()

        self.assertEqual(history.previous_status, "applied")
        self.assertEqual(history.new_status, "interview")

    def test_user_only_sees_own_applications(self):

        Application.objects.create(
            user=self.other_user,
            company_name="Other Company",
            job_title="Java Developer"
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(len(response.data), 0)

    def test_user_cannot_access_another_users_application(self):

        other_application = Application.objects.create(
            user=self.other_user,
            company_name="Other Company",
            job_title="Java Developer"
        )

        response = self.client.get(
            f"{self.url}{other_application.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_user_cannot_delete_another_users_application(self):

        other_application = Application.objects.create(
            user=self.other_user,
            company_name="Other Company",
            job_title="Java Developer"
        )

        response = self.client.delete(
            f"{self.url}{other_application.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.assertTrue(
            Application.objects.filter(
                id=other_application.id
            ).exists()
        )

    def test_invalid_status_is_rejected(self):

        response = self.client.post(
            self.url,
            {
                "company_name": "Infosys",
                "job_title": "Python Developer",
                "status": "offer"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )
