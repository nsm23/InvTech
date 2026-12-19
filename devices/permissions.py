"""
Permissions для devices app.

Используют поле User.role для проверки прав доступа.
Для обратной совместимости также проверяют устаревшие is_admin/is_mol.
"""
from rest_framework.permissions import BasePermission


def _is_admin(user) -> bool:
    """Проверка админских прав (role + fallback на is_admin)"""
    if hasattr(user, "role"):
        return user.role == user.Role.ADMIN
    return getattr(user, "is_admin", False)


def _is_mol(user) -> bool:
    """Проверка МОЛ (role + fallback на is_mol)"""
    if hasattr(user, "role"):
        return user.role == user.Role.MOL
    return getattr(user, "is_mol", False)


def _is_observer(user) -> bool:
    """Проверка наблюдателя"""
    if hasattr(user, "role"):
        return user.role == user.Role.OBSERVER
    return False


def _is_inspector(user) -> bool:
    """Проверка проверяющего"""
    if hasattr(user, "role"):
        return user.role == user.Role.INSPECTOR
    return False


class IsAdminUser(BasePermission):
    """Только администратор"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and _is_admin(request.user)


class IsAdminOrMOL(BasePermission):
    """Администратор или МОЛ"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            _is_admin(request.user) or _is_mol(request.user)
        )


class IsMOLUser(BasePermission):
    """Только МОЛ"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and _is_mol(request.user)


class IsAdminOrMOLOrOwner(BasePermission):
    """
    Админ/МОЛ — полный доступ.
    Обычный пользователь — только своё оборудование.
    Наблюдатель — только просмотр.
    """

    def has_permission(self, request, view):
        return request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        if _is_admin(request.user) or _is_mol(request.user):
            return True
        # Наблюдатель — только безопасные методы
        if _is_observer(request.user):
            return request.method in ("GET", "HEAD", "OPTIONS")
        # Владелец — только просмотр
        return obj.assigned_to == request.user and request.method in ("GET", "HEAD", "OPTIONS")


class CanAssignDevice(BasePermission):
    """Выдача оборудования — только МОЛ или админ"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            _is_admin(request.user) or _is_mol(request.user)
        )


class CanChangeStatus(BasePermission):
    """Смена статуса — админ или МОЛ"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            _is_admin(request.user) or _is_mol(request.user)
        )


class CanCreateDevice(BasePermission):
    """Создание оборудования — только админ"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and _is_admin(request.user)


class DeleteDevice(BasePermission):
    """Удаление запрещено всем"""

    def has_permission(self, request, view):
        return False


class IsInspectorOrAbove(BasePermission):
    """Проверяющий, МОЛ или админ — доступ к инвентаризации"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            _is_admin(request.user)
            or _is_mol(request.user)
            or _is_inspector(request.user)
        )


class ReadOnly(BasePermission):
    """Только чтение (для наблюдателей)"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.method in ("GET", "HEAD", "OPTIONS")
