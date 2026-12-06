from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm

from homepage.models import User as Owner
from maintenance_tasks.inlines import TaskInline

from .models import User


class AccountCreationForm(AdminUserCreationForm):
    class Meta(AdminUserCreationForm.Meta):
        model = User


class AccountChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User


class CreatedTaskInline(TaskInline):
    fk_name = "created_by"
    verbose_name_plural = "Задачи, созданные этой учётной записью"


class OwnerInline(admin.StackedInline):
    model = Owner
    extra = 0
    can_delete = False
    show_change_link = True
    fields = ("name", "email")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(User)
class AccountAdmin(DjangoUserAdmin):
    form = AccountChangeForm
    add_form = AccountCreationForm
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("Профиль проекта", {"fields": ("name",)}),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ("Профиль проекта", {"fields": ("name", "email")}),
    )
    list_display = ("username", "name", "email", "is_staff", "is_active")
    search_fields = ("username", "name", "email")
    inlines = (OwnerInline, CreatedTaskInline)
