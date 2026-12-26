from django.db import models
import logging
import string
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from datetime import timedelta
from django.utils.text import slugify
from simple_history.models import HistoricalRecords
from transliterate import translit
from locationapp.models import Location
from certapp.utils import extract_serial_from_certificate

logger = logging.getLogger("invtech.userapp")


def password_strength_error(password):
    """Политика пароля: 12+ символов, заглавные, строчные, цифры, спецсимволы."""
    pwd = password or ''
    if len(pwd) < 12:
        return 'Пароль — минимум 12 символов'
    if not any(c.isupper() for c in pwd):
        return 'Добавьте заглавные буквы'
    if not any(c.islower() for c in pwd):
        return 'Добавьте строчные буквы'
    if not any(c.isdigit() for c in pwd):
        return 'Добавьте цифры'
    if not any(not c.isalnum() for c in pwd):
        return 'Добавьте спецсимволы (!@#$%...)'
    return None


class Role(models.Model):
    """Справочник ролей (для M2M связи)"""

    code = models.CharField("Код", max_length=20, unique=True)
    name = models.CharField("Название", max_length=100)

    class Meta:
        verbose_name = "Роль"
        verbose_name_plural = "Роли"
        ordering = ["name"]

    def __str__(self):
        return self.name


class User(AbstractUser):
    """Пользователь системы"""

    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Администратор"
        MOL = "MOL", "МОЛ"
        USER = "USER", "Пользователь"
        OBSERVER = "OBSERVER", "Наблюдатель"
        INSPECTOR = "INSPECTOR", "Проверяющий"
        AUDITOR = "AUDITOR", "Аудитор"
        VERIFIER = "VERIFIER", "Проверяющий самоинвентаризацию"

    locations = models.ManyToManyField(
        Location, related_name="users", blank=True, verbose_name="Локация"
    )
    tab_number = models.CharField("Табельный номер", max_length=8, unique=True)
    position = models.CharField("Должность", max_length=200, blank=True)
    department = models.CharField("Департамент", max_length=200, blank=True)
    email = models.EmailField(
        "Почтовый ящик", unique=True, help_text="Прием уведомлений"
    )
    certificate_file = models.FileField(
        "Открытый ключ", upload_to="certificates/", blank=True, null=True
    )
    certificate_serial = models.CharField(
        "Серийный номер", max_length=300, unique=True, blank=True, null=True
    )
    roles = models.ManyToManyField(
        "userapp.Role",
        blank=True,
        related_name="users",
        verbose_name="Роли",
    )
    # Устаревшее поле — будет удалено после миграции данных
    role = models.CharField(
        "Роль (устарело)",
        max_length=20,
        choices=Role.choices,
        default=Role.USER,
        db_index=True,
    )
    # Устаревшие поля — будут удалены после миграции данных
    is_admin = models.BooleanField("Администратор (устарело)", default=False)
    is_mol = models.BooleanField(
        "МОЛ (устарело)",
        default=False,
    )
    password_changed_at = models.DateTimeField(
        "Дата последней смены пароля", auto_now_add=True
    )
    slug = models.SlugField("Slug", max_length=200, unique=True, blank=True)
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    updated_at = models.DateTimeField("Дата изменения", auto_now=True)
    # created_by = models.ForeignKey("self", on_delete=models.PROTECT,
    #                               related_name="created_users",
    #                               verbose_name="Кто создал",
    #                               null=True,
    #                               blank=True)
    # updated_by = models.ForeignKey("self", on_delete=models.PROTECT,
    #                               related_name="updated_users",
    #                               verbose_name="Кто изменил",
    #                               null=True,
    #                               blank=True)
    history = HistoricalRecords(
        table_name="userapp_user_history", verbose_name="История изменений"
    )
    groups = models.ManyToManyField(
        "auth.Group", related_name="userapp_user_set", blank=True, verbose_name="Группы"
    )
    user_permissions = models.ManyToManyField(
        "auth.Permission",
        related_name="userapp_user_set",
        blank=True,
        verbose_name="Права доступа",
    )

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"
        ordering = ["last_name", "first_name"]
        indexes = [
            models.Index(fields=["tab_number"]),
            models.Index(fields=["certificate_serial"]),
            models.Index(fields=["created_at"]),
            models.Index(fields=["role"]),
        ]

    def __str__(self):
        return f"{self.get_full_name()} ({self.tab_number} — {self.get_role_display()})"

    def save(self, *args, **kwargs):
        if not self.slug and self.first_name and self.last_name:
            initials = f"{self.last_name[0]}_{self.first_name[0]}"
            latin_name = translit(initials, "ru", reversed=True)
            self.slug = f"{slugify(latin_name)}_{self.tab_number}"

        if self.certificate_file:
            try:
                self.certificate_serial = extract_serial_from_certificate(
                    self.certificate_file
                )
            except Exception as e:
                logger.error(
                    f"Ошибка извлечения certificate_serial из {self.certificate_file}: {e}")
                self.certificate_serial = None

        super().save(*args, **kwargs)

    def generate_password(self):
        import random
        rng = random.SystemRandom()
        symbols = "!@#$%^&*()"
        pools = [string.ascii_uppercase,
                 string.ascii_lowercase, string.digits, symbols]
        chars = string.ascii_letters + string.digits + symbols
        # Гарантируем все классы символов (политика: 12+, большие/маленькие/цифры/символы)
        password = [rng.choice(p) for p in pools] + \
            [rng.choice(chars) for _ in range(8)]
        rng.shuffle(password)
        password = "".join(password)
        self.set_password(password)
        self.password_changed_at = timezone.now()
        return password

    def password_change(self):
        if not self.password_changed_at:
            return True
        return timezone.now() - self.password_changed_at > timedelta(days=90)

    def reset_password(self):
        new_password = self.generate_password()
        self.password_changed_at = timezone.now()
        self.save()
        return new_password

    def get_location(self):
        return self.locations.first()

    # =========================================================================
    # Helper-методы для ролей (M2M)
    # =========================================================================

    def has_role(self, role_code: str) -> bool:
        """Проверка наличия роли"""
        return self.roles.filter(code=role_code).exists()

    @property
    def is_admin_role(self) -> bool:
        """Пользователь — администратор"""
        return self.has_role("ADMIN")

    @property
    def is_mol_role(self) -> bool:
        """Пользователь — МОЛ"""
        return self.has_role("MOL")

    @property
    def is_auditor_role(self) -> bool:
        """Пользователь — аудитор"""
        return self.has_role("AUDITOR")

    @property
    def is_verifier_role(self) -> bool:
        """Пользователь — проверяющий самоинвентаризацию"""
        return self.has_role("VERIFIER")

    @property
    def is_inspector_role(self) -> bool:
        """Пользователь — проверяющий (инвентаризация)"""
        return self.has_role("INSPECTOR")

    def can_manage_devices(self) -> bool:
        """Может управлять оборудованием (админ или МОЛ)"""
        return self.is_admin_role or self.is_mol_role

    def can_sign_documents(self) -> bool:
        """Может подписывать документы (админ или МОЛ)"""
        return self.is_admin_role or self.is_mol_role

    def can_view_all(self) -> bool:
        """Может видеть все данные (админ, МОЛ, наблюдатель, аудитор)"""
        return self.is_admin_role or self.is_mol_role or self.has_role("OBSERVER") or self.is_auditor_role

    def can_manage_inventory(self) -> bool:
        """Может проводить инвентаризацию (админ, МОЛ, проверяющий, аудитор)"""
        return self.is_admin_role or self.is_mol_role or self.is_inspector_role or self.is_auditor_role

    def can_verify_self_audit(self) -> bool:
        """Может проверять самоинвентаризацию (аудитор или проверяющий)"""
        return self.is_auditor_role or self.is_verifier_role
