
# Create your views here.

from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

from .throttles import (
    LoginRateThrottle,
    PasswordChangeRateThrottle,
    RegisterRateThrottle,
    TokenRefreshRateThrottle,
)
from .serializers import (
    ChangePasswordSerializer,
    RegisterSerializer,
    UserProfileSerializer,
)


class LoginView(TokenObtainPairView):
    throttle_classes = [LoginRateThrottle]


class TokenRefreshThrottledView(TokenRefreshView):
    throttle_classes = [TokenRefreshRateThrottle]


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    throttle_classes = [RegisterRateThrottle]


class UserProfileView(generics.RetrieveUpdateAPIView):
    """GET the signed-in user's profile, PATCH to update it."""

    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    """
    Change the password. Every existing refresh token is revoked so other
    devices are signed out, and a fresh pair is returned for this one.
    """

    permission_classes = [IsAuthenticated]
    throttle_classes = [PasswordChangeRateThrottle]

    def post(self, request):

        serializer = ChangePasswordSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])

        for token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=token)

        refresh = RefreshToken.for_user(user)

        return Response({
            "message": "Password changed successfully.",
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        })


class LogoutView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        try:
            refresh_token = request.data.get("refresh")

            # Check whether refresh token is provided
            if not refresh_token:
                return Response(
                    {"error": "Refresh token is required"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Validate refresh token
            token = RefreshToken(refresh_token)

            # Verify token ownership
            if str(token["user_id"]) != str(request.user.id):
                return Response(
                    {"error": "You cannot logout another user's session"},
                    status=status.HTTP_403_FORBIDDEN
                )

            # Blacklist refresh token
            token.blacklist()

            return Response(
                {"message": "Logout successful"},
                status=status.HTTP_205_RESET_CONTENT
            )

        except TokenError:
            return Response(
                {"error": "Invalid, expired or blacklisted token"},
                status=status.HTTP_400_BAD_REQUEST
            )
