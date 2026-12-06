from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db import transaction

from homepage.models import User as Owner

from .models import User


def clean_account_email(email, account=None):
    email = email.strip().lower()
    accounts = User.objects.filter(email__iexact=email)
    profiles = Owner.objects.filter(email__iexact=email)
    if account:
        accounts = accounts.exclude(pk=account.pk)
        profiles = profiles.exclude(account_id=account.pk)
    if accounts.exists() or profiles.exists():
        raise forms.ValidationError(
            "Этот адрес электронной почты уже используется."
        )
    return email


class LoginForm(AuthenticationForm):
    username = forms.CharField(label="Логин", max_length=150)


class RegistrationForm(UserCreationForm):
    name = forms.CharField(label="Имя для отображения", max_length=150)
    email = forms.EmailField(label="Электронная почта")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "name", "email")

    def clean_email(self):
        return clean_account_email(self.cleaned_data["email"])

    @transaction.atomic
    def save(self):
        account = super().save()
        Owner.objects.create(
            account=account,
            name=self.cleaned_data["name"],
            email=account.email,
        )
        return account


class ProfileForm(forms.ModelForm):
    name = forms.CharField(label="Имя для отображения", max_length=150)
    email = forms.EmailField(label="Электронная почта")

    class Meta:
        model = User
        fields = ("name", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = getattr(self.instance, "maintenance_profile", None)
        if self.owner:
            if not self.initial.get("name"):
                self.initial["name"] = self.owner.name
            if not self.initial.get("email"):
                self.initial["email"] = self.owner.email

    def clean_email(self):
        return clean_account_email(self.cleaned_data["email"], self.instance)

    @transaction.atomic
    def save(self):
        account = super().save()
        if self.owner:
            self.owner.name = account.name
            self.owner.email = account.email
            self.owner.save(update_fields=["name", "email"])
        return account
