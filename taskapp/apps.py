"""
Конфигурация приложения фоновых задач
"""

from django.apps import AppConfig


class TaskappConfig(AppConfig):
    """Конфигурация приложения фоновых задач"""

    default_auto_field = "django.db.models.BigAutoField"
    name = "taskapp"
    verbose_name = "Фоновые задачи"
