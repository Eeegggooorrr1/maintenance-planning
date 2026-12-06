from django.db import migrations
from django.db.models import OuterRef, Subquery
from django.db.models.functions import Coalesce


def migrate_legacy_identity(apps, schema_editor):
    alias = schema_editor.connection.alias
    Account = apps.get_model("accounts", "User")
    Owner = apps.get_model("homepage", "User")
    ContentType = apps.get_model("contenttypes", "ContentType")
    types = ContentType.objects.using(alias)

    original = types.filter(app_label="auth", model="user")
    if original.exists():
        if types.filter(app_label="accounts", model="user").exists():
            raise RuntimeError("Обнаружены два типа учётной записи Django.")
        original.update(app_label="accounts")

    owner_name = Owner.objects.using(alias).filter(account_id=OuterRef("pk"))
    Account.objects.using(alias).filter(name="").update(
        name=Coalesce(Subquery(owner_name.values("name")[:1]), "first_name")
    )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_custom_user"),
        ("homepage", "0003_account_access"),
    ]

    operations = [
        migrations.RunPython(
            migrate_legacy_identity, migrations.RunPython.noop
        ),
    ]
