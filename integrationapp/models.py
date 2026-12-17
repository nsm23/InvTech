"""
Модели для интеграции с внешними системами (SAP и др.)
"""
import logging
from django.db import models
from django.core.exceptions import ValidationError

logger = logging.getLogger("invtech.integrationapp")


class IntegrationSettings(models.Model):
    """
    Настройки интеграции с внешними системами.
    
    Singleton — может быть только одна запись настроек.
    Позволяет настраивать URL, API ключи, включать/выключать синхронизацию
    без перезапуска сервера.
    """
    
    class Status(models.TextChoices):
        ENABLED = "ENABLED", "Включено"
        DISABLED = "DISABLED", "Отключено"
    
    # SAP интеграция
    sap_enabled = models.BooleanField(
        "SAP интеграция",
        default=False,
        help_text="Включить синхронизацию с SAP"
    )
    sap_api_url = models.URLField(
        "SAP API URL",
        blank=True,
        help_text="URL API сервиса SAP (например, http://sap.company.ru/api/)"
    )
    sap_api_key = models.CharField(
        "SAP API Key",
        max_length=200,
        blank=True,
        help_text="Ключ доступа к SAP API"
    )
    sap_last_sync_at = models.DateTimeField(
        "Последняя синхронизация SAP",
        null=True,
        blank=True,
        editable=False
    )
    
    # Общие настройки
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=Status.choices,
        default=Status.DISABLED,
        help_text="Общий статус интеграции"
    )
    auto_sync_enabled = models.BooleanField(
        "Автосинхронизация",
        default=False,
        help_text="Автоматическая синхронизация по расписанию (Celery Beat)"
    )
    
    # Метаданные
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    updated_at = models.DateTimeField("Дата изменения", auto_now=True)
    
    class Meta:
        verbose_name = "Настройки интеграции"
        verbose_name_plural = "Настройки интеграции"
    
    def __str__(self):
        return f"Настройки интеграции ({self.get_status_display()})"
    
    def clean(self):
        """Валидация: только одна запись настроек"""
        if not self.pk and IntegrationSettings.objects.exists():
            raise ValidationError("Может быть только одна запись настроек интеграции")
    
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
    
    @classmethod
    def get_settings(cls):
        """Получить текущие настройки (или создать дефолтные)"""
        settings, created = cls.objects.get_or_create(
            pk=1,
            defaults={"status": cls.Status.DISABLED}
        )
        return settings


class SyncLog(models.Model):
    """
    Лог синхронизации с внешними системами.
    
    Записывает результат каждой синхронизации:
    - Тип (пользователи, оборудование, локации)
    - Статус (успешно, частично, ошибка)
    - Количество обработанных записей
    - Ошибки
    """
    
    class SyncType(models.TextChoices):
        USERS = "USERS", "Пользователи"
        DEVICES = "DEVICES", "Оборудование"
        LOCATIONS = "LOCATIONS", "Локации"
        ALL = "ALL", "Всё"
    
    class Status(models.TextChoices):
        SUCCESS = "SUCCESS", "Успешно"
        PARTIAL = "PARTIAL", "Частично"
        FAILED = "FAILED", "Ошибка"
    
    sync_type = models.CharField(
        "Тип синхронизации",
        max_length=20,
        choices=SyncType.choices
    )
    started_at = models.DateTimeField("Начало")
    finished_at = models.DateTimeField("Окончание", null=True, blank=True)
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=Status.choices
    )
    total_count = models.IntegerField("Всего записей", default=0)
    created_count = models.IntegerField("Создано", default=0)
    updated_count = models.IntegerField("Обновлено", default=0)
    error_count = models.IntegerField("Ошибки", default=0)
    error_message = models.TextField("Сообщение об ошибке", blank=True)
    
    class Meta:
        verbose_name = "Лог синхронизации"
        verbose_name_plural = "Логи синхронизации"
        ordering = ["-started_at"]
        indexes = [
            models.Index(fields=["sync_type", "status"]),
            models.Index(fields=["-started_at"]),
        ]
    
    def __str__(self):
        duration = ""
        if self.finished_at and self.started_at:
            delta = self.finished_at - self.started_at
            duration = f" ({delta.total_seconds():.1f}s)"
        
        return f"{self.get_sync_type_display()} — {self.get_status_display()}{duration}"
    
    @property
    def duration_seconds(self):
        """Длительность синхронизации в секундах"""
        if self.finished_at and self.started_at:
            return (self.finished_at - self.started_at).total_seconds()
        return None
