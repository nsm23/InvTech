from django.db import models
import string
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from datetime import timedelta
from django.utils.crypto import get_random_string
from django.utils.text import slugify
from simple_history.models import HistoricalRecords
from transliterate import translit
from locationapp.models import Location
from certapp.utils import extract_serial_from_certificate


class User(AbstractUser):
    """МОЛ"""
    locations = models.ManyToManyField(Location,
                                        related_name="user",
                                        blank=True,
                                        verbose_name="Локация")
    tab_number = models.CharField("Табельный номер",
                                  max_length=8,
                                  unique=True)
    position = models.CharField("Должность",
                                max_length=200,
                                blank=True)
    department = models.CharField("Департамент",
                                  max_length=200,
                                  blank=True)
    email = models.EmailField("Почтовый ящик",
                                           unique=True,
                                           help_text="Прием уведомлений")
    certificate_file = models.FileField("Открытый ключ",
                                        upload_to="certificates/",
                                        blank=True,
                                        null=True)
    certificate_serial = models.CharField("Серийный номер",
                                          max_length=300,
                                          unique=True,
                                          blank=True,
                                          null=True)
    is_admin = models.BooleanField("Администратор",
                                   default=False)
    is_mol = models.BooleanField(
        'Материально ответственное лицо',
        default=False,
    )
    password_changed_at = models.DateTimeField("Дата последней смены пароля",
                                               auto_now_add=True)
    slug = models.SlugField("Slug", max_length=200,
                            unique=True,
                            blank=True)
    created_at = models.DateTimeField("Дата создания", auto_now=True)
    updated_at = models.DateTimeField("Дата изменения", auto_now=True)
    #created_by = models.ForeignKey("self", on_delete=models.PROTECT,
    #                               related_name="created_users",
    #                               verbose_name="Кто создал",
    #                               null=True,
    #                               blank=True)
    #updated_by = models.ForeignKey("self", on_delete=models.PROTECT,
    #                               related_name="updated_users",
    #                               verbose_name="Кто изменил",
    #                               null=True,
    #                               blank=True)
    history = HistoricalRecords(table_name="userapp_user_history",
                                verbose_name="История изменений")
    groups = models.ManyToManyField("auth.Group",
                                    related_name="userapp_user_set",
                                    blank=True,
                                    verbose_name="Группы")
    user_permissions = models.ManyToManyField("auth.Permission",
                                              related_name="userapp_user_set",
                                              blank=True,
                                              verbose_name="Права доступа")

    class Meta:
        verbose_name = "МОЛ"
        verbose_name_plural = "МОЛы"
        ordering = ["last_name", "first_name"]
        indexes = [models.Index(fields=["tab_number"]),
                   models.Index(fields=["certificate_serial"]),
                   models.Index(fields=["created_at"])]


    def __str__(self):
        role = "Администратор" if self.is_admin else "МОЛ"
        return f"{self.get_full_name()} ({self.tab_number} - {role})"

    def save(self, *args, **kwargs):
        if not self.slug and self.first_name and self.last_name:
            initials = f"{self.last_name[0]}_{self.first_name[0]}"
            latin_name = translit(initials, 'ru', reversed=True)
            self.slug = f'{slugify(latin_name)}_{self.tab_number}'

        if self.certificate_file:
            try:
                self.certificate_serial = extract_serial_from_certificate(
                    self.certificate_file)
            except Exception:
                print((f"ошибка"))
                self.certificate_serial = None


        super().save(*args, **kwargs)


    def generate_password(self):
        characters = string.ascii_letters +string.digits + "!@#$%^&*()"
        password = get_random_string(12, allowed_chars=characters)
        self.set_password(password)
        self.password_changed_at = timezone.now()
        return password

    def password_change(self):
        if not self.password_changed_at:
            return True
        return timezone.now() - self.password_changed_at>timedelta(days=90)

    def reset_password(self):
        new_password = self.generate_password()
        self.password_changed_at = timezone.now()
        self.save()
        return new_password

    def get_location(self):
        return self.locations.first()






