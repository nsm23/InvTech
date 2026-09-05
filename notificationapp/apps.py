from django.apps import AppConfig


class NotificationappConfig(AppConfig):
    """Конфигурация приложения уведомлений"""

    default_auto_field = "django.db.models.BigAutoField"
    name = "notificationapp"
    verbose_name = "Уведомления"
