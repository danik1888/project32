from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class LeaveType(models.Model):
    name = models.CharField("Атауы", max_length=80, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Демалыс түрі"
        verbose_name_plural = "Демалыс түрлері"

    def __str__(self):
        return self.name


class LeaveBalance(models.Model):
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT, verbose_name="Демалыс түрі")
    remaining_days = models.PositiveIntegerField("Қалған күндер")

    class Meta:
        ordering = ["leave_type__name"]
        constraints = [models.UniqueConstraint(
            fields=["employee", "leave_type"], name="unique_employee_leave_balance"
        )]
        verbose_name = "Демалыс қалдығы"
        verbose_name_plural = "Демалыс қалдықтары"

    def __str__(self):
        return f"{self.employee} · {self.leave_type} · {self.remaining_days}"


class LeaveRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Қаралуда"
        APPROVED = "approved", "Бекітілді"
        REJECTED = "rejected", "Қабылданбады"
        CANCELLED = "cancelled", "Күші жойылды"

    balance = models.ForeignKey(LeaveBalance, on_delete=models.PROTECT, related_name="requests")
    start_date = models.DateField("Басталу күні")
    end_date = models.DateField("Аяқталу күні")
    note = models.TextField("Қызметкердің түсіндірмесі", blank=True, max_length=1000)
    status = models.CharField("Күй", max_length=10, choices=Status.choices, default=Status.PENDING)
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="leave_decisions",
        blank=True, null=True,
    )
    decision_note = models.TextField("Шешімнің себебі", blank=True, max_length=1000)
    decided_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gte=models.F("start_date")),
                name="leave_dates_in_order",
            ),
            models.CheckConstraint(
                condition=~models.Q(status="rejected") | ~models.Q(decision_note=""),
                name="rejected_leave_has_reason",
            ),
            models.CheckConstraint(
                condition=~models.Q(status__in=["approved", "rejected"]) | (
                    models.Q(reviewer__isnull=False) & models.Q(decided_at__isnull=False)
                ),
                name="leave_decision_has_reviewer_and_time",
            ),
        ]
        verbose_name = "Демалыс өтінімі"
        verbose_name_plural = "Демалыс өтінімдері"

    @property
    def days(self):
        return (self.end_date - self.start_date).days + 1

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "Аяқталу күні басталу күнінен ерте болмауы керек."})

    def __str__(self):
        return f"#{self.pk} {self.balance.leave_type} · {self.balance.employee}"