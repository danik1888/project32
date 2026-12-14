from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import LeaveBalance, LeaveRequest


class LoginForm(AuthenticationForm):
    username = forms.CharField(label="Пайдаланушы аты", widget=forms.TextInput(
        attrs={"autocomplete": "username", "autofocus": True}
    ))
    password = forms.CharField(label="Құпиясөз", strip=False, widget=forms.PasswordInput(
        attrs={"autocomplete": "current-password"}
    ))
    error_messages = {
        "invalid_login": "Пайдаланушы аты немесе құпиясөз қате.",
        "inactive": "Бұл есептік жазба белсенді емес.",
    }


class BalanceChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, balance):
        return f"{balance.leave_type.name} · {balance.remaining_days} күн қалды"


class RequestForm(forms.ModelForm):
    balance = BalanceChoiceField(label="Демалыс түрі", queryset=LeaveBalance.objects.none())

    class Meta:
        model = LeaveRequest
        fields = ["balance", "start_date", "end_date", "note"]
        widgets = {
            "start_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "end_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "note": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, employee, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["balance"].queryset = LeaveBalance.objects.filter(
            employee=employee
        ).select_related("leave_type")


class DecisionForm(forms.Form):
    status = forms.ChoiceField(label="Шешім", choices=[
        ("", "Шешімді таңдаңыз"),
        (LeaveRequest.Status.APPROVED, LeaveRequest.Status.APPROVED.label),
        (LeaveRequest.Status.REJECTED, LeaveRequest.Status.REJECTED.label),
    ])
    decision_note = forms.CharField(
        label="Шешімнің себебі", required=False, max_length=1000,
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text="Бас тартқанда себебін міндетті түрде көрсетіңіз.",
    )

    def clean(self):
        values = super().clean()
        if values.get("status") == LeaveRequest.Status.REJECTED and not values.get("decision_note"):
            self.add_error("decision_note", "Бас тарту себебін жазыңыз.")
        return values