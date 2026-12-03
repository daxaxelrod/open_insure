from rest_framework.permissions import BasePermission, SAFE_METHODS

from policies.models import Risk


class IsRiskOwner(BasePermission):
    def has_object_permission(self, request, view, obj: Risk):
        return bool(request.user) and obj.user_id == request.user.id


class IsRiskOwnerOrReadOnly(IsRiskOwner):
    def has_object_permission(self, request, view, obj: Risk):
        return request.method in SAFE_METHODS or super().has_object_permission(
            request, view, obj
        )
