from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class LoginRateThrottle(AnonRateThrottle):
    """Slows down password guessing. Counted per visitor address."""

    scope = "login"


class RegisterRateThrottle(AnonRateThrottle):
    """Limits account creation per visitor address."""

    scope = "register"


class TokenRefreshRateThrottle(AnonRateThrottle):
    scope = "token_refresh"


class PasswordChangeRateThrottle(UserRateThrottle):
    """Counted per signed-in user."""

    scope = "password_change"
