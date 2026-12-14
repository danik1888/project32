import os
from secrets import token_urlsafe

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction

from tickets.access import EMPLOYEE, SPECIALIST
from tickets.models import Category, Ticket, TicketEvent


class Command(BaseCommand):
    help = "Create or update the demo accounts and initialize sample tickets."

    @transaction.atomic
    def handle(self, *args, **options):
        supplied_password = os.getenv("DEMO_PASSWORD")
        password = supplied_password or token_urlsafe(18)
        users = get_user_model()
        employee_group, _ = Group.objects.get_or_create(name=EMPLOYEE)
        specialist_group, _ = Group.objects.get_or_create(name=SPECIALIST)
        for username, first_name, group in (
            ("demo_employee", "Айдана", employee_group),
            ("demo_specialist", "Данияр", specialist_group),
        ):
            user, created = users.objects.get_or_create(
                username=username, defaults={"first_name": first_name},
            )
            if created or supplied_password:
                user.set_password(password)
                user.save(update_fields=["password"])
            user.groups.add(group)
            if created and not supplied_password:
                self.stdout.write(f"{username} / {password}")

        if Ticket.objects.exists():
            return

        employee = users.objects.get(username="demo_employee")
        specialist = users.objects.get(username="demo_specialist")
        for title, description, category, status, priority, resolution in [
            ("Кеңседегі Wi-Fi желісі үзіліп тұр",
             "Екінші қабаттағы желіге қосылғанда байланыс бірнеше минут сайын үзіледі.",
             "Желі", Ticket.Status.OPEN, Ticket.Priority.HIGH, ""),
            ("Принтер құжатты басып шығармайды",
             "Құжат басып шығару кезегінде қалып қояды. Принтер қосулы.",
             "Жабдық", Ticket.Status.WORKING, Ticket.Priority.NORMAL, ""),
            ("Корпоративтік пошта ашылмайды",
             "Браузерде поштаға кіру кезінде қате шығады.",
             "Есептік жазба", Ticket.Status.CLOSED, Ticket.Priority.NORMAL,
             "Пошта профилі жаңартылды. Қызметкер кіруді тексерді."),
        ]:
            ticket_category, _ = Category.objects.get_or_create(name=category)
            ticket = Ticket.objects.create(
                title=title, description=description, category=ticket_category,
                status=status, priority=priority, resolution=resolution, author=employee,
                assignee=specialist if status != Ticket.Status.OPEN else None,
            )
            TicketEvent.objects.create(ticket=ticket, actor=employee,
                                       action=TicketEvent.Action.CREATED, status=Ticket.Status.OPEN)
            if status != Ticket.Status.OPEN:
                TicketEvent.objects.create(ticket=ticket, actor=specialist,
                                           action=TicketEvent.Action.UPDATED, status=status)
