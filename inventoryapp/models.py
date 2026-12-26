from django.db import models
from django.conf import settings
from django.utils import timezone
from userapp.models import User
from devices.models import Device
import uuid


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


# =============================================================================
# Кампания инвентаризации (событие с датами)
# =============================================================================

class InventoryCampaign(models.Model):
    """
    Инвентаризация как событие: даты начала/окончания, комиссии внутри.
    По завершении — всё уходит в архив (комиссии деактивируются, смены закрываются).
    """

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Проводится"
        COMPLETED = "COMPLETED", "Завершена"

    name = models.CharField("Название", max_length=200, help_text="Например: Инвентаризация 2026")
    start_date = models.DateField("Дата начала")
    end_date = models.DateField("Дата окончания")
    status = models.CharField(
        "Статус", max_length=20, choices=Status.choices,
        default=Status.ACTIVE, db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name="campaigns_created", verbose_name="Кто начал",
    )
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    completed_at = models.DateTimeField("Завершена", null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="campaigns_completed", verbose_name="Кто завершил",
    )
    reconciliation_file = models.FileField(
        "Сличительная ведомость", upload_to="reconciliations/", null=True, blank=True,
    )

    class Meta:
        verbose_name = "Кампания инвентаризации"
        verbose_name_plural = "Кампании инвентаризации"
        ordering = ["-start_date"]

    def __str__(self):
        return f"{self.name} ({self.start_date} — {self.end_date})"

    @property
    def days_left(self):
        """Дней до окончания (отрицательное если просрочено)"""
        return (self.end_date - timezone.now().date()).days

    @property
    def year(self):
        return self.start_date.year

    def finish(self, user):
        """Завершить инвентаризацию: комиссии деактивируются, смены закрываются"""
        from django.db import transaction
        with transaction.atomic():
            self.status = self.Status.COMPLETED
            self.completed_at = timezone.now()
            self.completed_by = user
            self.save(update_fields=["status", "completed_at", "completed_by"])
            # Деактивируем комиссии и закрываем смены
            for commission in self.commissions.all():
                commission.is_active = False
                commission.save(update_fields=["is_active"])
                for shift in commission.shifts.exclude(status=Shift.Status.CLOSED):
                    shift.close()


# =============================================================================
# Комиссии
# =============================================================================

class Commission(models.Model):
    """Комиссия по инвентаризации"""
    
    campaign = models.ForeignKey(
        InventoryCampaign,
        on_delete=models.CASCADE,
        related_name="commissions",
        null=True,
        blank=True,
        verbose_name="Кампания инвентаризации",
    )
    name = models.CharField("Название", max_length=200)
    chairman = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="commissions_chaired",
        verbose_name="Председатель",
    )
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="commissions_member",
        verbose_name="Участники",
        blank=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="commissions_created",
        verbose_name="Кто создал",
    )
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    is_active = models.BooleanField("Активна", default=True)
    change_reason = models.TextField("Причина последнего изменения", blank=True)
    
    class Meta:
        verbose_name = "Комиссия"
        verbose_name_plural = "Комиссии"
        ordering = ["-created_at"]
    
    def __str__(self):
        return f"{self.name} ({self.chairman.get_full_name() if self.chairman else '—'})"
    
    @property
    def members_count(self):
        return self.members.count()


# =============================================================================
# Смены
# =============================================================================

class Shift(models.Model):
    """Смена инвентаризации"""
    
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Активна"
        PAUSED = "PAUSED", "На паузе"
        CLOSED = "CLOSED", "Закрыта"
    
    commission = models.ForeignKey(
        Commission,
        on_delete=models.CASCADE,
        related_name="shifts",
        verbose_name="Комиссия",
    )
    opened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="shifts_opened",
        verbose_name="Кто открыл",
    )
    opened_at = models.DateTimeField("Открыта", auto_now_add=True)
    closed_at = models.DateTimeField("Закрыта", null=True, blank=True)
    auto_close_at = models.DateTimeField(
        "Автозакрытие",
        null=True,
        blank=True,
        help_text="Если не указано — смена активна пока не закроют вручную",
    )
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )
    location = models.ForeignKey(
        "locationapp.Location",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Локация сканирования",
    )
    
    class Meta:
        verbose_name = "Смена"
        verbose_name_plural = "Смены"
        ordering = ["-opened_at"]
    
    def __str__(self):
        return f"Смена {self.commission.name} ({self.get_status_display()})"
    
    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE
    
    @property
    def scan_count(self):
        """Количество сканирований в смене"""
        return self.audit_results.count()
    
    def close(self):
        """Закрыть смену"""
        self.status = self.Status.CLOSED
        self.closed_at = timezone.now()
        self.save(update_fields=["status", "closed_at"])


# =============================================================================
# Результаты сканирования
# =============================================================================

class AuditResult(models.Model):
    """Результат сканирования оборудования"""

    class Status(models.TextChoices):
        VERIFIED = "VERIFIED", "Определено"
        UNVERIFIED = "UNVERIFIED", "Неопределено"
        DELETED = "DELETED", "Удалено"

    class Source(models.TextChoices):
        SCANNER = "SCANNER", "Сканер"
        BULK = "BULK", "Массив"
        EXCEL = "EXCEL", "Excel"

    shift = models.ForeignKey(
        Shift,
        on_delete=models.CASCADE,
        related_name="audit_results",
        verbose_name="Смена",
    )
    scanned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="audit_results_scanned",
        verbose_name="Кто сканировал",
    )
    scanned_at = models.DateTimeField("Время скана", auto_now_add=True)

    # Источник скана: сканер / массив / Excel
    scan_source = models.CharField(
        "Источник",
        max_length=10,
        choices=Source.choices,
        default=Source.SCANNER,
    )

    # Заявленные данные из файла (для сверки с базой)
    declared_name = models.CharField("Наименование (из файла)", max_length=200, blank=True)
    declared_mol = models.CharField("МОЛ (из файла)", max_length=200, blank=True)
    declared_user = models.CharField("Пользователь (из файла)", max_length=200, blank=True)
    
    # Данные устройства
    serial_number = models.CharField("Серийный номер", max_length=100, db_index=True)
    inventory_number = models.CharField("Инвентарный номер", max_length=100, blank=True, db_index=True)
    device = models.ForeignKey(
        "devices.Device",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_results",
        verbose_name="Устройство в базе",
    )
    
    # Локация
    location = models.ForeignKey(
        "locationapp.Location",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Локация сканирования",
    )
    
    # Статус
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=Status.choices,
        default=Status.VERIFIED,
        db_index=True,
    )
    
    # Удаление
    deleted_at = models.DateTimeField("Удалено", null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_results_deleted",
        verbose_name="Кто удалил",
    )
    deletion_reason = models.TextField("Причина удаления", blank=True)
    
    # Повторное сканирование
    is_duplicate = models.BooleanField("Дубликат", default=False)
    duplicate_of = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="duplicates",
        verbose_name="Оригинал",
    )
    
    class Meta:
        verbose_name = "Результат сканирования"
        verbose_name_plural = "Результаты сканирования"
        ordering = ["-scanned_at"]
        indexes = [
            models.Index(fields=["shift", "scanned_by"]),
            models.Index(fields=["serial_number"]),
            models.Index(fields=["status"]),
        ]
    
    def __str__(self):
        return f"{self.serial_number} ({self.get_status_display()})"
    
    def soft_delete(self, user, reason):
        """Мягкое удаление"""
        self.status = self.Status.DELETED
        self.deleted_at = timezone.now()
        self.deleted_by = user
        self.deletion_reason = reason
        self.save(update_fields=["status", "deleted_at", "deleted_by", "deletion_reason"])


# =============================================================================
# Самоинвентаризация
# =============================================================================

class SelfAuditLink(models.Model):
    """Уникальная ссылка для самоинвентаризации"""
    
    token = models.UUIDField("Токен", default=uuid.uuid4, unique=True, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="self_audit_links_created",
        verbose_name="Кто создал",
    )
    expires_at = models.DateTimeField("Действует до")
    used = models.BooleanField("Использована", default=False)
    used_at = models.DateTimeField("Когда использована", null=True, blank=True)
    used_by = models.ForeignKey(
        "staffapp.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="self_audit_links_used",
        verbose_name="Кто использовал",
    )
    max_uses = models.IntegerField("Максимум использований", default=1)
    uses_count = models.IntegerField("Сколько раз использована", default=0)
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    
    class Meta:
        verbose_name = "Ссылка самоинвентаризации"
        verbose_name_plural = "Ссылки самоинвентаризации"
        ordering = ["-created_at"]
    
    def __str__(self):
        return f"Ссылка {self.token} (до {self.expires_at})"
    
    @property
    def is_valid(self):
        """Ссылка действительна"""
        return not self.used and self.expires_at > timezone.now() and self.uses_count < self.max_uses
    
    @property
    def url(self):
        """Полный URL ссылки"""
        return f"/self-audit/{self.token}/"


class SelfAuditPhoto(models.Model):
    """Фото для самоинвентаризации"""
    
    photo = models.ImageField("Фото", upload_to="self_audit/%Y/%m/")
    uploaded_at = models.DateTimeField("Загружено", auto_now_add=True)
    
    class Meta:
        verbose_name = "Фото самоинвентаризации"
        verbose_name_plural = "Фото самоинвентаризации"
    
    def __str__(self):
        return f"Фото {self.uploaded_at}"


class SelfAuditResult(models.Model):
    """Результат самоинвентаризации"""
    
    class Status(models.TextChoices):
        PENDING = "PENDING", "Ожидает проверки"
        VERIFIED = "VERIFIED", "Учтено"
        REJECTED = "REJECTED", "Не учтено"
        EXPIRED = "EXPIRED", "Просрочено"
    
    link = models.ForeignKey(
        SelfAuditLink,
        on_delete=models.CASCADE,
        related_name="results",
        verbose_name="Ссылка",
    )
    employee = models.ForeignKey(
        "staffapp.Employee",
        on_delete=models.CASCADE,
        related_name="self_audit_results",
        verbose_name="Сотрудник",
    )
    device = models.ForeignKey(
        "devices.Device",
        on_delete=models.CASCADE,
        related_name="self_audit_results",
        verbose_name="Устройство",
    )
    photos = models.ManyToManyField(
        SelfAuditPhoto,
        related_name="audit_results",
        verbose_name="Фото",
        blank=True,
    )
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    submitted_at = models.DateTimeField("Отправлено", auto_now_add=True)
    verified_at = models.DateTimeField("Проверено", null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="self_audit_results_verified",
        verbose_name="Кто проверил",
    )
    rejection_reason = models.TextField("Причина отклонения", blank=True)
    
    class Meta:
        verbose_name = "Результат самоинвентаризации"
        verbose_name_plural = "Результаты самоинвентаризации"
        ordering = ["-submitted_at"]
    
    def __str__(self):
        return f"{self.employee.full_name} — {self.device.name} ({self.get_status_display()})"


# =============================================================================
# Ведомость инвентаризации
# =============================================================================

class AuditLedger(models.Model):
    """
    Ведомость инвентаризации — одна общая на кампанию (140-150к строк).
    Загружает админ/аудитор; парсится в фоне (Celery), сверка со сканами кампании.
    """

    class Status(models.TextChoices):
        PARSING = "PARSING", "Парсится"
        READY = "READY", "Готово"
        ERROR = "ERROR", "Ошибка"

    campaign = models.ForeignKey(
        InventoryCampaign,
        on_delete=models.CASCADE,
        related_name="ledgers",
        verbose_name="Кампания инвентаризации",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="ledgers_uploaded",
        verbose_name="Кто загрузил",
    )
    uploaded_at = models.DateTimeField("Загружено", auto_now_add=True)
    file = models.FileField("Файл Excel", upload_to="audit_ledgers/")
    status = models.CharField(
        "Статус", max_length=10, choices=Status.choices, default=Status.PARSING, db_index=True,
    )
    items_count = models.IntegerField("Позиций", default=0)
    matched_count = models.IntegerField("Найдено в базе", default=0)
    error = models.TextField("Ошибка парсинга", blank=True)
    
    class Meta:
        verbose_name = "Ведомость инвентаризации"
        verbose_name_plural = "Ведомости инвентаризации"
        ordering = ["-uploaded_at"]
    
    def __str__(self):
        return f"Ведомость {self.commission.name} ({self.uploaded_at})"


class AuditLedgerItem(models.Model):
    """Позиция ведомости"""
    
    ledger = models.ForeignKey(
        AuditLedger,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Ведомость",
    )
    device_name = models.CharField("Наименование", max_length=200)
    serial_number = models.CharField("Серийный номер", max_length=100)
    inventory_number = models.CharField("Инвентарный номер", max_length=100)
    mol_name = models.CharField("МОЛ", max_length=200, blank=True)
    employee_name = models.CharField("Пользователь", max_length=200, blank=True)
    employee_tab = models.CharField("Таб. номер", max_length=8, blank=True)
    
    # Связь с реальными объектами (если найдены)
    device = models.ForeignKey(
        "devices.Device",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ledger_items",
    )
    employee = models.ForeignKey(
        "staffapp.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ledger_items",
    )
    
    class Meta:
        verbose_name = "Позиция ведомости"
        verbose_name_plural = "Позиции ведомости"
        indexes = [
            models.Index(fields=["serial_number"]),
        ]

    def __str__(self):
        return f"{self.device_name} ({self.serial_number})"