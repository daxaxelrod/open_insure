from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from pods.models import Pod, PodInvite, User
from policies.testing.helpers import create_test_policy


class InviteEmailFailureTests(TestCase):
    def test_smtp_failure_returns_clean_error_and_revokes_invite(self):
        alice = User.objects.create_user("alice", email="alice@example.com")
        pod = Pod.objects.create(name="Pod", creator=alice)
        create_test_policy(pod)
        client = APIClient()
        client.force_authenticate(alice)

        with patch(
            "django.core.mail.EmailMultiAlternatives.send",
            side_effect=ConnectionRefusedError,
        ):
            response = client.post(
                f"/api/v1/pods/{pod.id}/invite/",
                {"email": "friend@example.com"},
                format="json",
            )

        self.assertEqual(response.status_code, 502)
        invite = PodInvite.objects.get()
        self.assertTrue(invite.is_revoked_by_system)
