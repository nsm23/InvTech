"""
Admin интерфейс для логистики склада.
"""
from django.contrib import admin
from .models import ReplenishmentRequest, RepairShipment, DisposalShipment


@admin.register(ReplenishmentRequest)
class ReplenishmentRequestAdmin(admin.ModelAdmin):
    list_display = ("device_type", "quantity",
                    "requested_by", "status", "created_at")
    list_filter = ("status", "device_type", "created_at")
    search_fields = ("requested_by__username", "reason")
    readonly_fields = ("created_at", "updated_at")

    fieldsets = (
        ("Заявка", {
            "fields": ("device_type", "quantity", "reason"),
        }),
        ("Статус", {
            "fields": ("status", "requested_by", "approved_by", "completed_at"),
        }),
        ("Метаданные", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",),
        }),
    )


@admin.register(RepairShipment)
class RepairShipmentAdmin(admin.ModelAdmin):
    list_display = ("repair_company", "devices_count",
                    "sent_by", "status", "sent_at")
    list_filter = ("status", "sent_at")
    search_fields = ("repair_company", "tracking_number")
    readonly_fields = ("sent_at",)
    filter_horizontal = ("devices",)

    def devices_count(self, obj):
        return obj.devices.count()
    devices_count.short_description = "Кол-во устройств"


@admin.register(DisposalShipment)
class DisposalShipmentAdmin(admin.ModelAdmin):
    list_display = ("disposal_company", "act_number",
                    "devices_count", "status", "disposed_at")
    list_filter = ("status", "disposed_at")
    search_fields = ("disposal_company", "act_number")
    readonly_fields = ("disposed_at",)
    filter_horizontal = ("devices",)

    def devices_count(self, obj):
        return obj.devices.count()
    devices_count.short_description = "Кол-во устройств"
