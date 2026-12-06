from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.recorder import MigrationRecorder

INITIAL = ("accounts", "0001_initial")


class Command(BaseCommand):
    help = "Подключить существующие таблицы auth.User к модели accounts.User."

    def handle(self, *args, **options):
        with transaction.atomic():
            message = self.adopt()
        self.stdout.write(self.style.SUCCESS(message))

    def adopt(self):
        recorder = MigrationRecorder(connection)
        applied = recorder.applied_migrations()
        if INITIAL in applied:
            return "Пользовательская модель уже подключена."
        loader = MigrationLoader(connection)
        with connection.cursor() as cursor:
            tables = set(connection.introspection.table_names(cursor))
            if "auth_user" not in tables:
                if ("auth", "0001_initial") in applied:
                    raise CommandError("В старой базе отсутствует auth_user.")
                return "Старой таблицы пользователей нет. Выполните migrate."
            if (
                "auth",
                "0012_alter_user_first_name_max_length",
            ) not in applied:
                raise CommandError(
                    "Сначала примените миграции auth в прежней версии проекта."
                )
            legacy_user = loader.project_state([INITIAL]).apps.get_model(
                "accounts", "User"
            )
            models = [legacy_user] + [
                field.remote_field.through
                for field in legacy_user._meta.local_many_to_many
            ]
            for model in models:
                self.check_table(cursor, model, tables)
        recorder.record_applied(*INITIAL)
        loader.check_consistent_history(connection)
        return "Таблицы учётных записей приняты. Выполните migrate."

    def check_table(self, cursor, model, tables):
        table = model._meta.db_table
        if table not in tables:
            raise CommandError(f"Отсутствует таблица {table}.")
        fields = model._meta.local_fields
        actual = {
            field.name: field
            for field in connection.introspection.get_table_description(
                cursor, table
            )
        }
        if actual.keys() != {field.column for field in fields}:
            raise CommandError(f"Не совпадают поля таблицы {table}.")
        constraints = list(
            connection.introspection.get_constraints(cursor, table).values()
        )
        for field in fields:
            column = [field.column]
            if field.primary_key:
                valid = any(
                    c["primary_key"] and c["columns"] == column
                    for c in constraints
                )
            elif field.unique:
                valid = any(
                    c["unique"] and c["columns"] == column for c in constraints
                )
            elif field.is_relation:
                related = field.target_field.model._meta.db_table
                fk = (related, field.target_field.column)
                valid = any(
                    c["foreign_key"] == fk and c["columns"] == column
                    for c in constraints
                )
            else:
                valid = actual[field.column].null_ok == field.null
            if not valid:
                raise CommandError(
                    f"Не совпадает ограничение {table}.{field.column}."
                )
