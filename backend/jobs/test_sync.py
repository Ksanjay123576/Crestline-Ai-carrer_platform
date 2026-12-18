from datetime import timedelta
from decimal import Decimal

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from jobs.job_sync import (
    classify_experience_level,
    clean_text,
    expire_stale_jobs,
    expiry_plan,
    normalize_adzuna,
    normalize_jobicy,
    normalize_jooble,
    preview_provider_jobs,
    save_provider_jobs,
)
from jobs.models import Job


def adzuna_item(**overrides):
    item = {
        "id": "100",
        "title": "Python Developer",
        "company": {"display_name": "Acme"},
        "location": {"display_name": "Chennai"},
        "description": "Python and Django role.",
        "redirect_url": "https://www.adzuna.in/details/100",
        "created": (timezone.now() - timedelta(days=2)).isoformat(),
    }
    item.update(overrides)
    return item


def jooble_item(**overrides):
    item = {
        "id": 555,
        "title": "Django Developer",
        "company": "Beta",
        "location": "Remote",
        "snippet": "Django REST",
        "link": "https://in.jooble.org/jdp/555",
        "source": "example-board.com",
        "updated": (timezone.now() - timedelta(days=3)).isoformat(),
    }
    item.update(overrides)
    return item


def jobicy_item(**overrides):
    item = {
        "id": 777,
        "url": "https://jobicy.com/jobs/777-python-developer",
        "jobTitle": "Python Developer",
        "companyName": "Gamma",
        "jobGeo": "Remote",
        "jobType": ["Full-Time"],
        "jobExcerpt": "Short excerpt.",
        "jobDescription": "<p>Build <b>Python</b> APIs.</p>",
        "annualSalaryMin": 90000,
        "annualSalaryMax": 120000,
        "salaryCurrency": "USD",
        "pubDate": (timezone.now() - timedelta(days=1)).isoformat(),
    }
    item.update(overrides)
    return item


class CleanTextTests(SimpleTestCase):

    def test_strips_tags_entities_and_leading_ellipsis(self):
        raw = "&nbsp;...software role. We need <b>Python </b>Backend skills."
        self.assertEqual(
            clean_text(raw),
            "software role. We need Python Backend skills.",
        )

    def test_block_tags_become_spaces(self):
        self.assertEqual(clean_text("One<br>Two<li>Three"), "One Two Three")

    def test_none_and_empty_are_safe(self):
        self.assertEqual(clean_text(None), "")
        self.assertEqual(clean_text(""), "")


class NormalizerTests(SimpleTestCase):

    def test_adzuna_predicted_salary_is_flagged(self):
        data = normalize_adzuna(adzuna_item(
            salary_min=300000, salary_max=500000, salary_is_predicted="1",
        ))
        self.assertTrue(data["salary_is_estimated"])

    def test_adzuna_real_salary_is_not_flagged(self):
        data = normalize_adzuna(adzuna_item(
            salary_min=300000, salary_max=500000, salary_is_predicted="0",
        ))
        self.assertFalse(data["salary_is_estimated"])

    def test_adzuna_without_salary_is_not_estimated(self):
        data = normalize_adzuna(adzuna_item(salary_is_predicted="1"))
        self.assertFalse(data["salary_is_estimated"])

    def test_adzuna_missing_company_is_blank(self):
        item = adzuna_item()
        del item["company"]
        self.assertEqual(normalize_adzuna(item)["company_name"], "")

    def test_jooble_cleans_snippet_and_keeps_source_site(self):
        data = normalize_jooble(jooble_item(snippet="&nbsp;...<b>Django</b> role"))
        self.assertEqual(data["description"], "Django role")
        self.assertEqual(data["source_site"], "example-board.com")

    def test_jobicy_cleans_description_joins_types_and_parses_salary(self):
        data = normalize_jobicy(jobicy_item(
            jobDescription="<p>Build <b>Python</b> APIs.</p>",
            jobType=["Full-Time", "Contract"],
            annualSalaryMin="90,000",
            annualSalaryMax="120000",
            salaryCurrency="usd",
        ))

        self.assertEqual(data["source"], "jobicy")
        self.assertEqual(data["external_id"], "777")
        self.assertEqual(data["title"], "Python Developer")
        self.assertEqual(data["company_name"], "Gamma")
        self.assertEqual(data["location"], "Remote")
        self.assertEqual(data["description"], "Build Python APIs.")
        self.assertEqual(data["apply_url"], "https://jobicy.com/jobs/777-python-developer")
        self.assertEqual(data["employment_type"], "Full-Time, Contract")
        self.assertEqual(data["salary_min"], Decimal("90000"))
        self.assertEqual(data["salary_max"], Decimal("120000"))
        self.assertEqual(data["currency"], "USD")
        self.assertFalse(data["salary_is_estimated"])
        self.assertIsNotNone(data["posted_at"])

    def test_jobicy_falls_back_to_excerpt_without_description(self):
        data = normalize_jobicy(jobicy_item(
            jobDescription="",
            jobExcerpt="Short &amp; useful role.",
        ))

        self.assertEqual(data["description"], "Short & useful role.")

    def test_jobicy_ignores_invalid_salary_range_and_defaults_currency(self):
        data = normalize_jobicy(jobicy_item(
            annualSalaryMin=150000,
            annualSalaryMax=100000,
            salaryCurrency="",
        ))

        self.assertIsNone(data["salary_min"])
        self.assertIsNone(data["salary_max"])
        self.assertEqual(data["currency"], "USD")


class ExperienceClassificationTests(SimpleTestCase):

    def level(self, title="Developer", description=""):
        return classify_experience_level(title, description)

    def test_en_dash_range_starting_at_zero_is_fresher(self):
        self.assertEqual(self.level(description="Experience: 0\u20131 years"), "fresher")

    def test_hyphen_range_is_read_as_range(self):
        self.assertEqual(self.level(description="(3 - 4 Years Experience)"), "mid")

    def test_title_years_without_word_experience(self):
        self.assertEqual(self.level(title="Python Backend Developer - 6-8 Years"), "senior")

    def test_needs_years_counts_as_requirement(self):
        self.assertEqual(self.level(description="Needs 6\u20138 years in backend."), "senior")

    def test_one_to_three_years_is_entry(self):
        self.assertEqual(self.level(description="Experience 1 to 3 years"), "entry")

    def test_unrelated_years_are_ignored(self):
        self.assertEqual(
            self.level(description="Founded 10 years ago. Great culture."),
            "not_specified",
        )

    def test_fresher_keyword(self):
        self.assertEqual(self.level(description="Freshers can apply"), "fresher")


class SaveProviderJobsTests(TestCase):

    def test_saving_twice_does_not_duplicate(self):
        first = save_provider_jobs("adzuna", [adzuna_item()])
        second = save_provider_jobs("adzuna", [adzuna_item(title="Python Developer II")])

        self.assertEqual(first["created"], 1)
        self.assertEqual(second["created"], 0)
        self.assertEqual(second["updated"], 1)
        self.assertEqual(Job.objects.count(), 1)
        self.assertEqual(Job.objects.get().title, "Python Developer II")

    def test_same_id_from_different_providers_are_separate_jobs(self):
        save_provider_jobs("adzuna", [adzuna_item(id="777")])
        save_provider_jobs("jooble", [jooble_item(id="777")])
        self.assertEqual(Job.objects.count(), 2)

    def test_old_postings_are_skipped(self):
        old = (timezone.now() - timedelta(days=400)).isoformat()
        result = save_provider_jobs("adzuna", [adzuna_item(created=old)])

        self.assertEqual(result["skipped_old"], 1)
        self.assertEqual(Job.objects.count(), 0)

    def test_invalid_items_are_skipped(self):
        result = save_provider_jobs("adzuna", [
            adzuna_item(id=""),
            adzuna_item(id="2", title=""),
            adzuna_item(id="3", redirect_url="javascript:alert(1)"),
        ])

        self.assertEqual(result["fetched"], 0)
        self.assertEqual(Job.objects.count(), 0)

    def test_provider_link_is_stored_unchanged(self):
        save_provider_jobs("jooble", [jooble_item()])
        self.assertEqual(Job.objects.get().apply_url, "https://in.jooble.org/jdp/555")

    def test_jobicy_jobs_are_saved_with_their_source(self):
        result = save_provider_jobs("jobicy", [jobicy_item()])

        job = Job.objects.get()
        self.assertEqual(result["created"], 1)
        self.assertEqual(job.source, "jobicy")
        self.assertEqual(job.external_id, "777")
        self.assertEqual(job.company_name, "Gamma")
        self.assertEqual(job.employment_type, "Full-Time")
        self.assertEqual(job.description, "Build Python APIs.")

    def test_unknown_provider_is_rejected(self):
        with self.assertRaises(ValueError):
            save_provider_jobs("linkedin", [])

    def test_update_preserves_salary_when_provider_omits_it(self):
        save_provider_jobs("adzuna", [adzuna_item(
            salary_min=500000, salary_max=800000,
            salary_is_predicted="1",
        )])

        save_provider_jobs("adzuna", [adzuna_item(
            title="Senior Python Developer",
        )])

        job = Job.objects.get()
        self.assertEqual(job.title, "Senior Python Developer")
        self.assertEqual(job.salary_min, Decimal("500000"))
        self.assertEqual(job.salary_max, Decimal("800000"))
        self.assertTrue(job.salary_is_estimated)
        self.assertEqual(job.currency, "INR")

    def test_update_replaces_salary_when_provider_provides_new_values(self):
        save_provider_jobs("adzuna", [adzuna_item(
            salary_min=500000, salary_max=800000,
            salary_is_predicted="1",
        )])

        save_provider_jobs("adzuna", [adzuna_item(
            salary_min=600000, salary_max=900000,
            salary_is_predicted="0",
        )])

        job = Job.objects.get()
        self.assertEqual(job.salary_min, Decimal("600000"))
        self.assertEqual(job.salary_max, Decimal("900000"))
        self.assertFalse(job.salary_is_estimated)

    def test_update_preserves_missing_salary_bound(self):
        save_provider_jobs("adzuna", [adzuna_item(
            salary_min=500000, salary_max=800000,
        )])

        save_provider_jobs("adzuna", [adzuna_item(
            salary_min=600000, salary_max=None,
        )])

        job = Job.objects.get()
        self.assertEqual(job.salary_min, Decimal("600000"))
        self.assertEqual(job.salary_max, Decimal("800000"))

    def test_update_preserves_description_and_experience_when_new_is_blank(self):
        save_provider_jobs("adzuna", [adzuna_item(
            description="Freshers can apply. Python role.",
        )])

        save_provider_jobs("adzuna", [adzuna_item(description="")])

        job = Job.objects.get()
        self.assertEqual(job.description, "Freshers can apply. Python role.")
        self.assertEqual(job.experience_level, "fresher")

    def test_update_preserves_blank_optional_text_fields(self):
        save_provider_jobs("jooble", [jooble_item(type="Full-time")])

        save_provider_jobs("jooble", [jooble_item(
            company="",
            location="",
            snippet="",
            source="",
            type="",
            updated="",
        )])

        job = Job.objects.get()
        self.assertEqual(job.company_name, "Beta")
        self.assertEqual(job.location, "Remote")
        self.assertEqual(job.description, "Django REST")
        self.assertEqual(job.source_site, "example-board.com")
        self.assertEqual(job.employment_type, "Full-time")
        self.assertIsNotNone(job.posted_at)

    def test_valid_replacement_url_is_stored_while_blank_fields_are_preserved(self):
        save_provider_jobs("jooble", [jooble_item()])

        save_provider_jobs("jooble", [jooble_item(
            link="https://in.jooble.org/jdp/556",
            company="",
            snippet="",
        )])

        job = Job.objects.get()
        self.assertEqual(job.apply_url, "https://in.jooble.org/jdp/556")
        self.assertEqual(job.company_name, "Beta")
        self.assertEqual(job.description, "Django REST")

    def test_invalid_or_missing_url_does_not_overwrite_existing_apply_url(self):
        save_provider_jobs("jooble", [jooble_item()])

        save_provider_jobs("jooble", [jooble_item(link="javascript:alert(1)")])
        save_provider_jobs("jooble", [jooble_item(link="")])

        self.assertEqual(
            Job.objects.get().apply_url,
            "https://in.jooble.org/jdp/555",
        )


class ExpiryTests(TestCase):

    def make(self, external_id, last_seen_days_ago, source="adzuna"):
        job = Job.objects.create(
            source=source, external_id=external_id, title="Dev",
            apply_url="https://example.com/x",
            last_seen_at=timezone.now() - timedelta(days=last_seen_days_ago),
        )
        return job

    def test_unseen_jobs_are_deactivated_and_recent_ones_kept(self):
        stale = self.make("stale", 30)
        fresh = self.make("fresh", 1)

        count = expire_stale_jobs(days=14, force=True)

        stale.refresh_from_db()
        fresh.refresh_from_db()
        self.assertEqual(count, 1)
        self.assertFalse(stale.is_active)
        self.assertTrue(fresh.is_active)

    def test_reappearing_job_is_reactivated(self):
        job = self.make("back", 30)
        expire_stale_jobs(days=14, force=True)

        save_provider_jobs("adzuna", [adzuna_item(id="back")])

        job.refresh_from_db()
        self.assertTrue(job.is_active)

    def test_expiry_can_be_limited_to_one_provider(self):
        adzuna = self.make("a-stale", 45, source="adzuna")
        jooble = self.make("j-stale", 45, source="jooble")

        count = expire_stale_jobs(days=30, provider="adzuna", force=True)

        adzuna.refresh_from_db()
        jooble.refresh_from_db()
        self.assertEqual(count, 1)
        self.assertFalse(adzuna.is_active)
        self.assertTrue(jooble.is_active)

    def test_expiry_plan_reports_counts_and_percentage(self):
        stale = self.make("stale", 45)
        fresh_one = self.make("fresh-1", 1)
        fresh_two = self.make("fresh-2", 1)

        plan = expiry_plan(provider="adzuna", days=30, max_percent=25)

        self.assertEqual(plan["active_count"], 3)
        self.assertEqual(plan["candidate_count"], 1)
        self.assertAlmostEqual(plan["percent"], 33.333, places=2)
        self.assertTrue(plan["exceeds_threshold"])
        self.assertTrue(stale.is_active)
        self.assertTrue(fresh_one.is_active)
        self.assertTrue(fresh_two.is_active)

    def test_candidate_over_threshold_is_not_expired_without_force(self):
        stale = self.make("stale", 45)
        self.make("fresh-1", 1)
        self.make("fresh-2", 1)

        count = expire_stale_jobs(days=30, provider="adzuna")

        stale.refresh_from_db()
        self.assertEqual(count, 0)
        self.assertTrue(stale.is_active)

    def test_candidate_within_threshold_is_expired_without_force(self):
        stale = self.make("stale", 45)
        for index in range(4):
            self.make(f"fresh-{index}", 1)

        count = expire_stale_jobs(days=30, provider="adzuna")

        stale.refresh_from_db()
        self.assertEqual(count, 1)
        self.assertFalse(stale.is_active)

    def test_plan_ignores_jobs_that_a_dry_run_would_refresh(self):
        stale = self.make("would-refresh", 45)
        self.make("fresh-1", 1)
        self.make("fresh-2", 1)

        plan = expiry_plan(
            provider="adzuna",
            days=30,
            max_percent=25,
            refreshed_ids={"would-refresh"},
        )

        self.assertEqual(plan["candidate_count"], 0)
        self.assertFalse(plan["exceeds_threshold"])
        self.assertTrue(stale.is_active)


class PreviewProviderJobsTests(TestCase):

    def test_preview_counts_create_and_update_without_writing(self):
        existing = Job.objects.create(
            source="adzuna",
            external_id="100",
            title="Existing title",
            apply_url="https://www.adzuna.in/details/100",
            posted_at=timezone.now() - timedelta(days=2),
            last_seen_at=timezone.now() - timedelta(days=2),
        )

        first = preview_provider_jobs("adzuna", [adzuna_item(id="100")])
        second = preview_provider_jobs(
            "adzuna",
            [adzuna_item(id="200"), adzuna_item(id="100")],
        )

        existing.refresh_from_db()
        self.assertEqual(first["updated"], 1)
        self.assertEqual(first["created"], 0)
        self.assertEqual(second["created"], 1)
        self.assertEqual(second["updated"], 1)
        self.assertEqual(Job.objects.count(), 1)
        self.assertEqual(existing.title, "Existing title")

    def test_preview_tracks_jobs_already_planned_as_creates(self):
        pending_creates = set()

        first = preview_provider_jobs(
            "adzuna",
            [adzuna_item(id="300")],
            pending_creates=pending_creates,
        )
        second = preview_provider_jobs(
            "adzuna",
            [adzuna_item(id="300")],
            pending_creates=pending_creates,
        )

        self.assertEqual(first["created"], 1)
        self.assertEqual(second["updated"], 1)
        self.assertEqual(second["created"], 0)
        self.assertEqual(Job.objects.count(), 0)
