import shutil
import tempfile
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from pods.models import User
from policies.models import Claim, ClaimApproval, Policy, Premium, Risk


class SeedDevCommandTest(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # keep the seeded claim evidence image out of the real media/ dir
        cls.media_root = tempfile.mkdtemp()
        cls.media_override = override_settings(MEDIA_ROOT=cls.media_root)
        cls.media_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls.media_override.disable()
        shutil.rmtree(cls.media_root, ignore_errors=True)
        super().tearDownClass()

    def seed(self):
        call_command("seed_dev", stdout=StringIO())

    @override_settings(DEBUG=False)
    def test_refuses_without_debug(self):
        with self.assertRaises(CommandError):
            self.seed()
        self.assertFalse(User.objects.exists())

    @override_settings(DEBUG=True)
    def test_seeds_and_is_idempotent(self):
        self.seed()
        counts = (
            User.objects.count(),
            Policy.objects.count(),
            Risk.objects.count(),
            Premium.objects.count(),
            Claim.objects.count(),
            ClaimApproval.objects.count(),
        )
        self.seed()  # second run must not duplicate anything
        self.assertEqual(
            counts,
            (
                User.objects.count(),
                Policy.objects.count(),
                Risk.objects.count(),
                Premium.objects.count(),
                Claim.objects.count(),
                ClaimApproval.objects.count(),
            ),
        )

        admin = User.objects.get(username="admin@example.com")
        self.assertTrue(admin.is_superuser and admin.check_password("openinsure-admin"))
        alice = User.objects.get(username="alice@example.com")
        self.assertTrue(alice.check_password("openinsure-demo"))

        policy = Policy.objects.get(name="Demo Phone Pod")
        self.assertEqual(policy.pod.members.count(), 3)
        self.assertEqual(policy.risks.count(), 3)
        self.assertEqual(policy.premiums.count(), 3 * 12)
        self.assertTrue(policy.premiums.filter(paid=True).exists())
        self.assertTrue(policy.premiums.filter(paid=False).exists())
        self.assertEqual(policy.claims.count(), 2)
        open_claim = policy.claims.get(paid_on__isnull=True)
        self.assertTrue(open_claim.has_evidence())
        self.assertEqual(open_claim.approvals.count(), 2)
        self.assertFalse(User.objects.get(username="dave@example.com").pods.exists())

    @override_settings(DEBUG=True)
    def test_seeded_user_can_log_in_and_see_policies(self):
        self.seed()
        resp = self.client.post(
            "/api/token/",
            {"username": "alice@example.com", "password": "openinsure-demo"},
        )
        self.assertEqual(resp.status_code, 200)
        access = resp.json()["access"]
        resp = self.client.get(
            "/api/v1/policies/?where_member=true",
            HTTP_AUTHORIZATION=f"Bearer {access}",
        )
        self.assertEqual(resp.status_code, 200)
        names = [p["name"] for p in resp.json()["results"]]
        self.assertIn("Demo Phone Pod", names)
