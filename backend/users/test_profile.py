from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

User = get_user_model()

PASSWORD = "Str0ng-Pass!42"
NEW_PASSWORD = "An0ther-Str0ng-Pass!77"


class ProfileTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="alice", email="alice@example.com", password=PASSWORD
        )
        self.client.force_authenticate(self.user)
        self.url = reverse("profile")

    def test_new_users_get_sensible_defaults(self):
        data = self.client.get(self.url).data

        self.assertEqual(data["experience_level"], "fresher")
        self.assertEqual(data["target_roles"], [])
        self.assertEqual(data["preferred_locations"], [])
        self.assertEqual(data["education"], "")

    def test_profile_can_be_updated(self):
        response = self.client.patch(self.url, {
            "first_name": "Alice",
            "phone": "+91 98765 43210",
            "location": "Chennai",
            "education": "B.Tech CSE, 2026",
            "experience_level": "entry",
            "target_roles": ["Technical Support Engineer", "Python Developer"],
            "preferred_locations": ["Chennai", "Hyderabad"],
        }, format="json")

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.experience_level, "entry")
        self.assertEqual(self.user.target_roles[0], "Technical Support Engineer")

    def test_username_and_email_cannot_be_changed(self):
        self.client.patch(
            self.url, {"username": "mallory", "email": "m@example.com"}, format="json"
        )

        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "alice")
        self.assertEqual(self.user.email, "alice@example.com")

    def test_lists_are_trimmed_and_deduplicated(self):
        response = self.client.patch(self.url, {
            "target_roles": ["  Python   Developer ", "python developer", "QA Tester"],
        }, format="json")

        self.assertEqual(response.data["target_roles"], ["Python Developer", "QA Tester"])

    def test_lists_are_limited_to_five_items(self):
        response = self.client.patch(
            self.url, {"target_roles": [f"Role {n}" for n in range(6)]}, format="json"
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_experience_level_is_rejected(self):
        response = self.client.patch(self.url, {"experience_level": "wizard"}, format="json")

        self.assertEqual(response.status_code, 400)

    def test_invalid_phone_is_rejected(self):
        for phone in ("abc", "12", "++91 1234"):
            with self.subTest(phone=phone):
                response = self.client.patch(self.url, {"phone": phone}, format="json")
                self.assertEqual(response.status_code, 400)

    def test_phone_can_be_cleared(self):
        self.client.patch(self.url, {"phone": "9876543210"}, format="json")

        response = self.client.patch(self.url, {"phone": ""}, format="json")

        self.assertEqual(response.status_code, 200)

    def test_put_is_not_allowed(self):
        self.assertEqual(self.client.put(self.url, {}, format="json").status_code, 405)

    def test_requires_login(self):
        self.client.force_authenticate(None)

        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(self.client.patch(self.url, {}, format="json").status_code, 401)

    def test_users_only_change_their_own_profile(self):
        other = User.objects.create_user(
            username="bob", email="bob@example.com", password=PASSWORD
        )

        self.client.patch(self.url, {"location": "Pune"}, format="json")

        other.refresh_from_db()
        self.assertEqual(other.location, "")


class ChangePasswordTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="alice", email="alice@example.com", password=PASSWORD
        )
        self.url = reverse("change_password")

    def login(self, password):
        return self.client.post(
            reverse("login"), {"username": "alice", "password": password}, format="json"
        )

    def authenticate(self):
        tokens = self.login(PASSWORD).data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        return tokens

    def change(self, current=PASSWORD, new=NEW_PASSWORD):
        return self.client.post(
            self.url, {"current_password": current, "new_password": new}, format="json"
        )

    def test_requires_login(self):
        self.assertEqual(self.change().status_code, 401)

    def test_wrong_current_password_is_rejected(self):
        self.authenticate()

        response = self.change(current="not-my-password")

        self.assertEqual(response.status_code, 400)
        self.assertIn("current_password", response.data)
        self.assertTrue(self.login(PASSWORD).status_code == 200)

    def test_weak_new_password_is_rejected(self):
        self.authenticate()

        response = self.change(new="password123")

        self.assertEqual(response.status_code, 400)
        self.assertIn("new_password", response.data)

    def test_same_password_is_rejected(self):
        self.authenticate()

        response = self.change(new=PASSWORD)

        self.assertEqual(response.status_code, 400)

    def test_successful_change_switches_the_password(self):
        self.authenticate()

        response = self.change()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.login(NEW_PASSWORD).status_code, 200)
        self.assertEqual(self.login(PASSWORD).status_code, 401)

    def test_old_refresh_tokens_are_revoked_and_new_ones_work(self):
        old_tokens = self.authenticate()

        new_tokens = self.change().data

        self.client.credentials()
        old = self.client.post(
            reverse("token_refresh"), {"refresh": old_tokens["refresh"]}, format="json"
        )
        new = self.client.post(
            reverse("token_refresh"), {"refresh": new_tokens["refresh"]}, format="json"
        )
        self.assertEqual(old.status_code, 401)
        self.assertEqual(new.status_code, 200)

    def test_response_never_contains_the_password(self):
        self.authenticate()

        data = str(self.change().data)

        self.assertNotIn(NEW_PASSWORD, data)
        self.assertNotIn(PASSWORD, data)
