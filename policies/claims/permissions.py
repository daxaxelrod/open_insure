from rest_framework.permissions import BasePermission, SAFE_METHODS

from policies.models import Claim, ClaimApproval, ClaimComment
from policies.permissions import IsPolicyMember, is_pod_member


class InClaimPod(IsPolicyMember):
    """Member of the policy in the URL (404 if it doesn't exist) and of the object's policy."""

    def has_object_permission(self, request, view, obj: Claim):
        return is_pod_member(request.user, obj.policy.pod)


class IsClaimantOrReadOnly(BasePermission):
    """Only the claimant may edit or withdraw their claim; other members can read it."""

    def has_object_permission(self, request, view, obj: Claim):
        return request.method in SAFE_METHODS or obj.claimant_id == request.user.id


class InClaimApprovalPod(BasePermission):
    def has_object_permission(self, request, view, obj: ClaimApproval):
        return is_pod_member(request.user, obj.claim.policy.pod)


class IsNotClaimant(BasePermission):
    def has_object_permission(self, request, view, obj: ClaimApproval):
        return obj.claim.claimant_id != request.user.id


class IsCommentOwner(BasePermission):
    """Anyone allowed by the other permissions can read; only the author can edit/delete."""

    def has_object_permission(self, request, view, obj: ClaimComment):
        return request.method in SAFE_METHODS or obj.commenter_id == request.user.id
