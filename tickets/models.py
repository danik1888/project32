from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Category(models.Model):
    name = models.CharField("Атауы", max_length=80, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Санат"
        verbose_name_plural = "Санаттар"

    def __str__(self):
        return self.name


class Ticket(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Жаңа"
        WORKING = "working", "Орындалуда"
        CLOSED = "closed", "Жабылды"
        CANCELLED = "cancelled", "Күші жойылды"

    class Priority(models.TextChoices):
        LOW = "low", "Төмен"
        NORMAL = "normal", "Орташа"
        HIGH = "high", "Жоғары"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="support_tickets"
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="assigned_tickets",
        null=True, blank=True, verbose_name="Жауапты маман",
    )
    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name="Санат")
    title = models.CharField("Тақырып", max_length=120)
    description = models.TextField("Мәселенің сипаттамасы", max_length=3000)
    priority = models.CharField(
        "Басымдық", max_length=10, choices=Priority.choices, default=Priority.NORMAL
    )
    status = models.CharField("Күй", max_length=10, choices=Status.choices, default=Status.OPEN)
    resolution = models.TextField("Шешім сипаттамасы", max_length=3000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(status="closed") | (
                    models.Q(assignee__isnull=False) & ~models.Q(resolution="")
                ),
                name="closed_ticket_has_resolution_and_assignee",
            )
        ]
        verbose_name = "Өтінім"
        verbose_name_plural = "Өтінімдер"

    def clean(self):
        super().clean()
        if self.status == self.Status.CLOSED and not self.resolution.strip():
            raise ValidationError({"resolution": "Өтінімді жабу үшін шешім сипаттамасын енгізіңіз."})

    def __str__(self):
        return f"#{self.pk} {self.title}"


class TicketEvent(models.Model):
    class Action(models.TextChoices):
        CREATED = "created", "Өтінім тіркелді"
        EDITED = "edited", "Мәселе сипаттамасы жаңартылды"
        UPDATED = "updated", "Өтінімді маман жаңартты"
        CANCELLED = "cancelled", "Өтінімнің күші жойылды"

    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=10, choices=Action.choices)
    status = models.CharField(max_length=10, choices=Ticket.Status.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name = "Өтінім оқиғасы"
        verbose_name_plural = "Өтінім тарихы"

    def __str__(self):
        return f"#{self.ticket_id} · {self.get_action_display()}"