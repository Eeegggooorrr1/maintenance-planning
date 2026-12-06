from contextlib import suppress
from datetime import date
from functools import cached_property

from django.contrib.auth.decorators import permission_required
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from maintenance_tasks.models import Task
from maintenance_web.mixins import DataMixin
from maintenance_web.queries import (
    due_tasks,
    statistics,
    task_totals,
)

from .forms import SORT_OPTIONS, TaskFilterForm, TaskForm


def filtered_tasks(queryset, form):
    if not form.is_valid():
        return queryset.none()
    data = form.cleaned_data
    if not data["status"]:
        queryset = queryset.active()
    if data["q"]:
        queryset = queryset.filter(
            Q(title__icontains=data["q"])
            | Q(device__name__icontains=data["q"])
        )
    for field, value in (
        ("scheduled_date__lte", data["until"]),
        ("device_id", data["device"]),
        ("owner_id", data["owner"]),
        ("status", data["status"]),
    ):
        if value:
            queryset = queryset.filter(**{field: value})
    return queryset.order_by(SORT_OPTIONS[data["sort"] or "date"][0], "pk")


def task_actions(user, status):
    allowed = status in (
        Task.Status.PLANNED,
        Task.Status.IN_PROGRESS,
    ) and user.has_perm("maintenance_tasks.change_task")
    return {"can_edit": allowed, "can_cancel": allowed}


class TaskListView(DataMixin, ListView):
    model = Task
    template_name = "maintenance_tasks/task_list.html"
    context_object_name = "tasks"
    paginate_by = 5
    allow_empty = True
    page_title = "Задачи обслуживания"

    @cached_property
    def filter_form(self):
        return TaskFilterForm(self.request.GET)

    def get_queryset(self):
        return filtered_tasks(Task.objects.all(), self.filter_form).for_list()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(
            filter_form=self.filter_form,
            errors=self.filter_form.errors,
            active_task_count=Task.objects.active().count(),
            **kwargs,
        )
        for task in context["tasks"]:
            task.update(task_actions(self.request.user, task["status"]))
        return context


class TaskDetailView(DataMixin, DetailView):
    model = Task
    template_name = "maintenance_tasks/task_detail.html"
    context_object_name = "task"
    pk_url_kwarg = "task_id"

    def get_queryset(self):
        return Task.objects.with_related()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        task = self.object
        if task:
            context.update(task_actions(self.request.user, task.status))
        return context

    def get_page_title(self):
        return self.object.title if self.object else "Задача не найдена"

    def get(self, request, *args, **kwargs):
        try:
            return super().get(request, *args, **kwargs)
        except Http404:
            self.object = None
            return self.render_to_response(self.get_context_data(), status=404)


def due_search(request: HttpRequest) -> HttpResponse:
    raw_date = request.GET.get("until", "")
    selected_date = ""
    if raw_date:
        with suppress(ValueError):
            selected_date = date.fromisoformat(raw_date).isoformat()
    return render(
        request,
        "maintenance_tasks/due_search.html",
        {
            "selected_date": selected_date,
            "invalid_date": bool(raw_date and not selected_date),
            "tasks": (due_tasks(selected_date) if selected_date else None),
        },
    )


def task_statistics(request: HttpRequest) -> HttpResponse:
    by_device, by_status = statistics()
    return render(
        request,
        "maintenance_tasks/statistics.html",
        {
            "by_device": by_device,
            "by_status": by_status,
            "totals": task_totals(),
        },
    )


class TaskFormMixin(PermissionRequiredMixin, DataMixin):
    raise_exception = True
    model = Task
    form_class = TaskForm
    template_name = "maintenance_tasks/task_form.html"
    http_method_names = ["get", "post", "head", "options"]

    def get_form_kwargs(self):
        options = super().get_form_kwargs()
        owner = (
            self.object.owner
            if self.object
            else getattr(self.request.user, "maintenance_profile", None)
        )
        if owner is None:
            raise PermissionDenied("Сначала свяжите аккаунт с владельцем.")
        return {**options, "owner": owner}

    def get_success_url(self):
        return reverse(
            "maintenance_tasks:detail", kwargs={"task_id": self.object.pk}
        )


class TaskCreateView(TaskFormMixin, CreateView):
    permission_required = "maintenance_tasks.add_task"
    page_title = "Новая задача"

    def form_valid(self, form):
        form.instance.owner = self.request.user.maintenance_profile
        return super().form_valid(form)


class TaskUpdateView(TaskFormMixin, UpdateView):
    permission_required = "maintenance_tasks.change_task"
    page_title = "Редактирование задачи"
    context_object_name = "task"
    pk_url_kwarg = "task_id"

    def get_queryset(self):
        return Task.objects.with_related().active()


@permission_required("maintenance_tasks.change_task", raise_exception=True)
@require_POST
def task_cancel(request, task_id):
    get_object_or_404(Task, pk=task_id)
    Task.objects.filter(pk=task_id).cancel()
    return redirect("maintenance_tasks:detail", task_id=task_id)
