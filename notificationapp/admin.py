"""
Admin для уведомлений
"""

from django.contrib import admin
from .models import Notification, NotificationSettings


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Админка уведомлений"""

    list_display = [
        "id",
        "recipient",
        "notification_type_display",
        "title",
        "is_read",
        "created_at",
    ]
    list_filter = ["notification_type", "is_read", "created_at"]
    search_fields = ["recipient__username",
                     "recipient__email", "title", "message"]
    readonly_fields = ["created_at", "read_at"]
    date_hierarchy = "created_at"

    def notification_type_display(self, obj):
        return obj.get_notification_type_display()

    notification_type_display.short_description = "Тип"


@admin.register(NotificationSettings)
class NotificationSettingsAdmin(admin.ModelAdmin):
    """Настройки уведомлений"""

    list_display = ["user", "email_enabled", "in_app_enabled"]
    search_fields = ["user__username", "user__email"]
