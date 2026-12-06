from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    name = models.CharField("Имя для отображения", max_length=150, blank=True)

    class Meta:
        db_table = "auth_user"
        swappable = "AUTH_USER_MODEL"
        verbose_name = "Учётная запись"
        verbose_name_plural = "Учётные записи"

    def get_full_name(self) -> str:
        return self.name or super().get_full_name()
