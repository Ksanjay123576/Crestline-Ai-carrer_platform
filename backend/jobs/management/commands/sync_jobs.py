from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from jobs.models import JobSyncRun
from jobs.job_sync import (
    expire_stale_jobs,
    expiry_plan,
    preview_provider_jobs,
    save_provider_jobs,
    stale_jobs_queryset,
)
from jobs.providers.adzuna import search_adzuna, ProviderError
from jobs.providers.jobicy import search_jobicy
from jobs.providers.jooble import search_jooble

def get_client(provider):
    # Resolve at call time so tests and patches can replace the functions.
    clients = {
        "adzuna": search_adzuna,
        "jooble": search_jooble,
        "jobicy": search_jobicy,
    }
    return clients[provider]


class Command(BaseCommand):
    help = "Fetch and synchronize jobs from Adzuna, Jooble and Jobicy."

    def add_arguments(self, parser):
        parser.add_argument(
            "--provider",
            choices=["adzuna", "jooble", "jobicy", "all"],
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
        parser.add_argument(
            "--force-expire",
            action="store_true",
            help=(
                "Expire even when the candidate share exceeds the safety "
                "threshold. Failed or empty provider syncs are never expired."
            ),
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help=(
                "Call the providers and report what would change without "
                "writing to the database."
            ),
        )

    def handle(self, *args, **options):
        providers = (
            ["adzuna", "jooble", "jobicy"]
            if options["provider"] == "all"
            else [options["provider"]]
        )

        keywords = options["keywords"] or settings.JOB_SYNC_KEYWORDS
        locations = options["locations"] or settings.JOB_SYNC_LOCATIONS

        if not keywords:
            raise CommandError(
                "No sync keywords configured. Set JOB_SYNC_KEYWORDS or pass "
                "--keyword."
            )

        if not locations:
            raise CommandError(
                "No sync locations configured. Set JOB_SYNC_LOCATIONS or pass "
                "--location."
            )

        pages = options["pages"]
        results = options["results"]

        if not 1 <= pages <= 3:
            raise CommandError("Pages must be between 1 and 3.")

        if not 1 <= results <= 50:
            raise CommandError("Results must be between 1 and 50.")

        if options["dry_run"]:
            self.dry_run(providers, keywords, locations, pages, results, options)
            return

        for provider in providers:
            provider_failed = False
            provider_fetched = 0

            for keyword in keywords:
                for location in locations:
                    outcome = self.sync_one(
                        provider, keyword, location, pages, results
                    )
                    provider_fetched += outcome["fetched"]

                    if outcome["status"] != "success":
                        provider_failed = True

            self.expire_provider(
                provider=provider,
                healthy=not provider_failed,
                fetched=provider_fetched,
                options=options,
            )

    def sync_one(self, provider, keyword, location, pages, results):
        run = JobSyncRun.objects.create(
            provider=provider,
            keyword=keyword,
            location=location,
        )

        self.stdout.write(
            f"Searching {provider}: {keyword} in {location}"
        )

        client = get_client(provider)

        total_fetched = 0
        total_created = 0
        total_updated = 0
        errors = []

        try:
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

        return {
            "status": run.status,
            "fetched": total_fetched,
            "created": total_created,
            "updated": total_updated,
        }

    def expire_provider(self, provider, healthy, fetched, options):
        if options["no_expire"]:
            self.stdout.write(
                f"Expiry skipped for {provider}: --no-expire was given."
            )
            return 0

        if not healthy:
            self.stdout.write(
                self.style.WARNING(
                    f"Expiry skipped for {provider}: at least one configured "
                    f"search failed. No {provider} jobs were deactivated."
                )
            )
            return 0

        if fetched == 0:
            self.stdout.write(
                self.style.WARNING(
                    f"Expiry skipped for {provider}: all searches succeeded "
                    f"but returned zero usable jobs. No {provider} jobs were "
                    f"deactivated."
                )
            )
            return 0

        plan = expiry_plan(provider=provider)

        if plan["exceeds_threshold"] and not options["force_expire"]:
            self.stdout.write(
                self.style.WARNING(
                    f"Expiry skipped for {provider}: "
                    f"{plan['candidate_count']} of {plan['active_count']} "
                    f"active jobs ({plan['percent']:.1f}%) would expire, "
                    f"which exceeds the {plan['max_percent']}% safety "
                    f"threshold. Review the candidates and re-run with "
                    f"--force-expire only if this is intended."
                )
            )
            return 0

        expired = expire_stale_jobs(
            provider=provider,
            force=options["force_expire"],
        )

        if expired:
            self.stdout.write(
                self.style.WARNING(
                    f"Expired {expired} stale {provider} job(s)."
                )
            )
        else:
            self.stdout.write(f"No stale {provider} jobs to expire.")

        return expired

    def dry_run(self, providers, keywords, locations, pages, results, options):
        self.stdout.write(
            self.style.MIGRATE_HEADING(
                "DRY RUN: no database changes will be made."
            )
        )
        self.stdout.write("Planned searches:")

        for provider in providers:
            for keyword in keywords:
                for location in locations:
                    self.stdout.write(
                        f"  {provider} | keyword={keyword!r} | "
                        f"location={location!r} | pages={pages} | "
                        f"results_per_page={results}"
                    )

        for provider in providers:
            provider_failed = False
            fetched_total = 0
            refreshed_ids = set()
            pending_creates = set()
            client = get_client(provider)

            for keyword in keywords:
                for location in locations:
                    for page in range(1, pages + 1):
                        label = (
                            f"{provider} | keyword={keyword!r} | "
                            f"location={location!r} | page={page}"
                        )

                        try:
                            items = client(
                                keyword=keyword,
                                location=location,
                                page=page,
                                results_per_page=results,
                            )

                            if not isinstance(items, list):
                                raise ProviderError(
                                    f"{provider} returned an unexpected "
                                    f"response."
                                )

                        except ProviderError as exc:
                            provider_failed = True
                            self.stdout.write(
                                self.style.ERROR(
                                    f"[DRY RUN] {label}: FAILED - {exc}"
                                )
                            )
                            break

                        counts = preview_provider_jobs(
                            provider,
                            items,
                            pending_creates=pending_creates,
                        )
                        fetched_total += counts["fetched"]
                        refreshed_ids.update(counts["external_ids"])

                        self.stdout.write(
                            f"[DRY RUN] {label}: fetched={counts['fetched']} "
                            f"would_create={counts['created']} "
                            f"would_update={counts['updated']} "
                            f"skipped_old={counts['skipped_old']}"
                        )

                        if not items:
                            break

            self.dry_run_expiry(
                provider=provider,
                healthy=not provider_failed,
                fetched_total=fetched_total,
                refreshed_ids=refreshed_ids,
                options=options,
            )

    def dry_run_expiry(
        self,
        provider,
        healthy,
        fetched_total,
        refreshed_ids,
        options,
    ):
        if options["no_expire"]:
            self.stdout.write(
                f"[DRY RUN] Expiry for {provider}: skipped (--no-expire)."
            )
            return

        if not healthy:
            self.stdout.write(
                self.style.WARNING(
                    f"[DRY RUN] Expiry for {provider}: skipped because at "
                    f"least one search failed."
                )
            )
            return

        if fetched_total == 0:
            self.stdout.write(
                self.style.WARNING(
                    f"[DRY RUN] Expiry for {provider}: skipped because "
                    f"searches returned zero usable jobs."
                )
            )
            return

        plan = expiry_plan(provider=provider, refreshed_ids=refreshed_ids)
        candidates = list(
            stale_jobs_queryset(
                provider=provider,
                refreshed_ids=refreshed_ids,
            )
            .values_list("id", "title")[:10]
        )

        self.stdout.write(
            f"[DRY RUN] Expiry for {provider}: "
            f"{plan['candidate_count']} of {plan['active_count']} active jobs "
            f"({plan['percent']:.1f}%) would expire "
            f"(threshold {plan['max_percent']}%)."
        )

        for job_id, title in candidates:
            self.stdout.write(
                f"    would expire: id={job_id} title={title[:80]!r}"
            )

        if plan["candidate_count"] > len(candidates):
            self.stdout.write(
                f"    ... and {plan['candidate_count'] - len(candidates)} more"
            )

        if plan["exceeds_threshold"]:
            if options["force_expire"]:
                self.stdout.write(
                    self.style.WARNING(
                        f"[DRY RUN] Expiry for {provider}: would run only "
                        f"because --force-expire was given (exceeds threshold)."
                    )
                )
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f"[DRY RUN] Expiry for {provider}: would be skipped "
                        f"because {plan['percent']:.1f}% exceeds the "
                        f"{plan['max_percent']}% safety threshold. Re-run "
                        f"with --force-expire if this is intended."
                    )
                )
        elif plan["candidate_count"]:
            self.stdout.write(
                f"[DRY RUN] Expiry for {provider}: would deactivate "
                f"{plan['candidate_count']} job(s)."
            )
        else:
            self.stdout.write(
                f"[DRY RUN] Expiry for {provider}: no jobs would expire."
            )
