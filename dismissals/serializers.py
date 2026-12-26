"""
Сериализаторы для приложения увольнений.
"""
from rest_framework import serializers
from staffapp.models import Employee
from .models import Dismissal, DismissalStatus


class DismissalListSerializer(serializers.ModelSerializer):
    """Сериализатор для списка увольнений"""
    employee_name = serializers.CharField(
        source='employee.full_name', read_only=True)
    employee_tab = serializers.CharField(
        source='employee.tab_number', read_only=True)
    equipment_count = serializers.IntegerField(
        source='get_equipment_count', read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    days_until_dismissal = serializers.IntegerField(read_only=True)
    location_name = serializers.CharField(
        source='location.full_address', read_only=True, default='—')

    class Meta:
        model = Dismissal
        fields = [
            'id', 'employee', 'employee_name', 'employee_tab',
            'application_number', 'dismissal_date', 'status',
            'mol', 'location', 'location_name',
            'equipment_count', 'is_overdue', 'days_until_dismissal',
            'created_at',
        ]


class DismissalDetailSerializer(serializers.ModelSerializer):
    """Сериализатор для детальной информации"""
    employee_name = serializers.CharField(
        source='employee.full_name', read_only=True)
    employee_tab = serializers.CharField(
        source='employee.tab_number', read_only=True)
    employee_position = serializers.CharField(
        source='employee.position', read_only=True)
    employee_department = serializers.CharField(
        source='employee.department', read_only=True)
    equipment_count = serializers.IntegerField(
        source='get_equipment_count', read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    days_until_dismissal = serializers.IntegerField(read_only=True)

    class Meta:
        model = Dismissal
        fields = [
            'id', 'employee', 'employee_name', 'employee_tab',
            'employee_position', 'employee_department',
            'application_number', 'application_link', 'dismissal_date',
            'status', 'mol', 'notes',
            'equipment_count', 'is_overdue', 'days_until_dismissal',
            'created_at', 'created_by', 'updated_at', 'updated_by',
        ]


class DismissalCreateSerializer(serializers.ModelSerializer):
    """Сериализатор для создания увольнения"""

    class Meta:
        model = Dismissal
        fields = [
            'employee', 'application_number', 'application_link',
            'dismissal_date', 'status', 'mol', 'location', 'notes',
        ]

    def validate_employee(self, value):
        """Проверяем что сотрудник активен"""
        if not value.is_active:
            raise serializers.ValidationError("Сотрудник не активен")
        return value


class DismissalFromEmailSerializer(serializers.Serializer):
    """
    Сериализатор для приёма данных из внешней системы (письма).

    Ожидает:
    - tab_number: табельный номер
    - dismissal_date: дата увольнения
    - application_number: № заявления (опционально)
    - application_link: ссылка на заявление (опционально)
    """
    tab_number = serializers.CharField(max_length=8)
    dismissal_date = serializers.DateField()
    application_number = serializers.CharField(
        max_length=50, required=False, default='')
    application_link = serializers.URLField(required=False, default='')

    def validate_tab_number(self, value):
        """Проверяем что сотрудник существует"""
        try:
            Employee.objects.get(tab_number=value)
        except Employee.DoesNotExist:
            raise serializers.ValidationError(
                f"Сотрудник с табельным номером {value} не найден")
        return value

    def validate(self, data):
        """Проверяем что записи ещё нет"""
        tab_number = data['tab_number']
        dismissal_date = data['dismissal_date']

        existing = Dismissal.objects.filter(
            employee__tab_number=tab_number,
            dismissal_date=dismissal_date,
            status__in=[DismissalStatus.PENDING, DismissalStatus.NOT_RETURNED]
        ).exists()

        if existing:
            raise serializers.ValidationError(
                "Запись об увольнении уже существует")

        return data
