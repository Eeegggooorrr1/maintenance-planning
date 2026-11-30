from contextlib import suppress
from datetime import date

from django.contrib.auth.decorators import permission_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from maintenance_tasks.models import Task
from maintenance_web.queries import (
    due_tasks,
    find_task,
    list_tasks,
    statistics,
    task_totals,
)

from .forms import SORT_OPTIONS, TaskFilterForm, TaskForm

PAGE_SIZE = 5


def filtered_tasks(form):
    queryset = list_tasks()
    if not form.is_valid():
        return queryset.none()
    data = form.cleaned_data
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


def tasks(request: HttpRequest) -> HttpResponse:
    form = TaskFilterForm(request.GET)
    page = Paginator(filtered_tasks(form), PAGE_SIZE).get_page(
        request.GET.get("page")
    )
    return render(
        request,
        "maintenance_tasks/task_list.html",
        {
            "tasks": page.object_list.for_list(),
            "page_obj": page,
            "filter_form": form,
            "errors": form.errors,
        },
    )


def task_detail(
    request: HttpRequest,
    task_id: int,
) -> HttpResponse:
    task = find_task(task_id)
    return render(
        request,
        "maintenance_tasks/task_detail.html",
        {"task": task},
        status=404 if task is None else 200,
    )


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
            "tasks": due_tasks(selected_date) if selected_date else None,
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


def _render_task_form(request, task=None):
    submitted = request.method == "POST"
    form = TaskForm(
        request.POST if submitted else None,
        request.FILES if submitted else None,
        instance=task,
    )
    if submitted and form.is_valid():
        saved = form.save()
        return redirect("maintenance_tasks:detail", task_id=saved.pk)
    return render(
        request,
        "maintenance_tasks/task_form.html",
        {
            "form": form,
            "task": task,
        },
    )


@permission_required("maintenance_tasks.add_task", raise_exception=True)
@require_http_methods(["GET", "POST"])
def task_create(request):
    return _render_task_form(request)


@permission_required("maintenance_tasks.change_task", raise_exception=True)
@require_http_methods(["GET", "POST"])
def task_update(request, task_id):
    task = get_object_or_404(Task.objects.active(), pk=task_id)
    return _render_task_form(request, task)


@permission_required("maintenance_tasks.change_task", raise_exception=True)
@require_POST
def task_cancel(request, task_id):
    get_object_or_404(Task, pk=task_id)
    Task.objects.active().filter(pk=task_id).update(
        status=Task.Status.CANCELLED
    )
    return redirect("maintenance_tasks:detail", task_id=task_id)
