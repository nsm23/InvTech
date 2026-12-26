"""
Views для уведомлений
"""

from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone

from .models import Notification, NotificationSettings
from .serializers import (
    NotificationSerializer,
    NotificationListSerializer,
    NotificationSettingsSerializer,
)


class NotificationViewSet(viewsets.ModelViewSet):
    """Работа с уведомлениями"""

    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Фильтруем для текущего пользователя"""
        return Notification.objects.filter(recipient=self.request.user).select_related(
            "recipient"
        )

    def get_serializer_class(self):
        if self.action == "list":
            return NotificationListSerializer
        return NotificationSerializer

    def list(self, request, *args, **kwargs):
        """Список  с пагинацией"""
        queryset = self.get_queryset()
        # Отдельный счётчик непрочитанных
        unread_count = queryset.filter(is_read=False).count()

        # Пагинация
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(
                {
                    "notifications": serializer.data,
                    "unread_count": unread_count,
                    "total_count": queryset.count(),
                }
            )

        serializer = self.get_serializer(queryset, many=True)
        return Response(
            {
                "notifications": serializer.data,
                "unread_count": unread_count,
                "total_count": queryset.count(),
            }
        )

    @action(detail=False, methods=["get"])
    def unread(self, request):
        """Получить только непрочитанные уведомления"""
        notifications = self.get_queryset().filter(is_read=False)[:20]
        serializer = self.get_serializer(notifications, many=True)
        return Response(
            {"notifications": serializer.data, "count": notifications.count()}
        )

    @action(detail=False, methods=["get"])
    def unread_count(self, request):
        """Количество непрочитанных"""
        count = self.get_queryset().filter(is_read=False).count()
        return Response({"unread_count": count})

    @action(detail=True, methods=["post"])
    def mark_read(self, request, pk=None):
        """Отметить уведомление как прочитанное"""
        notification = self.get_object()
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save()
        return Response(NotificationSerializer(notification).data)

    @action(detail=False, methods=["post"])
    def mark_all_read(self, request):
        """Отметить все уведомления как прочитанные"""
        updated = (
            self.get_queryset()
            .filter(is_read=False)
            .update(is_read=True, read_at=timezone.now())
        )
        return Response({"updated_count": updated})

    @action(detail=False, methods=["delete"])
    def clear(self, request):
        """Очистить все прочитанные уведомления"""
        deleted, _ = self.get_queryset().filter(is_read=True).delete()
        return Response({"deleted_count": deleted})


class NotificationSettingsViewSet(viewsets.ModelViewSet):
    """Настройки уведомлений"""

    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSettingsSerializer

    def get_queryset(self):
        return NotificationSettings.objects.filter(user=self.request.user)

    def get_object(self):
        """Получить или создать настройки для пользователя"""
        obj, _ = NotificationSettings.objects.get_or_create(
            user=self.request.user)
        return obj

    def list(self, request):
        """Получить настройки"""
        return Response(self.get_serializer(self.get_object()).data)

    def retrieve(self, request, pk=None):
        """Получить настройки"""
        return Response(self.get_serializer(self.get_object()).data)

    def update(self, request, *args, **kwargs):
        """Обновить настройки"""
        instance = self.get_object()
        serializer = self.get_serializer(
            instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def partial_update(self, request, *args, **kwargs):
        return self.update(request, *args, **kwargs)
