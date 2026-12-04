"""Tuần 6 — REST API với DRF: django-filter, Category/Comment API, action close,
và kiểm tra bảo mật (IDOR, thiếu token, token sai, dữ liệu sai).

Chạy: python manage.py test apps.tickets.test_week06_api
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.tickets.models import Category, Comment, Ticket

User = get_user_model()
PASSWORD = "Week06@Pass123"


class Week06APITestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        def user(username, role):
            return User.objects.create_user(username=username, password=PASSWORD, role=role)

        cls.requester = user("khach01", User.Role.REQUESTER)
        cls.other_requester = user("khach02", User.Role.REQUESTER)
        cls.agent = user("agent01", User.Role.SUPPORT_AGENT)
        cls.other_agent = user("agent02", User.Role.SUPPORT_AGENT)
        cls.manager = user("manager01", User.Role.MANAGER)

        # "Phần cứng", "Phần mềm" đã có sẵn từ data migration 0004
        cls.hardware, _ = Category.objects.get_or_create(name="Phần cứng")
        cls.software, _ = Category.objects.get_or_create(name="Phần mềm")
        cls.empty_category = Category.objects.create(name="Chưa dùng")

        cls.ticket = Ticket.objects.create(
            title="Máy in tầng 3 không in được",
            description="Báo lỗi kẹt giấy.",
            category=cls.hardware,
            created_by=cls.requester,
            assignee=cls.agent,
            status=Ticket.Status.IN_PROGRESS,
            priority=Ticket.Priority.HIGH,
        )
        cls.other_ticket = Ticket.objects.create(
            title="Không đăng nhập được email",
            description="Ticket của khách hàng khác.",
            category=cls.software,
            created_by=cls.other_requester,
            assignee=cls.other_agent,
        )
        cls.unassigned_ticket = Ticket.objects.create(
            title="Cài phần mềm kế toán",
            description="Chưa có người xử lý.",
            category=cls.software,
            created_by=cls.requester,
            priority=Ticket.Priority.LOW,
        )
        # Rải ngày tạo để thử lọc theo khoảng ngày (auto_now_add bỏ qua giá trị truyền vào)
        Ticket.objects.filter(pk=cls.unassigned_ticket.pk).update(
            created_at=timezone.now() - timedelta(days=10)
        )
        Comment.objects.create(ticket=cls.ticket, author=cls.requester, content="Em gửi ảnh lỗi.")
        Comment.objects.create(
            ticket=cls.other_ticket, author=cls.other_requester, content="Bí mật."
        )

    def setUp(self):
        self.client = APIClient()

    def as_user(self, user):
        self.client.force_authenticate(user)
        return self.client

    def ids(self, response):
        return {row["id"] for row in response.data["results"]}


class TicketFilterTests(Week06APITestCase):
    """django-filter thay cho phần lọc viết tay."""

    def test_filter_by_status_accepts_lowercase_and_hyphen(self):
        api = self.as_user(self.manager)
        response = api.get(reverse("ticket-list"), {"status": "in-progress"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.ids(response), {self.ticket.pk})

    def test_filter_by_priority_number_or_name(self):
        api = self.as_user(self.manager)
        by_number = api.get(reverse("ticket-list"), {"priority": "3"})
        by_name = api.get(reverse("ticket-list"), {"priority": "high"})
        self.assertEqual(self.ids(by_number), {self.ticket.pk})
        self.assertEqual(self.ids(by_name), {self.ticket.pk})

    def test_filter_category_unassigned_and_date_range(self):
        api = self.as_user(self.manager)
        self.assertEqual(
            self.ids(api.get(reverse("ticket-list"), {"category": self.software.pk})),
            {self.other_ticket.pk, self.unassigned_ticket.pk},
        )
        self.assertEqual(
            self.ids(api.get(reverse("ticket-list"), {"unassigned": "true"})),
            {self.unassigned_ticket.pk},
        )
        since = (timezone.localdate() - timedelta(days=1)).isoformat()
        self.assertEqual(
            self.ids(api.get(reverse("ticket-list"), {"created_after": since})),
            {self.ticket.pk, self.other_ticket.pk},
        )

    def test_filters_never_widen_the_visible_queryset(self):
        # Khách hàng lọc theo người tạo là khách khác: vẫn chỉ thấy ticket của mình (rỗng)
        api = self.as_user(self.requester)
        response = api.get(reverse("ticket-list"), {"created_by": self.other_requester.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)

    def test_invalid_filter_values_return_400(self):
        api = self.as_user(self.manager)
        for params in (
            {"status": "DONE"},
            {"priority": "9"},
            {"priority": "urgent"},
            {"category": "abc"},
            {"created_after": "04-12-2026"},
        ):
            response = api.get(reverse("ticket-list"), params)
            self.assertEqual(response.status_code, 400, params)
            self.assertIn(next(iter(params)), response.data)

    def test_search_and_ordering_still_work(self):
        api = self.as_user(self.manager)
        response = api.get(reverse("ticket-list"), {"search": "máy in", "ordering": "-priority"})
        self.assertEqual(self.ids(response), {self.ticket.pk})


class CategoryAPITests(Week06APITestCase):
    def test_any_user_can_list_categories_with_ticket_count(self):
        response = self.as_user(self.requester).get(reverse("category-list"))
        self.assertEqual(response.status_code, 200)
        counts = {row["name"]: row["ticket_count"] for row in response.data["results"]}
        self.assertEqual(counts["Phần mềm"], 2)
        self.assertEqual(counts["Chưa dùng"], 0)

    def test_only_manager_can_create_update_delete(self):
        requester = self.as_user(self.requester)
        self.assertEqual(
            requester.post(reverse("category-list"), {"name": "Máy chiếu"}).status_code, 403
        )
        detail = reverse("category-detail", kwargs={"pk": self.empty_category.pk})
        self.assertEqual(requester.patch(detail, {"name": "Đổi"}).status_code, 403)
        self.assertEqual(requester.delete(detail).status_code, 403)

        manager = self.as_user(self.manager)
        created = manager.post(reverse("category-list"), {"name": "  Máy chiếu  "})
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["name"], "Máy chiếu")
        self.assertEqual(manager.patch(detail, {"name": "Thiết bị văn phòng"}).status_code, 200)
        self.assertEqual(manager.delete(detail).status_code, 204)

    def test_category_validation(self):
        manager = self.as_user(self.manager)
        self.assertEqual(
            manager.post(reverse("category-list"), {"name": "phần CỨNG"}).status_code, 400
        )
        self.assertEqual(manager.post(reverse("category-list"), {"name": " "}).status_code, 400)
        self.assertEqual(manager.post(reverse("category-list"), {}).status_code, 400)

    def test_category_in_use_cannot_be_deleted(self):
        response = self.as_user(self.manager).delete(
            reverse("category-detail", kwargs={"pk": self.hardware.pk})
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "category_in_use")
        self.assertTrue(Category.objects.filter(pk=self.hardware.pk).exists())


class CommentAPITests(Week06APITestCase):
    def url(self, ticket):
        return reverse("ticket-comments", kwargs={"ticket_id": ticket.pk})

    def test_owner_and_assigned_agent_can_read_and_add_comments(self):
        response = self.as_user(self.requester).get(self.url(self.ticket))
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["content"] for row in response.data["results"]], ["Em gửi ảnh lỗi."])

        created = self.as_user(self.agent).post(
            self.url(self.ticket), {"content": " Đã thay hộp mực. "}
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["content"], "Đã thay hộp mực.")
        self.assertEqual(created.data["author"]["username"], "agent01")

    def test_author_and_ticket_come_from_server_not_client(self):
        response = self.as_user(self.requester).post(
            self.url(self.ticket),
            {"content": "Giả mạo", "author": self.manager.pk, "ticket": self.other_ticket.pk},
        )
        self.assertEqual(response.status_code, 201)
        comment = Comment.objects.get(pk=response.data["id"])
        self.assertEqual(comment.author, self.requester)
        self.assertEqual(comment.ticket, self.ticket)

    def test_empty_comment_returns_400(self):
        api = self.as_user(self.requester)
        self.assertEqual(api.post(self.url(self.ticket), {"content": "   "}).status_code, 400)
        self.assertEqual(api.post(self.url(self.ticket), {}).status_code, 400)
        self.assertEqual(api.post(self.url(self.ticket), {"content": "x" * 5001}).status_code, 400)


class CloseActionTests(Week06APITestCase):
    def url(self, ticket):
        return reverse("ticket-close", kwargs={"pk": ticket.pk})

    def test_assigned_agent_can_close_and_second_close_is_409(self):
        api = self.as_user(self.agent)
        response = api.post(self.url(self.ticket))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], Ticket.Status.CLOSED)
        again = api.post(self.url(self.ticket))
        self.assertEqual(again.status_code, 409)
        self.assertEqual(again.data["code"], "ticket_closed")

    def test_requester_cannot_close_own_ticket(self):
        self.assertEqual(self.as_user(self.requester).post(self.url(self.ticket)).status_code, 403)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.Status.IN_PROGRESS)

    def test_manager_can_close_any_ticket(self):
        self.assertEqual(
            self.as_user(self.manager).post(self.url(self.other_ticket)).status_code, 200
        )


class SecurityCheckTests(Week06APITestCase):
    """Thứ 6 tuần 6: IDOR, thiếu token, token sai, dữ liệu sai."""

    def protected_requests(self, ticket):
        """(method, url, body) của mọi endpoint ticket cần đăng nhập."""
        pk = ticket.pk
        return [
            ("get", reverse("ticket-list"), None),
            (
                "post",
                reverse("ticket-list"),
                {"title": "Thử tạo", "description": "x", "category": 1},
            ),
            ("get", reverse("ticket-detail", kwargs={"pk": pk}), None),
            ("patch", reverse("ticket-detail", kwargs={"pk": pk}), {"title": "Sửa tiêu đề"}),
            ("delete", reverse("ticket-detail", kwargs={"pk": pk}), None),
            ("patch", reverse("ticket-status", kwargs={"pk": pk}), {"status": "RESOLVED"}),
            ("patch", reverse("ticket-assign", kwargs={"pk": pk}), {"assignee": self.agent.pk}),
            ("post", reverse("ticket-close", kwargs={"pk": pk}), None),
            ("get", reverse("ticket-comments", kwargs={"ticket_id": pk}), None),
            ("post", reverse("ticket-comments", kwargs={"ticket_id": pk}), {"content": "Hi"}),
            ("get", reverse("ticket-attachments", kwargs={"ticket_id": pk}), None),
            ("get", reverse("ticket-stats"), None),
            ("get", reverse("category-list"), None),
            ("get", reverse("user-profile"), None),
        ]

    def call(self, method, url, body):
        return (
            getattr(self.client, method)(url, body, format="json")
            if body
            else getattr(self.client, method)(url)
        )

    def test_missing_token_returns_401_everywhere(self):
        for method, url, body in self.protected_requests(self.ticket):
            response = self.call(method, url, body)
            self.assertEqual(response.status_code, 401, f"{method.upper()} {url}")
        self.assertTrue(Ticket.objects.filter(pk=self.ticket.pk).exists())

    def test_invalid_or_malformed_token_returns_401(self):
        for header in ("Bearer not-a-jwt", "Bearer ", "Token abc", "Bearer a.b.c"):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            response = self.client.get(reverse("ticket-list"))
            self.assertEqual(response.status_code, 401, header)

    def test_real_jwt_flow_and_refresh_token_cannot_be_used_as_access(self):
        login = self.client.post(
            reverse("token_obtain_pair"),
            {"username": "khach01", "password": PASSWORD},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        self.assertEqual(self.client.get(reverse("ticket-list")).data["count"], 2)
        # Refresh token không được dùng thay access token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['refresh']}")
        self.assertEqual(self.client.get(reverse("ticket-list")).status_code, 401)

    def test_idor_requester_gets_404_for_other_users_ticket(self):
        """Khách khach01 đổi id trong URL sang ticket của khach02: mọi endpoint trả 404."""
        self.as_user(self.requester)
        for method, url, body in self.protected_requests(self.other_ticket):
            if (
                "/api/tickets/" not in url
                or url.rstrip("/").endswith("/api/tickets")
                or "stats" in url
            ):
                continue  # chỉ xét endpoint gắn với một ticket cụ thể
            response = self.call(method, url, body)
            self.assertEqual(
                response.status_code, 404, f"{method.upper()} {url} -> {response.status_code}"
            )
        self.other_ticket.refresh_from_db()
        self.assertEqual(self.other_ticket.title, "Không đăng nhập được email")
        self.assertEqual(self.other_ticket.comments.count(), 1)

    def test_idor_agent_gets_404_for_ticket_assigned_to_someone_else(self):
        self.as_user(self.agent)
        for url in (
            reverse("ticket-detail", kwargs={"pk": self.other_ticket.pk}),
            reverse("ticket-comments", kwargs={"ticket_id": self.other_ticket.pk}),
            reverse("ticket-attachments", kwargs={"ticket_id": self.other_ticket.pk}),
        ):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        self.assertEqual(
            self.client.patch(
                reverse("ticket-status", kwargs={"pk": self.other_ticket.pk}),
                {"status": "RESOLVED"},
            ).status_code,
            404,
        )

    def test_list_never_leaks_other_users_tickets(self):
        self.assertEqual(
            self.ids(self.as_user(self.requester).get(reverse("ticket-list"), {"page_size": 100})),
            {self.ticket.pk, self.unassigned_ticket.pk},
        )
        self.assertEqual(
            self.ids(self.as_user(self.agent).get(reverse("ticket-list"))), {self.ticket.pk}
        )

    def test_bad_data_returns_400_with_field_errors(self):
        api = self.as_user(self.requester)
        cases = [
            ({"title": "Ngắn", "description": "Mô tả", "category": self.hardware.pk}, "title"),
            (
                {"title": "Tiêu đề hợp lệ", "description": "   ", "category": self.hardware.pk},
                "description",
            ),
            ({"title": "Tiêu đề hợp lệ", "description": "Mô tả", "category": 99999}, "category"),
            ({"title": "Tiêu đề hợp lệ", "description": "Mô tả"}, "category"),
            (
                {
                    "title": "Tiêu đề hợp lệ",
                    "description": "Mô tả",
                    "category": self.hardware.pk,
                    "status": "CLOSED",
                },
                "status",
            ),
            (
                {
                    "title": "Tiêu đề hợp lệ",
                    "description": "Mô tả",
                    "category": self.hardware.pk,
                    "created_by": self.manager.pk,
                },
                "created_by",
            ),
        ]
        before = Ticket.objects.count()
        for body, field in cases:
            response = api.post(reverse("ticket-list"), body, format="json")
            self.assertEqual(response.status_code, 400, body)
            self.assertIn(field, response.data, body)
        self.assertEqual(Ticket.objects.count(), before)

    def test_malformed_json_returns_400(self):
        api = self.as_user(self.requester)
        response = api.generic(
            "POST",
            reverse("ticket-list"),
            '{"title": "thiếu ngoặc"',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_agent_cannot_escalate_fields_or_assign(self):
        api = self.as_user(self.agent)
        response = api.patch(
            reverse("ticket-detail", kwargs={"pk": self.ticket.pk}),
            {"title": "Agent sửa"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            api.patch(
                reverse("ticket-assign", kwargs={"pk": self.ticket.pk}),
                {"assignee": self.other_agent.pk},
                format="json",
            ).status_code,
            403,
        )
