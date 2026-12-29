from rest_framework import serializers
from .models import Device, DeviceType, DeviceStatus


class DeviceSerializer(serializers.ModelSerializer):
    """
    Основной сериализатор для оборудования
    """

    # Для чтения (вывод информации)
    device_type_display = serializers.CharField(
        source="get_device_type_display", read_only=True
    )
    status_display = serializers.CharField(
        source="get_status_display", read_only=True)

    mol_full_name = serializers.CharField(
        source="mol.get_full_name", read_only=True)
    mol_tab_number = serializers.CharField(
        source="mol.tab_number", read_only=True)

    assigned_to_full_name = serializers.CharField(
        source="assigned_to.get_full_name", read_only=True
    )
    assigned_to_tab_number = serializers.CharField(
        source="assigned_to.tab_number", read_only=True
    )

    location_full_address = serializers.CharField(
        source="location.full_address", read_only=True
    )

    class Meta:
        model = Device
        fields = [
            "inventory_number",
            "serial_number",
            "device_type",
            "device_type_display",
            "status",
            "status_display",
            "name",
            "arm",
            "specifications",
            "mol",
            "mol_full_name",
            "mol_tab_number",
            "assigned_to",
            "assigned_to_full_name",
            "assigned_to_tab_number",
            "location",
            "location_full_address",
            "notes",
            "purchase_date",
            "useful_life_years",
            "is_active",
            "created_at",
            "updated_at",
            "created_by",
        ]
        read_only_fields = [
            "created_at",
            "updated_at",
            "created_by",
            "mol_full_name",
            "mol_tab_number",
            "assigned_to_full_name",
            "assigned_to_tab_number",
            "location_full_address",
            "device_type_display",
            "status_display",
        ]

    def validate(self, data):
        """
        Валидация при создании/обновлении.
        Комплектующие (мониторы/ОЗУ/ССД/периферия) могут быть без МОЛ и SAP-номера,
        но входить в АРМ через поле arm.
        """
        device_type = data.get("device_type") or (
            self.instance.device_type if self.instance else None
        )
        status = data.get("status") or (
            self.instance.status if self.instance else None
        )
        mol = data.get("mol") if "mol" in data else (
            self.instance.mol if self.instance else None
        )
        if device_type == DeviceType.SYSTEM and status != DeviceStatus.WRITTEN_OFF and not mol:
            raise serializers.ValidationError(
                {"mol": 'МОЛ обязателен для системных блоков, кроме статуса "Списано"'}
            )

        assigned = data.get("assigned_to") if "assigned_to" in data else (
            self.instance.assigned_to if self.instance else None
        )
        if assigned and status != DeviceStatus.ASSIGNED:
            raise serializers.ValidationError(
                {"status": 'При наличии пользователя статус должен быть "Закреплен"'}
            )

        arm = data.get("arm") if "arm" in data else (
            self.instance.arm if self.instance else None
        )
        if arm and device_type not in (
            DeviceType.SYSTEM, DeviceType.MONITOR, DeviceType.RAM,
            DeviceType.SSD, DeviceType.OTHER,
        ):
            raise serializers.ValidationError(
                {"arm": "Это отдельное рабочее место, его нельзя сделать компонентом АРМ"}
            )

        return data

    def create(self, validated_data):
        """
        Заполняем created_by
        """
        request = self.context.get("request")
        if request and hasattr(request, "user"):
            validated_data["created_by"] = request.user
        return super().create(validated_data)


class DeviceListSerializer(serializers.ModelSerializer):
    """
    Сериализатор для списка
    """

    device_type_display = serializers.CharField(
        source="get_device_type_display", read_only=True
    )
    status_display = serializers.CharField(
        source="get_status_display", read_only=True)
    assigned_to_full_name = serializers.CharField(
        source="assigned_to.get_full_name", read_only=True
    )
    mol_full_name = serializers.CharField(
        source="mol.get_full_name", read_only=True, allow_null=True
    )
    location_full_address = serializers.CharField(
        source="location.full_address", read_only=True, allow_null=True
    )

    class Meta:
        model = Device
        fields = [
            "id",
            "inventory_number",
            "serial_number",
            "device_type",
            "device_type_display",
            "status",
            "status_display",
            "name",
            "arm",
            "assigned_to",
            "assigned_to_full_name",
            "mol_full_name",
            "location_full_address",
            "notes",
            "is_active",
        ]


class DeviceHistorySerializer(serializers.Serializer):
    """
    История изменений
    """

    date = serializers.DateTimeField()
    user = serializers.CharField()
    type = serializers.CharField()
    changes = serializers.JSONField(required=False)
