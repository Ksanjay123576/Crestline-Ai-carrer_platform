
import html
import re
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import Job


BLOCK_TAGS = re.compile(r"</?(?:br|p|li|ul|ol|div|h[1-6])\b[^>]*>", re.IGNORECASE)
ANY_TAG = re.compile(r"<[^>]+>")


def clean_text(value):
    """
    Provider text often contains HTML tags (<b>), entities (&nbsp;) and a
    leading "..." from snippet cutting. Return plain, single-spaced text.
    """
    if not value:
        return ""

    text = html.unescape(str(value)).replace("\xa0", " ")
    text = BLOCK_TAGS.sub(" ", text)
    text = ANY_TAG.sub("", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"^(?:\.{3}|\u2026)\s*", "", text)

    return text


def parse_posted_date(value):
    if not value:
        return None

    if isinstance(value, datetime):
        parsed = value
    else:
        parsed = parse_datetime(str(value))

    if parsed and timezone.is_naive(parsed):
        parsed = timezone.make_aware(
            parsed,
            timezone.get_current_timezone(),
        )

    return parsed


def parse_salary(value):
    """
    Convert a numeric salary value into a positive Decimal.

    Invalid, zero, negative, and missing values return None.
    """
    if value is None or value == "":
        return None

    try:
        amount = Decimal(str(value).replace(",", "").strip())

        if not amount.is_finite() or amount <= 0:
            return None

        return amount

    except (InvalidOperation, ValueError, TypeError):
        return None


def normalize_adzuna_salary(salary_min, salary_max):
    """
    Adzuna's India API provides annual salary values in INR.

    Zero or invalid values are treated as unavailable.
    Invalid ranges are discarded.
    """
    minimum = parse_salary(salary_min)
    maximum = parse_salary(salary_max)

    if minimum is not None and maximum is not None:
        if minimum > maximum:
            return None, None

    return minimum, maximum


def detect_salary_currency(text):
    """
    Identify currency only when the salary text contains
    an explicit currency code or recognizable symbol.
    """
    currency_patterns = {
        "INR": r"₹|\bINR\b|\bRs\.?\b|\brupees?\b",
        "USD": r"\bUSD\b|US\$",
        "GBP": r"£|\bGBP\b",
        "EUR": r"€|\bEUR\b",
        "CAD": r"C\$|\bCAD\b",
        "AUD": r"A\$|\bAUD\b",
        "AED": r"\bAED\b",
        "SGD": r"\bSGD\b",
    }

    detected = []

    for currency, pattern in currency_patterns.items():
        if re.search(pattern, text, re.IGNORECASE):
            detected.append(currency)

    # Conflicting currencies should never be guessed.
    if len(detected) != 1:
        return None

    return detected[0]


def parse_jooble_salary(value):
    """
    Parse Jooble salary only when:
    1. Currency is identifiable.
    2. Annual pay period is identifiable.
    3. One or two valid salary amounts are present.

    Supports examples:
    - INR 500000 - 800000 per annum
    - ₹5,00,000 - ₹8,00,000 per year
    - 8 LPA
    - 8.5 LPA

    Ambiguous values such as '8.00' are ignored.
    """
    if not value:
        return None, None, None

    text = str(value).strip()
    lower_text = text.lower()

    # LPA and lakh-per-annum explicitly indicate INR annually.
    is_lpa = bool(
        re.search(r"\blpa\b|\blakhs?\s*(?:per\s+annum|p\.?a\.?)", lower_text)
    )

    currency = detect_salary_currency(text)

    if is_lpa:
        if currency not in (None, "INR"):
            return None, None, None

        currency = "INR"

    if not currency:
        return None, None, None

    annual_pattern = (
        r"\bper\s+annum\b"
        r"|\bper\s+year\b"
        r"|\bannually\b"
        r"|\bannual(?:ly)?\b"
        r"|\byearly\b"
        r"|\bp\.?a\.?\b"
        r"|\ba\s+year\b"
        r"|/\s*(?:yr|year)\b"
        r"|\blpa\b"
        r"|\blakhs?\s*(?:per\s+annum|p\.?a\.?)"
    )

    if not re.search(annual_pattern, lower_text):
        return None, None, None

    number_strings = re.findall(
        r"\d[\d,]*(?:\.\d+)?",
        text,
    )

    if not number_strings or len(number_strings) > 2:
        return None, None, None

    try:
        amounts = [
            Decimal(number.replace(",", ""))
            for number in number_strings
        ]

        if any(
            not amount.is_finite() or amount <= 0
            for amount in amounts
        ):
            return None, None, None

        if is_lpa:
            amounts = [
                amount * Decimal("100000")
                for amount in amounts
            ]

        minimum = amounts[0]
        maximum = amounts[1] if len(amounts) == 2 else None

        if maximum is not None and minimum > maximum:
            return None, None, None

        return minimum, maximum, currency

    except (InvalidOperation, ValueError):
        return None, None, None


RANGE_SEPARATOR = r"(?:-|\u2013|\u2014|to)"

EXPERIENCE_CONTEXT = (
    r"\bexperience\b|\bexp\b|\bneeds?\b|\brequires?\b"
    r"|\brequired\b|\bminimum\b|\bmin\b"
)


def extract_experience_requirements(text, require_context=True):
    """
    Extract required years of experience.

    Handles hyphen, en dash and "to" ranges (0-1, 0\u20131, 3 to 5).
    Years must appear near words like experience/exp/needs/required,
    unless require_context is False (used for job titles).
    """
    text = (text or "").lower()
    requirements = []
    range_spans = []

    def has_context(match):
        if not require_context:
            return True

        prefix = text[max(0, match.start() - 40):match.start()]
        suffix = text[match.end():match.end() + 45]

        return bool(
            re.search(EXPERIENCE_CONTEXT, prefix)
            or re.search(EXPERIENCE_CONTEXT, suffix)
        )

    range_pattern = (
        r"(\d+(?:\.\d+)?)\s*"
        + RANGE_SEPARATOR
        + r"\s*(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\b"
    )

    for match in re.finditer(range_pattern, text):
        if has_context(match):
            requirements.append(float(match.group(1)))
            range_spans.append(match.span())

    single_pattern = r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\b"

    for match in re.finditer(single_pattern, text):
        if any(start <= match.start() < end for start, end in range_spans):
            continue

        if has_context(match):
            requirements.append(float(match.group(1)))

    return requirements


def classify_experience_level(title, description, employment_type=""):

    title_text = (title or "").lower()

    combined_text = " ".join([
        title or "",
        description or "",
        employment_type or "",
    ]).lower()

    # 1. Strong senior-level title indicators.
    senior_title_patterns = [
        r"\bsenior\b",
        r"\bsr\.?\b",
        r"\blead\b",
        r"\bprincipal\b",
        r"\barchitect\b",
        r"\bmanager\b",
        r"\bhead of\b",
    ]

    if any(
        re.search(pattern, title_text)
        for pattern in senior_title_patterns
    ):
        return "senior"

    # 2. Extract explicit experience requirements.
    experience_values = extract_experience_requirements(
        combined_text
    ) + extract_experience_requirements(
        title_text,
        require_context=False,
    )

    if experience_values:
        minimum_required = min(experience_values)

        if minimum_required == 0:
            return "fresher"

        if minimum_required <= 2:
            return "entry"

        if minimum_required <= 4:
            return "mid"

        return "senior"

    # 3. Explicit fresher indicators.
    fresher_patterns = [
        r"\bfresher\b",
        r"\bfreshers\b",
        r"\bno experience required\b",
        r"\bzero experience\b",
        r"\bgraduate trainee\b",
        r"\binternship\b",
        r"\bintern\b",
        r"\btrainee\b",
    ]

    if any(
        re.search(pattern, combined_text)
        for pattern in fresher_patterns
    ):
        return "fresher"

    # 4. Entry-level title indicators.
    entry_patterns = [
        r"\bjunior\b",
        r"\bentry.level\b",
        r"\bassociate\b",
    ]

    if any(
        re.search(pattern, title_text)
        for pattern in entry_patterns
    ):
        return "entry"

    # 5. Mid-level title indicators.
    mid_patterns = [
        r"\bmid.level\b",
        r"\bintermediate\b",
    ]

    if any(
        re.search(pattern, title_text)
        for pattern in mid_patterns
    ):
        return "mid"

    return "not_specified"


def normalize_adzuna(item):
    company = item.get("company") or {}
    location = item.get("location") or {}

    salary_min, salary_max = normalize_adzuna_salary(
        item.get("salary_min"),
        item.get("salary_max"),
    )

    predicted = str(
        item.get("salary_is_predicted", "0")
    ).strip().lower() in ("1", "true")

    return {
        "source": "adzuna",
        "external_id": str(item.get("id", "")),
        "title": clean_text(item.get("title")),
        "company_name": clean_text(company.get("display_name")),
        "location": clean_text(location.get("display_name")),
        "description": clean_text(item.get("description")),
        "apply_url": item.get("redirect_url") or "",
        "salary_min": salary_min,
        "salary_max": salary_max,
        "salary_is_estimated": bool(
            predicted and (salary_min or salary_max)
        ),
        "currency": "INR",
        "employment_type": clean_text(item.get("contract_type")),
        "source_site": "",
        "posted_at": parse_posted_date(item.get("created")),
    }


def normalize_jooble(item):
    salary_min, salary_max, currency = parse_jooble_salary(
        item.get("salary")
    )

    return {
        "source": "jooble",
        "external_id": str(item.get("id", "")),
        "title": clean_text(item.get("title")),
        "company_name": clean_text(item.get("company")),
        "location": clean_text(item.get("location")),
        "description": clean_text(item.get("snippet")),
        "apply_url": item.get("link") or "",
        "salary_min": salary_min,
        "salary_max": salary_max,
        "salary_is_estimated": False,
        "currency": currency or "INR",
        "employment_type": clean_text(item.get("type")),
        "source_site": clean_text(item.get("source"))[:150],
        "posted_at": parse_posted_date(item.get("updated")),
    }


def format_jobicy_location(value):
    cleaned = clean_text(value)
    tokens = {
        part.strip().lower()
        for part in cleaned.replace(";", ",").split(",")
        if part.strip()
    }

    if "india" in tokens:
        return "India (Remote)"
    if tokens & {"anywhere", "worldwide", "global"}:
        return "Remote (Worldwide)"
    if tokens & {"apac", "asia"}:
        return "Remote (APAC, includes India)"
    return cleaned


def normalize_jobicy(item):
    job_types = item.get("jobType")

    if isinstance(job_types, list):
        employment_type = clean_text(", ".join(str(value) for value in job_types))
    else:
        employment_type = clean_text(job_types)

    salary_min = parse_salary(item.get("annualSalaryMin"))
    salary_max = parse_salary(item.get("annualSalaryMax"))

    if (
        salary_min is not None
        and salary_max is not None
        and salary_min > salary_max
    ):
        salary_min = None
        salary_max = None

    currency = clean_text(item.get("salaryCurrency")).upper() or "USD"

    return {
        "source": "jobicy",
        "external_id": str(item.get("id", "")),
        "title": clean_text(item.get("jobTitle")),
        "company_name": clean_text(item.get("companyName")),
        "location": format_jobicy_location(item.get("jobGeo")),
        "description": clean_text(
            item.get("jobDescription") or item.get("jobExcerpt")
        ),
        "apply_url": item.get("url") or "",
        "salary_min": salary_min,
        "salary_max": salary_max,
        "salary_is_estimated": False,
        "currency": currency,
        "employment_type": employment_type,
        "source_site": "",
        "posted_at": parse_posted_date(item.get("pubDate")),
    }


NORMALIZERS = {
    "adzuna": normalize_adzuna,
    "jooble": normalize_jooble,
    "jobicy": normalize_jobicy,
}


def prepare_provider_jobs(provider, items):
    """
    Validate and normalize provider items without touching the database.
    Returns (prepared_items, skipped_old_count).
    """
    if provider not in NORMALIZERS:
        raise ValueError(f"Unsupported provider: {provider}")

    normalize = NORMALIZERS[provider]
    cutoff = timezone.now() - timedelta(days=settings.JOB_MAX_AGE_DAYS)
    prepared = []
    skipped_old = 0

    for item in items:
        data = normalize(item)

        if (
            not data["external_id"]
            or not data["title"]
            or not data["apply_url"].startswith(("http://", "https://"))
        ):
            continue

        # Providers sometimes return very old postings; do not store them.
        if data["posted_at"] and data["posted_at"] < cutoff:
            skipped_old += 1
            continue

        data["experience_level"] = classify_experience_level(
            title=data["title"],
            description=data["description"],
            employment_type=data["employment_type"],
        )
        prepared.append(data)

    return prepared, skipped_old


OPTIONAL_TEXT_FIELDS = (
    "company_name",
    "location",
    "description",
    "employment_type",
    "source_site",
)


def build_existing_job_updates(existing, data, fetched_at):
    """
    Merge a provider response into an existing job.

    Missing or blank optional values keep the stored value, so a thinner
    response from a provider does not erase useful information. A valid
    replacement apply_url is always stored.
    """
    updates = {
        "title": data["title"],
        "apply_url": data["apply_url"],
        "is_active": True,
        "last_seen_at": fetched_at,
    }

    for field in OPTIONAL_TEXT_FIELDS:
        value = data.get(field)
        if value:
            updates[field] = value

    if data.get("posted_at") is not None:
        updates["posted_at"] = data["posted_at"]

    salary_min = data.get("salary_min")
    salary_max = data.get("salary_max")

    if salary_min is not None:
        updates["salary_min"] = salary_min
    if salary_max is not None:
        updates["salary_max"] = salary_max

    # Only touch salary metadata when the response actually carries salary.
    if salary_min is not None or salary_max is not None:
        if data.get("currency"):
            updates["currency"] = data["currency"]
        updates["salary_is_estimated"] = data.get(
            "salary_is_estimated", False
        )

    updates["experience_level"] = classify_experience_level(
        title=updates["title"],
        description=updates.get("description", existing.description),
        employment_type=updates.get(
            "employment_type", existing.employment_type
        ),
    )

    return updates


def save_provider_jobs(provider, items):
    prepared, skipped_old = prepare_provider_jobs(provider, items)

    created_count = 0
    updated_count = 0

    for data in prepared:
        fetched_at = timezone.now()
        existing = (
            Job.objects
            .filter(source=provider, external_id=data["external_id"])
            .first()
        )

        if existing is not None:
            updates = build_existing_job_updates(existing, data, fetched_at)
            for field, value in updates.items():
                setattr(existing, field, value)
            existing.save()
            updated_count += 1
            continue

        create_values = {
            key: value
            for key, value in data.items()
            if key not in ("source", "external_id")
        }
        create_values.update({
            "is_active": True,
            "last_seen_at": fetched_at,
        })

        Job.objects.create(
            source=provider,
            external_id=data["external_id"],
            **create_values,
        )
        created_count += 1

    return {
        "fetched": len(prepared),
        "created": created_count,
        "updated": updated_count,
        "skipped_old": skipped_old,
    }


def preview_provider_jobs(provider, items, pending_creates=None):
    """
    Report what save_provider_jobs would do for these items without writing.
    `pending_creates` tracks external ids that earlier searches in the same
    dry run would already have created, so repeated results count as updates.
    """
    prepared, skipped_old = prepare_provider_jobs(provider, items)
    external_ids = [data["external_id"] for data in prepared]

    existing_ids = set()
    if external_ids:
        existing_ids = set(
            Job.objects
            .filter(source=provider, external_id__in=external_ids)
            .values_list("external_id", flat=True)
        )

    new_ids = pending_creates if pending_creates is not None else set()
    created_count = 0
    updated_count = 0

    for external_id in external_ids:
        if external_id in existing_ids or external_id in new_ids:
            updated_count += 1
        else:
            created_count += 1
            new_ids.add(external_id)

    return {
        "fetched": len(prepared),
        "created": created_count,
        "updated": updated_count,
        "skipped_old": skipped_old,
        "external_ids": external_ids,
    }


def stale_jobs_queryset(days=None, provider=None, refreshed_ids=None):
    """
    Active jobs that have not been seen within `days`.
    Optionally limited to one provider, or excluding jobs that a dry run
    predicts would be refreshed.
    """
    days = settings.JOB_EXPIRY_DAYS if days is None else days
    cutoff = timezone.now() - timedelta(days=days)

    queryset = (
        Job.objects
        .filter(is_active=True)
        .filter(
            Q(last_seen_at__lt=cutoff)
            | Q(last_seen_at__isnull=True, created_at__lt=cutoff)
        )
    )

    if provider:
        queryset = queryset.filter(source=provider)

    if refreshed_ids:
        queryset = queryset.exclude(external_id__in=list(refreshed_ids))

    return queryset


def expiry_plan(provider=None, days=None, max_percent=None, refreshed_ids=None):
    """Calculate what an expiry run would do, without changing any rows."""
    days = settings.JOB_EXPIRY_DAYS if days is None else days
    max_percent = (
        settings.JOB_EXPIRY_MAX_PERCENT
        if max_percent is None
        else max_percent
    )

    active = Job.objects.filter(is_active=True)
    if provider:
        active = active.filter(source=provider)
    active_count = active.count()

    candidates = stale_jobs_queryset(
        days=days,
        provider=provider,
        refreshed_ids=refreshed_ids,
    )
    candidate_count = candidates.count()

    percent = (candidate_count * 100.0 / active_count) if active_count else 0.0
    exceeds_threshold = (
        active_count > 0
        and candidate_count * 100 > active_count * max_percent
    )

    return {
        "provider": provider,
        "days": days,
        "max_percent": max_percent,
        "active_count": active_count,
        "candidate_count": candidate_count,
        "percent": percent,
        "exceeds_threshold": exceeds_threshold,
    }


def expire_stale_jobs(days=None, provider=None, force=False, max_percent=None):
    """
    Mark jobs inactive when no sync has seen them for `days` days.
    Rows are kept (applications may refer to them); they are only hidden.
    Refuses to deactivate more than `max_percent` of a provider's active jobs
    unless `force=True`. Returns the number of jobs deactivated.
    """
    plan = expiry_plan(
        provider=provider,
        days=days,
        max_percent=max_percent,
    )

    if plan["exceeds_threshold"] and not force:
        return 0

    return (
        stale_jobs_queryset(days=plan["days"], provider=provider)
        .update(is_active=False)
    )
