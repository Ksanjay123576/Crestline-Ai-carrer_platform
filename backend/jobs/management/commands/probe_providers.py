from datetime import timedelta
from urllib.parse import urlparse

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from jobs.job_sync import (
    classify_experience_level,
    normalize_adzuna,
    normalize_jobicy,
    normalize_jooble,
)
from jobs.providers.adzuna import ProviderError, search_adzuna
from jobs.providers.jobicy import search_jobicy
from jobs.providers.jooble import search_jooble


def short(value, limit=90):
    text = str(value if value is not None else "")
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit] + "..."


class Command(BaseCommand):
    help = (
        "Call Adzuna/Jooble/Jobicy once and print what they really return. "
        "Read-only: nothing is saved to the database and credentials are "
        "not printed."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--provider",
            choices=["adzuna", "jooble", "jobicy", "all"],
            default="all",
        )
        parser.add_argument("--keyword", default="Python Developer")
        parser.add_argument("--location", default="India")
        parser.add_argument("--limit", type=int, default=3)

    def handle(self, *args, **options):
        providers = (
            ["adzuna", "jooble", "jobicy"]
            if options["provider"] == "all"
            else [options["provider"]]
        )

        configured = {
            "adzuna": bool(settings.ADZUNA_APP_ID and settings.ADZUNA_APP_KEY),
            "jooble": bool(settings.JOOBLE_API_KEY),
            "jobicy": bool(settings.JOBICY_API_URL),
        }

        for provider in providers:
            self.stdout.write(self.style.MIGRATE_HEADING(f"\n=== {provider.upper()} ==="))
            self.stdout.write(f"Credentials configured: {configured[provider]}")

            if not configured[provider]:
                self.stdout.write(self.style.WARNING("Skipped: add the configuration to backend/.env"))
                continue

            self.probe(provider, options)

    def probe(self, provider, options):
        clients = {
            "adzuna": search_adzuna,
            "jooble": search_jooble,
            "jobicy": search_jobicy,
        }
        normalizers = {
            "adzuna": normalize_adzuna,
            "jooble": normalize_jooble,
            "jobicy": normalize_jobicy,
        }
        client = clients[provider]
        normalizer = normalizers[provider]

        try:
            items = client(
                keyword=options["keyword"],
                location=options["location"],
                page=1,
                results_per_page=10,
            )
        except ProviderError as exc:
            self.stdout.write(self.style.ERROR(f"FAILED: {exc}"))
            return

        self.stdout.write(self.style.SUCCESS(f"OK: {len(items)} jobs returned"))

        if not items:
            return

        self.stdout.write(f"Raw fields on first item: {sorted(items[0].keys())}")

        hosts = {}
        with_salary = 0
        estimated_salary = 0
        long_descriptions = 0
        dates = []
        cutoff = timezone.now() - timedelta(days=settings.JOB_MAX_AGE_DAYS)

        for raw in items:
            data = normalizer(raw)
            host = urlparse(data["apply_url"]).netloc
            hosts[host] = hosts.get(host, 0) + 1
            if data["salary_min"] or data["salary_max"]:
                with_salary += 1
            if data["salary_is_estimated"]:
                estimated_salary += 1
            if len(data["description"] or "") > 600:
                long_descriptions += 1
            if data["posted_at"]:
                dates.append(data["posted_at"])

        self.stdout.write(f"Apply-link hosts across {len(items)} jobs: {hosts}")
        self.stdout.write(f"Jobs with parsed salary: {with_salary}/{len(items)}")
        self.stdout.write(f"Salaries flagged as estimated: {estimated_salary}")
        if dates:
            too_old = sum(1 for d in dates if d < cutoff)
            self.stdout.write(
                f"Posted dates: newest {max(dates):%Y-%m-%d}, "
                f"oldest {min(dates):%Y-%m-%d}; "
                f"older than {settings.JOB_MAX_AGE_DAYS} days: {too_old}/{len(dates)}"
            )
        self.stdout.write(f"Descriptions longer than 600 chars: {long_descriptions}/{len(items)}")

        for index, raw in enumerate(items[: options["limit"]], start=1):
            data = normalizer(raw)
            level = classify_experience_level(
                data["title"], data["description"], data["employment_type"]
            )
            self.stdout.write(f"\n--- Sample {index} ---")
            for key in (
                "external_id", "title", "company_name", "location",
                "employment_type", "salary_min", "salary_max",
                "salary_is_estimated", "currency", "source_site", "posted_at",
            ):
                self.stdout.write(f"{key}: {short(data[key])}")
            self.stdout.write(f"experience_level (classified): {level}")
            self.stdout.write(f"apply_url: {short(data['apply_url'], 110)}")
            self.stdout.write(f"description length: {len(data['description'] or '')}")
            self.stdout.write(f"description start: {short(data['description'], 160)}")
