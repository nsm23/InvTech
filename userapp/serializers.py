from rest_framework import serializers
from django.contrib.auth import get_user_model
from locationapp.models import Location

User = get_user_model()


class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = ["building", "floor", "place"]


def get_full_name(obj):
    return obj.get_full_name()


class UserSerializer(serializers.ModelSerializer):
    full_name =serializers.SerializerMethodField()
    locations = LocationSerializer(many=True, read_only=True)
    locations_ids = serializers.PrimaryKeyRelatedField(
        source='locations',
        queryset=Location.objects.all(),
        many=True,
        write_only=True,
        required=False
    )

    class Meta:
        model = User
        fields = [
            'username',
            'email',
            'first_name',
            'last_name',
            'full_name',
            'tab_number',
            'slug',
            'position',
            'department',
            'notification_email',
            'locations',
            'location_ids',
            'is_admin',
            'is_active',
            'certificate_serial',
            'password_changed_at',
            'last_login',
            'date_joined',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'slug',
            'certificate_serial',
            'password_changed_at',
            'last_login',
            'date_joined',
            'created_at',
            'updated_at',
        ]
    def create(self, validated_data):
        locations = validated_data.pop("locations", [])
        password = validated_data.pop("password", None)

        user = User.objects.create_user(**validated_data)

        if password:
            user.set_password(password)
        else:
            user.generate_password()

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
        if locations:
            instance.locations.set(locations)

        instance.save()
        return instance

    def to_representation(self, instance):
        """Динамические поля для просмотра взависимости от прав"""
        data = super().to_representation(instance)
        request = self.context.get('request')

        if not request or not request.user or not request.user.is_authenticated:
            return {}

        if request.user.is_admin or request.user.is_staff:
            return data

        allowed_fields = ["full_name", "tab_number", "email"]
        return {key: value for key, value in data.items() if key in allowed_fields}

