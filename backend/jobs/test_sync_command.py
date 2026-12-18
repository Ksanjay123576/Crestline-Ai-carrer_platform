import os
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from config.settings import _csv_env, _int_env
from jobs.models import Job, JobSyncRun
from jobs.providers.adzuna import ProviderError

ADZUNA = "jobs.management.commands.sync_jobs.search_adzuna"
JOOBLE = "jobs.management.commands.sync_jobs.search_jooble"
JOBICY = "jobs.management.commands.sync_jobs.search_jobicy"


def run_sync(**kwargs):
    stdout = StringIO()
    stderr = StringIO()
    call_command("sync_jobs", stdout=stdout, stderr=stderr, **kwargs)
    return stdout.getvalue(), stderr.getvalue()


def adzuna_result(job_id="9001", **overrides):
    item = {
        "id": str(job_id),
        "title": "Python Developer",
        "company": {"display_name": "Acme"},
        "location": {"display_name": "India"},
        "description": "Python and Django role.",
        "redirect_url": f"https://www.adzuna.in/details/{job_id}",
        "created": timezone.now().isoformat(),
    }
    item.update(overrides)
    return item


def jooble_result(job_id="8001", **overrides):
    item = {
        "id": job_id,
        "title": "Django Developer",
        "company": "Beta",
        "location": "India",
        "snippet": "Django REST",
        "link": f"https://in.jooble.org/jdp/{job_id}",
        "source": "example-board.com",
        "updated": timezone.now().isoformat(),
    }
    item.update(overrides)
    return item


def jobicy_result(job_id="7001", **overrides):
    item = {
        "id": job_id,
        "url": f"https://jobicy.com/jobs/{job_id}-python-developer",
        "jobTitle": "Python Developer",
        "companyName": "Gamma",
        "jobGeo": "Remote",
        "jobType": ["Full-Time"],
        "jobExcerpt": "Python role.",
        "jobDescription": "Python role.",
        "pubDate": timezone.now().isoformat(),
    }
    item.update(overrides)
    return item


class JobEnvSettingsTests(SimpleTestCase):

    def test_missing_keywords_env_falls_back_to_default(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("JOB_SYNC_KEYWORDS", None)
            self.assertEqual(
                _csv_env("JOB_SYNC_KEYWORDS", "Alpha,Beta"),
                ["Alpha", "Beta"],
            )

    def test_blank_keywords_env_falls_back_to_default(self):
        with patch.dict(os.environ, {"JOB_SYNC_KEYWORDS": "   "}):
            self.assertEqual(
                _csv_env("JOB_SYNC_KEYWORDS", "Alpha,Beta"),
                ["Alpha", "Beta"],
            )

    def test_custom_keywords_are_preserved(self):
        with patch.dict(
            os.environ,
            {"JOB_SYNC_KEYWORDS": " Data Analyst , QA Engineer "},
        ):
            self.assertEqual(
                _csv_env("JOB_SYNC_KEYWORDS", "Alpha,Beta"),
                ["Data Analyst", "QA Engineer"],
            )

    def test_locations_blank_falls_back_and_custom_is_preserved(self):
        with patch.dict(os.environ, {"JOB_SYNC_LOCATIONS": ""}):
            self.assertEqual(_csv_env("JOB_SYNC_LOCATIONS", "India"), ["India"])

        with patch.dict(os.environ, {"JOB_SYNC_LOCATIONS": "Pune, Chennai"}):
            self.assertEqual(
                _csv_env("JOB_SYNC_LOCATIONS", "India"),
                ["Pune", "Chennai"],
            )

    def test_expiry_days_defaults_to_30_when_missing_or_blank(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("JOB_EXPIRY_DAYS", None)
            self.assertEqual(_int_env("JOB_EXPIRY_DAYS", 30), 30)

        with patch.dict(os.environ, {"JOB_EXPIRY_DAYS": "   "}):
            self.assertEqual(_int_env("JOB_EXPIRY_DAYS", 30), 30)

        with patch.dict(os.environ, {"JOB_EXPIRY_DAYS": "45"}):
            self.assertEqual(_int_env("JOB_EXPIRY_DAYS", 30), 45)

    def test_circuit_breaker_threshold_defaults_to_25_when_missing_or_blank(self):
        with patch.dict(os.environ, {"JOB_EXPIRY_MAX_PERCENT": "  "}):
            self.assertEqual(_int_env("JOB_EXPIRY_MAX_PERCENT", 25), 25)


class SyncCommandTests(TestCase):

    def make_stale_job(self):
        return Job.objects.create(
            source="adzuna",
            external_id="old",
            title="Old job",
            apply_url="https://example.com/old",
            last_seen_at=timezone.now() - timedelta(days=30),
        )

    @override_settings(
        JOB_SYNC_KEYWORDS=["Alpha", "Beta"],
        JOB_SYNC_LOCATIONS=["India"],
    )
    def test_default_searches_come_from_settings(self):
        with patch(ADZUNA, return_value=[]) as client:
            run_sync(provider="adzuna")

        used = [call.kwargs["keyword"] for call in client.call_args_list]
        self.assertEqual(used, ["Alpha", "Beta"])

    def test_explicit_keywords_override_settings(self):
        with patch(ADZUNA, return_value=[]) as client:
            run_sync(provider="adzuna", keywords=["Custom"])

        used = [call.kwargs["keyword"] for call in client.call_args_list]
        self.assertEqual(used, ["Custom"])

    @override_settings(JOB_SYNC_KEYWORDS=[], JOB_SYNC_LOCATIONS=["India"])
    def test_empty_keywords_fail_loudly_instead_of_running_zero_searches(self):
        with self.assertRaises(CommandError):
            run_sync(provider="adzuna")

    @override_settings(JOB_SYNC_KEYWORDS=["X"], JOB_SYNC_LOCATIONS=[])
    def test_empty_locations_fail_loudly_instead_of_running_zero_searches(self):
        with self.assertRaises(CommandError):
            run_sync(provider="adzuna")

    def test_successful_sync_expires_stale_jobs(self):
        job = self.make_stale_job()
        for index in range(4):
            Job.objects.create(
                source="adzuna",
                external_id=f"fresh-{index}",
                title="Fresh job",
                apply_url="https://example.com/fresh",
                last_seen_at=timezone.now() - timedelta(days=1),
            )

        with patch(ADZUNA, return_value=[adzuna_result("fresh-0")]):
            out, err = run_sync(provider="adzuna", keywords=["X"])

        job.refresh_from_db()
        self.assertFalse(job.is_active)
        self.assertIn("Expired 1 stale adzuna job(s).", out)

    def test_failed_sync_does_not_expire_jobs(self):
        job = self.make_stale_job()

        with patch(ADZUNA, side_effect=ProviderError("Adzuna is down.")):
            run_sync(provider="adzuna", keywords=["X"])

        job.refresh_from_db()
        self.assertTrue(job.is_active)

    def test_no_expire_flag_keeps_stale_jobs(self):
        job = self.make_stale_job()

        with patch(ADZUNA, return_value=[]):
            run_sync(provider="adzuna", keywords=["X"], no_expire=True)

        job.refresh_from_db()
        self.assertTrue(job.is_active)

    def test_sync_run_is_recorded_with_safe_error(self):
        with patch(ADZUNA, side_effect=ProviderError("Adzuna is down.")):
            run_sync(provider="adzuna", keywords=["X"])

        run = JobSyncRun.objects.get()
        self.assertEqual(run.status, "failed")
        self.assertIn("down", run.error_message)

    def test_jobicy_provider_can_be_synced(self):
        with patch(JOBICY, return_value=[jobicy_result("j-1")]) as client:
            out, err = run_sync(provider="jobicy", keywords=["Python"])

        self.assertIn("SUCCESS: jobicy", out)
        self.assertTrue(
            Job.objects.filter(source="jobicy", external_id="j-1").exists()
        )
        client.assert_called_once_with(
            keyword="Python",
            location="India",
            page=1,
            results_per_page=10,
        )


class SyncSafetyTests(TestCase):

    def make_job(self, source, external_id, days_ago, is_active=True):
        return Job.objects.create(
            source=source,
            external_id=external_id,
            title=f"{source} {external_id}",
            apply_url="https://example.org/job",
            last_seen_at=timezone.now() - timedelta(days=days_ago),
            is_active=is_active,
        )

    def make_stale(self, source, external_id):
        return self.make_job(source, external_id, days_ago=45)

    def make_fresh(self, source, count):
        for index in range(count):
            self.make_job(
                source,
                f"{source}-fresh-{index}",
                days_ago=1,
            )

    def test_all_providers_failing_expire_nothing(self):
        adzuna = self.make_stale("adzuna", "a-old")
        jooble = self.make_stale("jooble", "j-old")
        jobicy = self.make_stale("jobicy", "i-old")

        with (
            patch(ADZUNA, side_effect=ProviderError("Adzuna is down.")),
            patch(JOOBLE, side_effect=ProviderError("Jooble is down.")),
            patch(JOBICY, side_effect=ProviderError("Jobicy is down.")),
        ):
            out, err = run_sync(keywords=["X"])

        adzuna.refresh_from_db()
        jooble.refresh_from_db()
        jobicy.refresh_from_db()
        self.assertTrue(adzuna.is_active)
        self.assertTrue(jooble.is_active)
        self.assertTrue(jobicy.is_active)
        self.assertEqual(
            JobSyncRun.objects.filter(status="failed").count(),
            3,
        )
        self.assertIn("Expiry skipped for adzuna", out)
        self.assertIn("Expiry skipped for jooble", out)
        self.assertIn("Expiry skipped for jobicy", out)

    def test_one_provider_failing_expires_only_the_healthy_provider(self):
        adzuna = self.make_stale("adzuna", "a-old")
        jooble = self.make_stale("jooble", "j-old")
        self.make_fresh("jooble", 4)

        with (
            patch(ADZUNA, side_effect=ProviderError("Adzuna is down.")),
            patch(JOOBLE, return_value=[jooble_result("j-new")]),
            patch(JOBICY, return_value=[jobicy_result("i-new")]),
        ):
            out, err = run_sync(keywords=["X"])

        adzuna.refresh_from_db()
        jooble.refresh_from_db()
        self.assertTrue(adzuna.is_active)
        self.assertFalse(jooble.is_active)
        self.assertIn("Expiry skipped for adzuna", out)
        self.assertIn("Expired 1 stale jooble job(s).", out)

    def test_provider_returning_zero_jobs_expires_nothing(self):
        stale = self.make_stale("adzuna", "a-old")
        self.make_fresh("adzuna", 4)

        with patch(ADZUNA, return_value=[]):
            out, err = run_sync(provider="adzuna", keywords=["X"])

        stale.refresh_from_db()
        self.assertTrue(stale.is_active)
        self.assertEqual(
            JobSyncRun.objects.filter(
                status="success", fetched_count=0,
            ).count(),
            1,
        )
        self.assertIn("zero usable jobs", out)

    def test_one_failed_search_blocks_expiry_for_that_provider(self):
        stale = self.make_stale("adzuna", "a-old")
        self.make_fresh("adzuna", 4)

        def adzuna(keyword, **kwargs):
            if keyword == "Bad":
                raise ProviderError("Adzuna is down.")
            return [adzuna_result("a-new")]

        with patch(ADZUNA, side_effect=adzuna):
            out, err = run_sync(provider="adzuna", keywords=["Good", "Bad"])

        stale.refresh_from_db()
        self.assertTrue(stale.is_active)
        self.assertEqual(
            list(
                JobSyncRun.objects
                .order_by("started_at")
                .values_list("status", flat=True)
            ),
            ["success", "failed"],
        )
        self.assertIn("Expiry skipped for adzuna", out)

    def test_expiry_skipped_when_more_than_25_percent_would_expire(self):
        stale = self.make_stale("adzuna", "a-old")
        self.make_fresh("adzuna", 2)

        with patch(
            ADZUNA,
            return_value=[adzuna_result("adzuna-fresh-0")],
        ):
            out, err = run_sync(provider="adzuna", keywords=["X"])

        stale.refresh_from_db()
        self.assertTrue(stale.is_active)
        self.assertIn("Expiry skipped for adzuna", out)
        self.assertIn("33.3%", out)
        self.assertIn("--force-expire", out)

    def test_force_expire_overrides_the_circuit_breaker(self):
        stale = self.make_stale("adzuna", "a-old")
        self.make_fresh("adzuna", 2)

        with patch(
            ADZUNA,
            return_value=[adzuna_result("adzuna-fresh-0")],
        ):
            out, err = run_sync(
                provider="adzuna",
                keywords=["X"],
                force_expire=True,
            )

        stale.refresh_from_db()
        self.assertFalse(stale.is_active)
        self.assertIn("Expired 1 stale adzuna job(s).", out)

    def test_force_expire_does_not_override_failed_searches(self):
        stale = self.make_stale("adzuna", "a-old")
        self.make_fresh("adzuna", 4)

        with patch(ADZUNA, side_effect=ProviderError("Adzuna is down.")):
            out, err = run_sync(
                provider="adzuna",
                keywords=["X"],
                force_expire=True,
            )

        stale.refresh_from_db()
        self.assertTrue(stale.is_active)
        self.assertIn("Expiry skipped for adzuna", out)

    def test_dry_run_makes_no_database_changes(self):
        stale = self.make_stale("adzuna", "a-old")
        self.make_fresh("adzuna", 4)
        jobs_before = list(
            Job.objects.order_by("id").values_list(
                "id", "title", "is_active", "apply_url", "last_seen_at",
                "updated_at",
            )
        )

        with (
            patch(
                ADZUNA,
                return_value=[
                    adzuna_result("adzuna-new"),
                    adzuna_result(
                        "adzuna-fresh-0",
                        title="Changed title",
                        redirect_url="https://www.adzuna.in/details/changed",
                    ),
                ],
            ),
            patch(JOOBLE, return_value=[jooble_result("jooble-new")]),
            patch(JOBICY, return_value=[jobicy_result("jobicy-new")]),
        ):
            out, err = run_sync(keywords=["X"], dry_run=True)

        jobs_after = list(
            Job.objects.order_by("id").values_list(
                "id", "title", "is_active", "apply_url", "last_seen_at",
                "updated_at",
            )
        )
        self.assertEqual(jobs_before, jobs_after)
        self.assertFalse(
            Job.objects.filter(
                external_id__in=["adzuna-new", "jooble-new", "jobicy-new"]
            ).exists()
        )
        self.assertEqual(JobSyncRun.objects.count(), 0)
        self.assertIn("DRY RUN", out)
        self.assertIn("adzuna", out)
        self.assertIn("jooble", out)
        self.assertIn("jobicy", out)
        self.assertIn("keyword='X'", out)
        self.assertIn("would_create=1", out)
        self.assertIn("would_update=1", out)
        self.assertIn("would deactivate 1", out)

    def test_dry_run_reports_when_expiry_would_be_skipped(self):
        stale = self.make_stale("adzuna", "a-old")
        self.make_fresh("adzuna", 2)

        with (
            patch(
                ADZUNA,
                return_value=[adzuna_result("adzuna-fresh-0")],
            ),
            patch(JOOBLE, return_value=[jooble_result("jooble-new")]),
            patch(JOBICY, return_value=[jobicy_result("jobicy-new")]),
        ):
            out, err = run_sync(keywords=["X"], dry_run=True)

        stale.refresh_from_db()
        self.assertTrue(stale.is_active)
        self.assertEqual(JobSyncRun.objects.count(), 0)
        self.assertIn("would be skipped", out)
        self.assertIn("33.3%", out)
