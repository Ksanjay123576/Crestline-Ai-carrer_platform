from unittest.mock import MagicMock, patch

import requests
from django.test import SimpleTestCase, override_settings

from jobs.providers.adzuna import ProviderError, search_adzuna
from jobs.providers.jooble import search_jooble
from jobs.providers.jobicy import search_jobicy

SECRET = "SUPERSECRETKEY123"


def http_error(status_code):
    response = MagicMock()
    response.status_code = status_code
    error = requests.HTTPError(
        f"{status_code} Error for url: https://x/?app_key={SECRET}"
    )
    error.response = response
    return error


@override_settings(
    ADZUNA_APP_ID="id", ADZUNA_APP_KEY=SECRET, ADZUNA_COUNTRY="in",
    JOOBLE_API_KEY=SECRET, JOOBLE_API_URL="https://in.jooble.org/api/",
    JOBICY_API_URL="https://jobicy.example/api/jobs",
)
class ProviderErrorTests(SimpleTestCase):

    def setUp(self):
        patcher = patch("jobs.providers.adzuna.time.sleep")
        self.sleep = patcher.start()
        self.addCleanup(patcher.stop)

    def run_adzuna(self, side_effect):
        with patch("jobs.providers.adzuna.requests.get", side_effect=side_effect):
            with self.assertRaises(ProviderError) as ctx:
                search_adzuna("python", "India")
        return str(ctx.exception)

    def run_jooble(self, side_effect):
        with patch("jobs.providers.jooble.requests.post", side_effect=side_effect):
            with self.assertRaises(ProviderError) as ctx:
                search_jooble("python", "India")
        return str(ctx.exception)

    def test_adzuna_http_error_does_not_leak_key(self):
        response = MagicMock()
        response.raise_for_status.side_effect = http_error(500)
        message = self.run_adzuna(lambda *a, **k: response)
        self.assertNotIn(SECRET, message)
        self.assertIn("500", message)

    def test_jooble_http_error_does_not_leak_key(self):
        response = MagicMock()
        response.raise_for_status.side_effect = http_error(403)
        message = self.run_jooble(lambda *a, **k: response)
        self.assertNotIn(SECRET, message)
        self.assertIn("credentials", message)

    def test_rate_limit_is_reported(self):
        response = MagicMock()
        response.raise_for_status.side_effect = http_error(429)
        self.assertIn("rate limit", self.run_adzuna(lambda *a, **k: response))

    def test_timeout_is_reported(self):
        message = self.run_adzuna(requests.Timeout(f"timeout {SECRET}"))
        self.assertNotIn(SECRET, message)
        self.assertIn("timed out", message)

    def test_connection_error_is_reported(self):
        message = self.run_jooble(requests.ConnectionError(f"dns {SECRET}"))
        self.assertNotIn(SECRET, message)
        self.assertIn("Could not connect", message)

    def test_connection_error_names_the_root_cause_without_leaking(self):
        class NameResolutionError(Exception):
            pass

        inner = NameResolutionError(f"failed to resolve https://x/?key={SECRET}")
        message = self.run_adzuna(requests.ConnectionError(inner))

        self.assertIn("NameResolutionError", message)
        self.assertNotIn(SECRET, message)
        self.assertNotIn("https://", message)

    def test_invalid_json_is_reported(self):
        response = MagicMock()
        response.json.side_effect = ValueError("bad")
        self.assertIn("invalid JSON", self.run_adzuna(lambda *a, **k: response))

    def test_non_object_json_is_rejected(self):
        response = MagicMock()
        response.json.return_value = ["not", "an", "object"]
        self.assertIn("unexpected", self.run_jooble(lambda *a, **k: response))

    def test_success_returns_result_lists(self):
        response = MagicMock()
        response.json.return_value = {"results": [{"id": 1}]}
        with patch("jobs.providers.adzuna.requests.get", return_value=response):
            self.assertEqual(search_adzuna("python", "India"), [{"id": 1}])

        response.json.return_value = {"jobs": [{"id": 2}]}
        with patch("jobs.providers.jooble.requests.post", return_value=response):
            self.assertEqual(search_jooble("python", "India"), [{"id": 2}])

    @override_settings(ADZUNA_APP_ID="", ADZUNA_APP_KEY="", JOOBLE_API_KEY="")
    def test_missing_credentials_raise_clear_errors(self):
        with self.assertRaises(ProviderError):
            search_adzuna("python", "India")
        with self.assertRaises(ProviderError):
            search_jooble("python", "India")


@override_settings(JOBICY_API_URL="https://jobicy.example/api/jobs")
class JobicyProviderTests(SimpleTestCase):

    @staticmethod
    def response(jobs):
        response = MagicMock()
        response.json.return_value = {"jobs": jobs}
        return response

    def test_returns_jobs_for_the_keyword(self):
        jobs = [{"id": 1}, {"id": 2}]

        with patch(
            "jobs.providers.jobicy.requests.get",
            return_value=self.response(jobs),
        ) as get:
            result = search_jobicy("python", "India", page=1, results_per_page=20)

        self.assertEqual(result, jobs)
        self.assertEqual(get.call_count, 1)
        url = get.call_args.args[0]
        self.assertEqual(url, "https://jobicy.example/api/jobs")
        self.assertEqual(
            get.call_args.kwargs["params"],
            {"count": 20, "tag": "python"},
        )

    def test_later_pages_slice_the_fetched_results(self):
        jobs = [{"id": index} for index in range(1, 6)]

        with patch(
            "jobs.providers.jobicy.requests.get",
            return_value=self.response(jobs),
        ) as get:
            result = search_jobicy("python", "India", page=2, results_per_page=2)

        self.assertEqual(result, [{"id": 3}, {"id": 4}])
        self.assertEqual(get.call_args.kwargs["params"]["count"], 4)

    def test_small_result_set_returns_empty_for_later_pages(self):
        with patch(
            "jobs.providers.jobicy.requests.get",
            return_value=self.response([{"id": 1}]),
        ):
            self.assertEqual(
                search_jobicy("python", "India", page=2, results_per_page=20),
                [],
            )

    def test_invalid_json_is_reported(self):
        response = MagicMock()
        response.json.side_effect = ValueError("bad")

        with patch("jobs.providers.jobicy.requests.get", return_value=response):
            with self.assertRaises(ProviderError) as ctx:
                search_jobicy("python", "India")

        self.assertIn("invalid JSON", str(ctx.exception))

    def test_non_list_jobs_are_rejected(self):
        response = MagicMock()
        response.json.return_value = {"jobs": "not-a-list"}

        with patch("jobs.providers.jobicy.requests.get", return_value=response):
            with self.assertRaises(ProviderError) as ctx:
                search_jobicy("python", "India")

        self.assertIn("unexpected", str(ctx.exception))

    def test_http_error_does_not_leak_request_details(self):
        response = MagicMock()
        response.raise_for_status.side_effect = http_error(500)

        with patch("jobs.providers.jobicy.requests.get", return_value=response):
            with self.assertRaises(ProviderError) as ctx:
                search_jobicy("python", "India")

        self.assertNotIn(SECRET, str(ctx.exception))
        self.assertIn("Jobicy", str(ctx.exception))


@override_settings(
    ADZUNA_APP_ID="id", ADZUNA_APP_KEY=SECRET, ADZUNA_COUNTRY="in",
)
class RetryTests(SimpleTestCase):

    def setUp(self):
        patcher = patch("jobs.providers.adzuna.time.sleep")
        self.sleep = patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def ok_response(results):
        response = MagicMock()
        response.json.return_value = {"results": results}
        return response

    def test_connection_blip_is_retried_and_succeeds(self):
        with patch(
            "jobs.providers.adzuna.requests.get",
            side_effect=[requests.ConnectionError("blip"), self.ok_response([{"id": 1}])],
        ) as get:
            result = search_adzuna("python", "India")

        self.assertEqual(result, [{"id": 1}])
        self.assertEqual(get.call_count, 2)
        self.sleep.assert_called_once_with(1)

    def test_gateway_error_is_retried(self):
        bad = MagicMock()
        bad.raise_for_status.side_effect = http_error(503)

        with patch(
            "jobs.providers.adzuna.requests.get",
            side_effect=[bad, self.ok_response([{"id": 2}])],
        ) as get:
            result = search_adzuna("python", "India")

        self.assertEqual(result, [{"id": 2}])
        self.assertEqual(get.call_count, 2)

    def test_gives_up_after_three_attempts(self):
        with patch(
            "jobs.providers.adzuna.requests.get",
            side_effect=requests.ConnectionError("down"),
        ) as get:
            with self.assertRaises(ProviderError):
                search_adzuna("python", "India")

        self.assertEqual(get.call_count, 3)
        self.assertEqual([call.args[0] for call in self.sleep.call_args_list], [1, 3])

    def test_rate_limit_and_auth_errors_are_not_retried(self):
        for code in (401, 403, 429, 500):
            with self.subTest(code=code):
                bad = MagicMock()
                bad.raise_for_status.side_effect = http_error(code)

                with patch("jobs.providers.adzuna.requests.get", return_value=bad) as get:
                    with self.assertRaises(ProviderError):
                        search_adzuna("python", "India")

                self.assertEqual(get.call_count, 1)

