from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from pods.models import Pod, User
from policies.models import ClaimApproval, ClaimEvidence
from policies.testing.helpers import create_paid_claim_for_user, create_test_policy


class PolicyListQueryCountTestCase(TestCase):
    """The policy list nests pod, members, premiums, claims, votes and evidence."""

    def setUp(self):
        self.viewer = User.objects.create_user("viewer@example.com", password="p")
        self.client = APIClient()
        self.client.force_authenticate(self.viewer)

    def add_policy(self, n):
        creator = User.objects.create_user(f"creator{n}@example.com", password="p")
        member = User.objects.create_user(f"member{n}@example.com", password="p")
        pod = Pod.objects.create(name=f"Pod {n}", creator=creator)
        pod.members.add(member)
        _, policy = create_test_policy(pod)  # public, with premiums
        for amount in (100, 200):
            create_paid_claim_for_user(member, policy, amount)

    def count_list_queries(self):
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get("/api/v1/policies/")
        self.assertEqual(response.status_code, 200)
        return len(ctx.captured_queries)

    def test_policy_list_query_count_does_not_grow_with_policies(self):
        self.add_policy(1)
        one = self.count_list_queries()
        for n in range(2, 6):
            self.add_policy(n)
        five = self.count_list_queries()
        self.assertEqual(one, five)

    def test_claim_tally_matches_without_prefetch(self):
        self.add_policy(1)
        response = self.client.get("/api/v1/policies/")
        claims = response.json()["results"][0]["claims"]
        self.assertEqual(len(claims), 2)
        self.assertTrue(all(c["is_approved"] for c in claims))
