"""
Permissions для инвентаризации.
"""
from rest_framework.permissions import BasePermission


class IsAuditorOrAdmin(BasePermission):
    """Write-действия инвентаризации — только AUDITOR или ADMIN"""

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        return (
            user.has_role('ADMIN') or user.has_role('AUDITOR')
            or user.is_superuser or user.is_staff
        )


class IsVerifierOrAbove(BasePermission):
    """Проверка самоинвентаризации — VERIFIER, AUDITOR, ADMIN"""

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        return (
            user.has_role('VERIFIER') or user.has_role(
                'AUDITOR') or user.has_role('ADMIN')
            or user.is_superuser or user.is_staff
        )
