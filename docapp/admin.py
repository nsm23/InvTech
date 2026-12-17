from django.contrib import admin
from import_export.admin import ImportExportModelAdmin
from .models import Document, SigningToken, DocumentSigner


@admin.register(Document)
class DocumentAdmin(ImportExportModelAdmin):
    list_display = [
        "id",
        "device",
        "doc_type_display",
        "status_display",
        "scan_preview",
        "manual_signed_at",
        "created_at",
        "created_by",
    ]
    list_filter = ["doc_type", "status", "created_at"]
    search_fields = [
        "device__name",
        "device__serial_number",
        "device__inventory_number",
        "device__mol__username",
        "device__assigned_to__username",
    ]
    readonly_fields = ["created_at", "updated_at", "manual_signed_at"]
    date_hierarchy = "created_at"

    def doc_type_display(self, obj):
        return obj.get_doc_type_display()

    doc_type_display.short_description = "Тип документа"

    def status_display(self, obj):
        return obj.get_status_display()

    status_display.short_description = "Статус"

    def scan_preview(self, obj):
        if obj.scan:
            return f"✓ {obj.scan.name.split('/')[-1]}"
        return "—"

    scan_preview.short_description = "Скан"

    def get_readonly_fields(self, request, obj=None):
        base = ["created_at", "updated_at", "manual_signed_at"]
        if obj and obj.scan:
            base.append("scan")
        return base


@admin.register(SigningToken)
class SigningTokenAdmin(admin.ModelAdmin):
    list_display = [
        "token",
        "document",
        "user_email",
        "role",
        "created_at",
        "expires_at",
        "used",
    ]
    list_filter = ["role", "used", "created_at"]
    search_fields = ["token", "user_email", "document__device__name"]
    readonly_fields = ["token", "created_at"]


@admin.register(DocumentSigner)
class DocumentSignerAdmin(admin.ModelAdmin):
    list_display = ["id", "document", "user", "role", "signed_at"]
    list_filter = ["role", "signed_at"]
    search_fields = [
        "document__device__name",
        "user__username",
        "user__email",
        "certificate_serial",
    ]
    readonly_fields = ["signed_at", "signature_data", "certificate_serial"]
