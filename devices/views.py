from datetime import date

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.generic import CreateView

from maintenance_web.queries import (
    devices_without_tasks_on,
    find_device,
    list_devices,
)

from .models import Device


def devices(request: HttpRequest) -> HttpResponse:
    available_on = request.GET.get("available_on", "")
    queryset = list_devices()
    error = ""
    if available_on:
        try:
            selected = date.fromisoformat(available_on)
        except ValueError:
            error = "Укажите корректную дату."
            queryset = queryset.none()
        else:
            queryset = devices_without_tasks_on(selected)
    return render(
        request,
        "devices/device_list.html",
        {
            "devices": queryset,
            "available_on": available_on,
            "error": error,
        },
    )


def device_detail(
    request: HttpRequest,
    device_id: int,
) -> HttpResponse:
    device = find_device(device_id)
    return render(
        request,
        "devices/device_detail.html",
        {"device": device},
        status=404 if device is None else 200,
    )


def device_by_slug(request: HttpRequest, slug: str) -> HttpResponse:
    device = get_object_or_404(
        Device.objects.select_related("owner"), slug=slug
    )
    return render(request, "devices/device_detail.html", {"device": device})


class DeviceCreateView(LoginRequiredMixin, CreateView):
    model = Device
    fields = ("name", "category", "brand", "model")
    template_name = "accounts/form.html"
    extra_context = {
        "page_title": "Новое устройство",
        "submit_label": "Добавить",
    }

    def form_valid(self, form):
        owner = getattr(self.request.user, "maintenance_profile", None)
        if owner is None:
            raise PermissionDenied("Сначала свяжите аккаунт с владельцем.")
        form.instance.owner = owner
        return super().form_valid(form)
