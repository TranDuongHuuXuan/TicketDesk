"""Test nghiệm thu: mỗi test ứng với một tiêu chí Given/When/Then trong
docs/ACCEPTANCE_CRITERIA.md (tuần 2). Mã ACxx-y = User Story xx, tiêu chí thứ y.

Tiêu chí mà hệ thống CHƯA đáp ứng được đánh dấu xfail(strict=True):
- bộ test vẫn xanh, nhưng khoảng trống được ghi lại rõ ràng trong code;
- strict=True: khi ai đó cài đặt tính năng, test tự "XPASS" → báo đỏ để nhắc bỏ xfail.
Bảng đối chiếu đầy đủ: docs/week-07/02_TEST_TU_TIEU_CHI_NGHIEM_THU.md
"""

import pytest
from django.core import mail
from django.urls import reverse

from apps.tickets.models import Comment, Ticket

from .factories import CategoryFactory, TicketFactory, UserFactory

pytestmark = pytest.mark.django_db

TICKETS = "/api/tickets/"


def detail(ticket):
    return f"{TICKETS}{ticket.pk}/"


class TestUS01CreateTicket:
    def test_ac01_1_valid_ticket_is_created_and_returned(self, api_as, requester, category):
        payload = {
            "title": "Không đăng nhập được VPN",
            "description": "Báo lỗi 809",
            "category": category.pk,
        }

        resp = api_as(requester).post(TICKETS, payload, format="json")

        assert resp.status_code == 201
        ticket = Ticket.objects.get(pk=resp.data["id"])
        assert ticket.created_by == requester
        assert ticket.status == Ticket.Status.NEW

    @pytest.mark.parametrize("missing", ["title", "description", "category"])
    def test_ac01_2_missing_required_field_names_the_field_and_creates_nothing(
        self, api_as, requester, category, missing
    ):
        payload = {
            "title": "Không đăng nhập được VPN",
            "description": "Báo lỗi 809",
            "category": category.pk,
        }
        del payload[missing]

        resp = api_as(requester).post(TICKETS, payload, format="json")

        assert resp.status_code == 400
        assert missing in resp.data
        assert Ticket.objects.count() == 0


class TestUS02ReferenceCode:
    def test_ac02_1_created_ticket_has_reference_that_opens_it(self, api_as, requester, category):
        client = api_as(requester)
        created = client.post(
            TICKETS,
            {"title": "Màn hình nhấp nháy", "description": "d", "category": category.pk},
            format="json",
        )

        reference = created.data["id"]  # mã tham chiếu = id ticket
        resp = client.get(f"{TICKETS}{reference}/")

        assert resp.status_code == 200
        assert resp.data["title"] == "Màn hình nhấp nháy"


class TestUS03ViewMyTicket:
    def test_ac03_1_owner_sees_current_status(self, api_as, requester, assigned_ticket):
        resp = api_as(requester).get(detail(assigned_ticket))

        assert resp.status_code == 200
        assert resp.data["status"] == Ticket.Status.IN_PROGRESS

    def test_ac03_2_other_customer_gets_404_without_content(self, api_as, other_requester, ticket):
        resp = api_as(other_requester).get(detail(ticket))

        assert resp.status_code == 404
        assert ticket.title not in resp.content.decode()

    def test_ac03_2_anonymous_gets_401(self, api, ticket):
        assert api.get(detail(ticket)).status_code == 401


class TestUS04AddInformation:
    def test_ac04_1_owner_adds_info_to_open_ticket(self, api_as, requester, ticket):
        resp = api_as(requester).post(
            f"{detail(ticket)}comments/", {"content": "Bổ sung: lỗi từ sáng nay"}, format="json"
        )

        assert resp.status_code == 201
        assert ticket.comments.get().content == "Bổ sung: lỗi từ sáng nay"

    @pytest.mark.xfail(
        strict=True,
        reason="Chưa cài đặt: API vẫn nhận bình luận trên ticket CLOSED (cần mentor chốt).",
    )
    def test_ac04_2_closed_ticket_does_not_accept_more_info(self, api_as, requester):
        closed = TicketFactory(created_by=requester, closed=True)

        resp = api_as(requester).post(
            f"{detail(closed)}comments/", {"content": "Còn lỗi"}, format="json"
        )

        assert resp.status_code in (400, 409)
        assert not Comment.objects.filter(ticket=closed).exists()


class TestUS05AgentQueue:
    def test_ac05_1_agent_sees_only_assigned_tickets_with_status(
        self, api_as, agent, assigned_ticket, ticket
    ):
        TicketFactory(assigned=True)  # gán cho nhân viên khác

        resp = api_as(agent).get(TICKETS)

        assert resp.status_code == 200
        assert [row["id"] for row in resp.data["results"]] == [assigned_ticket.pk]
        assert resp.data["results"][0]["status"] == Ticket.Status.IN_PROGRESS

    def test_ac05_2_empty_queue_shows_clear_message(self, client, agent, ticket):
        client.force_login(agent)

        resp = client.get(reverse("tickets:list"))

        assert resp.status_code == 200
        assert "Không có ticket nào." in resp.content.decode()


class TestUS06UpdateStatus:
    def test_ac06_1_assigned_agent_updates_status(self, api_as, agent, assigned_ticket):
        resp = api_as(agent).patch(
            f"{detail(assigned_ticket)}status/", {"status": "RESOLVED"}, format="json"
        )

        assert resp.status_code == 200
        assert resp.data["status"] == Ticket.Status.RESOLVED

    def test_ac06_2_unknown_status_is_rejected(self, api_as, agent, assigned_ticket):
        resp = api_as(agent).patch(
            f"{detail(assigned_ticket)}status/", {"status": "DONE"}, format="json"
        )

        assert resp.status_code == 400
        assert "status" in resp.data

    def test_ac06_2_closing_a_closed_ticket_is_rejected_with_reason(self, api_as, manager):
        closed = TicketFactory(closed=True)

        resp = api_as(manager).post(f"{detail(closed)}close/")

        assert resp.status_code == 409
        assert resp.data["code"] == "ticket_closed"

    def test_ac06_2_customer_cannot_change_status(self, api_as, requester, ticket):
        resp = api_as(requester).patch(
            f"{detail(ticket)}status/", {"status": "CLOSED"}, format="json"
        )

        assert resp.status_code == 403

    @pytest.mark.xfail(
        strict=True,
        reason="Chưa có quy tắc chuyển trạng thái: CLOSED → NEW vẫn được chấp nhận.",
    )
    def test_ac06_2_reopening_closed_ticket_is_not_allowed(self, api_as, agent):
        closed = TicketFactory(assignee=agent, closed=True)

        resp = api_as(agent).patch(f"{detail(closed)}status/", {"status": "NEW"}, format="json")

        assert resp.status_code in (400, 409)


class TestUS07Conversation:
    def test_ac07_1_agent_reply_is_visible_to_ticket_owner(
        self, api_as, agent, requester, assigned_ticket
    ):
        api_as(agent).post(
            f"{detail(assigned_ticket)}comments/", {"content": "Đã thay mực"}, format="json"
        )

        resp = api_as(requester).get(f"{detail(assigned_ticket)}comments/")

        assert [c["content"] for c in resp.data["results"]] == ["Đã thay mực"]
        assert resp.data["results"][0]["author"]["username"] == agent.username

    @pytest.mark.parametrize("content", ["", "   "])
    def test_ac07_2_empty_reply_is_rejected_with_reason(
        self, api_as, agent, assigned_ticket, content
    ):
        resp = api_as(agent).post(
            f"{detail(assigned_ticket)}comments/", {"content": content}, format="json"
        )

        assert resp.status_code == 400
        assert "content" in resp.data
        assert not assigned_ticket.comments.exists()


class TestUS08Categorize:
    def test_ac08_1_manager_sets_category(self, api_as, manager, ticket):
        software = CategoryFactory(name="Phần mềm")

        resp = api_as(manager).patch(detail(ticket), {"category": software.pk}, format="json")

        assert resp.status_code == 200
        ticket.refresh_from_db()
        assert ticket.category == software

    def test_ac08_2_invalid_category_is_rejected(self, api_as, manager, ticket):
        resp = api_as(manager).patch(detail(ticket), {"category": 999_999}, format="json")

        assert resp.status_code == 400
        assert "category" in resp.data


class TestUS09Assign:
    def test_ac09_1_manager_assigns_active_agent(self, api_as, manager, agent, ticket):
        resp = api_as(manager).patch(
            f"{detail(ticket)}assign/", {"assignee": agent.pk}, format="json"
        )

        assert resp.status_code == 200
        assert resp.data["assignee"]["id"] == agent.pk

    @pytest.mark.parametrize(
        "assignee_kwargs",
        [{}, {"manager": True}, {"agent": True, "is_active": False}],
        ids=["requester", "manager", "inactive-agent"],
    )
    def test_ac09_2_ineligible_assignee_is_rejected_with_reason(
        self, api_as, manager, ticket, assignee_kwargs
    ):
        target = UserFactory(**assignee_kwargs)

        resp = api_as(manager).patch(
            f"{detail(ticket)}assign/", {"assignee": target.pk}, format="json"
        )

        assert resp.status_code == 400
        assert "assignee" in resp.data
        ticket.refresh_from_db()
        assert ticket.assignee is None

    def test_ac09_2_agent_cannot_assign(self, api_as, agent, assigned_ticket, other_agent):
        resp = api_as(agent).patch(
            f"{detail(assigned_ticket)}assign/", {"assignee": other_agent.pk}, format="json"
        )

        assert resp.status_code == 403


class TestUS10Notifications:
    """Tuần 8: email chạy nền qua Celery (trong test: eager + mail.outbox)."""

    def test_ac10_1_status_change_notifies_owner_with_reference(
        self, api_as, agent, assigned_ticket, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            api_as(agent).patch(
                f"{detail(assigned_ticket)}status/", {"status": "RESOLVED"}, format="json"
            )

        (email,) = mail.outbox
        assert email.to == [assigned_ticket.created_by.email]
        assert f"#{assigned_ticket.pk}" in email.subject  # mã tham chiếu
        assert f"/tickets/{assigned_ticket.pk}/" in email.body  # liên kết

    def test_ac10_2_opted_out_user_gets_no_email(
        self, api_as, agent, requester, assigned_ticket, django_capture_on_commit_callbacks
    ):
        api_as(requester).patch("/api/auth/me/", {"email_notifications": False}, format="json")

        with django_capture_on_commit_callbacks(execute=True):
            api_as(agent).patch(
                f"{detail(assigned_ticket)}status/", {"status": "RESOLVED"}, format="json"
            )

        assert mail.outbox == []


class TestUS11SearchFilter:
    def test_ac11_1_results_match_criteria_and_visibility(self, api_as, agent):
        mine = TicketFactory(title="Máy in kẹt giấy", assignee=agent, assigned=True)
        TicketFactory(title="Máy in hết mực", assigned=True)  # khớp nhưng của người khác
        TicketFactory(title="Quên mật khẩu", assignee=agent, assigned=True)  # của mình, không khớp

        resp = api_as(agent).get(TICKETS, {"search": "máy in", "status": "in_progress"})

        assert resp.status_code == 200
        assert [row["id"] for row in resp.data["results"]] == [mine.pk]

    def test_ac11_1_invalid_filter_value_is_rejected(self, api_as, manager):
        resp = api_as(manager).get(TICKETS, {"priority": "9"})

        assert resp.status_code == 400
        assert "priority" in resp.data

    def test_ac11_2_no_result_shows_message(self, client, manager, ticket):
        client.force_login(manager)

        resp = client.get(reverse("tickets:list"), {"q": "khong-ton-tai-xyz"})

        assert "Không có ticket nào." in resp.content.decode()


class TestUS12Overview:
    def test_ac12_1_manager_sees_counts_by_status(self, api_as, manager):
        TicketFactory.create_batch(2)
        TicketFactory(closed=True)

        resp = api_as(manager).get(f"{TICKETS}stats/")

        assert resp.status_code == 200
        by_status = {row["status"]: row["total"] for row in resp.data["by_status"]}
        assert by_status == {"NEW": 2, "CLOSED": 1}

    def test_ac12_1_non_manager_cannot_see_overview(self, api_as, agent):
        assert api_as(agent).get(f"{TICKETS}stats/").status_code == 403

    @pytest.mark.xfail(strict=True, reason="Thống kê chưa hỗ trợ chọn khoảng thời gian.")
    def test_ac12_1_overview_respects_date_range(self, api_as, manager):
        TicketFactory()  # tạo hôm nay, nằm ngoài khoảng thời gian bên dưới

        resp = api_as(manager).get(
            f"{TICKETS}stats/", {"created_after": "2000-01-01", "created_before": "2000-01-02"}
        )

        assert resp.data["totals"]["total"] == 0

    @pytest.mark.xfail(strict=True, reason="Thống kê chưa kiểm tra khoảng thời gian sai.")
    def test_ac12_2_invalid_date_range_is_rejected(self, api_as, manager):
        resp = api_as(manager).get(
            f"{TICKETS}stats/", {"created_after": "2026-12-31", "created_before": "2026-01-01"}
        )

        assert resp.status_code == 400
