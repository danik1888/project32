from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .access import is_employee, is_manager
from .forms import DecisionForm, RequestForm
from .models import LeaveBalance, LeaveRequest, LeaveType


class InsufficientBalance(Exception):
    pass


def visible_requests(user):
    requests = LeaveRequest.objects.select_related(
        "balance__employee", "balance__leave_type", "reviewer"
    )
    if is_manager(user):
        return requests
    if not is_employee(user):
        raise PermissionDenied
    return requests.filter(balance__employee=user)


def pending_version(leave_request, updated_at):
    return LeaveRequest.objects.filter(
        pk=leave_request.pk, status=LeaveRequest.Status.PENDING, updated_at=updated_at
    )


def save_decision(leave_request, reviewer, status, decision_note):
    now = timezone.now()
    with transaction.atomic():
        changed = pending_version(leave_request, leave_request.updated_at).update(
            status=status, reviewer=reviewer, decision_note=decision_note,
            decided_at=now, updated_at=now,
        )
        if changed and status == LeaveRequest.Status.APPROVED:
            debit = LeaveBalance.objects.filter(
                pk=leave_request.balance_id, remaining_days__gte=leave_request.days,
            ).update(remaining_days=F("remaining_days") - leave_request.days)
            if not debit:
                raise InsufficientBalance
    return bool(changed)


@login_required
def request_list(request):
    items = visible_requests(request.user)
    counts = {
        row["status"]: row["count"]
        for row in items.order_by().values("status").annotate(count=Count("pk"))
    }
    query = request.GET.get("q", "").strip()[:120]
    status = request.GET.get("status", "")
    leave_type = request.GET.get("type", "")
    if query:
        search = (Q(balance__employee__username__icontains=query)
                  | Q(balance__employee__first_name__icontains=query)
                  | Q(balance__leave_type__name__icontains=query)
                  | Q(note__icontains=query))
        reference = query.removeprefix("#")
        if reference.isascii() and reference.isdecimal() and len(reference) < 19:
            search |= Q(pk=int(reference))
        items = items.filter(search)
    if status in LeaveRequest.Status.values:
        items = items.filter(status=status)
    if leave_type.isascii() and leave_type.isdecimal() and len(leave_type) < 19:
        items = items.filter(balance__leave_type_id=int(leave_type))
    employee = is_employee(request.user)
    balances = (LeaveBalance.objects.filter(employee=request.user).select_related("leave_type")
                if employee else ())
    return render(request, "leave/list.html", {
        "items": items, "q": query, "status": status, "selected_type": leave_type,
        "statuses": LeaveRequest.Status.choices, "leave_types": LeaveType.objects.all(),
        "can_create": employee, "manager": is_manager(request.user), "balances": balances,
        "total": sum(counts.values()), "pending": counts.get(LeaveRequest.Status.PENDING, 0),
        "approved": counts.get(LeaveRequest.Status.APPROVED, 0),
        "rejected": counts.get(LeaveRequest.Status.REJECTED, 0),
    })


@login_required
def request_detail(request, pk):
    item = get_object_or_404(visible_requests(request.user), pk=pk)
    pending = item.status == LeaveRequest.Status.PENDING
    own = item.balance.employee_id == request.user.pk
    return render(request, "leave/detail.html", {
        "item": item, "editable": pending and own and is_employee(request.user),
        "reviewable": pending and not own and is_manager(request.user),
    })


@login_required
@require_http_methods(["GET", "POST"])
def request_create(request):
    if not is_employee(request.user):
        raise PermissionDenied
    form = RequestForm(request.POST if request.method == "POST" else None, employee=request.user)
    if form.is_valid():
        item = form.save()
        messages.success(request, "Демалыс өтінімі жіберілді.")
        return redirect("leave:detail", pk=item.pk)
    return render(request, "leave/form.html", {"form": form, "heading": "Жаңа өтінім"})


def employee_pending_request(request, pk):
    if not is_employee(request.user):
        raise PermissionDenied
    return get_object_or_404(
        LeaveRequest, pk=pk, balance__employee=request.user, status=LeaveRequest.Status.PENDING,
    )


def unchanged_warning(request, pk):
    messages.error(request, "Өтінім жаңартылып қойған. Ағымдағы деректерді қайта қараңыз.")
    return redirect("leave:detail", pk=pk)


@login_required
@require_http_methods(["GET", "POST"])
def request_edit(request, pk):
    item = employee_pending_request(request, pk)
    original_update = item.updated_at
    form = RequestForm(request.POST if request.method == "POST" else None,
                       employee=request.user, instance=item)
    if form.is_valid():
        if not pending_version(item, original_update).update(**form.cleaned_data, updated_at=timezone.now()):
            return unchanged_warning(request, pk)
        messages.success(request, "Өтінім жаңартылды.")
        return redirect("leave:detail", pk=pk)
    return render(request, "leave/form.html", {
        "item": item, "form": form, "heading": "Өтінімді өңдеу",
    })


@login_required
@require_http_methods(["POST"])
def request_cancel(request, pk):
    item = employee_pending_request(request, pk)
    if not pending_version(item, item.updated_at).update(
        status=LeaveRequest.Status.CANCELLED, updated_at=timezone.now(),
    ):
        return unchanged_warning(request, pk)
    messages.success(request, "Өтінімнің күші жойылды. Ол тізімде сақталды.")
    return redirect("leave:detail", pk=pk)


@login_required
@require_http_methods(["GET", "POST"])
def request_review(request, pk):
    if not is_manager(request.user):
        raise PermissionDenied
    item = get_object_or_404(visible_requests(request.user), pk=pk, status=LeaveRequest.Status.PENDING)
    if item.balance.employee_id == request.user.pk:
        raise PermissionDenied
    form = DecisionForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            saved = save_decision(item, request.user, **form.cleaned_data)
        except InsufficientBalance:
            item.balance.refresh_from_db(fields=["remaining_days"])
            form.add_error("status", (
                f"Демалыс қалдығы жеткіліксіз: сұралды {item.days} күн, "
                f"қалды {item.balance.remaining_days} күн."
            ))
        else:
            if not saved:
                return unchanged_warning(request, pk)
            messages.success(request, "Шешім сақталды.")
            return redirect("leave:detail", pk=pk)
    return render(request, "leave/form.html", {
        "item": item, "form": form, "heading": "Өтінімді қарау", "review": True,
    })