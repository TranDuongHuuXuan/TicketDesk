from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.tickets.models import Category, Ticket

User = get_user_model()


class TicketAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.requester = User.objects.create_user(
            username="requester",
            password="not-used-in-force-auth",
            role=User.Role.REQUESTER,
        )
        self.other_requester = User.objects.create_user(
            username="other-requester",
            password="not-used-in-force-auth",
            role=User.Role.REQUESTER,
        )
        self.agent = User.objects.create_user(
            username="agent",
            password="not-used-in-force-auth",
            role=User.Role.SUPPORT_AGENT,
        )
        self.other_agent = User.objects.create_user(
            username="other-agent",
            password="not-used-in-force-auth",
            role=User.Role.SUPPORT_AGENT,
        )
        self.manager = User.objects.create_user(
            username="manager",
            password="not-used-in-force-auth",
            role=User.Role.MANAGER,
        )
        self.category = Category.objects.create(name="Technical Support")
        self.ticket = Ticket.objects.create(
            title="Cannot log in",
            description="Login returns an error.",
            category=self.category,
            created_by=self.requester,
            assignee=self.agent,
        )
        self.other_ticket = Ticket.objects.create(
            title="Private ticket",
            description="Belongs to another requester.",
            category=self.category,
            created_by=self.other_requester,
        )

    def authenticate_as(self, user):
        self.client.force_authenticate(user)

    def test_anonymous_user_cannot_list_tickets(self):
        response = self.client.get(reverse("ticket-list"))

        self.assertEqual(response.status_code, 401)

    def test_requester_sees_only_owned_tickets(self):
        self.authenticate_as(self.requester)

        response = self.client.get(reverse("ticket-list"))

        self.assertEqual(response.status_code, 200)
        returned_ids = {row["id"] for row in response.data["results"]}
        self.assertEqual(returned_ids, {self.ticket.pk})

    def test_agent_sees_only_assigned_tickets(self):
        self.authenticate_as(self.agent)

        response = self.client.get(reverse("ticket-list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.data["results"]], [self.ticket.pk])

    def test_manager_sees_all_tickets(self):
        self.authenticate_as(self.manager)

        response = self.client.get(reverse("ticket-list"))

        self.assertEqual(response.status_code, 200)
        returned_ids = {row["id"] for row in response.data["results"]}
        self.assertEqual(returned_ids, {self.ticket.pk, self.other_ticket.pk})

    def test_requester_create_sets_creator_and_default_fields(self):
        self.authenticate_as(self.requester)

        response = self.client.post(
            reverse("ticket-list"),
            {
                "title": "New issue",
                "description": "Please help.",
                "category": self.category.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        created = Ticket.objects.get(pk=response.data["id"])
        self.assertEqual(created.created_by_id, self.requester.id)
        self.assertEqual(created.status, Ticket.Status.NEW)
        self.assertIsNone(created.assignee_id)

    def test_create_rejects_client_supplied_creator_or_status(self):
        self.authenticate_as(self.requester)

        response = self.client.post(
            reverse("ticket-list"),
            {
                "title": "Spoofed ticket",
                "description": "Should not be created.",
                "category": self.category.pk,
                "created_by": self.other_requester.pk,
                "status": Ticket.Status.CLOSED,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Ticket.objects.filter(title="Spoofed ticket").exists())

    def test_create_rejects_unknown_category(self):
        self.authenticate_as(self.requester)

        response = self.client.post(
            reverse("ticket-list"),
            {"title": "New issue", "description": "Help", "category": 999999},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_requester_cannot_read_another_users_ticket(self):
        self.authenticate_as(self.requester)

        response = self.client.get(reverse("ticket-detail", kwargs={"pk": self.other_ticket.pk}))

        self.assertEqual(response.status_code, 404)

    def test_requester_can_patch_owned_ticket_fields(self):
        self.authenticate_as(self.requester)

        response = self.client.patch(
            reverse("ticket-detail", kwargs={"pk": self.ticket.pk}),
            {"title": "Updated title"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.title, "Updated title")

    def test_requester_cannot_change_status_or_assignment(self):
        self.authenticate_as(self.requester)

        response = self.client.patch(
            reverse("ticket-detail", kwargs={"pk": self.ticket.pk}),
            {"status": Ticket.Status.CLOSED, "assignee": self.other_agent.pk},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.Status.NEW)
        self.assertEqual(self.ticket.assignee_id, self.agent.id)

    def test_assigned_agent_can_update_status(self):
        self.authenticate_as(self.agent)

        response = self.client.patch(
            reverse("ticket-status", kwargs={"pk": self.ticket.pk}),
            {"status": Ticket.Status.IN_PROGRESS},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.Status.IN_PROGRESS)

    def test_manager_can_assign_only_a_support_agent(self):
        self.authenticate_as(self.manager)

        response = self.client.patch(
            reverse("ticket-assign", kwargs={"pk": self.ticket.pk}),
            {"assignee": self.other_agent.pk},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.assignee_id, self.other_agent.id)

    def test_non_manager_cannot_assign_ticket(self):
        self.authenticate_as(self.requester)

        response = self.client.patch(
            reverse("ticket-assign", kwargs={"pk": self.ticket.pk}),
            {"assignee": self.other_agent.pk},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_manager_can_delete_ticket(self):
        self.authenticate_as(self.manager)

        response = self.client.delete(reverse("ticket-detail", kwargs={"pk": self.ticket.pk}))

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Ticket.objects.filter(pk=self.ticket.pk).exists())

    def test_requester_cannot_delete_ticket(self):
        self.authenticate_as(self.requester)

        response = self.client.delete(reverse("ticket-detail", kwargs={"pk": self.ticket.pk}))

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Ticket.objects.filter(pk=self.ticket.pk).exists())

    def test_status_search_ordering_and_pagination_filters(self):
        Ticket.objects.create(
            title="Login configuration",
            description="Searchable description.",
            category=self.category,
            created_by=self.requester,
            status=Ticket.Status.RESOLVED,
            priority=Ticket.Priority.HIGH,
        )
        self.authenticate_as(self.manager)

        response = self.client.get(
            reverse("ticket-list"),
            {"status": "resolved", "search": "login", "ordering": "-priority", "page_size": 1},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["status"], Ticket.Status.RESOLVED)


    def test_assign_closed_ticket_returns_409(self):
        # Tuần 6: vi phạm trạng thái nghiệp vụ trả 409 kèm mã lỗi, không còn là 400.
        self.ticket.status = Ticket.Status.CLOSED
        self.ticket.save()
        self.client.force_authenticate(self.manager)
        response = self.client.patch(
            reverse("ticket-assign", kwargs={"pk": self.ticket.pk}),
            {"assignee": self.other_agent.pk},
            format="json",
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "ticket_closed")
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.assignee, self.agent)

    def test_stats_endpoint_is_manager_only(self):
        self.client.force_authenticate(self.requester)
        self.assertEqual(self.client.get(reverse("ticket-stats")).status_code, 403)
        self.client.force_authenticate(self.manager)
        response = self.client.get(reverse("ticket-stats"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["totals"]["total"], Ticket.objects.count())
