from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AccountPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user("admin", password="x", role=User.Role.ADMIN)
        cls.manager = User.objects.create_user("manager", password="x", role=User.Role.MANAGER)
        cls.customer = User.objects.create_user("customer", password="x", role=User.Role.REQUESTER)

    def test_only_admin_can_manage_accounts(self):
        for user in (self.manager, self.customer):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("accounts:list")).status_code, 403)
            self.assertEqual(self.client.get(reverse("accounts:create")).status_code, 403)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("accounts:list")), "customer")

    def test_admin_creates_account_with_role(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("accounts:create"),
            {
                "username": "agent9",
                "email": "agent9@example.com",
                "role": User.Role.SUPPORT_AGENT,
                "password1": "Kh0ngDeDoan!2026",
                "password2": "Kh0ngDeDoan!2026",
            },
        )
        self.assertRedirects(response, reverse("accounts:list"))
        created = User.objects.get(username="agent9")
        self.assertEqual(created.role, User.Role.SUPPORT_AGENT)
        self.assertTrue(created.check_password("Kh0ngDeDoan!2026"))

    def test_toggle_active_with_htmx_returns_row(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("accounts:toggle-active", kwargs={"pk": self.customer.pk}),
            HTTP_HX_REQUEST="true",
        )
        self.assertTemplateUsed(response, "accounts/_account_row.html")
        self.assertContains(response, "Mở khoá")
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)

    def test_admin_cannot_lock_self(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("accounts:toggle-active", kwargs={"pk": self.admin.pk}))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
