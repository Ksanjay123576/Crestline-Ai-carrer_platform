import requests
from django.conf import settings

from .adzuna import ProviderError, send_with_retry

# Jobicy's public Jobs API returns at most 100 listings per request.
MAX_RESULTS = 100

# Jobicy is a worldwide remote feed and has no India-only location slug.
# These are the eligibility labels that include candidates based in India
# (or that are open worldwide / across Asia-Pacific).
INDIA_ELIGIBLE_GEO_TOKENS = {
    "india",
    "anywhere",
    "worldwide",
    "global",
    "apac",
    "asia",
}


def _geo_tokens(item):
    geo = item.get("jobGeo") if isinstance(item, dict) else ""

    if isinstance(geo, list):
        geo = ", ".join(str(part) for part in geo)

    if not geo:
        return []

    return [
        part.strip().lower()
        for part in str(geo).replace(";", ",").split(",")
        if part.strip()
    ]


def is_india_eligible_job(item):
    """True when a Jobicy listing accepts applicants in India."""
    return any(
        token in INDIA_ELIGIBLE_GEO_TOKENS
        or any(
            word in INDIA_ELIGIBLE_GEO_TOKENS
            for word in token.replace("/", " ").replace("-", " ").split()
        )
        for token in _geo_tokens(item)
    )


def search_jobicy(keyword, location="", page=1, results_per_page=20):
    """
    Search Jobicy's public remote-jobs feed for roles open to India.

    Jobicy has no page parameter, so one batch of up to 100 listings is
    fetched and the requested page is sliced out of the India-eligible
    listings. The public feed needs no API key.
    """
    url = settings.JOBICY_API_URL
    page = max(1, int(page or 1))
    results_per_page = max(1, int(results_per_page or 20))

    params = {
        "count": MAX_RESULTS,
        "tag": keyword,
        # Narrow server-side to Asia-Pacific / worldwide first, then keep
        # only listings whose own geographic eligibility includes India.
        "geo": "apac,anywhere",
    }

    try:
        response = send_with_retry(
            lambda: requests.get(url, params=params, timeout=25),
            "Jobicy",
        )
        data = response.json()
    except ValueError:
        raise ProviderError("Jobicy returned invalid JSON.") from None

    if not isinstance(data, dict):
        raise ProviderError("Jobicy returned an unexpected response.")

    jobs = data.get("jobs", [])

    if not isinstance(jobs, list):
        raise ProviderError("Jobicy returned an unexpected response.")

    eligible_jobs = [item for item in jobs if is_india_eligible_job(item)]
    start = (page - 1) * results_per_page

    return eligible_jobs[start:start + results_per_page]
