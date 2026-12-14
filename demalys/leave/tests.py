from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.urls import reverse

from .access import EMPLOYEE, MANAGER
from .models import LeaveBalance, LeaveRequest, LeaveType
from .views import InsufficientBalance, save_decision


@override_settings(SECURE_SSL_REDIRECT=False, STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class LeaveWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.employee = users.objects.create_user("employee", password="test-password")
        cls.other = users.objects.create_user("another")
        cls.manager = users.objects.create_user("manager")
        cls.employee.groups.add(Group.objects.get(name=EMPLOYEE))
        cls.other.groups.add(Group.objects.get(name=EMPLOYEE))
        cls.manager.groups.add(Group.objects.get(name=MANAGER))
        cls.leave_type = LeaveType.objects.get(name="Жыл сайынғы демалыс")
        cls.balance = LeaveBalance.objects.create(employee=cls.employee, leave_type=cls.leave_type,
                                                  remaining_days=10)
        cls.other_balance = LeaveBalance.objects.create(employee=cls.other, leave_type=cls.leave_type,
                                                        remaining_days=10)
        cls.item = LeaveRequest.objects.create(balance=cls.balance, start_date=date(2030, 5, 3),
                                               end_date=date(2030, 5, 5))
        cls.detail = reverse("leave:detail", args=[cls.item.pk])
        cls.review = reverse("leave:review", args=[cls.item.pk])
        cls.edit = reverse("leave:edit", args=[cls.item.pk])
        cls.cancel = reverse("leave:cancel", args=[cls.item.pk])
        cls.create = reverse("leave:create")

    def test_login_logout(self):
        self.assertRedirects(self.client.get("/"), "/login/?next=/")
        self.assertContains(self.client.get("/login/"), "Жүйеге кіру")
        self.assertRedirects(self.client.post("/login/", {
            "username": "employee", "password": "test-password",
        }), "/")
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.assertRedirects(self.client.post("/logout/"), "/login/")

    def test_create_edit_cancel_and_invalid_dates(self):
        self.client.force_login(self.employee)
        self.assertContains(self.client.get(self.create), "Жаңа өтінім")
        data = {"balance": self.balance.pk, "start_date": "2030-06-10", "end_date": "2030-06-12"}
        invalid = self.client.post(self.create, {**data, "end_date": "2030-06-01"})
        self.assertIn("end_date", invalid.context["form"].errors)
        foreign = self.client.post(self.create, {**data, "balance": self.other_balance.pk})
        self.assertIn("balance", foreign.context["form"].errors)
        item = LeaveRequest.objects.latest("pk")
        self.assertEqual(item, self.item)
        response = self.client.post(self.create, data)
        item = LeaveRequest.objects.latest("pk")
        self.assertEqual(item.days, 3)
        detail, edit, cancel = (
            reverse(f"leave:{route}", args=[item.pk]) for route in ("detail", "edit", "cancel")
        )
        self.assertRedirects(response, detail)
        self.assertContains(self.client.get(edit), 'value="2030-06-10"')
        self.assertRedirects(self.client.post(edit, {**data, "end_date": "2030-06-15"}), detail)
        self.assertEqual(self.client.get(cancel).status_code, 405)
        self.assertRedirects(self.client.post(cancel), detail)
        item.refresh_from_db()
        self.assertEqual(item.days, 6)
        self.assertEqual(item.status, LeaveRequest.Status.CANCELLED)
        self.balance.refresh_from_db()
        self.assertEqual(self.balance.remaining_days, 10)

    def test_roles_and_ownership(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.detail).status_code, 404)
        self.assertEqual(self.client.get(self.edit).status_code, 404)
        self.assertEqual(self.client.post(self.cancel).status_code, 404)
        self.assertEqual(self.client.post(self.review).status_code, 403)
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(self.detail), "Шешім қабылдау")
        self.assertEqual(self.client.get(self.create).status_code, 403)

    def test_approval_debits_and_total_cannot_exceed_balance(self):
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(self.review), "Шешімді сақтау")
        self.assertRedirects(self.client.post(self.review, {"status": "approved"}), self.detail)
        self.item.refresh_from_db()
        self.balance.refresh_from_db()
        self.assertEqual(self.item.status, LeaveRequest.Status.APPROVED)
        self.assertEqual(self.item.reviewer, self.manager)
        self.assertEqual(self.balance.remaining_days, 7)
        self.assertEqual(self.client.post(self.review, {"status": "approved"}).status_code, 404)

        next_item = LeaveRequest.objects.create(balance=self.balance, start_date=date(2030, 5, 10),
                                                   end_date=date(2030, 5, 17))
        response = self.client.post(reverse("leave:review", args=[next_item.pk]), {"status": "approved"})
        self.assertContains(response, "Демалыс қалдығы жеткіліксіз")
        next_item.refresh_from_db()
        self.balance.refresh_from_db()
        self.assertEqual(next_item.status, LeaveRequest.Status.PENDING)
        self.assertIsNone(next_item.reviewer)
        self.assertEqual(self.balance.remaining_days, 7)

    def test_rejection_requires_reason_and_preserves_balance(self):
        self.client.force_login(self.manager)
        response = self.client.post(self.review, {"status": "rejected", "decision_note": "   "})
        self.assertContains(response, "Бас тарту себебін жазыңыз.")
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, LeaveRequest.Status.PENDING)
        self.assertRedirects(self.client.post(self.review, {
            "status": "rejected", "decision_note": "Қызметтік қажеттілік.",
        }), self.detail)
        self.item.refresh_from_db()
        self.balance.refresh_from_db()
        self.assertEqual(self.item.status, LeaveRequest.Status.REJECTED)
        self.assertEqual(self.item.decision_note, "Қызметтік қажеттілік.")
        self.assertEqual(self.balance.remaining_days, 10)

    def test_decision_uses_current_database_balance_and_rejects_stale_request(self):
        LeaveBalance.objects.filter(pk=self.balance.pk).update(remaining_days=2)
        with self.assertRaises(InsufficientBalance):
            save_decision(self.item, self.manager, LeaveRequest.Status.APPROVED, "")
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, LeaveRequest.Status.PENDING)
        self.assertTrue(save_decision(self.item, self.manager, LeaveRequest.Status.REJECTED, "Reason"))
        self.assertFalse(save_decision(self.item, self.manager, LeaveRequest.Status.APPROVED, ""))
        self.balance.refresh_from_db()
        self.assertEqual(self.balance.remaining_days, 2)

    def test_search_and_filters(self):
        self.client.force_login(self.manager)
        self.assertContains(self.client.get("/", {
            "q": "employee", "status": "pending", "type": self.leave_type.pk,
        }), self.detail)
        self.assertContains(self.client.get("/", {"q": f"#{self.item.pk}"}), self.detail)
        self.assertNotContains(self.client.get("/", {"status": "approved"}), self.detail)