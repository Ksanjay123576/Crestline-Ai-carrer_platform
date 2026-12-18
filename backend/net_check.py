import requests
for url in ("https://api.adzuna.com", "https://in.jooble.org", "https://jobicy.com/api/jobs"):
    try:
        print(url, requests.get(url, timeout=15).status_code)
    except Exception as error:
        print(url, type(error).__name__, str(error)[:200])
