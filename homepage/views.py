from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.generic import TemplateView

from maintenance_web.mixins import DataMixin


class HomepageView(DataMixin, TemplateView):
    template_name = "homepage/index.html"
    page_title = "Главная"


def page_not_found(
    request: HttpRequest,
    exception: Exception,
) -> HttpResponse:
    return render(request, "404.html", status=404)
