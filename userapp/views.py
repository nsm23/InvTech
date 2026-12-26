from rest_framework import viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import User
from .serializers import UserSerializer


class UserViewSet(viewsets.GenericViewSet):
    """Доступ к профилям пользователей.

    Через API доступны только:
      - GET/PATCH /api/users/me/            — свой профиль (авторизованный)
      - GET/PATCH /api/users/<tab_number>/  — профиль по табельному номеру (админ)

    Создание, удаление и список пользователей через API недоступны:
    пользователей создаёт только админ через админку Django.
    """

    serializer_class = UserSerializer
    lookup_field = "tab_number"
    queryset = User.objects.all()

    def get_permissions(self):
        if self.action in ("me", "lookup", "change_password", "my_stats"):
            return [permissions.IsAuthenticated()]
        # Всё остальное (чужой профиль по табельному номеру) — только админ
        return [permissions.IsAdminUser()]

    @action(detail=False, methods=["post"])
    def change_password(self, request):
        """Смена своего пароля: текущий + новый + подтверждение."""
        from django.utils import timezone

        old = request.data.get("old_password", "")
        new = request.data.get("new_password", "")
        confirm = request.data.get("confirm_password", "")

        if not request.user.check_password(old):
            return Response({"error": "Текущий пароль неверный"}, status=400)
        from .models import password_strength_error
        strength_error = password_strength_error(new)
        if strength_error:
            return Response({"error": strength_error}, status=400)
        if new != confirm:
            return Response({"error": "Пароли не совпадают"}, status=400)
        if new == old:
            return Response({"error": "Новый пароль должен отличаться от текущего"}, status=400)

        request.user.set_password(new)
        request.user.password_changed_at = timezone.now()
        request.user.save(update_fields=["password", "password_changed_at"])
        return Response({"status": "password changed"})

    @action(detail=False, methods=["get"])
    def my_stats(self, request):
        """Сводка по текущему пользователю для страницы профиля."""
        from devices.models import Device
        from docapp.models import Document, DocumentSigner

        user = request.user
        return Response({
            "devices_mol": Device.objects.filter(mol=user, is_active=True).count(),
            "devices_assigned": Device.objects.filter(assigned_to__user=user, is_active=True).count(),
            "documents_created": Document.objects.filter(created_by=user).count(),
            "documents_signed": DocumentSigner.objects.filter(user=user, signed_at__isnull=False).count(),
            "documents_pending": DocumentSigner.objects.filter(user=user, signed_at__isnull=True).count(),
        })

    @action(detail=False, methods=["get"])
    def lookup(self, request):
        """
        Лёгкий поиск пользователя по табельному номеру (для выбора в комиссиях).
        GET /api/users/lookup/?tab_number=00000123
        Возвращает только: id, full_name, tab_number, position, department.
        """
        tab_number = request.query_params.get("tab_number", "").strip()
        if not tab_number:
            return Response({"error": "Укажите табельный номер"}, status=400)
        user = User.objects.filter(
            tab_number=tab_number, is_active=True).first()
        if not user:
            return Response({"error": f"Сотрудник с табельным {tab_number} не найден"}, status=404)
        return Response({
            "id": user.id,
            "full_name": user.get_full_name() or user.username,
            "tab_number": user.tab_number,
            "position": user.position,
            "department": user.department,
        })

    @action(detail=False, methods=["get", "patch"])
    def me(self, request):
        """Свой профиль: чтение и обновление."""
        user = request.user
        if request.method == "PATCH":
            serializer = self.get_serializer(
                user, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
        else:
            serializer = self.get_serializer(user)
        return Response(serializer.data)

    def retrieve(self, request, *args, **kwargs):
        """Профиль по табельному номеру (только админ)."""
        user = self.get_object()
        serializer = self.get_serializer(user)
        return Response(serializer.data)

    def update(self, request, *args, **kwargs):
        """Обновление профиля по табельному номеру (только админ)."""
        user = self.get_object()
        serializer = self.get_serializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def partial_update(self, request, *args, **kwargs):
        """PATCH по табельному номеру — переиспользует update()."""
        return self.update(request, *args, **kwargs)
