"""Fixture pytest dùng chung cho mọi test (tuần 7).

Fixture = "đồ dùng" pytest tự đưa vào test qua tên tham số, ví dụ:

    def test_x(api, requester):
        api.force_authenticate(requester)
"""

import pytest
from rest_framework.test import APIClient

from apps.tickets.tests.factories import CategoryFactory, TicketFactory, UserFactory


@pytest.fixture
def api():
    """APIClient chưa đăng nhập."""
    return APIClient()


@pytest.fixture
def api_as(api):
    """Trả về hàm đăng nhập nhanh: client = api_as(user)."""

    def login(user):
        api.force_authenticate(user)
        return api

    return login


@pytest.fixture
def requester(db):
    return UserFactory(username="khach01")


@pytest.fixture
def other_requester(db):
    return UserFactory(username="khach02")


@pytest.fixture
def agent(db):
    return UserFactory(username="nhanvien01", agent=True)


@pytest.fixture
def other_agent(db):
    return UserFactory(username="nhanvien02", agent=True)


@pytest.fixture
def manager(db):
    return UserFactory(username="quanly01", manager=True)


@pytest.fixture
def category(db):
    return CategoryFactory(name="Phần cứng")


@pytest.fixture
def ticket(requester, category):
    """Ticket mới của khach01, chưa gán."""
    return TicketFactory(title="Máy in tầng 3 kẹt giấy", created_by=requester, category=category)


@pytest.fixture
def assigned_ticket(requester, agent, category):
    """Ticket của khach01 đã gán cho nhanvien01."""
    return TicketFactory(created_by=requester, category=category, assigned=True, assignee=agent)
