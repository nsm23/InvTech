"""
Admin интерфейс для приложения увольняющихся сотрудников.
"""
from django.contrib import admin
from django.utils.html import format_html
from .models import Dismissal, DismissalStatus


@admin.register(Dismissal)
class DismissalAdmin(admin.ModelAdmin):
    """Админка для увольняющихся сотрудников"""
    
    list_display = (
        "employee",
        "dismissal_date",
        "application_number",
        "status",
        "mol",
        "equipment_count",
        "is_overdue_display",
        "created_at",
    )
    list_filter = (
        "status",
        "dismissal_date",
        "mol",
    )
    search_fields = (
        "employee__tab_number",
        "employee__last_name",
        "employee__first_name",
        "application_number",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
        "equipment_list_display",
    )
    
    fieldsets = (
        ("Сотрудник", {
            "fields": ("employee",),
        }),
        ("Заявление", {
            "fields": (
                "application_number",
                "application_link",
                "dismissal_date",
            ),
        }),
        ("Статус и ответственные", {
            "fields": (
                "status",
                "mol",
                "notes",
            ),
        }),
        ("Оборудование", {
            "fields": ("equipment_list_display",),
            "classes": ("collapse",),
        }),
        ("Метаданные", {
            "fields": (
                "created_at",
                "created_by",
                "updated_at",
                "updated_by",
            ),
            "classes": ("collapse",),
        }),
    )
    
    def equipment_count(self, obj):
        """Количество оборудования"""
        count = obj.get_equipment_count()
        if count > 0:
            return format_html(
                '<a href="/admin/devices/device/?assigned_to__id__exact={}">{}</a>',
                obj.employee.id,
                count
            )
        return 0
    equipment_count.short_description = "Оборудование"
    
    def equipment_list_display(self, obj):
        """Список оборудования"""
        equipment = obj.get_equipment_list()
        if not equipment.exists():
            return "Нет оборудования"
        
        items = []
        for device in equipment:
            items.append(f"• {device.name} ({device.serial_number})")
        
        return format_html("<br>".join(items))
    equipment_list_display.short_description = "Список оборудования"
    
    def is_overdue_display(self, obj):
        """Индикатор просрочки"""
        if obj.is_overdue:
            days = abs(obj.days_until_dismissal)
            return format_html(
                '<span style="color: #dc3545; font-weight: bold;">⚠️ Просрочено на {} дн.</span>',
                days
            )
        elif obj.days_until_dismissal <= 3:
            return format_html(
                '<span style="color: #ffc107; font-weight: bold;">⏰ Через {} дн.</span>',
                obj.days_until_dismissal
            )
        return format_html(
            '<span style="color: #28a745;">✓ В срок</span>'
        )
    is_overdue_display.short_description = "Статус срока"
    
    def save_model(self, request, obj, form, change):
        """Автоматически заполняем created_by/updated_by"""
        if not change:
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
