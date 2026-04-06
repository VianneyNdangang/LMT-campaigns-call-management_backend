from rest_framework.permissions import BasePermission
from user.constants import ROLE_ADMIN, ROLE_MANAGER, ROLE_USER


class IsAdminUser(BasePermission):
    """Autorise uniquement les administrateurs."""
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.role == ROLE_ADMIN
        )

class IsAdminOrManager(BasePermission):
    """Autorise les administrateurs et les managers."""
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.role in [ROLE_ADMIN, ROLE_MANAGER]
        )


class IsOwnerOrAdminOrManager(BasePermission):
    """Autorise le propriétaire, les administrateurs et les managers."""
    def has_object_permission(self, request, view, obj):
        return (
            request.user and 
            request.user.is_authenticated and 
            (obj == request.user or request.user.role in [ROLE_ADMIN, ROLE_MANAGER])
        )


class IsUser(BasePermission):
    """Autorise uniquement les utilisateurs simples."""
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.role == ROLE_USER
        )
