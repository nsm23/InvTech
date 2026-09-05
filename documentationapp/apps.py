"""
Конфигурация приложения документации
"""

from django.apps import AppConfig


class DocumentationappConfig(AppConfig):
    """Конфигурация приложения документации"""

    default_auto_field = "django.db.models.BigAutoField"
    name = "documentationapp"
    verbose_name = "Документация API"
