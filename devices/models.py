from django.db import models
from django.core.exceptions import ValidationError
from django.utils.translation.trans_real import translation
from simple_history.models import HistoricalRecords
from django.utils.translation import gettext_lazy as _
from userapp.models import User
from locationapp.models import Location
from staffapp.models import Employee


class DeviceType(models.TextChoices):
    SYSTEM = "SYSTEM", _("Системный блок")
    MONITOR = "MONITOR", _("Монитор")
    LAPTOP = "LAPTOP", _("Ноутбук")
    TABLET = "TABLET", _("Планшет")
    PHONE = "PHONE", _("Сотовый телефон")
    ТА = "TA", _("Стационарный телефон")
    RAM = "RAM", _("ОЗУ")
    SSD = "SSD", _("Жесткий диск")
    OTHER = "OTHER", _("Прочее оборудование")


class DeviceStatus(models.TextChoices):
    NEW = "NEW", _("НОВЫЙ")
    PVH = "PVH", _("ПВХ")
    ASSIGNED = "ASSIGNED", _("ЗАКРЕПЛЁН")
    REPAIR = "REPAIR", _("В РЕМОНТЕ")
    WRITE_OFF = "WRITE_OFF", _("НА СПИСАНИИ")
    WRITTEN_OFF = "WRITTEN_OFF", _("СПИСАН")
    RESERVED = "RESERVED", _("ЗАРЕЗЕРВИРОВАН")


# Нормативные сроки службы по типам (лет), если не указан индивидуальный
DEFAULT_LIFE_YEARS = {
    "SYSTEM": 5,
    "MONITOR": 7,
    "LAPTOP": 5,
    "TABLET": 5,
    "PHONE": 3,
    "TA": 5,
    "RAM": 10,
    "SSD": 5,
    "OTHER": 5,
}


class Device(models.Model):
    inventory_number = models.CharField(
        "Инвентарный номер",
        max_length=25,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
    )
    serial_number = models.CharField(
        "Серийный номер", max_length=30, unique=True, db_index=True
    )
    device_type = models.CharField(
        "Тип устройства", max_length=20, choices=DeviceType.choices, db_index=True
    )
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=DeviceStatus.choices,
        default=DeviceStatus.NEW,
        db_index=True,
    )
    name = models.CharField("Наименование", max_length=200)
    arm = models.CharField(
        "APM",
        max_length=20,
        blank=True,
    )
    specifications = models.JSONField("Характеристики", default=dict, blank=True)
    mol = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mol_devices",
        verbose_name="МОЛ",
    )
    assigned_to = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="devices",
        verbose_name="закреплён за сотрудником",
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="devices",
        verbose_name="Локация",
    )
    notes = models.CharField("Примечания", max_length=100, blank=True)
    purchase_date = models.DateField(
        "Дата покупки/ввода в эксплуатацию", null=True, blank=True
    )
    useful_life_years = models.PositiveSmallIntegerField(
        "Срок службы (лет)", null=True, blank=True,
        help_text="Если не указан — берётся норматив по типу оборудования",
    )
    is_active = models.BooleanField("Активен", default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_device",
        verbose_name="Кем создан",
    )
    history = HistoricalRecords()

    @property
    def life_years(self):
        """Индивидуальный срок службы или норматив по типу."""
        return self.useful_life_years or DEFAULT_LIFE_YEARS.get(self.device_type, 5)

    @property
    def end_of_life(self):
        """Дата окончания срока эксплуатации (None если нет даты покупки)."""
        if not self.purchase_date:
            return None
        try:
            return self.purchase_date.replace(year=self.purchase_date.year + self.life_years)
        except ValueError:  # 29 февраля
            return self.purchase_date.replace(year=self.purchase_date.year + self.life_years, day=28)

    class Meta:
        ordering = ["inventory_number", "serial_number", "mol"]
        verbose_name = "Устройство"
        verbose_name_plural = "Устройства"
        indexes = [
            models.Index(fields=["inventory_number", "serial_number", "mol"]),
            models.Index(fields=["status", "device_type"]),
            models.Index(fields=["arm"]),
        ]

    def __str__(self):
        if self.inventory_number:
            return f"{self.inventory_number} - {self.name}"
        return f"{self.serial_number} - {self.name}"

    def clean(self):
        if not self.serial_number:
            raise ValidationError({"serial_number": "Введите серийный номер"})

        if (
            self.status not in (DeviceStatus.WRITTEN_OFF, DeviceStatus.NEW)
            and not self.mol
        ):
            raise ValidationError({"mol": "МОЛ обязателен"})

        if self.status == DeviceStatus.WRITTEN_OFF:
            if self.mol or self.location or self.assigned_to:
                raise ValidationError("Очистите поля МОЛ/Локация/пользователь")
        if self.arm and self.device_type != DeviceType.SYSTEM:
            raise ValidationError({"arm": "АРМ только для системных блоков"})

    def save(self, *args, **kwargs):
        if self.status == DeviceStatus.WRITTEN_OFF:
            self.mol = None
            self.assigned_to = None
            self.location = None
        else:
            # assigned_to — Employee (без локаций); локацию подтягиваем только от МОЛ
            if self.mol:
                mol_location = self.mol.locations.first()
                if mol_location:
                    self.location = mol_location
        self.full_clean()
        super().save(*args, **kwargs)

    def assign_to_user(self, user):
        """Выдать оборудование пользователю (закрепить)."""
        self.status = DeviceStatus.ASSIGNED
        self.assigned_to = user
        self.save()

    def return_to_pvh(self):
        """Вернуть оборудование на ПВХ."""
        self.status = DeviceStatus.PVH
        self.assigned_to = None
        self.save()


# Create your models here.
