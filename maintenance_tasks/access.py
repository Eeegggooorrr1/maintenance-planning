from django.db.models import QuerySet

from .models import Task


def tasks_for(user, action: str = "view") -> QuerySet:
    queryset = Task.objects.with_related()
    if not user.is_authenticated:
        return queryset.none()
    if user.has_perm(f"maintenance_tasks.{action}_task"):
        return queryset
    return queryset.filter(owner__account_id=user.pk)


def task_actions(user, status, owner_account_id):
    active = status in (Task.Status.PLANNED, Task.Status.IN_PROGRESS)
    owns_task = owner_account_id == user.pk
    return {
        "can_edit": active
        and (owns_task or user.has_perm("maintenance_tasks.change_task")),
        "can_cancel": active
        and (owns_task or user.has_perm("maintenance_tasks.cancel_task")),
    }
