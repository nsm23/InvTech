from django.contrib import admin
from django.utils.html import format_html
from simple_history.admin import SimpleHistoryAdmin
from import_export.admin import ImportExportModelAdmin
from .models import Device, DeviceStatus
from .resources import DeviceResource


@admin.register(Device)
class DeviceAdmin(ImportExportModelAdmin, SimpleHistoryAdmin):
    """
    Админка для управления оборудованием
    """

    resource_class = DeviceResource

    # Поля для отображения в списке
    list_display = (
        "inventory_number",
        "serial_number",
        "name",
        "device_type",
        "status",
        "arm",
        "assigned_to",
        "location_display",
        "is_active",
        "notes",
    )

    # Поля-ссылки для перехода к редактированию
    list_display_links = ("inventory_number", "serial_number")

    # Фильтры в правой панели
    list_filter = (
        "device_type",
        "status",
        "is_active",
        "created_at",
        "location",
        "mol",
    )

    # Поля для поиска
    search_fields = (
        "inventory_number",
        "serial_number",
        "name",
        "arm",
        "notes",
        "mol__username",
        "mol__email",
        "assigned_to__username",
        "assigned_to__email",
        "specifications",
    )

    # Поля, которые можно редактировать прямо в списке
    list_editable = ("status", "arm", "notes")

    # Сортировка по умолчанию
    ordering = ("-created_at",)

    # Количество записей на странице
    list_per_page = 50

    # Дата-иерархия
    date_hierarchy = "created_at"

    # Группировка полей в форме редактирования
    fieldsets = (
        (
            "Основная информация",
            {
                "fields": (
                    "inventory_number",
                    "serial_number",
                    "device_type",
                    "status",
                    "name",
                    "arm",
                    "specifications",
                ),
                "classes": ("wide",),
            },
        ),
        (
            "Ответственные лица",
            {
                "fields": (
                    "mol",
                    "assigned_to",
                ),
                "classes": ("wide",),
            },
        ),
        (
            "Срок эксплуатации",
            {
                "fields": (
                    "purchase_date",
                    "useful_life_years",
                ),
                "classes": ("wide",),
            },
        ),
        (
            "Локация и заметки",
            {
                "fields": (
                    "location",
                    "notes",
                ),
                "classes": ("wide",),
            },
        ),
        (
            "Системная информация",
            {
                "fields": (
                    "is_active",
                    "created_at",
                    "updated_at",
                    "created_by",
                ),
                "classes": ("collapse",),
            },
        ),
    )

    # Поля только для чтения
    readonly_fields = (
        "created_at",
        "updated_at",
        "created_by",
        "history",
    )

    # Действия, доступные в списке
    actions = [
        "mark_as_active",
        "mark_as_inactive",
        "change_status_to_pvh",
        "change_status_to_assigned",
        "change_status_to_repair",
        "change_status_to_write_off",
        "change_status_to_written_off",
        "change_status_to_reserved",
        "export_labels_csv",
    ]

    def location_display(self, obj):
        """Отображение локации в списке"""
        if obj.location:
            return obj.location.full_address
        return "-"

    location_display.short_description = "Локация"
    location_display.admin_order_field = "location"

    def get_queryset(self, request):
        """Оптимизация запросов"""
        return (
            super()
            .get_queryset(request)
            .select_related("mol", "assigned_to", "location", "created_by")
        )

    def save_model(self, request, obj, form, change):
        """Автоматически заполняем created_by при создании"""
        if not change:  # Если создается новый объект
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    # --- Действия для массовых операций ---

    def mark_as_active(self, request, queryset):
        """Активировать оборудование"""
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} устройств активировано.")

    mark_as_active.short_description = "Активировать выбранные устройства"

    def mark_as_inactive(self, request, queryset):
        """Деактивировать оборудование"""
        updated = queryset.update(is_active=False)
        self.message_user(request, f"{updated} устройств деактивировано.")

    mark_as_inactive.short_description = "Деактивировать выбранные устройства"

    def change_status_to_pvh(self, request, queryset):
        """Перевести на ПВХ"""
        updated = 0
        for device in queryset:
            device.status = DeviceStatus.PVH
            device.assigned_to = None
            device.save()
            updated += 1
        self.message_user(request, f"{updated} устройств переведено на ПВХ.")

    change_status_to_pvh.short_description = "Перевести на ПВХ"

    def change_status_to_assigned(self, request, queryset):
        """Перевести в статус "Закреплен" (только если есть пользователь)"""
        updated = 0
        for device in queryset:
            if device.assigned_to:
                device.status = DeviceStatus.ASSIGNED
                device.save()
                updated += 1
        self.message_user(
            request,
            f'{updated} устройств переведено в статус "Закреплен". '
            f"У {queryset.count() - updated} устройств не указан пользователь.",
        )

    change_status_to_assigned.short_description = 'Перевести в "Закреплен"'

    def change_status_to_repair(self, request, queryset):
        """Перевести в ремонт"""
        updated = queryset.update(status=DeviceStatus.REPAIR)
        self.message_user(request, f"{updated} устройств отправлено в ремонт.")

    change_status_to_repair.short_description = "Отправить в ремонт"

    def change_status_to_write_off(self, request, queryset):
        """Перевести на списание"""
        updated = queryset.update(status=DeviceStatus.WRITE_OFF)
        self.message_user(request, f"{updated} устройств отправлено на списание.")

    change_status_to_write_off.short_description = "Отправить на списание"

    def change_status_to_written_off(self, request, queryset):
        """Списать оборудование"""
        updated = 0
        for device in queryset:
            device.status = DeviceStatus.WRITTEN_OFF
            device.mol = None
            device.assigned_to = None
            device.location = None
            device.save()
            updated += 1
        self.message_user(request, f"{updated} устройств списано.")

    change_status_to_written_off.short_description = "Списать оборудование"

    def change_status_to_reserved(self, request, queryset):
        """Зарезервировать"""
        updated = queryset.update(status=DeviceStatus.RESERVED)
        self.message_user(request, f"{updated} устройств зарезервировано.")

    change_status_to_reserved.short_description = "Зарезервировать"

    # --- Дополнительный вывод в карточке объекта ---

    def get_readonly_fields(self, request, obj=None):
        """Если объект списан, блокируем редактирование важных полей"""
        if obj and obj.status == DeviceStatus.WRITTEN_OFF:
            return self.readonly_fields + (
                "inventory_number",
                "serial_number",
                "device_type",
                "name",
                "arm",
            )
        return self.readonly_fields

    def has_delete_permission(self, request, obj=None):
        """Запрещаем физическое удаление"""
        return False

    # --- Экспорт CSV для наклеек ---

    def export_labels_csv(self, request, queryset):
        """Экспорт CSV для печати наклеек на Brother P900W"""
        from qrapp.services import generate_labels_csv_response

        response = generate_labels_csv_response(queryset, filename="labels.csv")
        return response

    export_labels_csv.short_description = "🏷️ Экспорт CSV для наклеек (Brother P900W)"
