from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.tickets.models import Category, Comment, Ticket

User = get_user_model()


class WebViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user("customer", password="x", role=User.Role.REQUESTER)
        cls.other = User.objects.create_user("other", password="x", role=User.Role.REQUESTER)
        cls.agent = User.objects.create_user("agent", password="x", role=User.Role.SUPPORT_AGENT)
        cls.manager = User.objects.create_user("manager", password="x", role=User.Role.MANAGER)
        cls.category = Category.objects.create(name="Web test")
        cls.ticket = Ticket.objects.create(
            title="Máy in hỏng", description="d", category=cls.category, created_by=cls.customer
        )
        cls.other_ticket = Ticket.objects.create(
            title="Ticket của người khác",
            description="d",
            category=cls.category,
            created_by=cls.other,
        )

    def test_anonymous_is_redirected_to_login(self):
        response = self.client.get(reverse("tickets:list"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('tickets:list')}")

    def test_login_page_and_logout(self):
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
        self.assertTrue(self.client.login(username="customer", password="x"))
        response = self.client.post(reverse("web-logout"))
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)

    def test_customer_sees_only_own_tickets(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse("tickets:list"))
        self.assertContains(response, "Máy in hỏng")
        self.assertNotContains(response, "Ticket của người khác")

    def test_customer_gets_404_for_other_users_ticket(self):
        self.client.force_login(self.customer)
        url = reverse("tickets:detail", kwargs={"pk": self.other_ticket.pk})
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_customer_creates_ticket(self):
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("tickets:create"),
            {
                "title": "Không vào được VPN",
                "description": "Lỗi 809",
                "category": self.category.pk,
                "priority": 2,
            },
        )
        ticket = Ticket.objects.get(title="Không vào được VPN")
        self.assertRedirects(response, reverse("tickets:detail", kwargs={"pk": ticket.pk}))
        self.assertEqual(ticket.created_by, self.customer)
        self.assertEqual(ticket.status, Ticket.Status.NEW)

    def test_create_form_validates_title(self):
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("tickets:create"),
            {"title": "abc", "description": "x", "category": self.category.pk, "priority": 2},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tiêu đề tối thiểu 5 ký tự.")

    def test_agent_cannot_create_ticket(self):
        self.client.force_login(self.agent)
        self.assertEqual(self.client.get(reverse("tickets:create")).status_code, 403)

    def test_customer_cannot_change_status_through_edit_form(self):
        self.client.force_login(self.customer)
        self.client.post(
            reverse("tickets:update", kwargs={"pk": self.ticket.pk}),
            {
                "title": "Máy in hỏng nặng",
                "description": "d",
                "category": self.category.pk,
                "priority": 3,
                "status": Ticket.Status.CLOSED,
            },
        )
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.title, "Máy in hỏng nặng")
        self.assertEqual(self.ticket.status, Ticket.Status.NEW)

    def test_only_manager_can_delete(self):
        url = reverse("tickets:delete", kwargs={"pk": self.ticket.pk})
        self.client.force_login(self.customer)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.manager)
        self.assertRedirects(self.client.post(url), reverse("tickets:list"))
        self.assertFalse(Ticket.objects.filter(pk=self.ticket.pk).exists())

    def test_manager_assigns_ticket_and_status_moves_to_in_progress(self):
        self.client.force_login(self.manager)
        self.client.post(
            reverse("tickets:assign", kwargs={"pk": self.ticket.pk}), {"assignee": self.agent.pk}
        )
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.assignee, self.agent)
        self.assertEqual(self.ticket.status, Ticket.Status.IN_PROGRESS)

    def test_assigned_agent_updates_status(self):
        self.ticket.assignee = self.agent
        self.ticket.save()
        self.client.force_login(self.agent)
        self.client.post(
            reverse("tickets:update", kwargs={"pk": self.ticket.pk}),
            {"status": Ticket.Status.RESOLVED, "priority": 2},
        )
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.Status.RESOLVED)

    def test_comment_on_visible_ticket(self):
        self.client.force_login(self.customer)
        url = reverse("tickets:detail", kwargs={"pk": self.ticket.pk})
        self.assertRedirects(self.client.post(url, {"content": "Cảm ơn!"}), url)
        self.assertTrue(Comment.objects.filter(ticket=self.ticket, content="Cảm ơn!").exists())
        response = self.client.post(url, {"content": "   "})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["comment_form"].errors)
        self.assertEqual(Comment.objects.filter(ticket=self.ticket).count(), 1)

    def test_stats_page_is_manager_only(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse("tickets:stats")).status_code, 403)
        self.client.force_login(self.manager)
        response = self.client.get(reverse("tickets:stats"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["stats"]["totals"]["total"], 2)

    def test_list_page_query_count_does_not_grow_with_rows(self):
        for i in range(15):
            Ticket.objects.create(
                title=f"Ticket số {i}",
                description="d",
                category=self.category,
                created_by=self.customer,
                assignee=self.agent,
            )
        self.client.force_login(self.manager)
        # session + user + count + page rows = constant, independent of the number of tickets.
        with self.assertNumQueries(4):
            self.client.get(reverse("tickets:list"))


class HtmxTests(TestCase):
    """HTMX gửi header HX-Request; view chỉ trả phần HTML cần thay."""

    htmx = {"HTTP_HX_REQUEST": "true"}

    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user("customer", password="x", role=User.Role.REQUESTER)
        cls.agent = User.objects.create_user("agent", password="x", role=User.Role.SUPPORT_AGENT)
        cls.other_agent = User.objects.create_user(
            "agent2", password="x", role=User.Role.SUPPORT_AGENT
        )
        cls.manager = User.objects.create_user("manager", password="x", role=User.Role.MANAGER)
        category = Category.objects.create(name="HTMX test")
        cls.ticket = Ticket.objects.create(
            title="Wifi chập chờn",
            description="d",
            category=category,
            created_by=cls.customer,
            assignee=cls.agent,
        )

    def test_full_page_includes_htmx_script(self):
        self.client.force_login(self.customer)
        self.assertContains(self.client.get(reverse("tickets:list")), "js/htmx.min.js")

    def test_filter_returns_only_table_partial(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse("tickets:list"), {"q": "wifi"}, **self.htmx)
        self.assertTemplateUsed(response, "tickets/_ticket_table.html")
        self.assertTemplateNotUsed(response, "base.html")
        self.assertContains(response, "Wifi chập chờn")

    def test_comment_returns_comments_partial(self):
        self.client.force_login(self.customer)
        url = reverse("tickets:detail", kwargs={"pk": self.ticket.pk})
        response = self.client.post(url, {"content": "Vẫn chưa được"}, **self.htmx)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tickets/_comments.html")
        self.assertTemplateNotUsed(response, "base.html")
        self.assertContains(response, "Vẫn chưa được")

    def test_assigned_agent_changes_status_inline(self):
        self.client.force_login(self.agent)
        response = self.client.post(
            reverse("tickets:status", kwargs={"pk": self.ticket.pk}),
            {"status": Ticket.Status.RESOLVED},
            **self.htmx,
        )
        self.assertTemplateUsed(response, "tickets/_ticket_summary.html")
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.Status.RESOLVED)

    def test_other_agent_cannot_change_status(self):
        self.client.force_login(self.other_agent)
        response = self.client.post(
            reverse("tickets:status", kwargs={"pk": self.ticket.pk}),
            {"status": Ticket.Status.CLOSED},
            **self.htmx,
        )
        self.assertEqual(response.status_code, 404)  # ticket không thuộc phạm vi agent2

    def test_customer_cannot_change_status(self):
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("tickets:status", kwargs={"pk": self.ticket.pk}),
            {"status": Ticket.Status.CLOSED},
            **self.htmx,
        )
        self.assertEqual(response.status_code, 403)

    def test_assign_closed_ticket_shows_inline_error(self):
        self.ticket.status = Ticket.Status.CLOSED
        self.ticket.save()
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("tickets:assign", kwargs={"pk": self.ticket.pk}),
            {"assignee": self.other_agent.pk},
            **self.htmx,
        )
        self.assertContains(response, "Ticket đã đóng, không thể gán.")
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.assignee, self.agent)
