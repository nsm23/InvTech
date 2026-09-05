"""
Сериализаторы уведомлений
"""

from rest_framework import serializers
from .models import Notification, NotificationSettings


class NotificationSerializer(serializers.ModelSerializer):
    """Сериализатор уведомлений"""

    recipient_name = serializers.CharField(
        source="recipient.get_full_name", read_only=True
    )
    notification_type_display = serializers.CharField(
        source="get_notification_type_display", read_only=True
    )

    class Meta:
        model = Notification
        fields = [
            "id",
            "recipient",
            "recipient_name",
            "notification_type",
            "notification_type_display",
            "title",
            "message",
            "link",
            "device_serial",
            "document_id",
            "related_user_tab",
            "is_read",
            "read_at",
            "created_at",
        ]
        read_only_fields = ["recipient", "created_at"]


class NotificationListSerializer(serializers.ModelSerializer):
    """Краткий список"""

    notification_type_display = serializers.CharField(
        source="get_notification_type_display", read_only=True
    )

    class Meta:
        model = Notification
        fields = [
            "id",
            "notification_type",
            "notification_type_display",
            "title",
            "message",
            "link",
            "is_read",
            "created_at",
        ]


class NotificationSettingsSerializer(serializers.ModelSerializer):
    """Настройки уведомлений"""

    class Meta:
        model = NotificationSettings
        fields = [
            "email_enabled",
            "in_app_enabled",
            "document_signing",
            "equipment_changes",
            "password_expiring",
            "new_users",
        ]
