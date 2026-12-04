from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase, TransactionTestCase

from apps.tickets import services
from apps.tickets.models import Category, Comment, Ticket
from apps.tickets.stats import ticket_statistics

User = get_user_model()


class ServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user("c", password="x", role=User.Role.REQUESTER)
        cls.agent = User.objects.create_user("a", password="x", role=User.Role.SUPPORT_AGENT)
        cls.category = Category.objects.create(name="Service test")

    def _ticket(self, **kwargs):
        return Ticket.objects.create(
            title="Ticket service",
            description="d",
            category=self.category,
            created_by=self.customer,
            **kwargs,
        )

    def test_assign_moves_new_ticket_to_in_progress(self):
        ticket = services.assign_ticket(self._ticket().pk, self.agent)
        self.assertEqual(ticket.assignee, self.agent)
        self.assertEqual(ticket.status, Ticket.Status.IN_PROGRESS)

    def test_assign_keeps_resolved_status(self):
        ticket = services.assign_ticket(self._ticket(status=Ticket.Status.RESOLVED).pk, self.agent)
        self.assertEqual(ticket.status, Ticket.Status.RESOLVED)

    def test_cannot_assign_closed_ticket(self):
        ticket = self._ticket(status=Ticket.Status.CLOSED)
        with self.assertRaises(services.TicketClosedError):
            services.assign_ticket(ticket.pk, self.agent)
        ticket.refresh_from_db()
        self.assertIsNone(ticket.assignee)

    def test_cannot_assign_to_non_agent(self):
        with self.assertRaises(services.InvalidAssigneeError):
            services.assign_ticket(self._ticket().pk, self.customer)

    def test_add_comment_bumps_updated_at(self):
        ticket = self._ticket()
        comment = services.add_comment(ticket, self.customer, "Hello")
        ticket.refresh_from_db()
        self.assertEqual(ticket.updated_at, comment.created_at)


class ConstraintTests(TransactionTestCase):
    def test_database_rejects_empty_title_and_bad_priority(self):
        user = User.objects.create_user("u", password="x")
        category = Category.objects.create(name="Constraint test")
        base = {"description": "d", "category": category, "created_by": user}
        with self.assertRaises(IntegrityError), transaction.atomic():
            Ticket.objects.create(title="", **base)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Ticket.objects.create(title="ok title", priority=9, **base)


class StatsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        customer = User.objects.create_user("c", password="x", role=User.Role.REQUESTER)
        cls.agent = User.objects.create_user("a", password="x", role=User.Role.SUPPORT_AGENT)
        category = Category.objects.create(name="Stats test")
        for status, assignee in [
            (Ticket.Status.NEW, None),
            (Ticket.Status.IN_PROGRESS, cls.agent),
            (Ticket.Status.IN_PROGRESS, cls.agent),
            (Ticket.Status.CLOSED, cls.agent),
        ]:
            Ticket.objects.create(
                title="Stats ticket",
                description="d",
                category=category,
                created_by=customer,
                assignee=assignee,
                status=status,
            )

    def test_statistics_values(self):
        stats = ticket_statistics()
        self.assertEqual(stats["totals"]["total"], 4)
        self.assertEqual(stats["totals"]["open"], 3)
        self.assertEqual(stats["totals"]["unassigned"], 1)
        by_status = {row["status"]: row["total"] for row in stats["by_status"]}
        self.assertEqual(by_status, {"NEW": 1, "IN_PROGRESS": 2, "CLOSED": 1})
        agent_row = next(r for r in stats["by_assignee"] if r["id"] == self.agent.id)
        self.assertEqual(
            (agent_row["open_count"], agent_row["resolved_count"], agent_row["total"]), (2, 1, 3)
        )

    def test_statistics_use_fixed_number_of_queries(self):
        with self.assertNumQueries(5):
            ticket_statistics()


class CommandTests(TestCase):
    def test_seed_demo_is_idempotent(self):
        call_command("seed_demo", stdout=StringIO())
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(
            User.objects.filter(username__in=["admin", "manager", "agent1", "customer1"]).count(), 4
        )
        self.assertEqual(Ticket.objects.filter(title="Máy in tầng 2 bị kẹt giấy").count(), 1)
        self.assertTrue(User.objects.get(username="manager").check_password("Demo@12345"))

    def test_seed_tickets_bulk_creates(self):
        call_command("seed_tickets", count=120, stdout=StringIO())
        self.assertEqual(Ticket.objects.filter(title__startswith="[seed]").count(), 120)
        self.assertTrue(Comment.objects.exists())
        call_command("seed_tickets", count=30, clear=True, stdout=StringIO())
        self.assertEqual(Ticket.objects.filter(title__startswith="[seed]").count(), 30)
