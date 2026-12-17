from django.test import TestCase
from django.urls import reverse


class HealthCheckTests(TestCase):

    def test_health_check_answers_without_login_or_database(self):
        with self.assertNumQueries(0):
            response = self.client.get(reverse("healthz"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
