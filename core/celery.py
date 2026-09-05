"""
Настройка Celery для фоновых задач и периодических заданий
"""

import os
from celery import Celery

# Задаём настройки Django по умолчанию
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")

# Создаём экземпляр Celery
app = Celery("invtech")

# Загружаем настройки из Django settings (префикс CELERY_)
app.config_from_object("django.conf:settings", namespace="CELERY")

# Автоматически находим задачи в приложениях (tasks.py)
app.autodiscover_tasks()


@app.task(bind=True)
def debug_task(self):
    """Отладочная задача"""
    print(f"Request: {self.request!r}")
