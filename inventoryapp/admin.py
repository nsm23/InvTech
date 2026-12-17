from django.contrib import admin
from .models import InventorySession, InventoryItem


class InventoryItemInline(admin.TabularInline):
    model = InventoryItem
    extra = 0
    readonly_fields = ("serial_number", "device", "found_in_db", "scanned_at")
    can_delete = False


@admin.register(InventorySession)
class InventorySessionAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "started_by", "status", "started_at", "finished_at")
    list_filter = ("status",)
    search_fields = ("name", "started_by__last_name")
    inlines = [InventoryItemInline]


@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = ("serial_number", "session", "found_in_db", "scanned_at")
    list_filter = ("found_in_db", "session")
    search_fields = ("serial_number",)