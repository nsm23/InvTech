from rest_framework import serializers
from .models import InventorySession, InventoryItem
from .services import session_stats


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