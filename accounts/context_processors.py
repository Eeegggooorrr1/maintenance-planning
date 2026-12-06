def navigation_context(request):
    return {
        "is_task_manager": request.user.has_perm(
            "maintenance_tasks.change_task"
        )
    }
