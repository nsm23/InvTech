from django.contrib import admin
from .models import (
    InventorySession, InventoryItem,
    Commission, Shift, AuditResult,
    SelfAuditLink, SelfAuditResult, SelfAuditPhoto,
    AuditLedger, AuditLedgerItem,
)


class InventoryItemInline(admin.TabularInline):
    model = InventoryItem
    extra = 0
    readonly_fields = ("serial_number", "device", "found_in_db", "scanned_at")
    can_delete = False


@admin.register(InventorySession)
class InventorySessionAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "started_by", "status",
                    "started_at", "finished_at")
    list_filter = ("status",)
    search_fields = ("name", "started_by__last_name")
    inlines = [InventoryItemInline]


@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = ("serial_number", "session", "found_in_db", "scanned_at")
    list_filter = ("found_in_db", "session")
    search_fields = ("serial_number",)


# =============================================================================
# Комиссии
# =============================================================================

class ShiftInline(admin.TabularInline):
    model = Shift
    extra = 0
    readonly_fields = ("opened_by", "opened_at", "closed_at", "status")


@admin.register(Commission)
class CommissionAdmin(admin.ModelAdmin):
    list_display = ("name", "chairman", "members_count",
                    "is_active", "created_at")
    list_filter = ("is_active", "created_at")
    search_fields = ("name", "chairman__last_name")
    filter_horizontal = ("members",)
    inlines = [ShiftInline]
    readonly_fields = ("created_at",)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        # Делаем created_by необязательным в форме
        form.base_fields['created_by'].required = False
        return form


# =============================================================================
# Смены
# =============================================================================

class AuditResultInline(admin.TabularInline):
    model = AuditResult
    extra = 0
    readonly_fields = ("scanned_by", "scanned_at",
                       "serial_number", "inventory_number", "status")


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = ("commission", "opened_by", "status",
                    "opened_at", "closed_at", "scan_count")
    list_filter = ("status", "opened_at")
    search_fields = ("commission__name", "opened_by__last_name")
    inlines = [AuditResultInline]


# =============================================================================
# Результаты сканирования
# =============================================================================

@admin.register(AuditResult)
class AuditResultAdmin(admin.ModelAdmin):
    list_display = ("serial_number", "inventory_number",
                    "shift", "scanned_by", "status", "scanned_at")
    list_filter = ("status", "shift__commission")
    search_fields = ("serial_number", "inventory_number")
    readonly_fields = ("scanned_at",)


# =============================================================================
# Самоинвентаризация
# =============================================================================

@admin.register(SelfAuditLink)
class SelfAuditLinkAdmin(admin.ModelAdmin):
    list_display = ("token", "created_by", "expires_at",
                    "used", "uses_count", "max_uses")
    list_filter = ("used", "expires_at")
    search_fields = ("token",)
    readonly_fields = ("token", "created_at")


class SelfAuditPhotoInline(admin.TabularInline):
    model = SelfAuditResult.photos.through
    extra = 0


@admin.register(SelfAuditResult)
class SelfAuditResultAdmin(admin.ModelAdmin):
    list_display = ("employee", "device", "status",
                    "submitted_at", "verified_at")
    list_filter = ("status", "submitted_at")
    search_fields = ("employee__last_name", "device__name")
    readonly_fields = ("submitted_at",)


@admin.register(SelfAuditPhoto)
class SelfAuditPhotoAdmin(admin.ModelAdmin):
    list_display = ("id", "uploaded_at")
    readonly_fields = ("uploaded_at",)


# =============================================================================
# Ведомость
# =============================================================================

@admin.register(AuditLedger)
class AuditLedgerAdmin(admin.ModelAdmin):
    # Без inline позиций: ведомость — 150к строк, inline убил бы админку
    list_display = ("campaign", "status", "items_count",
                    "matched_count", "uploaded_by", "uploaded_at")
    list_filter = ("status", "uploaded_at")
    search_fields = ("campaign__name",)
    readonly_fields = ("uploaded_at", "status",
                       "items_count", "matched_count", "error")


@admin.register(AuditLedgerItem)
class AuditLedgerItemAdmin(admin.ModelAdmin):
    list_display = ("device_name", "serial_number",
                    "inventory_number", "ledger")
    list_filter = ("ledger",)
    search_fields = ("device_name", "serial_number", "inventory_number")
