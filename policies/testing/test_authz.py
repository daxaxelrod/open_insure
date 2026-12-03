"""
Authorization / mass-assignment regression tests for the policies app.

Each test pins down a hole that existed before the audit: a user acting on
objects that belong to another policy, another member, or fields that only the
server should write.
"""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from dateutil.relativedelta import relativedelta
from rest_framework.test import APIClient

from pods.models import Pod, User
from policies.claims.models import ClaimView
from policies.models import (
    Claim,
    ClaimApproval,
    ClaimComment,
    ClaimEvidence,
    Policy,
    Premium,
    Risk,
)
from policies.renewals.models import Renewal
from policies.risk.models import PhoneRisk, PropertyImage
from policies.testing.helpers import (
    create_test_policy,
    create_test_user_risk_for_policy,
    prepay_all_premiums_for_user,
)

SMALL_GIF = (
    b"\x47\x49\x46\x38\x39\x61\x01\x00\x01\x00\x00\x00\x00\x21\xf9\x04"
    b"\x01\x0a\x00\x01\x00\x2c\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02"
    b"\x02\x4c\x01\x00\x3b"
)


def make_user(name):
    return User.objects.create_user(
        f"{name}@example.com", password="password", email=f"{name}@example.com"
    )


class PoliciesAuthzTestCase(TestCase):
    def setUp(self):
        self.creator = make_user("creator")
        self.member = make_user("member")
        self.member_2 = make_user("member2")
        self.outsider = make_user("outsider")

        self.pod = Pod.objects.create(name="Pod A", creator=self.creator)
        self.pod.members.add(self.member, self.member_2)
        _, self.policy = create_test_policy(self.pod)
        self.policy.is_public = False
        self.policy.save()

        # a second, unrelated policy run by the outsider
        self.other_pod = Pod.objects.create(name="Pod B", creator=self.outsider)
        _, self.other_policy = create_test_policy(self.other_pod)
        self.other_policy.is_public = False
        self.other_policy.save()

        self.client = APIClient()

    def as_user(self, user):
        self.client.force_authenticate(user)
        return self.client

    def make_claim(self, policy, claimant, amount=1000, title="Broken phone"):
        claim = Claim.objects.create(
            policy=policy,
            claimant=claimant,
            title=title,
            description="dropped it",
            amount=amount,
        )
        for voter in policy.pod.members.exclude(id=claimant.id):
            ClaimApproval.objects.create(claim=claim, approver=voter)
        return claim

    def make_evidence(self, policy, owner):
        return ClaimEvidence.objects.create(
            image=SimpleUploadedFile("e.gif", SMALL_GIF, content_type="image/gif"),
            policy=policy,
            owner=owner,
            evidence_type="photo",
        )

    # ---- premiums -------------------------------------------------------

    def test_outsider_cannot_read_or_modify_premium_via_top_level_route(self):
        premium = Premium.objects.filter(policy=self.policy).first()
        client = self.as_user(self.outsider)

        self.assertEqual(client.get(f"/api/v1/premiums/{premium.id}/").status_code, 404)
        self.assertEqual(
            client.patch(
                f"/api/v1/premiums/{premium.id}/", {"paid": True}, format="json"
            ).status_code,
            405,
        )
        self.assertEqual(client.delete(f"/api/v1/premiums/{premium.id}/").status_code, 405)
        self.assertTrue(Premium.objects.filter(id=premium.id, paid=False).exists())

    def test_member_can_read_own_policy_premium_via_top_level_route(self):
        premium = Premium.objects.filter(policy=self.policy).first()
        response = self.as_user(self.member).get(f"/api/v1/premiums/{premium.id}/")
        self.assertEqual(response.status_code, 200)

    def test_outsider_cannot_list_premiums_of_private_policy(self):
        response = self.as_user(self.outsider).get(
            f"/api/v1/policies/{self.policy.id}/premiums/"
        )
        self.assertEqual(response.status_code, 403)

    def test_outsider_can_list_premiums_of_public_policy_but_not_modify(self):
        self.policy.is_public = True
        self.policy.save()
        premium = Premium.objects.filter(policy=self.policy).first()
        client = self.as_user(self.outsider)
        self.assertEqual(
            client.get(f"/api/v1/policies/{self.policy.id}/premiums/").status_code, 200
        )
        response = client.patch(
            f"/api/v1/policies/{self.policy.id}/premiums/{premium.id}/",
            {"paid": True},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_premium_amount_and_payer_are_not_writable(self):
        premium = Premium.objects.filter(policy=self.policy, payer=self.member).first()
        response = self.as_user(self.member).patch(
            f"/api/v1/policies/{self.policy.id}/premiums/{premium.id}/",
            {"paid": True, "amount": 1, "payer": self.creator.id, "policy": self.other_policy.id},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        premium.refresh_from_db()
        self.assertEqual(premium.amount, 590)
        self.assertEqual(premium.payer, self.member)
        self.assertEqual(premium.policy, self.policy)
        self.assertTrue(premium.paid)

    # ---- policy ---------------------------------------------------------

    def test_member_cannot_set_pool_balance_or_escrow_manager(self):
        response = self.as_user(self.member).patch(
            f"/api/v1/policies/{self.policy.id}/",
            {"pool_balance": 999999, "escrow_manager": self.member.id, "name": "renamed"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.pool_balance, 0)
        self.assertEqual(self.policy.escrow_manager, self.creator)
        self.assertEqual(self.policy.name, "renamed")

    def test_member_cannot_move_policy_to_another_pod(self):
        empty_pod = Pod.objects.create(name="Empty", creator=self.member)
        response = self.as_user(self.member).patch(
            f"/api/v1/policies/{self.policy.id}/", {"pod": empty_pod.id}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.pod, self.pod)

    def test_claim_approval_threshold_must_be_between_1_and_100(self):
        response = self.as_user(self.member).patch(
            f"/api/v1/policies/{self.policy.id}/",
            {"claim_approval_threshold_percentage": 0},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_only_pod_creator_can_delete_policy(self):
        response = self.as_user(self.member).delete(f"/api/v1/policies/{self.policy.id}/")
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Policy.objects.filter(id=self.policy.id).exists())

        response = self.as_user(self.creator).delete(f"/api/v1/policies/{self.policy.id}/")
        self.assertEqual(response.status_code, 204)

    def policy_payload(self, pod_id):
        return {
            "name": "Policy for an existing pod",
            "description": "x",
            "pod": pod_id,
            "coverage_type": "m_property",
            "premium_pool_type": "perpetual_pool",
            "governance_type": "direct_democracy",
            "available_underlying_insured_types": ["cell_phone"],
            "coverage_start_date": (timezone.now() + relativedelta(months=1)).isoformat(),
        }

    def test_cannot_create_policy_on_a_pod_you_are_not_in(self):
        victim_pod = Pod.objects.create(name="Victim", creator=self.member)
        response = self.as_user(self.outsider).post(
            "/api/v1/policies/", self.policy_payload(victim_pod.id), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Policy.objects.filter(pod=victim_pod).exists())

    def test_creating_policy_for_own_existing_pod_saves_it(self):
        # previously the "pod supplied" branch never called serializer.save()
        own_pod = Pod.objects.create(name="Mine", creator=self.outsider)
        response = self.as_user(self.outsider).post(
            "/api/v1/policies/", self.policy_payload(own_pod.id), format="json"
        )
        self.assertEqual(response.status_code, 201)
        policy = Policy.objects.get(pod=own_pod)
        self.assertEqual(policy.escrow_manager, self.outsider)

    # ---- risk settings --------------------------------------------------

    def test_outsider_cannot_read_or_change_risk_settings(self):
        self.policy.coverage_start_date = timezone.now() + relativedelta(months=1)
        self.policy.save()
        client = self.as_user(self.outsider)
        url = f"/api/v1/policies/{self.policy.id}/risk_settings/"
        self.assertEqual(client.get(url).status_code, 403)
        response = client.patch(url, {"conservative_factor": 90}, format="json")
        self.assertEqual(response.status_code, 403)
        self.policy.risk_settings.refresh_from_db()
        self.assertEqual(self.policy.risk_settings.conservative_factor, 0)

    def test_outsider_cannot_compute_hypothetical_premiums(self):
        response = self.as_user(self.outsider).post(
            f"/api/v1/policies/{self.policy.id}/risk_settings/hypothetical/",
            {"conservative_factor": 10},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_missing_risk_settings_is_404(self):
        response = self.as_user(self.member).get("/api/v1/policies/999999/risk_settings/")
        self.assertEqual(response.status_code, 404)

    # ---- risks ----------------------------------------------------------

    def test_member_cannot_modify_or_delete_another_members_risk(self):
        risk = Risk.objects.get(policy=self.policy, user=self.member)
        client = self.as_user(self.member_2)
        url = f"/api/v1/policies/{self.policy.id}/risk/{risk.id}/"
        self.assertEqual(client.patch(url, {"make": "Nokia"}, format="json").status_code, 403)
        self.assertEqual(client.delete(url).status_code, 403)
        self.assertEqual(client.get(url + "quote/").status_code, 403)
        self.assertTrue(Risk.objects.filter(id=risk.id).exists())
        self.assertEqual(risk.content_object.make, "Apple")

    def test_owner_can_update_own_risk(self):
        risk = Risk.objects.get(policy=self.policy, user=self.member)
        response = self.as_user(self.member).patch(
            f"/api/v1/policies/{self.policy.id}/risk/{risk.id}/",
            {"make": "Samsung"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        risk.refresh_from_db()
        self.assertEqual(risk.content_object.make, "Samsung")

    def test_outsider_cannot_read_or_create_risks_on_private_policy(self):
        client = self.as_user(self.outsider)
        url = f"/api/v1/policies/{self.policy.id}/risk/"
        self.assertEqual(client.get(url).status_code, 403)
        self.assertEqual(client.post(url, {}, format="json").status_code, 403)

    def test_non_member_can_create_risk_on_public_policy(self):
        # the quote flow: create a risk before joining
        self.policy.is_public = True
        self.policy.save()
        response = self.as_user(self.outsider).post(
            f"/api/v1/policies/{self.policy.id}/risk/", {}, format="json"
        )
        self.assertEqual(response.status_code, 201)

    def test_risk_cannot_be_pointed_at_someone_elses_property(self):
        victim_risk = Risk.objects.get(policy=self.policy, user=self.member_2)
        risk = Risk.objects.get(policy=self.policy, user=self.member)
        self.as_user(self.member).patch(
            f"/api/v1/policies/{self.policy.id}/risk/{risk.id}/",
            {"object_id": victim_risk.object_id, "value_at_risk": 1},
            format="json",
        )
        risk.refresh_from_db()
        self.assertNotEqual(risk.object_id, victim_risk.object_id)
        self.assertEqual(risk.value_at_risk, 8000)

    def test_risk_photo_owner_cannot_be_reassigned(self):
        risk = Risk.objects.get(policy=self.policy, user=self.member)
        phone: PhoneRisk = risk.content_object
        photo = PropertyImage.objects.create(
            image=SimpleUploadedFile("p.gif", SMALL_GIF, content_type="image/gif"),
            album=phone.album,
            owner=self.member,
        )
        self.as_user(self.member).patch(
            f"/api/v1/media/riskPhoto/{photo.id}", {"owner": self.member_2.id}, format="json"
        )
        photo.refresh_from_db()
        self.assertEqual(photo.owner, self.member)

    # ---- claims ---------------------------------------------------------

    def test_claim_list_is_scoped_to_the_url_policy(self):
        mine = self.make_claim(self.policy, self.member)
        theirs = self.make_claim(self.other_policy, self.outsider)
        response = self.as_user(self.member).get(f"/api/v1/policies/{self.policy.id}/claims/")
        ids = [c["id"] for c in response.json()]
        self.assertIn(mine.id, ids)
        self.assertNotIn(theirs.id, ids)

    def test_claims_on_missing_policy_is_404_not_500(self):
        response = self.as_user(self.member).get("/api/v1/policies/999999/claims/")
        self.assertEqual(response.status_code, 404)

    def test_payload_policy_cannot_bypass_premium_check(self):
        # member hasn't paid premiums on self.policy; naming a different policy in the
        # payload used to make validation run against that policy instead
        Premium.objects.filter(policy=self.other_policy).delete()
        response = self.as_user(self.member).post(
            f"/api/v1/policies/{self.policy.id}/claims/",
            {"title": "t", "description": "d", "amount": 100, "policy": self.other_policy.id, "evidence": []},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Claim.objects.filter(claimant=self.member).exists())

    def test_payload_policy_cannot_bypass_claim_payout_limit(self):
        prepay_all_premiums_for_user(self.member, self.policy)
        self.policy.claim_payout_limit = 500
        self.policy.save()
        response = self.as_user(self.member).post(
            f"/api/v1/policies/{self.policy.id}/claims/",
            {"title": "t", "description": "d", "amount": 100000, "policy": self.other_policy.id, "evidence": []},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_claimant_cannot_change_amount_or_server_fields(self):
        claim = self.make_claim(self.policy, self.member)
        response = self.as_user(self.member).patch(
            f"/api/v1/policies/{self.policy.id}/claims/{claim.id}/",
            {"amount": 999999},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

        self.as_user(self.member).patch(
            f"/api/v1/policies/{self.policy.id}/claims/{claim.id}/",
            {
                "approved_on": timezone.now().isoformat(),
                "is_claim_invalid": True,
                "title": "new title",
            },
            format="json",
        )
        claim.refresh_from_db()
        self.assertEqual(claim.amount, 1000)
        self.assertIsNone(claim.approved_on)
        self.assertFalse(claim.is_claim_invalid)
        self.assertEqual(claim.title, "new title")

    def test_member_cannot_edit_or_delete_another_members_claim(self):
        claim = self.make_claim(self.policy, self.member)
        client = self.as_user(self.member_2)
        url = f"/api/v1/policies/{self.policy.id}/claims/{claim.id}/"
        self.assertEqual(client.patch(url, {"title": "x"}, format="json").status_code, 403)
        self.assertEqual(client.delete(url).status_code, 403)
        self.assertEqual(client.get(url).status_code, 200)
        self.assertTrue(Claim.objects.filter(id=claim.id).exists())

    def test_cannot_attach_another_users_evidence_to_claim(self):
        prepay_all_premiums_for_user(self.member, self.policy)
        stolen = self.make_evidence(self.policy, self.member_2)
        response = self.as_user(self.member).post(
            f"/api/v1/policies/{self.policy.id}/claims/",
            {"title": "t", "description": "d", "amount": 100, "evidence": [stolen.id]},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn("evidence", response.json())
        stolen.refresh_from_db()
        self.assertIsNone(stolen.claim)

    # ---- votes ----------------------------------------------------------

    def test_voter_cannot_reassign_ballot_to_another_claim_or_user(self):
        claim = self.make_claim(self.policy, self.member)
        own_claim = self.make_claim(self.policy, self.member_2, title="mine")
        ballot = ClaimApproval.objects.get(claim=claim, approver=self.member_2)

        response = self.as_user(self.member_2).patch(
            f"/api/v1/claims/{claim.id}/approvals/{ballot.id}/",
            {"approved": True, "claim": own_claim.id, "approver": self.creator.id},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        ballot.refresh_from_db()
        self.assertEqual(ballot.claim, claim)
        self.assertEqual(ballot.approver, self.member_2)
        self.assertTrue(ballot.approved)
        self.assertIsNotNone(ballot.approved_on)

    def test_voter_cannot_delete_ballot(self):
        claim = self.make_claim(self.policy, self.member)
        ballot = ClaimApproval.objects.get(claim=claim, approver=self.member_2)
        response = self.as_user(self.member_2).delete(
            f"/api/v1/claims/{claim.id}/approvals/{ballot.id}/"
        )
        self.assertEqual(response.status_code, 405)
        self.assertTrue(ClaimApproval.objects.filter(id=ballot.id).exists())

    def test_ballot_must_match_claim_in_url(self):
        claim = self.make_claim(self.policy, self.member)
        other_claim = self.make_claim(self.policy, self.creator, title="other")
        ballot = ClaimApproval.objects.get(claim=claim, approver=self.member_2)
        response = self.as_user(self.member_2).get(
            f"/api/v1/claims/{other_claim.id}/approvals/{ballot.id}/"
        )
        self.assertEqual(response.status_code, 404)

    # ---- comments / views ----------------------------------------------

    def test_commenter_can_delete_own_comment_but_not_others(self):
        claim = self.make_claim(self.policy, self.member)
        mine = ClaimComment.objects.create(claim=claim, commenter=self.member_2, comment="hi")
        theirs = ClaimComment.objects.create(claim=claim, commenter=self.creator, comment="yo")
        base = f"/api/v1/policies/{self.policy.id}/claims/{claim.id}/comments/"
        client = self.as_user(self.member_2)

        self.assertEqual(client.delete(f"{base}{theirs.id}/").status_code, 403)
        self.assertEqual(client.delete(f"{base}{mine.id}/").status_code, 204)
        self.assertTrue(ClaimComment.objects.filter(id=theirs.id).exists())

    def test_comments_are_scoped_to_url_policy(self):
        # member of policy A must not be able to read/write comments on policy B's claims
        foreign_claim = self.make_claim(self.other_policy, self.outsider)
        ClaimComment.objects.create(claim=foreign_claim, commenter=self.outsider, comment="secret")
        url = f"/api/v1/policies/{self.policy.id}/claims/{foreign_claim.id}/comments/"
        client = self.as_user(self.member)

        self.assertEqual(client.get(url).status_code, 404)
        self.assertEqual(client.post(url, {"comment": "spam"}, format="json").status_code, 404)
        self.assertEqual(ClaimComment.objects.filter(claim=foreign_claim).count(), 1)

    def test_comment_cannot_be_moved_to_another_claim(self):
        claim = self.make_claim(self.policy, self.member)
        other = self.make_claim(self.policy, self.creator, title="other")
        comment = ClaimComment.objects.create(claim=claim, commenter=self.member_2, comment="hi")
        self.as_user(self.member_2).patch(
            f"/api/v1/policies/{self.policy.id}/claims/{claim.id}/comments/{comment.id}/",
            {"claim": other.id, "comment": "edited"},
            format="json",
        )
        comment.refresh_from_db()
        self.assertEqual(comment.claim, claim)
        self.assertEqual(comment.comment, "edited")

    def test_claim_views_are_scoped_and_bound_to_url_claim(self):
        claim = self.make_claim(self.policy, self.member)
        foreign_claim = self.make_claim(self.other_policy, self.outsider)
        client = self.as_user(self.member_2)

        response = client.post(
            f"/api/v1/policies/{self.policy.id}/claims/{claim.id}/views/",
            {"claim": foreign_claim.id, "source": "web"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        view = ClaimView.objects.get(id=response.json()["id"])
        self.assertEqual(view.claim, claim)
        self.assertEqual(view.viewer, self.member_2)

        response = client.get(
            f"/api/v1/policies/{self.policy.id}/claims/{foreign_claim.id}/views/"
        )
        self.assertEqual(response.status_code, 404)

    # ---- renewals -------------------------------------------------------

    def test_outsider_cannot_list_renewals(self):
        response = self.as_user(self.outsider).get(
            f"/api/v1/policies/{self.policy.id}/renewals/"
        )
        self.assertEqual(response.status_code, 403)

    def test_member_can_retrieve_renewal_but_not_edit_it(self):
        renewal = Renewal.objects.create(policy=self.policy, months_extension=3)
        client = self.as_user(self.member)
        url = f"/api/v1/policies/{self.policy.id}/renewals/{renewal.id}/"
        # used to 500: InPolicyPod read obj.pod on a Renewal
        self.assertEqual(client.get(url).status_code, 200)
        self.assertEqual(
            client.patch(url, {"months_extension": 30}, format="json").status_code, 405
        )
        self.assertEqual(client.delete(url).status_code, 405)
