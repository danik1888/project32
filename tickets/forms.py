from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import Ticket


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


class TicketForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ["title", "category", "description"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Мысалы: Wi-Fi желісіне қосыла алмаймын"}),
            "description": forms.Textarea(attrs={"rows": 6}),
        }


class TriageForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ["category", "priority", "status", "resolution"]
        widgets = {"resolution": forms.Textarea(attrs={"rows": 5})}
        help_texts = {"resolution": "Өтінімді жабу кезінде шешімді сипаттау міндетті."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].choices = [
            (value, label) for value, label in Ticket.Status.choices
            if value != Ticket.Status.CANCELLED
        ]