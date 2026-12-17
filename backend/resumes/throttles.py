from rest_framework.throttling import UserRateThrottle


class ResumeAnalyzeRateThrottle(UserRateThrottle):
    """Counted per signed-in user; protects paid AI review calls."""

    scope = "resume_analyze"
