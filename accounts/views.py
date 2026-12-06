from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import IntegrityError
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView, UpdateView

from .forms import ProfileForm, RegistrationForm


class RegistrationView(CreateView):
    form_class = RegistrationForm
    template_name = "accounts/form.html"
    success_url = reverse_lazy("accounts:registered")
    extra_context = {
        "page_title": "Регистрация",
        "submit_label": "Создать аккаунт",
    }

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except IntegrityError:
            form.add_error(
                None, "Логин или электронная почта уже используются."
            )
            return self.form_invalid(form)


class RegistrationDoneView(TemplateView):
    template_name = "accounts/account_message.html"
    extra_context = {
        "page_title": "Регистрация завершена",
        "message": (
            "Учётная запись создана. "
            "Войдите с указанным при регистрации логином."
        ),
        "show_login": True,
    }


class ProfileView(LoginRequiredMixin, UpdateView):
    form_class = ProfileForm
    template_name = "accounts/profile.html"
    success_url = reverse_lazy("accounts:profile")
    extra_context = {
        "page_title": "Мой профиль",
        "submit_label": "Сохранить изменения",
    }

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except IntegrityError:
            form.add_error(
                "email", "Этот адрес электронной почты уже используется."
            )
            return self.form_invalid(form)
