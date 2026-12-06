from django.urls import path

from . import views

app_name = "maintenance_tasks"

urlpatterns = [
    path("", views.TaskListView.as_view(), name="list"),
    path("due/", views.due_search, name="due"),
    path("statistics/", views.task_statistics, name="statistics"),
    path("new/", views.TaskCreateView.as_view(), name="create"),
    path("<int:task_id>/edit/", views.TaskUpdateView.as_view(), name="update"),
    path("<int:task_id>/cancel/", views.task_cancel, name="cancel"),
    path("<int:task_id>/", views.TaskDetailView.as_view(), name="detail"),
]
