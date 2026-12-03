import shutil
import tempfile
from io import BytesIO
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from elections.models import Election, Vote
from pods.models import Pod, PodInvite, User
from policies.testing.helpers import create_test_policy


class SecurityTestBase(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            "alice", email="alice@example.com", password="password"
        )
        self.bob = User.objects.create_user(
            "bob", email="bob@example.com", password="password"
        )
        self.mallory = User.objects.create_user(
            "mallory", email="mallory@example.com", password="password"
        )
        self.pod = Pod.objects.create(name="Alice's pod", creator=self.alice)
        self.pod.members.add(self.bob)
        self.client = APIClient()

    def login(self, user):
        self.client.force_authenticate(user=user)


class UserEndpointTests(SecurityTestBase):
    def test_cannot_patch_another_users_password(self):
        self.login(self.mallory)
        response = self.client.patch(
            f"/api/v1/users/{self.alice.id}/", {"password": "hijacked"}, format="json"
        )
        self.assertEqual(response.status_code, 405)
        self.alice.refresh_from_db()
        self.assertTrue(self.alice.check_password("password"))

    def test_cannot_delete_another_user(self):
        self.login(self.mallory)
        response = self.client.delete(f"/api/v1/users/{self.alice.id}/")
        self.assertEqual(response.status_code, 405)
        self.assertTrue(User.objects.filter(id=self.alice.id).exists())

    def test_cannot_list_all_users(self):
        self.login(self.mallory)
        response = self.client.get("/api/v1/users/")
        self.assertEqual(response.status_code, 405)

    def test_email_hidden_from_strangers(self):
        self.login(self.mallory)
        response = self.client.get(f"/api/v1/users/{self.alice.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("email", response.json())

    def test_email_visible_to_self_and_pod_mates(self):
        for viewer in (self.alice, self.bob):
            self.login(viewer)
            response = self.client.get(f"/api/v1/users/{self.alice.id}/")
            self.assertEqual(response.json()["email"], "alice@example.com")

    def test_registration_cannot_self_verify_email(self):
        response = self.client.post(
            "/api/v1/users/",
            {
                "username": "eve@example.com",
                "email": "eve@example.com",
                "first_name": "Eve",
                "last_name": "Example",
                "password": "a-Strong-passphrase-42",
                "verified_email": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["email"], "eve@example.com")
        eve = User.objects.get(username="eve@example.com")
        self.assertFalse(eve.verified_email)
        self.assertTrue(eve.check_password("a-Strong-passphrase-42"))

    def test_registration_rejects_weak_password(self):
        response = self.client.post(
            "/api/v1/users/",
            {
                "username": "eve@example.com",
                "email": "eve@example.com",
                "first_name": "Eve",
                "last_name": "Example",
                "password": "password",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.json())
        self.assertFalse(User.objects.filter(username="eve@example.com").exists())

    def test_registration_without_names_does_not_crash(self):
        response = self.client.post(
            "/api/v1/users/",
            {
                "username": "eve@example.com",
                "email": "eve@example.com",
                "password": "a-Strong-passphrase-42",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)


class SelfEndpointTests(SecurityTestBase):
    def test_cannot_change_email_to_existing_users_email(self):
        self.login(self.mallory)
        response = self.client.patch(
            "/api/v1/me/", {"email": "ALICE@example.com"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.mallory.refresh_from_db()
        self.assertEqual(self.mallory.email, "mallory@example.com")

    def test_changing_email_clears_verified_flag(self):
        self.mallory.verified_email = True
        self.mallory.save()
        self.login(self.mallory)
        response = self.client.patch(
            "/api/v1/me/", {"email": "new@example.com"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.mallory.refresh_from_db()
        self.assertEqual(self.mallory.email, "new@example.com")
        self.assertFalse(self.mallory.verified_email)

    def _png(self, name):
        buffer = BytesIO()
        Image.new("RGB", (2, 2)).save(buffer, format="PNG")
        return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")

    def test_oversized_profile_picture_rejected(self):
        self.login(self.mallory)
        with patch("pods.serializers.MAX_PROFILE_PICTURE_BYTES", 10):
            response = self.client.patch(
                "/api/v1/me/", {"profile_picture": self._png("a.png")}, format="multipart"
            )
        self.assertEqual(response.status_code, 400)
        self.assertIn("profile_picture", response.json())

    def test_profile_picture_upload_uses_basename(self):
        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root, ignore_errors=True)
        self.login(self.mallory)
        with override_settings(MEDIA_ROOT=media_root):
            response = self.client.patch(
                "/api/v1/me/",
                {"profile_picture": self._png("../../evil.png")},
                format="multipart",
            )
        self.assertEqual(response.status_code, 200, response.content)
        self.mallory.refresh_from_db()
        self.assertIn(f"profile_pictures/user_{self.mallory.id}_", self.mallory.picture)
        self.assertNotIn("..", self.mallory.picture)


class PodEndpointTests(SecurityTestBase):
    def test_non_creator_cannot_update_or_delete_pod(self):
        for user in (self.mallory, self.bob):
            self.login(user)
            response = self.client.patch(
                f"/api/v1/pods/{self.pod.id}/", {"name": "pwned"}, format="json"
            )
            self.assertEqual(response.status_code, 403)
            response = self.client.delete(f"/api/v1/pods/{self.pod.id}/")
            self.assertEqual(response.status_code, 403)
        self.pod.refresh_from_db()
        self.assertEqual(self.pod.name, "Alice's pod")

    def test_creator_can_update_pod(self):
        self.login(self.alice)
        response = self.client.patch(
            f"/api/v1/pods/{self.pod.id}/", {"name": "renamed"}, format="json"
        )
        self.assertEqual(response.status_code, 200)

    def test_creator_is_requesting_user_not_payload(self):
        self.login(self.mallory)
        response = self.client.post(
            "/api/v1/pods/", {"name": "Framed", "creator": self.alice.id}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        pod = Pod.objects.get(id=response.json()["id"])
        self.assertEqual(pod.creator, self.mallory)

    def test_member_emails_hidden_from_non_members(self):
        self.login(self.mallory)
        response = self.client.get(f"/api/v1/pods/{self.pod.id}/")
        self.assertEqual(response.status_code, 200)
        for member in response.json()["members"]:
            self.assertNotIn("email", member)

    def test_member_emails_visible_to_members(self):
        self.login(self.bob)
        response = self.client.get(f"/api/v1/pods/{self.pod.id}/")
        emails = {m["email"] for m in response.json()["members"]}
        self.assertEqual(emails, {"alice@example.com", "bob@example.com"})

    def test_non_member_cannot_send_invites(self):
        create_test_policy(self.pod)
        self.login(self.mallory)
        response = self.client.post(
            f"/api/v1/pods/{self.pod.id}/invite/",
            {"email": "victim@example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(PodInvite.objects.exists())

    def test_member_can_send_invites(self):
        create_test_policy(self.pod)
        self.login(self.bob)
        response = self.client.post(
            f"/api/v1/pods/{self.pod.id}/invite/",
            {"email": "friend@example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(PodInvite.objects.filter(email="friend@example.com").exists())

    def test_non_member_cannot_leave(self):
        create_test_policy(self.pod)
        self.login(self.mallory)
        response = self.client.post(f"/api/v1/pods/{self.pod.id}/leave/")
        self.assertEqual(response.status_code, 403)


class InviteTests(SecurityTestBase):
    def setUp(self):
        super().setUp()
        self.invite = PodInvite.objects.create(
            pod=self.pod, invitor=self.alice, email="friend@example.com"
        )

    def test_token_uses_csprng(self):
        with patch("pods.utils.stringUtils.secrets.choice", return_value="x") as choice:
            invite = PodInvite.objects.create(
                pod=self.pod, invitor=self.alice, email="other@example.com"
            )
        self.assertTrue(choice.called)
        self.assertEqual(invite.token, "x" * 32)

    def test_invite_cannot_be_modified_via_token(self):
        for method in (self.client.patch, self.client.put):
            response = method(
                f"/api/v1/invites/{self.invite.token}/",
                {"email": "attacker@example.com", "is_revoked_by_admin": False},
                format="json",
            )
            self.assertEqual(response.status_code, 405)
        self.invite.refresh_from_db()
        self.assertEqual(self.invite.email, "friend@example.com")

    def test_invite_hides_member_emails_from_anonymous_token_holder(self):
        response = self.client.get(f"/api/v1/invites/{self.invite.token}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["email"], "friend@example.com")
        for member in response.json()["pod"]["members"]:
            self.assertNotIn("email", member)

    def _register_with_invite(self, email="friend@example.com"):
        return self.client.post(
            "/api/v1/users/",
            {
                "username": email,
                "email": email,
                "first_name": "Friend",
                "last_name": "Example",
                "password": "a-Strong-passphrase-42",
                "invite_token": self.invite.token,
            },
            format="json",
        )

    def test_register_with_invite_joins_pod(self):
        response = self._register_with_invite()
        self.assertEqual(response.status_code, 201, response.content)
        friend = User.objects.get(username="friend@example.com")
        self.assertIn(friend, self.pod.members.all())
        self.invite.refresh_from_db()
        self.assertTrue(self.invite.is_accepted)

    def test_register_with_invite_for_other_email_creates_nothing(self):
        response = self._register_with_invite("someoneelse@example.com")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(username="someoneelse@example.com").exists())

    def test_register_with_invite_to_full_pod_is_rejected(self):
        self.pod.max_pod_size = 2
        self.pod.save()
        response = self._register_with_invite()
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(username="friend@example.com").exists())


class ElectionTests(SecurityTestBase):
    def setUp(self):
        super().setUp()
        self.election = Election.objects.create(
            name="Renewal", start_date=timezone.now(), pod=self.pod
        )

    def test_member_can_vote_and_voter_is_request_user(self):
        self.login(self.bob)
        response = self.client.post(
            f"/api/v1/elections/{self.election.id}/votes/",
            {"election": self.election.id, "voter": self.alice.id, "affirmed": True},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        vote = Vote.objects.get()
        self.assertEqual(vote.voter, self.bob)

    def test_non_member_cannot_vote(self):
        self.login(self.mallory)
        response = self.client.post(
            f"/api/v1/elections/{self.election.id}/votes/",
            {"election": self.election.id, "affirmed": True},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Vote.objects.exists())

    def test_cannot_modify_or_delete_elections(self):
        self.login(self.alice)
        response = self.client.patch(
            f"/api/v1/elections/{self.election.id}/", {"name": "x"}, format="json"
        )
        self.assertEqual(response.status_code, 405)
        response = self.client.delete(f"/api/v1/elections/{self.election.id}/")
        self.assertEqual(response.status_code, 405)

    def test_elections_scoped_to_users_pods(self):
        self.login(self.mallory)
        response = self.client.get(f"/api/v1/elections/{self.election.id}/")
        self.assertEqual(response.status_code, 404)
        self.login(self.bob)
        response = self.client.get(f"/api/v1/elections/{self.election.id}/")
        self.assertEqual(response.status_code, 200)

    def test_updating_vote_on_election_without_content_type_does_not_crash(self):
        vote = Vote.objects.create(election=self.election, voter=self.bob)
        self.login(self.bob)
        response = self.client.patch(
            f"/api/v1/elections/{self.election.id}/votes/{vote.id}/",
            {"affirmed": True},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)


class BadgeAdminTests(TestCase):
    def test_image_tag_escapes_picture_url(self):
        from django.contrib import admin as django_admin
        from pods.admin import BadgeAdmin
        from pods.models import Badge

        badge = Badge(name="x", picture='http://x/"><script>alert(1)</script>')
        html = BadgeAdmin(Badge, django_admin.site).image_tag(badge)
        self.assertNotIn("<script>", html)
