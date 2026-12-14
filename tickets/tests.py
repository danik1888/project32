from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .access import EMPLOYEE, SPECIALIST
from .models import Category, Ticket, TicketEvent


@override_settings(SECURE_SSL_REDIRECT=False, STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class TicketWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.employee = users.objects.create_user("employee", password="testing-password")
        cls.other_employee = users.objects.create_user("another")
        cls.specialist = users.objects.create_user("specialist")
        cls.unassigned = users.objects.create_user("unassigned")
        for user in (cls.employee, cls.other_employee):
            user.groups.add(Group.objects.get(name=EMPLOYEE))
        cls.specialist.groups.add(Group.objects.get(name=SPECIALIST))
        cls.category = Category.objects.get(name="Желі")
        cls.ticket = Ticket.objects.create(
            author=cls.employee, category=cls.category, title="Wi-Fi connection",
            description="The connection is unstable.",
        )
        cls.detail = reverse("tickets:detail", args=[cls.ticket.pk])
        cls.manage = reverse("tickets:manage", args=[cls.ticket.pk])
        cls.edit = reverse("tickets:edit", args=[cls.ticket.pk])
        cls.cancel = reverse("tickets:cancel", args=[cls.ticket.pk])

    def test_login_and_logout_require_post_for_logout(self):
        self.assertRedirects(self.client.get("/"), "/login/?next=/")
        self.assertContains(self.client.get("/login/"), "Жүйеге кіру")
        response = self.client.post("/login/", {
            "username": "employee", "password": "testing-password",
        })
        self.assertRedirects(response, "/")
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.assertRedirects(self.client.post("/logout/"), "/login/")

    def test_employee_creates_edits_and_cancels_with_history(self):
        self.client.force_login(self.employee)
        create = reverse("tickets:create")
        self.assertContains(self.client.get(create), "Жаңа өтінім")
        invalid = self.client.post(create, {"title": " ", "category": self.category.pk})
        self.assertIn("title", invalid.context["form"].errors)
        response = self.client.post(create, {
            "title": "VPN", "category": self.category.pk, "description": "VPN unavailable.",
            "status": Ticket.Status.CLOSED, "author": self.other_employee.pk,
        })
        ticket = Ticket.objects.get(title="VPN")
        detail, edit, cancel = (
            reverse(f"tickets:{route}", args=[ticket.pk])
            for route in ("detail", "edit", "cancel")
        )
        self.assertRedirects(response, detail)
        self.assertEqual(ticket.author, self.employee)
        self.assertEqual(ticket.status, Ticket.Status.OPEN)
        self.assertRedirects(self.client.post(edit, {
            "title": "VPN issue", "category": self.category.pk, "description": "Still unavailable.",
        }), detail)
        self.assertEqual(self.client.get(cancel).status_code, 405)
        self.assertRedirects(self.client.post(cancel), detail)
        ticket.refresh_from_db()
        self.assertEqual(ticket.title, "VPN issue")
        self.assertEqual(ticket.status, Ticket.Status.CANCELLED)
        self.assertEqual(list(ticket.events.values_list("action", flat=True)),
                         ["cancelled", "edited", "created"])
        self.assertEqual(self.client.get(edit).status_code, 404)

    def test_server_enforces_roles_and_ownership(self):
        self.client.force_login(self.other_employee)
        for url in (self.detail, self.edit):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(self.cancel).status_code, 404)
        self.assertEqual(self.client.post(self.manage).status_code, 403)
        self.client.force_login(self.unassigned)
        self.assertEqual(self.client.get("/").status_code, 403)
        self.client.force_login(self.specialist)
        self.assertContains(self.client.get(self.detail), self.ticket.title)
        self.assertEqual(self.client.get(reverse("tickets:create")).status_code, 403)

    def test_specialist_must_enter_resolution_before_closing(self):
        self.client.force_login(self.specialist)
        self.assertContains(self.client.get(self.manage), "Өтінімді басқару")
        data = {"status": Ticket.Status.CLOSED, "priority": Ticket.Priority.HIGH,
                "category": self.category.pk}
        for blank in ("", "   \n "):
            response = self.client.post(self.manage, {**data, "resolution": blank})
            self.assertContains(response, "Өтінімді жабу үшін шешім сипаттамасын енгізіңіз.")
            self.ticket.refresh_from_db()
            self.assertEqual(self.ticket.status, Ticket.Status.OPEN)
            self.assertFalse(self.ticket.events.exists())
        self.assertRedirects(self.client.post(self.manage, {
            **data, "resolution": "Маршрутизатор қайта бапталды.",
        }), self.detail)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.Status.CLOSED)
        self.assertEqual(self.ticket.assignee, self.specialist)
        self.assertEqual(self.ticket.events.get().status, Ticket.Status.CLOSED)
        self.assertEqual(self.client.get(self.manage).status_code, 404)

    def test_search_and_status_category_filters(self):
        self.client.force_login(self.employee)
        self.assertContains(self.client.get("/", {
            "q": "connection", "status": Ticket.Status.OPEN, "category": self.category.pk,
        }), self.ticket.title)
        self.assertContains(self.client.get("/", {"q": f"#{self.ticket.pk}"}), self.ticket.title)
        self.assertNotContains(self.client.get("/", {"status": Ticket.Status.CLOSED}),
                               self.ticket.title)
        self.assertNotContains(self.client.get("/", {
            "category": Category.objects.get(name="Жабдық").pk,
        }), self.ticket.title)

    def test_mutations_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.employee)
        self.assertEqual(client.post(self.cancel).status_code, 403)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.Status.OPEN)
