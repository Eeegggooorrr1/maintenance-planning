from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from maintenance_tasks.views import task_photo

urlpatterns = [
    path("media/task_photos/<str:filename>", task_photo, name="task_photo"),
    path("admin/", admin.site.urls),
    path("users/", include("accounts.urls")),
    path("", include("homepage.urls")),
    path("devices/", include("devices.urls")),
    path("tasks/", include("maintenance_tasks.urls")),
]

handler404 = "homepage.views.page_not_found"


if settings.DEBUG_TOOLBAR_ENABLED:
    from debug_toolbar.toolbar import debug_toolbar_urls

    urlpatterns += debug_toolbar_urls()
