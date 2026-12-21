"""
Модели для приложения увольняющихся сотрудников.
"""
import logging
from django.db import models
from django.conf import settings
from django.utils import timezone
from staffapp.models import Employee

logger = logging.getLogger("invtech.dismissals")


class DismissalStatus(models.TextChoices):
    """Статусы увольнения"""
    PENDING = "PENDING", "Ожидает сдачи"
    NOT_RETURNED = "NOT_RETURNED", "Не сдано"
    RETURNED_TO_PVH = "RETURNED_TO_PVH", "Сдан на ПВХ"
    TECHNICAL_DISMISSAL = "TECHNICAL_DISMISSAL", "Техническое увольнение"
    CANCELLED = "CANCELLED", "Отмена"


class Dismissal(models.Model):
    """
    Запись об увольняющемся сотруднике.
    
    Отслеживает процесс сдачи оборудования при увольнении.
    """
    
    # Сотрудник
    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name="dismissals",
        verbose_name="Сотрудник",
    )
    
    # Информация из заявления
    application_number = models.CharField(
        "№ заявления",
        max_length=50,
        blank=True,
        help_text="Номер заявления на увольнение",
    )
    application_link = models.URLField(
        "Ссылка на заявление",
        blank=True,
        help_text="Гиперссылка на заявление в системе",
    )
    dismissal_date = models.DateField(
        "Дата увольнения",
    )
    
    # Статус
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=DismissalStatus.choices,
        default=DismissalStatus.PENDING,
        db_index=True,
    )
    
    # Ответственный МОЛ
    mol = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dismissals_responsible",
        verbose_name="Ответственный МОЛ",
    )
    
    # Локация (для фильтрации МОЛ)
    location = models.ForeignKey(
        "locationapp.Location",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dismissals",
        verbose_name="Локация",
        help_text="Локация сотрудника (для фильтрации МОЛ)",
    )
    
    # Примечания
    notes = models.TextField(
        "Примечания",
        blank=True,
    )
    
    # Метаданные
    created_at = models.DateTimeField(
        "Создано",
        auto_now_add=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="dismissals_created",
        verbose_name="Кем создано",
    )
    updated_at = models.DateTimeField(
        "Обновлено",
        auto_now=True,
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dismissals_updated",
        verbose_name="Кем обновлено",
    )
    
    class Meta:
        verbose_name = "Увольняющийся"
        verbose_name_plural = "Увольняющиеся"
        ordering = ["-dismissal_date", "-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["dismissal_date"]),
            models.Index(fields=["employee"]),
            models.Index(fields=["location"]),
            models.Index(fields=["mol"]),
        ]
    
    def __str__(self):
        return f"{self.employee.full_name} ({self.get_status_display()})"
    
    @property
    def is_overdue(self) -> bool:
        """Просрочено ли увольнение"""
        if self.status in [DismissalStatus.COMPLETED, DismissalStatus.CANCELLED]:
            return False
        return self.dismissal_date < timezone.now().date()
    
    @property
    def days_until_dismissal(self) -> int:
        """Дней до увольнения (отрицательное число если просрочено)"""
        delta = self.dismissal_date - timezone.now().date()
        return delta.days
    
    def get_equipment_list(self):
        """Список оборудования за сотрудником"""
        return self.employee.devices.all()
    
    def get_equipment_count(self) -> int:
        """Количество оборудования за сотрудником"""
        return self.employee.devices.count()
