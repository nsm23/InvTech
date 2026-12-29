from rest_framework import serializers

from .models import Employee


class EmployeeSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True, allow_null=True)

    class Meta:
        model = Employee
        fields = [
            "id", "tab_number", "full_name", "position",
            "department_name", "email", "is_active",
        ]
