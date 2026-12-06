from datetime import timedelta
from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from PIL import Image

from devices.models import Device
from homepage.models import User
from maintenance_tasks.models import Task


class TaskFormTests(TestCase):
    def setUp(self):
        owner = User.objects.create(name="Владелец", email="owner@example.com")
        self.device = Device.objects.create(
            owner=owner, name="Чайник", category="Кухня"
        )
        account = get_user_model().objects.create_superuser(
            "operator", password="test"
        )
        owner.account = account
        owner.save(update_fields=["account"])
        self.client.force_login(account)
        self.data = {
            "device": self.device.pk,
            "owner": User.objects.create(
                name="Другой владелец", email="other@example.com"
            ).pk,
            "priority": 2,
            "scheduled_date": timezone.localdate() + timedelta(days=1),
            "title": "Проверить чайник",
        }

    def test_create_edit_conflict_and_post_cancellation(self):
        url = "/tasks/new/"
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(url, self.data)
        task = Task.objects.get()
        self.assertEqual(task.owner_id, self.device.owner_id)
        detail = f"/tasks/{task.pk}/"
        self.assertRedirects(response, detail)
        self.assertContains(
            self.client.post(url, self.data), "уже есть незавершённая задача"
        )
        self.assertRedirects(
            self.client.post(
                f"{detail}edit/", {**self.data, "title": "Новое название"}
            ),
            detail,
        )
        task.refresh_from_db()
        self.assertEqual(task.title, "Новое название")
        self.assertEqual(self.client.get(f"{detail}cancel/").status_code, 405)
        self.assertRedirects(self.client.post(f"{detail}cancel/"), detail)
        task.refresh_from_db()
        self.assertEqual(task.status, Task.Status.CANCELLED)
        self.assertEqual(self.client.post(url, self.data).status_code, 302)

    def test_invalid_form_preserves_values_and_requires_permission_and_csrf(
        self,
    ):
        bad = {
            **self.data,
            "scheduled_date": timezone.localdate() - timedelta(days=1),
        }
        response = self.client.post("/tasks/new/", bad)
        self.assertContains(response, "не может быть в прошлом")
        self.assertContains(response, self.data["title"])
        self.assertFalse(Task.objects.exists())
        self.assertEqual(self.client.get("/tasks/9999/edit/").status_code, 404)
        guarded = Client(enforce_csrf_checks=True)
        guarded.force_login(get_user_model().objects.get(username="operator"))
        self.assertEqual(
            guarded.post("/tasks/new/", self.data).status_code, 403
        )
        self.client.logout()
        self.assertEqual(
            self.client.post("/tasks/new/", self.data).status_code, 403
        )

    def test_photo_upload_and_display(self):
        buffer = BytesIO()
        Image.new("RGB", (4, 4)).save(buffer, format="PNG")
        photo = SimpleUploadedFile(
            "task.png", buffer.getvalue(), content_type="image/png"
        )
        with TemporaryDirectory(dir=".") as root, override_settings(
            MEDIA_ROOT=root
        ):
            response = self.client.post(
                "/tasks/new/", {**self.data, "photo": photo}
            )
            task = Task.objects.get()
            self.assertRedirects(response, f"/tasks/{task.pk}/")
            self.assertTrue(task.photo.storage.exists(task.photo.name))
            self.assertContains(
                self.client.get(f"/tasks/{task.pk}/"), task.photo.url
            )
