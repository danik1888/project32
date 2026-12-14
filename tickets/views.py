from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .access import is_employee, is_specialist
from .forms import TicketForm, TriageForm
from .models import Category, Ticket, TicketEvent


def visible_tickets(user):
    tickets = Ticket.objects.select_related("author", "assignee", "category")
    if is_specialist(user):
        return tickets
    if not is_employee(user):
        raise PermissionDenied
    return tickets.filter(author=user)


@login_required
def ticket_list(request):
    tickets = visible_tickets(request.user)
    counts = {
        row["status"]: row["count"]
        for row in tickets.order_by().values("status").annotate(count=Count("pk"))
    }
    query = request.GET.get("q", "").strip()[:120]
    status = request.GET.get("status", "")
    category = request.GET.get("category", "")
    if query:
        search = Q(title__icontains=query) | Q(description__icontains=query)
        reference = query.removeprefix("#")
        if reference.isascii() and reference.isdecimal() and len(reference) < 19:
            search |= Q(pk=int(reference))
        tickets = tickets.filter(search)
    if status in Ticket.Status.values:
        tickets = tickets.filter(status=status)
    if category.isascii() and category.isdecimal() and len(category) < 19:
        tickets = tickets.filter(category_id=int(category))
    return render(request, "tickets/list.html", {
        "tickets": tickets, "q": query, "status": status, "category": category,
        "statuses": Ticket.Status.choices, "categories": Category.objects.all(),
        "can_create": is_employee(request.user), "specialist": is_specialist(request.user),
        "total": sum(counts.values()), "opened": counts.get(Ticket.Status.OPEN, 0),
        "working": counts.get(Ticket.Status.WORKING, 0),
        "closed": counts.get(Ticket.Status.CLOSED, 0),
    })


@login_required
def ticket_detail(request, pk):
    ticket = get_object_or_404(visible_tickets(request.user), pk=pk)
    editable = (
        ticket.author_id == request.user.pk and is_employee(request.user)
        and ticket.status == Ticket.Status.OPEN
    )
    manageable = is_specialist(request.user) and ticket.status in (
        Ticket.Status.OPEN, Ticket.Status.WORKING
    )
    return render(request, "tickets/detail.html", {
        "ticket": ticket, "editable": editable, "manageable": manageable,
        "events": ticket.events.select_related("actor"),
    })


@login_required
@require_http_methods(["GET", "POST"])
def ticket_create(request):
    if not is_employee(request.user):
        raise PermissionDenied
    form = TicketForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        with transaction.atomic():
            ticket = form.save(commit=False)
            ticket.author = request.user
            ticket.save()
            record_event(ticket, request.user, TicketEvent.Action.CREATED)
        messages.success(request, "Өтінім тіркелді.")
        return redirect("tickets:detail", pk=ticket.pk)
    return render(request, "tickets/form.html", {"form": form, "heading": "Жаңа өтінім"})


def employee_open_ticket(request, pk):
    if not is_employee(request.user):
        raise PermissionDenied
    return get_object_or_404(Ticket, pk=pk, author=request.user, status=Ticket.Status.OPEN)


def record_event(ticket, actor, action):
    TicketEvent.objects.create(ticket=ticket, actor=actor, action=action, status=ticket.status)


def update_ticket(ticket, original_update, actor, action, changes):
    with transaction.atomic():
        updated = Ticket.objects.filter(pk=ticket.pk, updated_at=original_update).update(
            **changes, updated_at=timezone.now()
        )
        if updated:
            record_event(ticket, actor, action)
    return bool(updated)


def conflict_response(request, ticket):
    messages.error(request, "Өтінім жаңартылып қойған. Ағымдағы деректерді қарап, қайталап көріңіз.")
    return redirect("tickets:detail", pk=ticket.pk)


@login_required
@require_http_methods(["GET", "POST"])
def ticket_edit(request, pk):
    ticket = employee_open_ticket(request, pk)
    original_update = ticket.updated_at
    form = TicketForm(request.POST if request.method == "POST" else None, instance=ticket)
    if form.is_valid():
        if not update_ticket(ticket, original_update, request.user, TicketEvent.Action.EDITED,
                             form.cleaned_data):
            return conflict_response(request, ticket)
        messages.success(request, "Өтінім жаңартылды.")
        return redirect("tickets:detail", pk=pk)
    return render(request, "tickets/form.html", {
        "ticket": ticket, "form": form, "heading": "Өтінімді өңдеу",
    })


@login_required
@require_http_methods(["POST"])
def ticket_cancel(request, pk):
    ticket = employee_open_ticket(request, pk)
    ticket.status = Ticket.Status.CANCELLED
    if not update_ticket(ticket, ticket.updated_at, request.user, TicketEvent.Action.CANCELLED,
                         {"status": ticket.status}):
        return conflict_response(request, ticket)
    messages.success(request, "Өтінімнің күші жойылды. Ол тарихта сақталды.")
    return redirect("tickets:detail", pk=pk)


@login_required
@require_http_methods(["GET", "POST"])
def ticket_manage(request, pk):
    if not is_specialist(request.user):
        raise PermissionDenied
    ticket = get_object_or_404(
        Ticket, pk=pk, status__in=[Ticket.Status.OPEN, Ticket.Status.WORKING]
    )
    original_update = ticket.updated_at
    form = TriageForm(request.POST if request.method == "POST" else None, instance=ticket)
    if form.is_valid():
        changes = {**form.cleaned_data, "assignee": request.user}
        if not update_ticket(ticket, original_update, request.user, TicketEvent.Action.UPDATED,
                             changes):
            return conflict_response(request, ticket)
        messages.success(request, "Өтінім жаңартылды.")
        return redirect("tickets:detail", pk=pk)
    return render(request, "tickets/form.html", {
        "ticket": ticket, "form": form, "heading": "Өтінімді басқару",
    })