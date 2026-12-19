"""
Модели для qrapp — QR-наклейки и упаковочные листы.
"""
import logging
from django.db import models
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger("invtech.qrapp")


class PackingListStatus(models.TextChoices):
    DRAFT = "DRAFT", "Черновик"
    PACKED = "PACKED", "Упакован"
    RECEIVED = "RECEIVED", "Принят"
    CANCELLED = "CANCELLED", "Отменён"


class PackingList(models.Model):
    """
    Упаковочный лист (коробка) для вывоза оборудования.
    
    Содержит список устройств, которые упакованы в коробку
    и отправляются на другой склад/в ремонт/на списание.
    """
    
    number = models.CharField(
        "Номер листа",
        max_length=50,
        unique=True,
        help_text="Автоматически генерируется (PL-2026-001)",
    )
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=PackingListStatus.choices,
        default=PackingListStatus.DRAFT,
        db_index=True,
    )
    
    # Устройства в коробке
    devices = models.ManyToManyField(
        "devices.Device",
        related_name="packing_lists",
        verbose_name="Устройства",
    )
    
    # Кто создал
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_packing_lists",
        verbose_name="Кем создан",
    )
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    
    # Даты статусов
    packed_at = models.DateTimeField("Дата упаковки", null=True, blank=True)
    received_at = models.DateTimeField("Дата приёмки", null=True, blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_packing_lists",
        verbose_name="Кем принят",
    )
    
    # Куда отправляется
    destination = models.CharField(
        "Куда",
        max_length=200,
        help_text="Например: Склад Санкт-Петербург, Ремонтная мастерская",
    )
    recipient = models.ForeignKey(
        "staffapp.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_packing_lists",
        verbose_name="Получатель",
    )
    
    notes = models.TextField("Примечания", blank=True)
    
    class Meta:
        verbose_name = "Упаковочный лист"
        verbose_name_plural = "Упаковочные листы"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["number"]),
            models.Index(fields=["status"]),
            models.Index(fields=["-created_at"]),
        ]
    
    def __str__(self):
        return f"Упаковочный лист {self.number} ({self.get_status_display()})"
    
    def save(self, *args, **kwargs):
        # Автогенерация номера при создании
        if not self.number:
            self.number = self._generate_number()
        super().save(*args, **kwargs)
    
    def _generate_number(self) -> str:
        """Генерация номера листа: PL-YYYY-NNN"""
        year = timezone.now().year
        last = PackingList.objects.filter(
            number__startswith=f"PL-{year}-"
        ).order_by("-number").first()
        
        if last:
            last_num = int(last.number.split("-")[-1])
            new_num = last_num + 1
        else:
            new_num = 1
        
        return f"PL-{year}-{new_num:03d}"
    
    def pack(self, user):
        """Упаковать лист (смена статуса на PACKED)"""
        self.status = PackingListStatus.PACKED
        self.packed_at = timezone.now()
        self.save(update_fields=["status", "packed_at"])
        logger.info(f"Упаковочный лист {self.number} упакован пользователем {user}")
    
    def receive(self, user):
        """Принять лист на складе (смена статуса на RECEIVED)"""
        self.status = PackingListStatus.RECEIVED
        self.received_at = timezone.now()
        self.received_by = user
        self.save(update_fields=["status", "received_at", "received_by"])
        logger.info(f"Упаковочный лист {self.number} принят пользователем {user}")
    
    def cancel(self):
        """Отменить лист"""
        self.status = PackingListStatus.CANCELLED
        self.save(update_fields=["status"])
        logger.info(f"Упаковочный лист {self.number} отменён")
    
    @property
    def devices_count(self):
        """Количество устройств в листе"""
        return self.devices.count()
