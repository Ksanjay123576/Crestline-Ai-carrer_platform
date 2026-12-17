import time

import requests
from django.conf import settings

# One failed network call should not fail a whole sync.
RETRY_ATTEMPTS = 3
RETRY_DELAYS = (1, 3)  # seconds to wait before the 2nd and 3rd attempt
RETRY_STATUS_CODES = (502, 503, 504)


class ProviderError(Exception):
    pass


def root_cause_name(exc):
    """Name (class only) of the innermost error, e.g. NameResolutionError."""
    current = exc

    for _ in range(5):
        inner = getattr(current, "reason", None)

        if inner is None and getattr(current, "args", None):
            first = current.args[0]
            inner = first if isinstance(first, BaseException) else None

        if inner is None:
            break

        current = inner

    return type(current).__name__


def send_with_retry(send, provider):
    """
    Call send() and return the response. Connection problems, timeouts and
    502/503/504 are retried; other HTTP errors (401, 403, 429, 500, ...)
    are not, because repeating them would not help.
    """
    last_error = None

    for attempt in range(RETRY_ATTEMPTS):
        has_more_attempts = attempt < RETRY_ATTEMPTS - 1

        try:
            response = send()
            response.raise_for_status()
            return response

        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else None

            if status in RETRY_STATUS_CODES and has_more_attempts:
                last_error = exc
                time.sleep(RETRY_DELAYS[attempt])
                continue

            raise ProviderError(describe_request_error(provider, exc)) from None

        except (requests.ConnectionError, requests.Timeout) as exc:
            last_error = exc

            if has_more_attempts:
                time.sleep(RETRY_DELAYS[attempt])

        except requests.RequestException as exc:
            raise ProviderError(describe_request_error(provider, exc)) from None

    raise ProviderError(describe_request_error(provider, last_error)) from None


def describe_request_error(provider, exc):
    """
    Build a safe error message.

    Never use str(exc): requests includes the full URL in it, and the URL
    contains API credentials (Adzuna: query string, Jooble: path).
    """
    if isinstance(exc, requests.Timeout):
        return f"{provider} request timed out."

    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        code = exc.response.status_code

        if code == 429:
            return f"{provider} rate limit reached (HTTP 429)."

        if code in (401, 403):
            return f"{provider} rejected the credentials (HTTP {code})."

        return f"{provider} returned HTTP {code}."

    if isinstance(exc, requests.ConnectionError):
        return f"Could not connect to {provider} ({root_cause_name(exc)})."

    return f"{provider} request failed."


def search_adzuna(keyword, location, page=1, results_per_page=20):
    app_id = settings.ADZUNA_APP_ID
    app_key = settings.ADZUNA_APP_KEY
    country = settings.ADZUNA_COUNTRY

    if not app_id or not app_key:
        raise ProviderError("Adzuna credentials are not configured.")

    url = (
        f"https://api.adzuna.com/v1/api/jobs/"
        f"{country}/search/{page}"
    )

    params = {
        "app_id": app_id,
        "app_key": app_key,
        "results_per_page": results_per_page,
        "what": keyword,
        "sort_by": "date",
        "max_days_old": settings.JOB_MAX_AGE_DAYS,
        "content-type": "application/json",
    }

    if location:
        params["where"] = location

    try:
        response = send_with_retry(
            lambda: requests.get(url, params=params, timeout=25),
            "Adzuna",
        )
        data = response.json()
    except ValueError:
        raise ProviderError("Adzuna returned invalid JSON.") from None

    if not isinstance(data, dict):
        raise ProviderError("Adzuna returned an unexpected response.")

    return data.get("results", [])
