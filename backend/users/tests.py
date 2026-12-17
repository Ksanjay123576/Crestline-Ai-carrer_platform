from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()

STRONG_PASSWORD = "Str0ng-Pass!word42"


class AuthTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="alice",
            email="alice@example.com",
            password=STRONG_PASSWORD,
        )

    def login(self, username="alice", password=STRONG_PASSWORD):
        return self.client.post(
            reverse("login"),
            {"username": username, "password": password},
            format="json",
        )

    def authenticate(self, access):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

    # ---- registration ----

    def test_register_creates_user_without_returning_password(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "bob",
                "email": "bob@example.com",
                "password": STRONG_PASSWORD,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("password", response.data)
        self.assertTrue(User.objects.filter(username="bob").exists())

    def test_register_stores_hashed_password(self):
        self.client.post(
            reverse("register"),
            {
                "username": "bob",
                "email": "bob@example.com",
                "password": STRONG_PASSWORD,
            },
            format="json",
        )

        stored = User.objects.get(username="bob").password
        self.assertNotEqual(stored, STRONG_PASSWORD)
        self.assertTrue(User.objects.get(username="bob").check_password(STRONG_PASSWORD))

    def test_register_rejects_duplicate_email(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "other",
                "email": "alice@example.com",
                "password": STRONG_PASSWORD,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_register_rejects_weak_password(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "bob",
                "email": "bob@example.com",
                "password": "password123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)

    # ---- login ----

    def test_login_returns_access_and_refresh_tokens(self):
        response = self.login()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_login_rejects_wrong_password(self):
        response = self.login(password="wrong-password")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # ---- profile ----

    def test_profile_requires_authentication(self):
        response = self.client.get(reverse("profile"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_profile_returns_current_user_only(self):
        User.objects.create_user(
            username="carol",
            email="carol@example.com",
            password=STRONG_PASSWORD,
        )
        self.authenticate(self.login().data["access"])

        response = self.client.get(reverse("profile"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["username"], "alice")
        self.assertNotIn("password", response.data)

    # ---- refresh and logout ----

    def test_refresh_returns_new_access_token(self):
        refresh = self.login().data["refresh"]

        response = self.client.post(
            reverse("token_refresh"), {"refresh": refresh}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)

    def test_logout_blacklists_refresh_token(self):
        tokens = self.login().data
        self.authenticate(tokens["access"])

        logout = self.client.post(
            reverse("logout"), {"refresh": tokens["refresh"]}, format="json"
        )
        self.assertEqual(logout.status_code, status.HTTP_205_RESET_CONTENT)

        self.client.credentials()
        refresh = self.client.post(
            reverse("token_refresh"),
            {"refresh": tokens["refresh"]},
            format="json",
        )
        self.assertEqual(refresh.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_requires_refresh_token(self):
        self.authenticate(self.login().data["access"])

        response = self.client.post(reverse("logout"), {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_logout_rejects_another_users_refresh_token(self):
        User.objects.create_user(
            username="carol",
            email="carol@example.com",
            password=STRONG_PASSWORD,
        )
        carol_refresh = self.login("carol").data["refresh"]
        self.authenticate(self.login().data["access"])

        response = self.client.post(
            reverse("logout"), {"refresh": carol_refresh}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
