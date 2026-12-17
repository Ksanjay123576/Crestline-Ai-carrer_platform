from datetime import timedelta

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from jobs.job_sync import (
    classify_experience_level,
    clean_text,
    expire_stale_jobs,
    normalize_adzuna,
    normalize_jooble,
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

    def test_unknown_provider_is_rejected(self):
        with self.assertRaises(ValueError):
            save_provider_jobs("linkedin", [])


class ExpiryTests(TestCase):

    def make(self, external_id, last_seen_days_ago):
        job = Job.objects.create(
            source="adzuna", external_id=external_id, title="Dev",
            apply_url="https://example.com/x",
            last_seen_at=timezone.now() - timedelta(days=last_seen_days_ago),
        )
        return job

    def test_unseen_jobs_are_deactivated_and_recent_ones_kept(self):
        stale = self.make("stale", 30)
        fresh = self.make("fresh", 1)

        count = expire_stale_jobs(days=14)

        stale.refresh_from_db()
        fresh.refresh_from_db()
        self.assertEqual(count, 1)
        self.assertFalse(stale.is_active)
        self.assertTrue(fresh.is_active)

    def test_reappearing_job_is_reactivated(self):
        job = self.make("back", 30)
        expire_stale_jobs(days=14)

        save_provider_jobs("adzuna", [adzuna_item(id="back")])

        job.refresh_from_db()
        self.assertTrue(job.is_active)
