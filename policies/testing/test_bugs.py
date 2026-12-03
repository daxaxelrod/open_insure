"""Regression tests for correctness bugs found in the policies audit."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from dateutil.relativedelta import relativedelta
from rest_framework.test import APIClient

from pods.models import Pod, User
from policies.claims.models import ClaimView
from policies.models import Claim, ClaimApproval, Policy, Premium
from policies.renewals.models import Renewal
from policies.testing.helpers import create_paid_claim_for_user, create_test_policy
from policies.utils import unique_code_generator


def make_user(name):
    return User.objects.create_user(
        f"{name}@example.com", password="password", email=f"{name}@example.com"
    )


class PoliciesBugsTestCase(TestCase):
    def setUp(self):
        self.creator = make_user("creator")
        self.member = make_user("member")
        self.pod = Pod.objects.create(name="Pod", creator=self.creator)
        self.pod.members.add(self.member)
        _, self.policy = create_test_policy(self.pod)
        self.client = APIClient()
        self.client.force_authenticate(self.creator)

    # ---- premiums -------------------------------------------------------

    def premium_url(self, premium):
        return f"/api/v1/policies/{self.policy.id}/premiums/{premium.id}/"

    def test_marking_premium_paid_twice_only_credits_pool_once(self):
        premium = Premium.objects.filter(policy=self.policy).first()
        for _ in range(2):
            response = self.client.patch(self.premium_url(premium), {"paid": True}, format="json")
            self.assertEqual(response.status_code, 200)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.pool_balance, premium.amount)

    def test_unmarking_unpaid_premium_does_not_debit_pool(self):
        premium = Premium.objects.filter(policy=self.policy).first()
        self.client.patch(self.premium_url(premium), {"paid": False}, format="json")
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.pool_balance, 0)

    def test_unmarking_premium_clears_paid_metadata(self):
        premium = Premium.objects.filter(policy=self.policy).first()
        self.client.patch(self.premium_url(premium), {"paid": True}, format="json")
        self.client.patch(self.premium_url(premium), {"paid": False}, format="json")
        premium.refresh_from_db()
        self.assertFalse(premium.paid)
        self.assertIsNone(premium.paid_date)
        self.assertIsNone(premium.marked_paid_by)

    def test_premium_patch_without_paid_is_not_a_500(self):
        premium = Premium.objects.filter(policy=self.policy).first()
        response = self.client.patch(self.premium_url(premium), {}, format="json")
        self.assertEqual(response.status_code, 200)

    # ---- claim payout ---------------------------------------------------

    def payout(self, claim):
        return self.client.post(
            f"/api/v1/policies/{self.policy.id}/claims/{claim.id}/payout/"
        )

    def test_invalid_claim_cannot_be_paid_out(self):
        claim = create_paid_claim_for_user(self.member, self.policy, 500)
        claim.paid_on = None
        claim.is_claim_invalid = True
        claim.save()
        self.policy.pool_balance = 1000
        self.policy.save()

        response = self.payout(claim)

        self.assertEqual(response.status_code, 400)
        claim.refresh_from_db()
        self.policy.refresh_from_db()
        self.assertIsNone(claim.paid_on)
        self.assertEqual(self.policy.pool_balance, 1000)

    def test_payout_twice_only_debits_once(self):
        claim = create_paid_claim_for_user(self.member, self.policy, 500)
        claim.paid_on = None
        claim.save()
        self.policy.pool_balance = 1000
        self.policy.save()

        self.assertEqual(self.payout(claim).status_code, 200)
        self.assertEqual(self.payout(claim).status_code, 400)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.pool_balance, 500)

    def test_payout_does_not_clobber_concurrent_pool_balance_changes(self):
        # pool_balance must be updated with F() rather than read-modify-write of a
        # stale in-memory copy: simulate a premium landing after the claim's
        # policy was loaded.
        claim = create_paid_claim_for_user(self.member, self.policy, 500)
        claim.paid_on = None
        claim.save()
        self.policy.pool_balance = 1000
        self.policy.save()

        original_is_approved = Claim.is_approved

        landed = []

        def is_approved_and_premium_lands(claim_self):
            if not landed:  # a 590 premium is credited exactly once, mid-request
                landed.append(True)
                Policy.objects.filter(pk=self.policy.pk).update(pool_balance=1590)
            return original_is_approved(claim_self)

        from unittest.mock import patch

        with patch.object(Claim, "is_approved", is_approved_and_premium_lands):
            self.assertEqual(self.payout(claim).status_code, 200)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.pool_balance, 1090)

    # ---- approvals ------------------------------------------------------

    def test_approved_on_records_first_approval_instant(self):
        claim = Claim.objects.create(
            policy=self.policy, claimant=self.creator, title="t", description="d", amount=100
        )
        ballot = ClaimApproval.objects.create(claim=claim, approver=self.member)
        url = f"/api/v1/claims/{claim.id}/approvals/{ballot.id}/"
        self.client.force_authenticate(self.member)

        self.client.patch(url, {"approved": True}, format="json")
        claim.refresh_from_db()
        first = claim.approved_on
        self.assertIsNotNone(first)

        self.client.patch(url, {"comment": "still yes"}, format="json")
        claim.refresh_from_db()
        self.assertEqual(claim.approved_on, first)

    # ---- policy list ----------------------------------------------------

    def test_where_member_false_returns_public_policies_user_is_not_in(self):
        outsider = make_user("outsider")
        other_pod = Pod.objects.create(name="Other", creator=outsider)
        _, other_policy = create_test_policy(other_pod)  # public
        private_pod = Pod.objects.create(name="Private", creator=outsider)
        _, private_policy = create_test_policy(private_pod)
        private_policy.is_public = False
        private_policy.save()

        response = self.client.get("/api/v1/policies/?where_member=false")
        ids = [p["id"] for p in response.json()["results"]]
        self.assertIn(other_policy.id, ids)
        self.assertNotIn(self.policy.id, ids)
        self.assertNotIn(private_policy.id, ids)

        response = self.client.get("/api/v1/policies/?where_member=true")
        ids = [p["id"] for p in response.json()["results"]]
        self.assertEqual(ids, [self.policy.id])

    # ---- renewals -------------------------------------------------------

    def renew(self, months):
        return self.client.post(
            f"/api/v1/policies/{self.policy.id}/renewals/",
            {"months_extension": months},
            format="json",
        )

    def test_renewal_months_extension_must_be_positive(self):
        self.policy.coverage_start_date = timezone.now() - relativedelta(months=11)
        self.policy.save()
        self.assertEqual(self.renew(0).status_code, 400)
        self.assertEqual(self.renew(-6).status_code, 400)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.coverage_duration, 12)
        self.assertFalse(Renewal.objects.exists())

    def test_renewal_of_unstarted_policy_is_400_not_500(self):
        self.policy.coverage_start_date = None
        self.policy.save()
        self.assertEqual(self.renew(3).status_code, 400)

    # ---- misc -----------------------------------------------------------

    def test_claim_view_str(self):
        claim = Claim.objects.create(
            policy=self.policy, claimant=self.member, title="t", description="d", amount=100
        )
        view = ClaimView.objects.create(claim=claim, viewer=self.creator)
        self.assertIn("t", str(view))

    def test_unique_code_generator_retries_with_same_arguments(self):
        from unittest.mock import patch

        codes = iter(["taken", "fresh"])
        Policy.objects.filter(pk=self.policy.pk).update(pool_address="taken")
        with patch("policies.utils.random_string_generator", lambda size: next(codes)):
            code = unique_code_generator(self.policy, "pool_address")
        self.assertEqual(code, "fresh")
