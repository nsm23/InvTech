"""
Модели для логистики склада.
"""
from django.db import models
from django.conf import settings
from devices.models import Device, DeviceType


class ReplenishmentRequestStatus(models.TextChoices):
    PENDING = "PENDING", "Ожидает одобрения"
    APPROVED = "APPROVED", "Одобрено"
    COMPLETED = "COMPLETED", "Выполнено"
    REJECTED = "REJECTED", "Отклонено"


class ReplenishmentRequest(models.Model):
    """Заявка на пополнение склада"""
    
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="replenishment_requests",
        verbose_name="Кто запросил",
    )
    device_type = models.CharField(
        "Тип устройства",
        max_length=20,
        choices=DeviceType.choices,
    )
    quantity = models.PositiveIntegerField("Количество", default=1)
    reason = models.TextField("Причина", blank=True)
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=ReplenishmentRequestStatus.choices,
        default=ReplenishmentRequestStatus.PENDING,
        db_index=True,
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_replenishment_requests",
        verbose_name="Кто одобрил",
    )
    completed_at = models.DateTimeField("Выполнено", null=True, blank=True)
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)
    
    class Meta:
        verbose_name = "Заявка на пополнение"
        verbose_name_plural = "Заявки на пополнение"
        ordering = ["-created_at"]
    
    def __str__(self):
        return f"Заявка на {self.device_type} x{self.quantity} ({self.get_status_display()})"


class RepairShipmentStatus(models.TextChoices):
    SENT = "SENT", "Отправлено в ремонт"
    IN_REPAIR = "IN_REPAIR", "В ремонте"
    RETURNED = "RETURNED", "Вернулось из ремонта"
    CANCELLED = "CANCELLED", "Отменено"


class RepairShipment(models.Model):
    """Отгрузка оборудования в ремонт"""
    
    devices = models.ManyToManyField(
        Device,
        related_name="repair_shipments",
        verbose_name="Оборудование",
    )
    sent_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="repair_shipments_sent",
        verbose_name="Кто отправил",
    )
    repair_company = models.CharField("Ремонтная компания", max_length=200)
    tracking_number = models.CharField("Номер отслеживания", max_length=100, blank=True)
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=RepairShipmentStatus.choices,
        default=RepairShipmentStatus.SENT,
        db_index=True,
    )
    sent_at = models.DateTimeField("Отправлено", auto_now_add=True)
    returned_at = models.DateTimeField("Вернулось", null=True, blank=True)
    notes = models.TextField("Примечания", blank=True)
    
    class Meta:
        verbose_name = "Отгрузка в ремонт"
        verbose_name_plural = "Отгрузки в ремонт"
        ordering = ["-sent_at"]
    
    def __str__(self):
        return f"Ремонт: {self.devices.count()} устройств → {self.repair_company}"


class DisposalShipmentStatus(models.TextChoices):
    PENDING = "PENDING", "Ожидает"
    COMPLETED = "COMPLETED", "Завершено"
    CANCELLED = "CANCELLED", "Отменено"


class DisposalShipment(models.Model):
    """Отгрузка на утилизацию"""
    
    devices = models.ManyToManyField(
        Device,
        related_name="disposal_shipments",
        verbose_name="Оборудование",
    )
    disposed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="disposal_shipments",
        verbose_name="Кто утилизировал",
    )
    disposal_company = models.CharField("Утилизирующая компания", max_length=200)
    act_number = models.CharField("№ акта утилизации", max_length=100)
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=DisposalShipmentStatus.choices,
        default=DisposalShipmentStatus.PENDING,
        db_index=True,
    )
    disposed_at = models.DateTimeField("Дата утилизации", null=True, blank=True)
    notes = models.TextField("Примечания", blank=True)
    
    class Meta:
        verbose_name = "Отгрузка на утилизацию"
        verbose_name_plural = "Отгрузки на утилизацию"
        ordering = ["-disposed_at"]
    
    def __str__(self):
        return f"Утилизация: {self.devices.count()} устройств (Акт {self.act_number})"
