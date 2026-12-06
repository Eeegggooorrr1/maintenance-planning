import re
from datetime import datetime, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.auth.tokens import default_token_generator
from django.contrib.contenttypes.models import ContentType
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from devices.models import Device
from homepage.models import User
from maintenance_tasks.models import Task

Account = get_user_model()
PASSWORD = "8-quasar-Glacier.17"
NEW_PASSWORD = "9-meteor-Forest.19"


class AccountsTests(TestCase):
    def test_registration_login_profile_password_change_and_logout(self):
        register = reverse("accounts:register")
        data = {
            "username": "techowner",
            "name": "Иван",
            "email": "OWNER@EXAMPLE.COM",
            "password1": PASSWORD,
            "password2": "wrong",
        }
        response = self.client.post(register, data)
        self.assertIn("password2", response.context["form"].errors)
        data["password2"] = PASSWORD
        self.assertRedirects(
            self.client.post(register, data), reverse("accounts:registered")
        )
        account = Account.objects.get(username="techowner")
        self.assertTrue(account.check_password(PASSWORD))
        self.assertEqual(account.name, "Иван")
        self.assertEqual(
            account.maintenance_profile.email, "owner@example.com"
        )
        self.assertIn(
            "username",
            self.client.post(register, {**data, "email": "new@example.com"})
            .context["form"]
            .errors,
        )
        self.assertIn(
            "email",
            self.client.post(register, {**data, "username": "another"})
            .context["form"]
            .errors,
        )

        profile = reverse("accounts:profile")
        self.assertRedirects(
            self.client.get(profile), f"/users/login/?next={profile}"
        )
        invalid_login = self.client.post(
            reverse("accounts:login"),
            {"username": account.username, "password": "wrong"},
        )
        self.assertTrue(invalid_login.context["form"].non_field_errors())
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertRedirects(
            self.client.post(
                reverse("accounts:login"),
                {
                    "username": account.username,
                    "password": PASSWORD,
                    "next": profile,
                },
            ),
            profile,
        )
        initial = self.client.get(profile).context["form"].initial
        self.assertEqual(initial["name"], "Иван")
        self.assertEqual(initial["email"], "owner@example.com")
        self.assertRedirects(
            self.client.post(
                profile,
                {
                    "name": "Новое имя",
                    "email": "NEW@example.com",
                    "username": "spoof",
                },
            ),
            profile,
        )
        account.refresh_from_db()
        self.assertEqual(account.username, "techowner")
        self.assertEqual(account.name, "Новое имя")
        self.assertEqual(account.email, "new@example.com")
        self.assertEqual(account.maintenance_profile.name, "Новое имя")
        self.assertEqual(account.maintenance_profile.email, account.email)
        index = reverse("homepage:index")
        self.assertContains(self.client.get(index), "Новое имя")

        self.assertRedirects(
            self.client.post(
                reverse("accounts:password_change"),
                {
                    "old_password": PASSWORD,
                    "new_password1": NEW_PASSWORD,
                    "new_password2": NEW_PASSWORD,
                },
            ),
            reverse("accounts:password_change_done"),
        )
        self.assertEqual(self.client.get(profile).status_code, 200)
        account.refresh_from_db()
        self.assertTrue(account.check_password(NEW_PASSWORD))
        self.assertEqual(
            self.client.get(reverse("accounts:logout")).status_code, 405
        )
        self.assertRedirects(self.client.post(reverse("accounts:logout")), "/")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertNotContains(self.client.get(index), "Новое имя")

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        PASSWORD_RESET_TIMEOUT=60,
    )
    def test_reset_uses_one_time_link_and_does_not_disclose_email_existence(
        self,
    ):
        account = Account.objects.create_user(
            "resetuser", "reset@example.com", PASSWORD
        )
        reset = reverse("accounts:password_reset")
        done = reverse("accounts:password_reset_done")
        self.assertRedirects(
            self.client.post(reset, {"email": "missing@example.com"}), done
        )
        self.assertEqual(len(mail.outbox), 0)
        self.assertRedirects(
            self.client.post(reset, {"email": account.email}), done
        )
        self.assertEqual(len(mail.outbox), 1)
        link = re.search(
            r"http://testserver(/users/password/reset/\S+)",
            mail.outbox[0].body,
        )[1]
        response = self.client.get(link, follow=True)
        self.assertTrue(response.context["validlink"])
        final_path = response.redirect_chain[-1][0]
        self.assertRedirects(
            self.client.post(
                final_path,
                {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD},
            ),
            reverse("accounts:password_reset_complete"),
        )
        account.refresh_from_db()
        self.assertTrue(account.check_password(NEW_PASSWORD))
        self.assertFalse(self.client.get(link).context["validlink"])
        start = datetime(2026, 1, 1)
        with patch.object(default_token_generator, "_now", return_value=start):
            token = default_token_generator.make_token(account)
            self.assertTrue(
                default_token_generator.check_token(account, token)
            )
        with patch.object(
            default_token_generator,
            "_now",
            return_value=start + timedelta(seconds=61),
        ):
            self.assertFalse(
                default_token_generator.check_token(account, token)
            )

    def test_registration_does_not_claim_historical_owner_by_email(self):
        owner = User.objects.create(
            name="Владелец", email="legacy@example.com"
        )
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "another",
                "name": "Тест",
                "email": "LEGACY@example.com",
                "password1": PASSWORD,
                "password2": PASSWORD,
            },
        )
        self.assertIn("email", response.context["form"].errors)
        owner.refresh_from_db()
        self.assertIsNone(owner.account_id)


class OwnerAccessTests(TestCase):
    def setUp(self):
        self.day = timezone.localdate() + timedelta(days=1)
        self.alice, self.device_a, self.task_a = self.create_owner(
            "alice", "Собственная задача"
        )
        self.bob, self.device_b, self.task_b = self.create_owner(
            "bob", "Чужая задача"
        )

    def create_owner(self, username, title):
        account = Account.objects.create_user(username)
        owner = User.objects.create(
            account=account, name=username, email=f"{username}@example.com"
        )
        device = Device.objects.create(
            owner=owner, name=username, category="Техника"
        )
        task = Task.objects.create(
            device=device,
            owner=owner,
            created_by=account,
            title=title,
            scheduled_date=self.day,
        )
        return account, device, task

    def test_guest_and_owner_scope_including_direct_urls(self):
        self.assertRedirects(
            self.client.get("/tasks/"), "/users/login/?next=/tasks/"
        )
        self.assertEqual(self.client.get("/devices/").status_code, 200)
        self.assertEqual(
            self.client.get("/tasks/statistics/").status_code, 200
        )
        self.client.force_login(self.alice)
        response = self.client.get("/tasks/", {"owner": self.task_b.owner_id})
        self.assertContains(response, self.task_a.title)
        self.assertNotContains(response, self.task_b.title)
        self.assertNotContains(
            self.client.get("/tasks/due/", {"until": self.day}),
            self.task_b.title,
        )
        self.assertEqual(
            self.client.get(f"/tasks/{self.task_a.pk}/").status_code, 200
        )
        for task_id in (self.task_b.pk, self.task_b.pk + 1):
            base = f"/tasks/{task_id}/"
            for path in (base, f"{base}edit/"):
                self.assertEqual(self.client.get(path).status_code, 404)
            self.assertEqual(
                self.client.post(f"{base}cancel/").status_code, 404
            )
        self.task_b.refresh_from_db()
        self.assertEqual(self.task_b.status, Task.Status.PLANNED)
        own = f"/tasks/{self.task_a.pk}/"
        self.assertEqual(self.client.get(f"{own}edit/").status_code, 200)
        self.assertRedirects(self.client.post(f"{own}cancel/"), own)
        self.task_a.refresh_from_db()
        self.assertEqual(self.task_a.status, Task.Status.CANCELLED)
        self.client.force_login(self.bob)
        response = self.client.get("/tasks/")
        self.assertContains(response, self.task_b.title)
        self.assertNotContains(response, self.task_a.title)

    def test_creation_scopes_device_and_owner_on_server(self):
        self.client.force_login(self.alice)
        payload = {
            "title": "Серверный владелец",
            "owner": self.task_b.owner_id,
            "priority": 2,
            "device": self.device_b.pk,
            "scheduled_date": self.day + timedelta(days=1),
        }
        response = self.client.post("/tasks/new/", payload)
        self.assertIn("device", response.context["form"].errors)
        payload["device"] = self.device_a.pk
        self.assertEqual(
            self.client.post("/tasks/new/", payload).status_code, 302
        )
        task = Task.objects.get(title=payload["title"])
        self.assertEqual(task.owner.account_id, self.alice.pk)
        self.assertEqual(task.created_by_id, self.alice.pk)
        self.assertEqual(
            self.client.post(
                "/devices/new/",
                {
                    "name": "Новая техника",
                    "category": "Бытовая техника",
                    "owner": self.task_b.owner_id,
                },
            ).status_code,
            302,
        )
        self.assertEqual(
            Device.objects.get(name="Новая техника").owner.account_id,
            self.alice.pk,
        )

    def test_group_scope_and_revocation(self):
        group = Group.objects.get(name="Менеджеры задач")
        self.alice.groups.add(group)
        self.client.force_login(self.alice)
        base = f"/tasks/{self.task_b.pk}/"
        self.assertContains(self.client.get("/tasks/"), "Менеджер задач")
        self.assertEqual(self.client.get(f"{base}edit/").status_code, 200)
        self.assertRedirects(self.client.post(f"{base}cancel/"), base)
        self.task_b.refresh_from_db()
        self.assertEqual(self.task_b.status, Task.Status.CANCELLED)
        self.alice.groups.remove(group)
        self.assertEqual(self.client.get(base).status_code, 404)

    def test_list_actions_follow_individual_permissions(self):
        task_type = ContentType.objects.get_for_model(Task)
        view = Permission.objects.get(
            content_type=task_type, codename="view_task"
        )
        cancel = Permission.objects.get(
            content_type=task_type, codename="cancel_task"
        )
        self.alice.user_permissions.add(view)
        self.client.force_login(self.alice)
        base = f"/tasks/{self.task_b.pk}/"
        response = self.client.get("/tasks/")
        self.assertContains(response, self.task_b.title)
        self.assertNotContains(response, f'href="{base}edit/"')
        self.assertNotContains(response, f'action="{base}cancel/"')
        self.assertContains(
            response, f'action="/tasks/{self.task_a.pk}/cancel/"'
        )
        self.assertEqual(self.client.post(f"{base}cancel/").status_code, 404)
        self.alice.user_permissions.add(cancel)
        self.assertContains(
            self.client.get("/tasks/"), f'action="{base}cancel/"'
        )
        self.alice.user_permissions.remove(view)
        self.assertRedirects(self.client.post(f"{base}cancel/"), "/tasks/")
        self.task_b.refresh_from_db()
        self.assertEqual(self.task_b.status, Task.Status.CANCELLED)
        self.alice.user_permissions.remove(cancel)
        self.assertEqual(self.client.post(f"{base}cancel/").status_code, 404)

    def test_admin_lists_custom_accounts_and_created_tasks(self):
        admin = Account.objects.create_superuser("admin")
        self.client.force_login(admin)
        self.assertContains(
            self.client.get(reverse("admin:accounts_user_changelist")),
            self.alice.username,
        )
        response = self.client.get(
            reverse("admin:accounts_user_change", args=[self.alice.pk])
        )
        self.assertContains(response, 'name="name"')
        self.assertContains(response, self.task_a.title)

    def test_photo_requires_same_scope_as_task(self):
        self.task_b.photo.name = "task_photos/private.png"
        self.task_b.save(update_fields=["photo"])
        url = self.task_b.photo.url
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(url).status_code, 404)
