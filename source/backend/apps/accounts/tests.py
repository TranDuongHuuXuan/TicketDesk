from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken


User = get_user_model()


class AuthenticationApiTests(TestCase):
    username = "swagger_user"
    password = "StrongPassword123!"

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username=self.username,
            email="swagger@example.com",
            password=self.password,
        )

    def test_public_registration_is_not_available(self):
        # Helpdesk nội bộ: tài khoản do admin cấp, không có đăng ký công khai.
        response = self.client.post(
            "/api/auth/register/",
            {"username": "new_customer", "password": "DifferentPassword123!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(User.objects.filter(username="new_customer").exists())

    def test_login_returns_access_and_refresh_tokens(self):
        response = self.client.post(
            "/api/auth/login/",
            {"username": self.username, "password": self.password},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_login_rejects_invalid_password_and_inactive_user(self):
        invalid_password = self.client.post(
            "/api/auth/login/",
            {"username": self.username, "password": "wrong-password"},
            format="json",
        )
        self.assertEqual(invalid_password.status_code, status.HTTP_401_UNAUTHORIZED)

        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        inactive_user = self.client.post(
            "/api/auth/login/",
            {"username": self.username, "password": self.password},
            format="json",
        )
        self.assertEqual(inactive_user.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_requires_a_valid_access_token(self):
        missing_token = self.client.get("/api/auth/me/")
        self.assertEqual(missing_token.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.credentials(HTTP_AUTHORIZATION="Bearer invalid-token")
        invalid_token = self.client.get("/api/auth/me/")
        self.assertEqual(invalid_token.status_code, status.HTTP_401_UNAUTHORIZED)

        refresh = RefreshToken.for_user(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
        valid_token = self.client.get("/api/auth/me/")
        self.assertEqual(valid_token.status_code, status.HTTP_200_OK)
        self.assertEqual(valid_token.data["username"], self.username)

    def test_refresh_returns_access_token_and_rejects_invalid_token(self):
        refresh = RefreshToken.for_user(self.user)
        valid_response = self.client.post(
            "/api/auth/refresh/", {"refresh": str(refresh)}, format="json"
        )
        self.assertEqual(valid_response.status_code, status.HTTP_200_OK)
        self.assertIn("access", valid_response.data)

        invalid_response = self.client.post(
            "/api/auth/refresh/", {"refresh": "invalid-token"}, format="json"
        )
        self.assertEqual(invalid_response.status_code, status.HTTP_401_UNAUTHORIZED)

        expired = RefreshToken.for_user(self.user)
        expired.set_exp(lifetime=timedelta(seconds=-1))
        expired_response = self.client.post(
            "/api/auth/refresh/", {"refresh": str(expired)}, format="json"
        )
        self.assertEqual(expired_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_blacklists_refresh_token(self):
        refresh = RefreshToken.for_user(self.user)
        logout_response = self.client.post(
            "/api/auth/logout/", {"refresh": str(refresh)}, format="json"
        )
        self.assertEqual(logout_response.status_code, status.HTTP_200_OK)

        refresh_response = self.client.post(
            "/api/auth/refresh/", {"refresh": str(refresh)}, format="json"
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_openapi_and_documentation_pages_are_available(self):
        schema_response = self.client.get(
            "/api/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json"
        )
        self.assertEqual(schema_response.status_code, status.HTTP_200_OK)
        schema = schema_response.json()
        self.assertNotIn("/api/auth/register/", schema["paths"])
        for path in (
            "/api/auth/login/",
            "/api/auth/refresh/",
            "/api/auth/logout/",
            "/api/auth/me/",
        ):
            self.assertIn(path, schema["paths"])
        self.assertIn("jwtAuth", schema["components"]["securitySchemes"])
        for path in (
            "/api/auth/login/",
            "/api/auth/refresh/",
            "/api/auth/logout/",
        ):
            operation = schema["paths"][path]["post"]
            self.assertIn("requestBody", operation)
            self.assertTrue(operation["responses"])
        self.assertEqual(
            schema["paths"]["/api/auth/me/"]["get"]["security"],
            [{"jwtAuth": []}],
        )
        swagger_response = self.client.get("/api/docs/")
        self.assertEqual(swagger_response.status_code, status.HTTP_200_OK)
        self.assertContains(swagger_response, "/static/drf_spectacular_sidecar/")
        self.assertNotContains(swagger_response, "cdn.jsdelivr.net")
        self.assertEqual(self.client.get("/api/redoc/").status_code, status.HTTP_200_OK)
