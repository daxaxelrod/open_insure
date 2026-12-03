from django.shortcuts import get_object_or_404
from rest_framework.permissions import BasePermission, SAFE_METHODS

from policies.models import Policy, PolicyRiskSettings

from policies.risk.models import PropertyImage


def is_pod_member(user, pod) -> bool:
    """Single membership query instead of loading every member of the pod."""
    return bool(
        user and user.is_authenticated and pod.members.filter(pk=user.pk).exists()
    )


def get_url_policy(view) -> Policy:
    """
    The policy named by the nested route (``policy_pk`` by default, override with
    ``policy_url_kwarg`` on the view). Cached on the view so permissions,
    querysets and perform_create share a single lookup. 404s if it doesn't exist.
    """
    if not hasattr(view, "_url_policy"):
        kwarg = getattr(view, "policy_url_kwarg", "policy_pk")
        view._url_policy = get_object_or_404(
            Policy.objects.select_related("pod"), pk=view.kwargs[kwarg]
        )
    return view._url_policy


class IsPolicyMember(BasePermission):
    """The requester must be a member of the pod that owns the policy in the URL."""

    def has_permission(self, request, view):
        return is_pod_member(request.user, get_url_policy(view).pod)


class CanAccessPolicy(BasePermission):
    """
    The policy in the URL is public, or the requester is a member of its pod.
    Mirrors the visibility rules of the policy list endpoint.
    """

    def has_permission(self, request, view):
        policy = get_url_policy(view)
        return policy.is_public or is_pod_member(request.user, policy.pod)


class IsPolicyMemberOrPublicReadOnly(BasePermission):
    """Reads allowed on public policies; everything else requires membership."""

    def has_permission(self, request, view):
        policy = get_url_policy(view)
        if request.method in SAFE_METHODS and policy.is_public:
            return True
        return is_pod_member(request.user, policy.pod)


class InRiskSettingsPolicyPod(BasePermission):
    def has_object_permission(self, request, view, obj: PolicyRiskSettings):
        return is_pod_member(request.user, obj.policy.pod)


class InPolicyPod(BasePermission):
    """
    Object permission for Policy. Members can read and edit; only the pod
    creator can delete the policy (deleting cascades every premium and claim).
    """

    def has_object_permission(self, request, view, obj: Policy):
        if request.method == "DELETE":
            return obj.pod.creator_id == request.user.id
        return is_pod_member(request.user, obj.pod)


class IsPhotoOwner(BasePermission):
    def has_object_permission(self, request, view, obj: PropertyImage):
        return request.user and obj.owner == request.user
