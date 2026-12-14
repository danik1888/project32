import os
from datetime import timedelta
from secrets import token_urlsafe

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from leave.access import EMPLOYEE, MANAGER
from leave.models import LeaveBalance, LeaveRequest, LeaveType


class Command(BaseCommand):
    help = "Create demo users, a ten-day balance and two sample requests."

    @transaction.atomic
    def handle(self, *args, **options):
        supplied_password = os.getenv("DEMO_PASSWORD")
        password = supplied_password or token_urlsafe(18)
        users = get_user_model()
        for username, first_name, role in (
            ("demo_employee", "Айдана", EMPLOYEE),
            ("demo_manager", "Данияр", MANAGER),
        ):
            group, _ = Group.objects.get_or_create(name=role)
            user, created = users.objects.get_or_create(
                username=username, defaults={"first_name": first_name},
            )
            if supplied_password or created:
                user.set_password(password)
                user.save(update_fields=["password"])
            user.groups.add(group)
            if created and not supplied_password:
                self.stdout.write(f"{username} / {password}")

        leave_type, _ = LeaveType.objects.get_or_create(name="Жыл сайынғы демалыс")
        employee = users.objects.get(username="demo_employee")
        balance, created = LeaveBalance.objects.get_or_create(
            employee=employee, leave_type=leave_type, defaults={"remaining_days": 10},
        )
        if created:
            for offset, days in [(7, 3), (21, 12)]:
                start = timezone.localdate() + timedelta(days=offset)
                LeaveRequest.objects.create(
                    balance=balance, start_date=start, end_date=start + timedelta(days=days - 1),
                )