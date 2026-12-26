from rest_framework import serializers
from django.utils import timezone
from locationapp.models import Location
from .models import User


class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = ["building", "floor", "place"]


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    roles = serializers.SerializerMethodField()
    locations = LocationSerializer(many=True, read_only=True)
    locations_ids = serializers.PrimaryKeyRelatedField(
        source="locations",
        queryset=Location.objects.all(),
        many=True,
        write_only=True,
        required=False,
    )

    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_roles(self, obj):
        """Список кодов ролей (M2M) + старое поле role для совместимости"""
        codes = list(obj.roles.values_list('code', flat=True))
        # Fallback: если M2M пустое — используем старое поле
        if not codes and obj.role:
            codes = [obj.role]
        # is_staff/superuser = ADMIN
        if (obj.is_staff or obj.is_superuser) and 'ADMIN' not in codes:
            codes.append('ADMIN')
        return codes

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "tab_number",
            "slug",
            "position",
            "department",
            "role",
            "roles",
            "locations",
            "locations_ids",
            "is_active",
            "certificate_serial",
            "password_changed_at",
            "last_login",
            "date_joined",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "slug",
            "certificate_serial",
            "password_changed_at",
            "last_login",
            "date_joined",
            "created_at",
            "updated_at",
        ]

    def create(self, validated_data):
        locations = validated_data.pop("locations", [])
        password = validated_data.pop("password", None)

        user = User.objects.create_user(**validated_data)

        if password:
            user.set_password(password)
        else:
            user.generate_password()
        user.password_changed_at = timezone.now()

        if locations:
            user.locations.set(locations)

        user.save()
        return user

    def update(self, instance, validated_data):
        locations = validated_data.pop("locations", [])
        password = validated_data.pop("password", None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        if password:
            instance.set_password(password)
            instance.password_changed_at = timezone.now()
        if locations:
            instance.locations.set(locations)

        instance.save()
        return instance

    def to_representation(self, instance):
        """Динамические поля для просмотра в зависимости от прав"""
        data = super().to_representation(instance)
        request = self.context.get("request")

        if not request or not request.user or not request.user.is_authenticated:
            return {}

        # Админ или staff — видит все данные
        user = request.user
        is_admin = (hasattr(user, "role") and user.role ==
                    user.Role.ADMIN) or getattr(user, "is_admin", False)
        if is_admin or user.is_staff:
            return data

        # Свой профиль — полные данные, чужие — только базовые поля
        if instance == request.user:
            return data

        allowed_fields = ["full_name", "tab_number", "email", "role"]
        return {key: value for key, value in data.items() if key in allowed_fields}
