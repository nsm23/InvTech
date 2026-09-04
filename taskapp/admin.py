"""
Админка приложения фоновых задач
"""
from django.contrib import admin


# Периодические задачи управляются через django-celery-beat
# (модели CrontabSchedule, IntervalSchedule, PeriodicTask)
# Регистрировать тут нечего — они уже в админке celery
