from rest_framework import serializers
from .models import (
    InventorySession, InventoryItem,
    InventoryCampaign,
    Commission, Shift, AuditResult,
    SelfAuditLink, SelfAuditResult, SelfAuditPhoto,
    AuditLedger, AuditLedgerItem,
)
from .services import session_stats


class InventoryCampaignSerializer(serializers.ModelSerializer):
    days_left = serializers.IntegerField(read_only=True)
    year = serializers.IntegerField(read_only=True)
    commissions_count = serializers.SerializerMethodField()

    class Meta:
        model = InventoryCampaign
        fields = [
            'id', 'name', 'start_date', 'end_date', 'status',
            'days_left', 'year', 'commissions_count',
            'created_by', 'created_at', 'completed_at', 'completed_by',
        ]
        read_only_fields = ['created_by', 'created_at', 'completed_at', 'completed_by', 'status']

    def get_commissions_count(self, obj):
        return obj.commissions.count()


class InventorySessionSerializer(serializers.ModelSerializer):
    """Сериализатор инвентаризации (создание, список, детали)."""

    started_by_name = serializers.CharField(
        source="started_by.get_full_name", read_only=True
    )
    started_by_tab = serializers.CharField(
        source="started_by.tab_number", read_only=True
    )
    counts = serializers.SerializerMethodField()

    class Meta:
        model = InventorySession
        fields = [
            "id",
            "name",
            "note",
            "started_by",
            "started_by_name",
            "started_by_tab",
            "status",
            "started_at",
            "finished_at",
            "counts",
        ]
        read_only_fields = ["started_by", "status", "started_at", "finished_at"]

    def get_counts(self, obj):
        return session_stats(obj)


class InventoryItemSerializer(serializers.ModelSerializer):
    """Позиция скана — используется на панелях результатов."""

    color = serializers.CharField(source="color", read_only=True)
    device_inventory_number = serializers.CharField(
        source="device.inventory_number", read_only=True
    )
    device_name = serializers.CharField(source="device.name", read_only=True)
    device_type_display = serializers.CharField(
        source="device.get_device_type_display", read_only=True
    )
    device_status_display = serializers.CharField(
        source="device.get_status_display", read_only=True
    )
    mol = serializers.CharField(source="device.mol.get_full_name", read_only=True)
    location = serializers.CharField(source="device.location", read_only=True)

    class Meta:
        model = InventoryItem
        fields = [
            "serial_number",
            "scanned_at",
            "color",
            "device_inventory_number",
            "device_name",
            "device_type_display",
            "device_status_display",
            "mol",
            "location",
        ]


# =============================================================================
# Комиссии
# =============================================================================

class CommissionSerializer(serializers.ModelSerializer):
    chairman_name = serializers.CharField(source='chairman.get_full_name', read_only=True)
    members_count = serializers.IntegerField(read_only=True)
    members_detail = serializers.SerializerMethodField()

    class Meta:
        model = Commission
        fields = [
            'id', 'campaign', 'name', 'chairman', 'chairman_name',
            'members', 'members_detail', 'members_count', 'is_active',
            'change_reason',
            'created_by', 'created_at',
        ]
        read_only_fields = ['created_by', 'created_at', 'is_active']

    def get_members_detail(self, obj):
        """Вложенные данные участников (для отображения состава)"""
        return [
            {'id': u.id, 'full_name': u.get_full_name() or u.username, 'tab_number': u.tab_number}
            for u in obj.members.all()
        ]


class ShiftSerializer(serializers.ModelSerializer):
    commission_name = serializers.CharField(source='commission.name', read_only=True)
    opened_by_name = serializers.CharField(source='opened_by.get_full_name', read_only=True)
    scan_count = serializers.IntegerField(read_only=True)
    
    class Meta:
        model = Shift
        fields = [
            'id', 'commission', 'commission_name',
            'opened_by', 'opened_by_name',
            'opened_at', 'closed_at', 'auto_close_at',
            'status', 'location', 'scan_count',
        ]
        read_only_fields = ['opened_by', 'opened_at', 'closed_at']


class AuditResultSerializer(serializers.ModelSerializer):
    scanned_by_name = serializers.CharField(source='scanned_by.get_full_name', read_only=True)
    device_name = serializers.CharField(source='device.name', read_only=True)

    class Meta:
        model = AuditResult
        fields = [
            'id', 'shift', 'scanned_by', 'scanned_by_name',
            'scanned_at', 'serial_number', 'inventory_number',
            'device', 'device_name', 'location', 'status',
            'scan_source',
            'declared_name', 'declared_mol', 'declared_user',
            'deleted_at', 'deleted_by', 'deletion_reason',
            'is_duplicate', 'duplicate_of',
        ]
        # Все поля read-only: изменения только через actions (scan, soft_delete)
        read_only_fields = fields


# =============================================================================
# Самоинвентаризация
# =============================================================================

class SelfAuditPhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = SelfAuditPhoto
        fields = ['id', 'photo', 'uploaded_at']
        read_only_fields = ['uploaded_at']


class SelfAuditLinkSerializer(serializers.ModelSerializer):
    url = serializers.CharField(read_only=True)
    is_valid = serializers.BooleanField(read_only=True)

    class Meta:
        model = SelfAuditLink
        fields = [
            'id', 'token', 'url', 'is_valid',
            'created_by', 'expires_at', 'used',
            'used_at', 'used_by', 'max_uses', 'uses_count',
            'created_at',
        ]
        # Всё read-only: ссылки создаются через start_self_audit, изменяются системой
        read_only_fields = fields


class SelfAuditResultSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    device_name = serializers.CharField(source='device.name', read_only=True)
    photos = SelfAuditPhotoSerializer(many=True, read_only=True)

    class Meta:
        model = SelfAuditResult
        fields = [
            'id', 'link', 'employee', 'employee_name',
            'device', 'device_name', 'photos',
            'status', 'submitted_at', 'verified_at',
            'verified_by', 'rejection_reason',
        ]
        # Всё read-only: верификация только через actions verify/reject
        read_only_fields = fields


# =============================================================================
# Ведомость
# =============================================================================

class AuditLedgerItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLedgerItem
        fields = [
            'id', 'ledger', 'device_name', 'serial_number',
            'inventory_number', 'mol_name', 'employee_name',
            'employee_tab', 'device', 'employee',
        ]


class AuditLedgerSerializer(serializers.ModelSerializer):
    items = AuditLedgerItemSerializer(many=True, read_only=True)
    
    class Meta:
        model = AuditLedger
        fields = [
            'id', 'commission', 'uploaded_by',
            'uploaded_at', 'file', 'items',
        ]
        read_only_fields = ['uploaded_by', 'uploaded_at']