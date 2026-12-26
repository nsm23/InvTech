"""
Кастомизация админки Django.

Скрываем из админки django-celery-beat неиспользуемые типы расписаний:
интервалы, события Солнца и «запланированные» — оставляем только
периодические задачи и расписания cron (crontab).
"""

from django.contrib import admin


def hide_beat_schedule_types():
    """Скрыть неиспользуемые типы расписаний django-celery-beat."""
    try:
        from django_celery_beat.models import IntervalSchedule, SolarSchedule, ClockedSchedule
        from django_celery_beat.admin import IntervalScheduleAdmin, SolarScheduleAdmin, ClockedScheduleAdmin
    except ImportError:
        # django-celery-beat не установлен или модели изменились — нечего скрывать
        return

    for model, model_admin in (
        (IntervalSchedule, IntervalScheduleAdmin),
        (SolarSchedule, SolarScheduleAdmin),
        (ClockedSchedule, ClockedScheduleAdmin),
    ):
        try:
            admin.site.unregister(model)
        except admin.sites.NotRegistered:
            pass


hide_beat_schedule_types()
