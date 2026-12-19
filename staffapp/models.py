"""
Модели для справочника сотрудников и организационной структуры.

staffapp — справочник ВСЕХ сотрудников организации (~25000 человек)
и иерархия подразделений (Управление → Департамент → Отдел).

Связь с userapp:
- User — те кто логинятся в систему (ADMIN, MOL, INSPECTOR, OBSERVER)
- Employee — справочник сотрудников (за кем закреплено оборудование)
- Employee.user = OneToOneField(User) — если сотрудник тоже логинится
"""
import logging
from django.db import models
from django.conf import settings

logger = logging.getLogger("invtech.staffapp")


class OrganizationUnitManager(models.Manager):
    """Менеджер для OrganizationUnit"""
    
    def get_by_natural_key(self, code):
        """Поиск по коду"""
        return self.get(code=code)


class OrganizationUnit(models.Model):
    """
    Подразделение организации (иерархия).
    
    Пример структуры:
        Управление IT (MANAGEMENT)
        ├── Департамент Инфраструктура (DEPARTMENT)
        │   ├── Отдел Сеть и связь (DIVISION)
        │   └── Отдел Серверы (DIVISION)
        └── Департамент Разработка (DEPARTMENT)
            └── Отдел Backend (DIVISION)
    """
    
    class UnitType(models.TextChoices):
        MANAGEMENT = "MANAGEMENT", "Управление"
        DEPARTMENT = "DEPARTMENT", "Департамент"
        DIVISION = "DIVISION", "Отдел"
        GROUP = "GROUP", "Группа"
    
    name = models.CharField("Название", max_length=200)
    unit_type = models.CharField(
        "Тип подразделения",
        max_length=20,
        choices=UnitType.choices,
        db_index=True,
    )
    code = models.CharField(
        "Код подразделения",
        max_length=50,
        blank=True,
        help_text="Код из SAP или другой системы",
    )
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="children",
        verbose_name="Родительское подразделение",
    )
    
    objects = OrganizationUnitManager()
    
    class Meta:
        verbose_name = "Подразделение"
        verbose_name_plural = "Подразделения"
        ordering = ["unit_type", "name"]
        indexes = [
            models.Index(fields=["unit_type", "name"]),
            models.Index(fields=["code"]),
        ]
    
    def __str__(self):
        return f"{self.get_unit_type_display()}: {self.name}"
    
    def get_full_path(self) -> str:
        """Полный путь от корня до текущего подразделения"""
        parts = [self.name]
        current = self.parent
        while current:
            parts.insert(0, current.name)
            current = current.parent
        return " → ".join(parts)
    
    def get_ancestors(self):
        """Все родительские подразделения (от корня до родителя)"""
        ancestors = []
        current = self.parent
        while current:
            ancestors.insert(0, current)
            current = current.parent
        return ancestors
    
    def get_descendants(self):
        """Все дочерние подразделения (рекурсивно)"""
        descendants = []
        for child in self.children.all():
            descendants.append(child)
            descendants.extend(child.get_descendants())
        return descendants


class EmployeeManager(models.Manager):
    """Менеджер для Employee с методами для отслеживания оборудования"""
    
    def active(self):
        """Только активные сотрудники"""
        return self.filter(is_active=True)
    
    def inactive(self):
        """Только неактивные сотрудники"""
        return self.filter(is_active=False)
    
    def with_equipment(self):
        """Сотрудники с закреплённым оборудованием"""
        return self.filter(devices__isnull=False).distinct()
    
    def inactive_with_equipment(self):
        """Неактивные сотрудники с закреплённым оборудованием"""
        return self.filter(is_active=False, devices__isnull=False).distinct()
    
    def without_equipment(self):
        """Сотрудники без закреплённого оборудования"""
        return self.filter(devices__isnull=True)


class Employee(models.Model):
    """
    Справочник ВСЕХ сотрудников организации (~25000 человек).
    
    Это НЕ системные пользователи (те кто логинятся), а справочник
    сотрудников за кем закреплено оборудование.
    
    Связь с User:
    - Если сотрудник одновременно является системным пользователем
      (МОЛ, админ, проверяющий), то user = OneToOneField(User)
    - Обычные сотрудники НЕ имеют связи с User
    """
    
    tab_number = models.CharField(
        "Табельный номер",
        max_length=8,
        unique=True,
        db_index=True,
        help_text="Уникальный табельный номер сотрудника",
    )
    last_name = models.CharField("Фамилия", max_length=100)
    first_name = models.CharField("Имя", max_length=100)
    middle_name = models.CharField("Отчество", max_length=100, blank=True)
    
    # Организационная структура
    management = models.ForeignKey(
        OrganizationUnit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees_management",
        verbose_name="Управление",
        limit_choices_to={"unit_type": OrganizationUnit.UnitType.MANAGEMENT},
    )
    department = models.ForeignKey(
        OrganizationUnit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees_department",
        verbose_name="Департамент",
        limit_choices_to={"unit_type": OrganizationUnit.UnitType.DEPARTMENT},
    )
    division = models.ForeignKey(
        OrganizationUnit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees_division",
        verbose_name="Отдел",
        limit_choices_to={"unit_type": OrganizationUnit.UnitType.DIVISION},
    )
    position = models.CharField("Должность", max_length=200, blank=True)
    
    # Фото
    photo = models.ImageField(
        "Фотография",
        upload_to="employees/photos/%Y/%m/",
        blank=True,
        null=True,
    )
    
    # Связь с системным пользователем (если сотрудник тоже логинится)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="employee_profile",
        verbose_name="Системный пользователь",
        help_text="Заполняется если сотрудник имеет доступ к системе (МОЛ, админ, проверяющий)",
    )
    
    # Метаданные
    email = models.EmailField("Email", blank=True)
    phone = models.CharField("Телефон", max_length=20, blank=True)
    is_active = models.BooleanField(
        "Активный сотрудник",
        default=True,
        db_index=True,
        help_text="Уволенные сотрудники не получают новое оборудование",
    )
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    updated_at = models.DateTimeField("Дата изменения", auto_now=True)
    
    objects = EmployeeManager()
    
    class Meta:
        verbose_name = "Сотрудник"
        verbose_name_plural = "Сотрудники"
        ordering = ["last_name", "first_name"]
        indexes = [
            models.Index(fields=["tab_number"]),
            models.Index(fields=["last_name", "first_name"]),
            models.Index(fields=["is_active"]),
            models.Index(fields=["management", "department", "division"]),
        ]
    
    def __str__(self):
        return f"{self.last_name} {self.first_name} {self.middle_name} ({self.tab_number})"
    
    @property
    def full_name(self) -> str:
        """Полное имя"""
        parts = [self.last_name, self.first_name]
        if self.middle_name:
            parts.append(self.middle_name)
        return " ".join(parts)
    
    @property
    def short_name(self) -> str:
        """Краткое имя (Фамилия И.О.)"""
        parts = [self.last_name]
        if self.first_name:
            parts.append(f"{self.first_name[0]}.")
        if self.middle_name:
            parts.append(f"{self.middle_name[0]}.")
        return " ".join(parts)
    
    @property
    def organization_path(self) -> str:
        """Полный путь подразделения"""
        parts = []
        if self.management:
            parts.append(self.management.name)
        if self.department:
            parts.append(self.department.name)
        if self.division:
            parts.append(self.division.name)
        return " → ".join(parts) if parts else "—"

    @property
    def has_equipment(self) -> bool:
        """Есть ли закреплённое оборудование"""
        return self.devices.exists()

    def get_devices_count(self) -> int:
        """Количество закреплённого оборудования"""
        return self.devices.count()

    def get_active_devices(self):
        """Активное закреплённое оборудование"""
        return self.devices.filter(is_active=True)
