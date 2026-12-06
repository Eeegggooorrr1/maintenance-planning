from contextlib import suppress
from datetime import date
from functools import cached_property

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import FileResponse, Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from devices.models import Device
from maintenance_tasks.models import Task
from maintenance_web.mixins import DataMixin
from maintenance_web.queries import (
    statistics,
    task_totals,
)

from .access import task_actions, tasks_for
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
        ("status", data["status"]),
    ):
        if value:
            queryset = queryset.filter(**{field: value})
    return queryset.order_by(SORT_OPTIONS[data["sort"] or "date"][0], "pk")


def task_return_url(user, task):
    if task.owner.account_id == user.pk or user.has_perm(
        "maintenance_tasks.view_task"
    ):
        return reverse("maintenance_tasks:detail", kwargs={"task_id": task.pk})
    return reverse("maintenance_tasks:list")


class TaskListView(LoginRequiredMixin, DataMixin, ListView):
    model = Task
    template_name = "maintenance_tasks/task_list.html"
    context_object_name = "tasks"
    paginate_by = 5
    allow_empty = True
    page_title = "Задачи обслуживания"

    @cached_property
    def filter_form(self):
        devices = Device.objects.all()
        if not self.request.user.has_perm("maintenance_tasks.view_task"):
            devices = devices.filter(owner__account_id=self.request.user.pk)
        return TaskFilterForm(self.request.GET, devices=devices)

    def get_queryset(self):
        return filtered_tasks(
            tasks_for(self.request.user), self.filter_form
        ).for_list()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(
            filter_form=self.filter_form,
            errors=self.filter_form.errors,
            active_task_count=tasks_for(self.request.user).active().count(),
            **kwargs,
        )
        for task in context["tasks"]:
            task.update(
                task_actions(
                    self.request.user, task["status"], task["owner_account_id"]
                )
            )
        return context


class TaskDetailView(LoginRequiredMixin, DataMixin, DetailView):
    model = Task
    template_name = "maintenance_tasks/task_detail.html"
    context_object_name = "task"
    pk_url_kwarg = "task_id"

    def get_queryset(self):
        return tasks_for(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        task = self.object
        if task:
            context.update(
                task_actions(
                    self.request.user, task.status, task.owner.account_id
                )
            )
        return context

    def get_page_title(self):
        return self.object.title if self.object else "Задача не найдена"

    def get(self, request, *args, **kwargs):
        try:
            return super().get(request, *args, **kwargs)
        except Http404:
            self.object = None
            return self.render_to_response(self.get_context_data(), status=404)


@login_required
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
            "tasks": (
                tasks_for(request.user)
                .active()
                .filter(scheduled_date__lte=selected_date)
                if selected_date
                else None
            ),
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


class TaskFormMixin(LoginRequiredMixin, DataMixin):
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
        return task_return_url(self.request.user, self.object)


class TaskCreateView(TaskFormMixin, CreateView):
    page_title = "Новая задача"

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class TaskUpdateView(TaskFormMixin, UpdateView):
    page_title = "Редактирование задачи"
    context_object_name = "task"
    pk_url_kwarg = "task_id"

    def get_queryset(self):
        return tasks_for(self.request.user, "change").active()


@login_required
@require_POST
def task_cancel(request, task_id):
    queryset = tasks_for(request.user, "cancel")
    task = get_object_or_404(queryset, pk=task_id)
    queryset.filter(pk=task_id).cancel()
    return redirect(task_return_url(request.user, task))


@login_required
@require_safe
@never_cache
def task_photo(request, filename):
    task = (
        tasks_for(request.user).filter(photo=f"task_photos/{filename}").first()
    )
    if task is None:
        raise Http404
    try:
        return FileResponse(task.photo.open("rb"))
    except FileNotFoundError as error:
        raise Http404 from error
