from asyncio import Future
from functools import partial
from pickle import FALSE

from django.core.serializers import serialize
from rest_framework import viewsets,permissions, status
from  rest_framework.decorators import action
from rest_framework.response import Response
from django.contrib.auth import get_user_model
from .serializers import UserSerializer
from notificationapp.services import notify_new_user


User = get_user_model()


class UserViewSet(viewsets.ModelViewSet):
    """Управление пользователями"""
    queryset = User.objects.all().order_by("first_name", "last_name")
    serializer_class = UserSerializer

    def get_permissions(self):
        if self.action == "profile":
            return [permissions.IsAdminUser()]
        return [permissions.IsAuthenticated()]

    def create(self, request, *args, **kwargs):
        """Создание пользователя с уведомлением администраторов"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        # Уведомляем всех администраторов о новом пользователе
        admins = User.objects.filter(is_admin=True)
        for admin in admins:
            notify_new_user(admin, user)

        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    @action(detail=False, methods=["get", "patch"], url_path="profile")
    def profile(self, request):
        user = request.user

        if request.method == "PATCH":
            serializer = self.get_serializer(user, data=request.data, partial=True)
            serializer.is_valid(raise_exception = True)
            serializer.save()
            return Response(serializer.data)

        serializer = self.get_serializer(user)
        return Response(serializer.data)
    

# Create your views here.
