from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework.throttling import SimpleRateThrottle

User = get_user_model()

PASSWORD = "Str0ng-Pass!42"


class ThrottleTestCase(APITestCase):
    """Runs with small limits; the test settings normally switch them off."""

    RATES = {
        "login": "3/min",
        "register": "2/hour",
        "token_refresh": "3/min",
        "password_change": "2/hour",
    }

    def setUp(self):
        cache.clear()
        patcher = patch.dict(SimpleRateThrottle.THROTTLE_RATES, self.RATES)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(cache.clear)

        self.user = User.objects.create_user(
            username="alice", email="alice@example.com", password=PASSWORD
        )


class LoginThrottleTests(ThrottleTestCase):

    def attempt(self, password="wrong-password", **extra):
        return self.client.post(
            reverse("login"),
            {"username": "alice", "password": password},
            format="json",
            **extra,
        )

    def test_repeated_attempts_are_blocked_with_retry_after(self):
        statuses = [self.attempt().status_code for _ in range(4)]

        self.assertEqual(statuses, [401, 401, 401, 429])

        blocked = self.attempt()
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("Retry-After", blocked)

    def test_even_the_correct_password_is_blocked_while_throttled(self):
        for _ in range(3):
            self.attempt()

        self.assertEqual(self.attempt(PASSWORD).status_code, 429)

    def test_each_visitor_address_has_its_own_limit(self):
        for _ in range(3):
            self.attempt(REMOTE_ADDR="10.0.0.1")

        self.assertEqual(self.attempt(REMOTE_ADDR="10.0.0.1").status_code, 429)
        self.assertEqual(self.attempt(PASSWORD, REMOTE_ADDR="10.0.0.2").status_code, 200)

    def test_normal_use_is_not_blocked(self):
        self.assertEqual(self.attempt(PASSWORD).status_code, 200)
        self.assertEqual(self.attempt(PASSWORD).status_code, 200)


class ProxyAddressTests(ThrottleTestCase):

    def attempt(self, forwarded):
        return self.client.post(
            reverse("login"),
            {"username": "alice", "password": "wrong-password"},
            format="json",
            HTTP_X_FORWARDED_FOR=forwarded,
            REMOTE_ADDR="10.0.0.99",
        )

    def with_proxies(self, count):
        rest = {**settings.REST_FRAMEWORK, "NUM_PROXIES": count}
        return override_settings(REST_FRAMEWORK=rest)

    def test_behind_one_proxy_visitors_are_told_apart(self):
        with self.with_proxies(1):
            for _ in range(3):
                self.attempt("203.0.113.5, 1.1.1.1")

            blocked = self.attempt("203.0.113.5, 1.1.1.1")
            other = self.attempt("203.0.113.5, 2.2.2.2")

        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(other.status_code, 401)

    def test_a_forged_address_does_not_reset_the_limit(self):
        with self.with_proxies(1):
            for _ in range(3):
                self.attempt("1.1.1.1")

            forged = self.attempt("6.6.6.6, 1.1.1.1")

        self.assertEqual(forged.status_code, 429)


class RegisterThrottleTests(ThrottleTestCase):

    def register(self, number):
        return self.client.post(
            reverse("register"),
            {
                "username": f"person{number}",
                "email": f"person{number}@example.com",
                "password": PASSWORD,
            },
            format="json",
        )

    def test_account_creation_is_limited_per_address(self):
        statuses = [self.register(n).status_code for n in range(3)]

        self.assertEqual(statuses, [201, 201, 429])


class RefreshAndPasswordThrottleTests(ThrottleTestCase):

    def test_token_refresh_is_limited(self):
        tokens = self.client.post(
            reverse("login"),
            {"username": "alice", "password": PASSWORD},
            format="json",
        ).data

        statuses = []
        refresh = tokens["refresh"]

        for _ in range(4):
            response = self.client.post(
                reverse("token_refresh"), {"refresh": refresh}, format="json"
            )
            statuses.append(response.status_code)
            refresh = response.data.get("refresh", refresh)

        self.assertEqual(statuses[-1], 429)
        self.assertEqual(statuses[0], 200)

    def test_password_change_attempts_are_limited_per_user(self):
        self.client.force_authenticate(self.user)
        url = reverse("change_password")

        statuses = [
            self.client.post(
                url,
                {"current_password": "wrong", "new_password": "An0ther-Pass!77"},
                format="json",
            ).status_code
            for _ in range(3)
        ]

        self.assertEqual(statuses, [400, 400, 429])


class GlobalLimitTests(ThrottleTestCase):

    def test_anonymous_browsing_has_a_generous_but_real_limit(self):
        with patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"anon": "3/min"}):
            statuses = [
                self.client.get(reverse("job-list")).status_code for _ in range(4)
            ]

        self.assertEqual(statuses, [200, 200, 200, 429])
