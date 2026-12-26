import logging
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from certapp.utils import extract_serial_from_certificate
from .models import User, Role

logger = logging.getLogger("invtech.userapp")


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("code", "name")
    search_fields = ("code", "name")


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = (
        "username",
        "tab_number",
        "email",
        "first_name",
        "last_name",
        "get_roles_display",
        "is_active",
        "certificate_serial",
        "slug",
    )

    list_filter = ("roles", "is_active", "locations")

    search_fields = (
        "tab_number",
        "username",
        "email",
        "first_name",
        "last_name",
        "certificate_serial",
    )

    filter_horizontal = ("locations", "groups", "user_permissions", "roles")
    readonly_fields = (
        "certificate_serial",
        "slug",
        "password_changed_at",
        "last_login",
        "date_joined",
    )

    def get_roles_display(self, obj):
        """Отображение ролей"""
        return ", ".join([r.name for r in obj.roles.all()]) or "—"
    get_roles_display.short_description = "Роли"

    fieldsets = (
        (None, {"fields": ("username", "password")}),
        (
            "Персональная информация",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "email",
                    "tab_number",
                    "position",
                    "department",
                )
            },
        ),
        (
            "Роль и локации",
            {"fields": ("roles", "locations", "is_active", "is_staff")},
        ),
        (
            "ЭЦП (КриптоПро)",
            {
                "fields": ("certificate_file", "certificate_serial"),
                "classes": ("collapse",),
                "description": "Загрузите публичный сертификат пользователя в формате .cer",
            },
        ),
        (
            "Безопасность",
            {
                "fields": ("password_changed_at", "last_login", "date_joined"),
                "classes": ("collapse",),
            },
        ),
        (
            "Права доступа",
            {"fields": ("groups", "user_permissions"),
             "classes": ("collapse",)},
        ),
    )

    # создание нового пользователя
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "username",
                    "password1",
                    "password2",
                    "first_name",
                    "last_name",
                    "email",
                    "tab_number",
                    "roles",
                    "locations",
                    "is_active",
                ),
            },
        ),
    )

    def save_model(self, request, obj, form, change):
        if obj.certificate_file:
            try:
                # Извлекаем серийный номер
                obj.certificate_serial = extract_serial_from_certificate(
                    obj.certificate_file
                )
            except Exception as e:
                # Если ошибка — ставим None и логируем
                obj.certificate_serial = None
                logger.error(
                    f"Ошибка извлечения серийного номера из сертификата: {e}")
        else:
            # Если файл удален — очищаем серийный номер
            obj.certificate_serial = None

        # Сохраняем модель
        super().save_model(request, obj, form, change)
