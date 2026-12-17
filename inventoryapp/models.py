from django.db import models
from userapp.models import User
from devices.models import Device


class InventoryStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "В работе"
    FINISHED = "FINISHED", "Завершена"


class InventorySession(models.Model):
    """Инвентаризация оборудования — одна «ревизия» со сканером."""

    name = models.CharField("Название", max_length=200)
    note = models.TextField("Примечание", blank=True)
    started_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="inventory_sessions",
        verbose_name="Создал",
    )
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=InventoryStatus.choices,
        default=InventoryStatus.ACTIVE,
        db_index=True,
    )
    started_at = models.DateTimeField("Начата", auto_now_add=True)
    finished_at = models.DateTimeField("Завершена", null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        verbose_name = "Инвентаризация"
        verbose_name_plural = "Инвентаризации"

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"

    @property
    def is_active(self):
        return self.status == InventoryStatus.ACTIVE


class InventoryItem(models.Model):
    """Зафиксированный скан серийного номера в рамках сессии."""

    session = models.ForeignKey(
        InventorySession,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Инвентаризация",
    )
    serial_number = models.CharField(
        "Серийный номер", max_length=100, db_index=True
    )
    device = models.ForeignKey(
        Device,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inventory_items",
        verbose_name="Оборудование в базе",
    )
    found_in_db = models.BooleanField("Найдено в базе", default=False)
    scanned_at = models.DateTimeField("Время скана", auto_now=True)

    # Статусы подсветки
    GREEN = "green"
    YELLOW = "yellow"

    class Meta:
        ordering = ["-scanned_at"]
        verbose_name = "Позиция инвентаризации"
        verbose_name_plural = "Позиции инвентаризации"
        constraints = [
            models.UniqueConstraint(
                fields=["session", "serial_number"],
                name="uniq_session_serial",
            )
        ]

    def __str__(self):
        return f"{self.serial_number} ({self.session_id})"

    @property
    def color(self):
        """Зелёный — в базе и отсканирован, жёлтый — не числится в базе."""
        return self.GREEN if self.found_in_db else self.YELLOW