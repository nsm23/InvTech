from django.db import models
import string
from django.contrib.auth.models import AbstractUser
from django.template.defaultfilters import length
from django.utils import timezone
from datetime import timedelta
from django.utils.crypto import get_random_string
from django.utils.text import slugify
from simple_history.models import HistoricalRecords
import OpenSSL.crypto as crypto
from locationapp.models import Location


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
    notification_email = models.EmailField("Почтовый ящик",
                                           unique=True,
                                           help_text="Прием уведомлений")
    certificate_file = models.FileField("Открытый ключ",
                                        upload_to="certificates/%d/%m/%Y",
                                        blank=True,
                                        null=True)
    certificate_serial = models.CharField("Серийнвй номер",
                                          max_length=300,
                                          unique=True,
                                          blank=True,
                                          null=True)
    is_admin = models.BooleanField("Администратор",
                                   default=False)
    password_changed_at = models.DateTimeField("Дата последней смены пароля",
                                               auto_now_add=True)
    slug = models.SlugField("Slug", max_length=200,
                            unique=True,
                            blank=True)
    created_at = models.DateTimeField("Дата создания", auto_now=True)
    updated_at = models.DateTimeField("Дата изменения", auto_now=True)
    created_by = models.ForeignKey("self", on_delete=models.PROTECT,
                                   related_name="created_users",
                                   verbose_name="Кто создал",
                                   null=True,
                                   blank=True)
    updated_by = models.ForeignKey("self", on_delete=models.PROTECT,
                                   related_name="updated_users",
                                   verbose_name="Кто изменил",
                                   null=True,
                                   blank=True)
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
        return f"{self.get_full_name()} ({self.tab_number} - {role}"

    def save(self, *args, **kwargs):
        if not self.slug and self.first_name and self.last_name:
            full_name= f"{self.last_name} {self.first_name}"
            self.slug = slugify(full_name)

        super().save(*args, **kwargs)


    def generate_password(self):
        characters = string.ascii_letters +string.digits + "!@#$%^&*()"
        password = get_random_string(length(12), allowed_chars = characters)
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

    @property
    def extract_certificate_serial(self):
        if not self.certificate_file:
            return None
        try:
            with self.certificate_file.storage.open(self.certificate_file.name, 'rb') as f:
                cert_data = f.read()
            cert = crypto.load_certificate(crypto.FILETYPE_ASN1, cert_data)
            serial = cert.get_serial_number()
            return str(serial)
        except Exception:
            return None




