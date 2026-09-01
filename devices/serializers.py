from rest_framework import serializers
from .models import Device, DeviceType, DeviceStatus
from locationapp.models import Location
from userapp.models import User


class DeviceSerializer(serializers.ModelSerializer):
    """
    Основной сериализатор для оборудования
    """
    # Для чтения (вывод информации)
    device_type_display = serializers.CharField(
        source='get_device_type_display',
        read_only=True
    )
    status_display = serializers.CharField(
        source='get_status_display',
        read_only=True
    )

    mol_full_name = serializers.CharField(
        source='mol.get_full_name',
        read_only=True
    )
    mol_tab_number = serializers.CharField(
        source='mol.tab_number',
        read_only=True
    )

    assigned_to_full_name = serializers.CharField(
        source='assigned_to.get_full_name',
        read_only=True
    )
    assigned_to_tab_number = serializers.CharField(
        source='assigned_to.tab_number',
        read_only=True
    )

    location_full_address = serializers.CharField(
        source='location.full_address',
        read_only=True
    )

    class Meta:
        model = Device
        fields = [
            'inventory_number',
            'serial_number',
            'device_type',
            'device_type_display',
            'status',
            'status_display',
            'name',
            'arm',
            'specifications',
            'mol',
            'mol_full_name',
            'mol_tab_number',
            'assigned_to',
            'assigned_to_full_name',
            'assigned_to_tab_number',
            'location',
            'location_full_address',
            'notes',
            'is_active',
            'created_at',
            'updated_at',
            'created_by',
        ]
        read_only_fields = [
            'created_at',
            'updated_at',
            'created_by',
            'mol_full_name',
            'mol_tab_number',
            'assigned_to_full_name',
            'assigned_to_tab_number',
            'location_full_address',
            'device_type_display',
            'status_display',
        ]

    def validate(self, data):
        """
        Валидация при создании/обновлении
        """
        if data.get('status') != DeviceStatus.WRITTEN_OFF:
            if not data.get('mol') and not self.instance:
                raise serializers.ValidationError({
                    'mol': 'МОЛ обязателен, кроме статуса "Списано"'
                })

        if data.get('arm') and data.get('device_type') != DeviceType.SYSTEM:
            raise serializers.ValidationError({
                'arm': 'АРМ можно указывать только для системных блоков'
            })

        if data.get('assigned_to') and data.get('status') != DeviceStatus.ASSIGNED:
            raise serializers.ValidationError({
                'status': 'При наличии пользователя статус должен быть "Закреплен"'
            })

        return data

    def create(self, validated_data):
        """
        Заполняем created_by
        """
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            validated_data['created_by'] = request.user
        return super().create(validated_data)


class DeviceListSerializer(serializers.ModelSerializer):
    """
    Сериализатор для списка
    """
    device_type_display = serializers.CharField(
        source='get_device_type_display',
        read_only=True
    )
    status_display = serializers.CharField(
        source='get_status_display',
        read_only=True
    )
    assigned_to_full_name = serializers.CharField(
        source='assigned_to.get_full_name',
        read_only=True
    )

    class Meta:
        model = Device
        fields = [
            'id',
            'inventory_number',
            'serial_number',
            'device_type',
            'device_type_display',
            'status',
            'status_display',
            'name',
            'arm',
            'assigned_to',
            'assigned_to_full_name',
            'is_active',
        ]


class DeviceHistorySerializer(serializers.Serializer):
    """
    История изменений
    """
    date = serializers.DateTimeField()
    user = serializers.CharField()
    type = serializers.CharField()
    changes = serializers.JSONField(required=False)