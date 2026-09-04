"""
Сериализаторы уведомлений
"""
from rest_framework import serializers
from .models import Notification, NotificationSettings


class NotificationSerializer(serializers.ModelSerializer):
    """Полный сериализатор уведомления"""
    recipient_name = serializers.CharField(source='recipient.get_full_name', read_only=True)
    notification_type_display = serializers.CharField(source='get_notification_type_display', read_only=True)

    class Meta:
        model = Notification
        fields = [
            'id', 'recipient', 'recipient_name', 'notification_type',
            'notification_type_display', 'title', 'message', 'link',
            'device_id', 'document_id', 'related_user_id',
            'is_read', 'read_at', 'created_at'
        ]
        read_only_fields = ['recipient', 'created_at']


class NotificationListSerializer(serializers.ModelSerializer):
    """Краткий сериализатор для списка"""
    notification_type_display = serializers.CharField(source='get_notification_type_display', read_only=True)

    class Meta:
        model = Notification
        fields = [
            'id', 'notification_type', 'notification_type_display',
            'title', 'message', 'link', 'is_read', 'created_at'
        ]


class NotificationSettingsSerializer(serializers.ModelSerializer):
    """Сериализатор настроек уведомлений"""

    class Meta:
        model = NotificationSettings
        fields = [
            'email_enabled', 'in_app_enabled',
            'document_signing', 'equipment_changes',
            'password_expiring', 'new_users'
        ]