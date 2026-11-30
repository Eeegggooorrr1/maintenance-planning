from django.urls import path

from . import views

app_name = "maintenance_tasks"

urlpatterns = [
    path("", views.tasks, name="list"),
    path("due/", views.due_search, name="due"),
    path("statistics/", views.task_statistics, name="statistics"),
    path("new/", views.task_create, name="create"),
    path("<int:task_id>/edit/", views.task_update, name="update"),
    path("<int:task_id>/cancel/", views.task_cancel, name="cancel"),
    path("<int:task_id>/", views.task_detail, name="detail"),
]
