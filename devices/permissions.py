from rest_framework.permissions import BasePermission


class IsAdminUser(BasePermission):
    """Админ"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_admin


class IsAdminOrMOL(BasePermission):
    """МОЛ и Админ"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.user.is_admin or request.user.is_mol
        )


class IsMOLUser(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_mol


class IsAdminOrMOLOrOwner(BasePermission):
    """Редактирование для МОЛа и Админа,
    пользователь видит только свое оборудование"""

    def has_permission(self, request, view):
        return request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        if request.user.is_admin or request.user.is_mol:
            return True
        return obj.assigned_to == request.user


class CanAssignedDevice(BasePermission):
    """Права на выдачу только МОЛ"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_mol


class CanChangeStatus(BasePermission):
    """Права на смену статуса"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.user.is_admin or request.user.is_mol
        )


class CanCreateDevice(BasePermission):
    """Создание оборудования, только Админ"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_admin


class DeleteDevice(BasePermission):
    """Запрет на удаление всем"""

    def has_permission(self, request, view):
        return False
