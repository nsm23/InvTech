"""
Руссификация админки.

Периодические задачи (django-celery-beat) по умолчанию отображаются
на английском и предлагают лишние типы расписаний (интервалы,
астрономические события, по времени). Оставляем только Cron-расписание
и переводим все поля на русский, сохраняя функциональность админа.
"""

from django.contrib import admin
from django import forms
from django_celery_beat.models import PeriodicTask
from django_celery_beat.admin import PeriodicTaskAdmin

# Отключаем стандартную регистрацию, чтобы заменить на русскую
admin.site.unregister(PeriodicTask)


class PeriodicTaskForm(forms.ModelForm):
    """Форма с русскими подписями полей. Только Cron-расписание."""

    class Meta:
        model = PeriodicTask
        # Исключаем интервалы, астрономические события и «по времени»
        exclude = ("interval", "solar", "clocked")
        labels = {
            "name": "Название",
            "task": "Задача",
            "crontab": "Cron-расписание",
            "args": "Аргументы",
            "kwargs": "Ключевые аргументы",
            "queue": "Очередь",
            "exchange": "Обменник",
            "routing_key": "Ключ маршрутизации",
            "headers": "Заголовки",
            "priority": "Приоритет",
            "expires": "Истекает",
            "expire_seconds": "Время жизни (сек)",
            "one_off": "Одноразовая",
            "start_time": "Время старта",
            "enabled": "Включена",
            "last_run_at": "Последний запуск",
            "total_run_count": "Всего запусков",
            "date_changed": "Изменено",
            "description": "Описание",
        }


@admin.register(PeriodicTask)
class PeriodicTaskRuAdmin(PeriodicTaskAdmin):
    """Руссификация админки периодических задач"""

    form = PeriodicTaskForm

    list_display = (
        "name",
        "enabled",
        "crontab",
        "start_time",
        "last_run_at",
        "one_off",
    )

    fieldsets = (
        (
            None,
            {
                "fields": (
                    "name",
                    "task",
                    "enabled",
                    "description",
                ),
                "classes": ("extrapretty", "wide"),
            },
        ),
        (
            "Расписание",
            {
                "fields": ("crontab", "start_time", "last_run_at", "one_off"),
                "classes": ("extrapretty", "wide"),
            },
        ),
        (
            "Аргументы",
            {
                "fields": ("args", "kwargs"),
                "classes": ("extrapretty", "wide", "collapse", "in"),
            },
        ),
        (
            "Параметры выполнения",
            {
                "fields": (
                    "expires",
                    "expire_seconds",
                    "queue",
                    "exchange",
                    "routing_key",
                    "priority",
                    "headers",
                ),
                "classes": ("extrapretty", "wide", "collapse", "in"),
            },
        ),
    )
