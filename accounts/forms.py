from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


class SignupForm(UserCreationForm):
    email = forms.EmailField(
        label="Email (opcjonalnie)",
        required=False,
        help_text="Wyślemy na niego tylko wiadomość, gdy wygrasz aukcję albo sprzedasz przedmiot.",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username", "email"]

    def clean_email(self):
        return User.objects.normalize_email(self.cleaned_data["email"])
