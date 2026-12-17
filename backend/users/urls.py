
from django.urls import path
from .views import (
    ChangePasswordView,
    LoginView,
    LogoutView,
    RegisterView,
    TokenRefreshThrottledView,
    UserProfileView,
)


urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path(
        "token/refresh/",
        TokenRefreshThrottledView.as_view(),
        name="token_refresh",
    ),
    path("profile/", UserProfileView.as_view(), name="profile"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path(
        "change-password/",
        ChangePasswordView.as_view(),
        name="change_password",
    ),
]