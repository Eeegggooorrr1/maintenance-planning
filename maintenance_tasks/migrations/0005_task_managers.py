from django.db import migrations


def create_task_manager_group(apps, schema_editor):
    alias = schema_editor.connection.alias
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    Group = apps.get_model("auth", "Group")
    content_type, _ = ContentType.objects.using(alias).get_or_create(
        app_label="maintenance_tasks", model="task"
    )
    group, _ = Group.objects.using(alias).get_or_create(name="Менеджеры задач")
    for codename, name in (
        ("view_task", "Can view Задача"),
        ("change_task", "Can change Задача"),
        ("cancel_task", "Может отменять задачи других владельцев"),
    ):
        permission, _ = Permission.objects.using(alias).get_or_create(
            content_type=content_type,
            codename=codename,
            defaults={"name": name},
        )
        group.permissions.add(permission)


class Migration(migrations.Migration):
    dependencies = [
        ("maintenance_tasks", "0004_account_access"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]
    operations = [
        migrations.RunPython(
            create_task_manager_group, migrations.RunPython.noop
        ),
    ]
