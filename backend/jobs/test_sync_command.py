from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from jobs.models import Job, JobSyncRun
from jobs.providers.adzuna import ProviderError

ADZUNA = "jobs.management.commands.sync_jobs.search_adzuna"


def run_sync(**kwargs):
    call_command("sync_jobs", stdout=StringIO(), stderr=StringIO(), **kwargs)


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

    def test_successful_sync_expires_stale_jobs(self):
        job = self.make_stale_job()

        with patch(ADZUNA, return_value=[]):
            run_sync(provider="adzuna", keywords=["X"])

        job.refresh_from_db()
        self.assertFalse(job.is_active)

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
