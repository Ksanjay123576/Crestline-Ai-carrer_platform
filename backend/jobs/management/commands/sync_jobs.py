
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from jobs.models import JobSyncRun
from jobs.job_sync import expire_stale_jobs, save_provider_jobs
from jobs.providers.adzuna import search_adzuna, ProviderError
from jobs.providers.jooble import search_jooble


class Command(BaseCommand):
    help = "Fetch and synchronize jobs from Adzuna and Jooble."

    def add_arguments(self, parser):
        parser.add_argument(
            "--provider",
            choices=["adzuna", "jooble", "all"],
            default="all",
        )
        parser.add_argument("--keyword", action="append", dest="keywords")
        parser.add_argument("--location", action="append", dest="locations")
        parser.add_argument("--pages", type=int, default=1)
        parser.add_argument("--results", type=int, default=10)
        parser.add_argument(
            "--no-expire",
            action="store_true",
            help="Do not deactivate jobs that sync has not seen recently.",
        )

    def handle(self, *args, **options):
        providers = (
            ["adzuna", "jooble"]
            if options["provider"] == "all"
            else [options["provider"]]
        )

        keywords = options["keywords"] or settings.JOB_SYNC_KEYWORDS
        locations = options["locations"] or settings.JOB_SYNC_LOCATIONS

        pages = options["pages"]
        results = options["results"]

        if not 1 <= pages <= 3:
            raise CommandError("Pages must be between 1 and 3.")

        if not 1 <= results <= 50:
            raise CommandError("Results must be between 1 and 50.")

        statuses = []

        for provider in providers:
            for keyword in keywords:
                for location in locations:
                    statuses.append(
                        self.sync_one(
                            provider, keyword, location, pages, results
                        )
                    )

        # Only expire when at least one search worked, so a provider
        # outage cannot hide the whole job list.
        if not options["no_expire"] and "success" in statuses:
            expired = expire_stale_jobs()
            self.stdout.write(f"Expired {expired} stale job(s).")

    def sync_one(self, provider, keyword, location, pages, results):
        run = JobSyncRun.objects.create(
            provider=provider,
            keyword=keyword,
            location=location,
        )

        self.stdout.write(
            f"Searching {provider}: {keyword} in {location}"
        )

        clients = {
            "adzuna": search_adzuna,
            "jooble": search_jooble,
        }

        total_fetched = 0
        total_created = 0
        total_updated = 0
        errors = []

        try:
            client = clients[provider]

            for page in range(1, pages + 1):
                items = client(
                    keyword=keyword,
                    location=location,
                    page=page,
                    results_per_page=results,
                )

                if not isinstance(items, list):
                    raise ProviderError(
                        f"{provider} returned an unexpected response."
                    )

                counts = save_provider_jobs(provider, items)

                total_fetched += counts["fetched"]
                total_created += counts["created"]
                total_updated += counts["updated"]

                if not items:
                    break

            run.status = "success"

        except ProviderError as exc:
            errors.append(str(exc))
            run.status = "partial" if total_fetched else "failed"

        except Exception:
            run.status = "partial" if total_fetched else "failed"
            run.error_message = "Unexpected synchronization error."
            run.finished_at = timezone.now()
            run.fetched_count = total_fetched
            run.created_count = total_created
            run.updated_count = total_updated
            run.save()
            raise

        run.fetched_count = total_fetched
        run.created_count = total_created
        run.updated_count = total_updated
        run.error_message = "\n".join(errors)
        run.finished_at = timezone.now()
        run.save()

        if run.status == "success":
            self.stdout.write(
                self.style.SUCCESS(
                    f"SUCCESS: {provider} | "
                    f"Fetched: {total_fetched} | "
                    f"Created: {total_created} | "
                    f"Updated: {total_updated}"
                )
            )
        else:
            self.stderr.write(
                self.style.ERROR(
                    f"FAILED: {provider} | {'; '.join(errors)}"
                )
            )

        return run.status
