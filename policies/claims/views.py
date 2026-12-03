from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated, SAFE_METHODS
from rest_framework.response import Response
from rest_framework.status import HTTP_200_OK, HTTP_400_BAD_REQUEST, HTTP_403_FORBIDDEN, HTTP_201_CREATED
from rest_framework.decorators import action
from rest_framework.generics import RetrieveUpdateAPIView, CreateAPIView

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.shortcuts import get_object_or_404

from policies.models import Claim, ClaimApproval, ClaimComment, Policy
from policies.claims.models import ClaimView
from policies.claims.serializers import ClaimSerializer, ClaimApprovalSerializer, ClaimEvidenceSerializer, FullClaimSerializer, ClaimViewSerializer, ClaimCommentSerializer
from policies.claims.permissions import InClaimPod, InClaimApprovalPod, IsNotClaimant, IsCommentOwner, IsClaimantOrReadOnly
from policies.claims.approvals import conditionally_create_claim_approvals, conditionally_approve_claim
from policies.permissions import IsPolicyMember, get_url_policy


class ClaimContextMixin:
    """For routes nested under /policies/<policy_pk>/claims/<claim_pk>/."""

    def get_url_claim(self):
        if not hasattr(self, "_url_claim"):
            self._url_claim = get_object_or_404(
                Claim, pk=self.kwargs["claim_pk"], policy=get_url_policy(self)
            )
        return self._url_claim


class ClaimViewSet(ModelViewSet):
    serializer_class = ClaimSerializer
    permission_classes = [IsAuthenticated & InClaimPod & IsClaimantOrReadOnly]

    def get_queryset(self):
        return Claim.objects.filter(policy=get_url_policy(self))

    def get_serializer_class(self):
        if self.request.method in SAFE_METHODS:
            return FullClaimSerializer
        return ClaimSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if "policy_pk" in self.kwargs:
            context["policy"] = get_url_policy(self)
        return context

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        # return a more full claim object, complete with evidence
        return Response(FullClaimSerializer(serializer.instance).data, status=HTTP_201_CREATED, headers=headers)


    def perform_create(self, serializer):
        claim = serializer.save(policy=get_url_policy(self))
        conditionally_create_claim_approvals(claim)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated & InClaimPod])
    def payout(self, request, policy_pk=None, pk=None):
        # a route that only the escrow agent can call
        # pays out the claim (and deducts from the policy reserves)
        # also maybe sends an email in the future
        claim = self.get_object()
        policy: Policy = claim.policy

        if policy.escrow_manager != request.user:
            return Response(
                {"error": "Only the escrow manager can payout claims"},
                status=HTTP_403_FORBIDDEN,
            )

        with transaction.atomic():
            # lock the claim row so concurrent payout requests can't both pay it
            claim = Claim.objects.select_for_update().get(pk=claim.pk)
            if claim.paid_on:
                return Response(
                    {"error": "This claim has already been paid out"},
                    status=HTTP_400_BAD_REQUEST,
                )
            if claim.is_claim_invalid:
                return Response(
                    {"error": "This claim has been marked invalid and cannot be paid out"},
                    status=HTTP_400_BAD_REQUEST,
                )
            if not claim.is_approved():
                return Response(data={"message": "Claim not approved, cannot pay out"}, status=HTTP_400_BAD_REQUEST)

            # F() so a premium credited concurrently isn't overwritten by a stale balance
            Policy.objects.filter(pk=policy.pk).update(
                pool_balance=F("pool_balance") - claim.amount
            )
            claim.paid_on = timezone.now()
            claim.save(update_fields=["paid_on", "updated_at"])

        return Response(data={"message": "Claim paid out", "claim": ClaimSerializer(claim).data}, status=HTTP_200_OK)


class ClaimApprovalViewSet(RetrieveUpdateAPIView):
    # No DELETE: removing a ballot changes the denominator of the vote tally.
    serializer_class = ClaimApprovalSerializer
    permission_classes = [IsAuthenticated & InClaimApprovalPod & IsNotClaimant]

    def get_queryset(self):
        return ClaimApproval.objects.filter(
            approver=self.request.user, claim_id=self.kwargs["claim_pk"]
        )

    def perform_update(self, serializer):
        extra = {}
        if "approved" in serializer.validated_data:
            extra["approved_on"] = timezone.now()
        approval = serializer.save(**extra)
        claim = approval.claim

        conditionally_approve_claim(claim)

class ClaimEvidenceAPIView(CreateAPIView):
    '''
        Frontend workflow necessitates that we create image assets for the claim before we can create the claim itself

        Clients will create images first (which is linked to the photo upload) and then attach them to the claim
    '''
    serializer_class = ClaimEvidenceSerializer
    permission_classes = [IsAuthenticated & InClaimPod]

    def perform_create(self, serializer):
        return serializer.save(policy=get_url_policy(self), owner=self.request.user)

class ClaimCommentsViewSet(ClaimContextMixin, ModelViewSet):

    permission_classes = [IsAuthenticated & IsPolicyMember & IsCommentOwner]
    serializer_class = ClaimCommentSerializer

    def perform_create(self, serializer):
        return serializer.save(claim=self.get_url_claim(), commenter=self.request.user)

    def get_queryset(self):
        return ClaimComment.objects.filter(claim=self.get_url_claim())


class ClaimViewModelViewSet(ClaimContextMixin, ModelViewSet):
    # view records are an audit trail: they can be created and read, not edited or deleted
    http_method_names = ["get", "post", "head", "options"]
    serializer_class = ClaimViewSerializer
    permission_classes = [IsAuthenticated & IsPolicyMember]

    def get_queryset(self):
        return ClaimView.objects.filter(claim=self.get_url_claim())

    def perform_create(self, serializer):
        serializer.save(claim=self.get_url_claim(), viewer=self.request.user)
