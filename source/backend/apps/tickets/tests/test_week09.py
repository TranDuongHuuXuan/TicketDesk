"""Test tuần 9: template tag/filter, layout chung, responsive markup, HTMX, fetch trang thống kê."""

import re
from datetime import timedelta

import pytest
from django.contrib.staticfiles import finders
from django.template import Context, Template
from django.test import RequestFactory
from django.urls import resolve, reverse
from django.utils import timezone

from apps.tickets.forms import AssignForm
from apps.tickets.models import Ticket
from apps.tickets.stats import is_overdue, overdue_q
from apps.tickets.templatetags.ticket_ui import time_ago

from .factories import TicketFactory, UserFactory

pytestmark = pytest.mark.django_db


def render(source, **context):
    return Template("{% load ticket_ui %}" + source).render(Context(context))


# --------------------------------------------------------------------------- tag / filter
class TestTemplateTags:
    def test_status_badge_renders_class_and_label(self):
        ticket = TicketFactory.build(status=Ticket.Status.IN_PROGRESS)

        html = render("{% status_badge t %}", t=ticket)

        assert html == '<span class="badge IN_PROGRESS">In progress</span>'

    def test_status_badge_escapes_nothing_unsafe(self):
        html = render("{% status_badge t %}", t=TicketFactory.build())

        assert "<script" not in html

    def test_is_overdue_matches_database_rule(self):
        """Filter dùng trong template và Q dùng trong thống kê phải cho cùng kết quả."""
        old = TicketFactory()
        Ticket.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=5))
        TicketFactory(priority=Ticket.Priority.HIGH)
        TicketFactory()
        TicketFactory(assigned=True, priority=Ticket.Priority.HIGH)

        in_python = {t.pk for t in Ticket.objects.all() if is_overdue(t)}
        in_database = set(Ticket.objects.filter(overdue_q()).values_list("pk", flat=True))

        assert in_python == in_database and len(in_python) == 2

    @pytest.mark.parametrize(
        ("delta", "expected"),
        [
            (timedelta(seconds=10), "vừa xong"),
            (timedelta(minutes=5), "5 phút trước"),
            (timedelta(hours=3, minutes=59), "3 giờ trước"),
            (timedelta(days=2), "2 ngày trước"),
            (timedelta(days=15), "2 tuần trước"),
            (timedelta(days=65), "2 tháng trước"),
            (timedelta(days=800), "2 năm trước"),
        ],
    )
    def test_time_ago_in_vietnamese(self, delta, expected):
        now = timezone.now()

        assert time_ago(now - delta, now=now) == expected

    def test_time_ago_empty_value(self):
        assert time_ago(None) == ""

    def test_nav_current_marks_only_matching_view(self):
        request = RequestFactory().get("/tickets/stats/")
        request.resolver_match = resolve("/tickets/stats/")

        html = render(
            '<a {% nav_current r "tickets:list" %}>T</a>'
            '<a {% nav_current r "tickets:stats" %}>S</a>',
            r=request,
        )

        assert html == '<a >T</a><a aria-current="page">S</a>'

    def test_agent_choice_shows_full_name(self):
        UserFactory(username="nv9", first_name="An", last_name="Trần", agent=True)

        labels = [label for _, label in AssignForm().fields["assignee"].choices]

        assert "An Trần (nv9)" in labels
        assert not any("SUPPORT_AGENT" in str(label) for label in labels)


# --------------------------------------------------------------------------- layout chung
class TestLayout:
    def test_base_has_viewport_skip_link_and_semantic_landmarks(self, client, requester):
        client.force_login(requester)

        html = client.get(reverse("tickets:list")).content.decode()

        assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in html
        assert 'href="#content"' in html and '<main id="content">' in html
        assert '<nav id="site-nav"' in html and "<footer" in html
        assert 'aria-controls="site-nav"' in html and 'aria-expanded="false"' in html
        assert "/static/css/app.css" in html and "/static/js/app.js" in html

    def test_current_menu_item_is_marked(self, client, manager):
        client.force_login(manager)

        html = client.get(reverse("tickets:stats")).content.decode()

        assert re.search(r'href="/tickets/stats/" aria-current="page"', html)
        assert not re.search(r'href="/tickets/" aria-current="page"', html)

    def test_htmx_csrf_header_is_set(self, client, requester):
        client.force_login(requester)

        html = client.get(reverse("tickets:list")).content.decode()

        assert re.search(r"hx-headers='\{\"X-CSRFToken\": \"[^\"]+\"\}'", html)

    @pytest.mark.parametrize(
        "path",
        ["css/app.css", "js/app.js", "js/stats-live.js", "js/htmx.min.js", "img/favicon.svg"],
    )
    def test_static_files_exist(self, path):
        assert finders.find(path), path

    def test_mobile_rules_exist_in_css(self):
        css = open(finders.find("css/app.css"), encoding="utf-8").read()

        assert "@media (max-width: 640px)" in css
        assert "content: attr(data-label)" in css  # bảng → thẻ trên điện thoại
        assert ".site-nav.open" in css  # menu thu gọn


# --------------------------------------------------------------------------- danh sách
class TestTicketList:
    def test_every_cell_has_a_mobile_label(self, client, requester):
        TicketFactory(created_by=requester)
        client.force_login(requester)

        html = client.get(reverse("tickets:list")).content.decode()
        row = re.search(r"<tbody>\s*<tr.*?</tr>", html, re.S).group(0)

        assert row.count("<td") == row.count("data-label=") == 9

    def test_overdue_ticket_row_is_highlighted(self, client, requester):
        TicketFactory(created_by=requester, priority=Ticket.Priority.HIGH)
        client.force_login(requester)

        html = client.get(reverse("tickets:list")).content.decode()

        assert '<tr class="overdue">' in html and ">Gấp<" in html

    def test_htmx_search_returns_only_the_table(self, client, requester):
        TicketFactory(created_by=requester, title="Máy chiếu không lên hình")
        TicketFactory(created_by=requester, title="Quên mật khẩu email")
        client.force_login(requester)

        resp = client.get(reverse("tickets:list"), {"q": "máy chiếu"}, HTTP_HX_REQUEST="true")
        html = resp.content.decode()

        assert "<html" not in html and "<table" in html
        assert "Máy chiếu không lên hình" in html and "Quên mật khẩu" not in html


# --------------------------------------------------------------------------- thống kê + fetch
class TestStatsLive:
    def test_page_points_fetch_to_the_stats_api(self, client, manager):
        client.force_login(manager)

        html = client.get(reverse("tickets:stats")).content.decode()

        assert f'data-url="{reverse("ticket-stats")}"' in html
        assert "/static/js/stats-live.js" in html

    def test_every_data_stat_exists_in_the_api_json(self, client, manager):
        """Hợp đồng giữa JS và API: đổi tên trường trong API thì test này đỏ."""
        TicketFactory()
        client.force_login(manager)

        page = client.get(reverse("tickets:stats")).content.decode()
        keys = set(re.findall(r'data-stat="([a-z_]+)"', page))
        api = client.get(reverse("ticket-stats"), HTTP_ACCEPT="application/json").json()

        assert keys == {"total", "open", "unassigned", "overdue", "avg_resolution_hours"}
        assert keys <= set(api["totals"])

    def test_session_login_can_call_stats_api(self, client, manager, agent):
        # fetch() trên trình duyệt dùng cookie session (SessionAuthentication), không cần JWT.
        client.force_login(manager)
        assert client.get(reverse("ticket-stats")).status_code == 200

        client.force_login(agent)
        assert client.get(reverse("ticket-stats")).status_code == 403
