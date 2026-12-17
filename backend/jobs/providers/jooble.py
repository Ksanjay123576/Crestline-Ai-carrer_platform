import requests
from django.conf import settings

from .adzuna import ProviderError, send_with_retry


def search_jooble(keyword, location, page=1, results_per_page=20):
    api_key = settings.JOOBLE_API_KEY
    endpoint = settings.JOOBLE_API_URL

    if not api_key:
        raise ProviderError("Jooble API key is not configured.")

    url = f"{endpoint.rstrip('/')}/{api_key}"

    payload = {
        "keywords": keyword,
        "location": location or "India",
        "page": page,
        "ResultOnPage": results_per_page,
    }

    try:
        response = send_with_retry(
            lambda: requests.post(
                url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=25,
            ),
            "Jooble",
        )
        data = response.json()
    except ValueError:
        raise ProviderError("Jooble returned invalid JSON.") from None

    if not isinstance(data, dict):
        raise ProviderError("Jooble returned an unexpected response.")

    return data.get("jobs", [])
