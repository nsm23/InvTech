from rest_framework import serializers
from .models import (
    InventoryCampaign,
    Commission, Shift, AuditResult,
    SelfAuditLink, SelfAuditResult, SelfAuditPhoto,
    AuditLedger, AuditLedgerItem,
)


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
        read_only_fields = ['created_by', 'created_at',
                            'completed_at', 'completed_by', 'status']

    def get_commissions_count(self, obj):
        ann = getattr(obj, 'commissions_count_ann', None)
        return ann if ann is not None else obj.commissions.count()


# =============================================================================
# Комиссии
# =============================================================================

class CommissionSerializer(serializers.ModelSerializer):
    chairman_name = serializers.CharField(
        source='chairman.get_full_name', read_only=True)
    members_count = serializers.SerializerMethodField()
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

    def get_members_count(self, obj):
        ann = getattr(obj, 'members_count_ann', None)
        return ann if ann is not None else obj.members.count()

    def get_members_detail(self, obj):
        """Вложенные данные участников (для отображения состава)"""
        return [
            {'id': u.id, 'full_name': u.get_full_name() or u.username,
             'tab_number': u.tab_number}
            for u in obj.members.all()
        ]


class ShiftSerializer(serializers.ModelSerializer):
    commission_name = serializers.CharField(
        source='commission.name', read_only=True)
    opened_by_name = serializers.CharField(
        source='opened_by.get_full_name', read_only=True)
    scan_count = serializers.SerializerMethodField()

    class Meta:
        model = Shift
        fields = [
            'id', 'commission', 'commission_name',
            'opened_by', 'opened_by_name',
            'opened_at', 'closed_at', 'auto_close_at',
            'status', 'location', 'scan_count',
        ]
        read_only_fields = ['opened_by', 'opened_at', 'closed_at']

    def get_scan_count(self, obj):
        ann = getattr(obj, 'scan_count_ann', None)
        return ann if ann is not None else obj.audit_results.count()


class AuditResultSerializer(serializers.ModelSerializer):
    scanned_by_name = serializers.CharField(
        source='scanned_by.get_full_name', read_only=True)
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
    employee_name = serializers.CharField(
        source='employee.full_name', read_only=True)
    device_name = serializers.CharField(source='device.name', read_only=True)
    serial_number = serializers.CharField(
        source='device.serial_number', read_only=True)
    inventory_number = serializers.CharField(
        source='device.inventory_number', read_only=True)
    photos = SelfAuditPhotoSerializer(many=True, read_only=True)

    class Meta:
        model = SelfAuditResult
        fields = [
            'id', 'link', 'employee', 'employee_name',
            'device', 'device_name', 'serial_number', 'inventory_number', 'photos',
            'status', 'submitted_at', 'verified_at',
            'verified_by', 'rejection_reason',
        ]
        # Всё read-only: верификация только через actions verify/reject
        read_only_fields = fields


# =============================================================================
# Ведомость
# =============================================================================

class AuditLedgerItemSerializer(serializers.ModelSerializer):
    matched = serializers.SerializerMethodField()
    scanned = serializers.BooleanField(read_only=True)

    class Meta:
        model = AuditLedgerItem
        fields = [
            'id', 'ledger', 'device_name', 'serial_number',
            'inventory_number', 'mol_name', 'employee_name',
            'employee_tab', 'device', 'employee', 'matched', 'scanned',
        ]

    def get_matched(self, obj):
        return obj.device_id is not None


class AuditLedgerSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLedger
        fields = [
            'id', 'campaign', 'uploaded_by', 'uploaded_at', 'file',
            'status', 'items_count', 'matched_count', 'error',
        ]
        read_only_fields = ['uploaded_by', 'uploaded_at',
                            'status', 'items_count', 'matched_count', 'error']
