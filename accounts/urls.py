from django.contrib.auth import views as auth
from django.urls import path, reverse_lazy

from .forms import LoginForm
from .views import ProfileView, RegistrationDoneView, RegistrationView

app_name = "accounts"


def password_form(view, title, button, **kwargs):
    return view.as_view(
        template_name="accounts/form.html",
        extra_context={"page_title": title, "submit_label": button},
        **kwargs,
    )


def password_message(view, title, message, show_login=False):
    return view.as_view(
        template_name="accounts/account_message.html",
        extra_context={
            "page_title": title,
            "message": message,
            "show_login": show_login,
        },
    )


urlpatterns = [
    path("register/", RegistrationView.as_view(), name="register"),
    path("register/done/", RegistrationDoneView.as_view(), name="registered"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path(
        "login/",
        auth.LoginView.as_view(
            template_name="accounts/login.html",
            authentication_form=LoginForm,
            redirect_authenticated_user=True,
            extra_context={"page_title": "Вход", "submit_label": "Войти"},
        ),
        name="login",
    ),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path(
        "password/change/",
        password_form(
            auth.PasswordChangeView,
            "Смена пароля",
            "Сменить пароль",
            success_url=reverse_lazy("accounts:password_change_done"),
        ),
        name="password_change",
    ),
    path(
        "password/change/done/",
        password_message(
            auth.PasswordChangeDoneView,
            "Пароль изменён",
            "Новый пароль сохранён.",
        ),
        name="password_change_done",
    ),
    path(
        "password/reset/",
        password_form(
            auth.PasswordResetView,
            "Восстановление пароля",
            "Отправить ссылку",
            email_template_name="accounts/password_reset_email.txt",
            subject_template_name="accounts/password_reset_subject.txt",
            success_url=reverse_lazy("accounts:password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "password/reset/done/",
        password_message(
            auth.PasswordResetDoneView,
            "Запрос принят",
            (
                "Если активная учётная запись с этим адресом существует, "
                "для неё сформировано письмо со ссылкой."
            ),
        ),
        name="password_reset_done",
    ),
    path(
        "password/reset/<uidb64>/<token>/",
        auth.PasswordResetConfirmView.as_view(
            template_name="accounts/password_reset_confirm.html",
            success_url=reverse_lazy("accounts:password_reset_complete"),
            extra_context={
                "page_title": "Новый пароль",
                "submit_label": "Сохранить пароль",
            },
        ),
        name="password_reset_confirm",
    ),
    path(
        "password/reset/complete/",
        password_message(
            auth.PasswordResetCompleteView,
            "Пароль восстановлен",
            "Войдите с новым паролем.",
            show_login=True,
        ),
        name="password_reset_complete",
    ),
]
