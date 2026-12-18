import requests
from django.conf import settings

from .adzuna import ProviderError, send_with_retry

# Jobicy's public Jobs API returns at most 100 listings per request.
MAX_RESULTS = 100


def search_jobicy(keyword, location="", page=1, results_per_page=20):
    """
    Search Jobicy's public remote-jobs feed.

    Jobicy has no page parameter, so later pages fetch a larger batch from
    the start and slice out the requested page. The public feed needs no
    API key.
    """
    url = settings.JOBICY_API_URL
    page = max(1, int(page or 1))
    results_per_page = max(1, int(results_per_page or 20))
    count = min(MAX_RESULTS, page * results_per_page)

    params = {
        "count": count,
        "tag": keyword,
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

    start = (page - 1) * results_per_page

    return jobs[start:start + results_per_page]
