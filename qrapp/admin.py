"""
Admin interface для qrapp — упаковочные листы.
"""
import logging
from django.contrib import admin
from django.utils.html import format_html
from .models import PackingList, PackingListStatus

logger = logging.getLogger("invtech.qrapp")


@admin.register(PackingList)
class PackingListAdmin(admin.ModelAdmin):
    """Админка для упаковочных листов"""
    
    list_display = (
        "number",
        "status",
        "devices_count",
        "destination",
        "created_by",
        "created_at",
        "packed_at",
        "received_at",
    )
    list_filter = ("status", "created_at")
    search_fields = ("number", "destination", "notes")
    readonly_fields = (
        "number",
        "created_at",
        "packed_at",
        "received_at",
        "received_by",
        "devices_count_display",
    )
    
    fieldsets = (
        ("Основная информация", {
            "fields": (
                "number",
                "status",
                "destination",
                "recipient",
                "notes",
            ),
        }),
        ("Устройства", {
            "fields": ("devices", "devices_count_display"),
        }),
        ("Даты и пользователи", {
            "fields": (
                "created_by",
                "created_at",
                "packed_at",
                "received_at",
                "received_by",
            ),
            "classes": ("collapse",),
        }),
    )
    
    filter_horizontal = ("devices",)
    
    def devices_count_display(self, obj):
        """Количество устройств"""
        return obj.devices_count
    devices_count_display.short_description = "Кол-во устройств"
    
    def save_model(self, request, obj, form, change):
        """При сохранении устанавливаем created_by"""
        if not obj.created_by:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
