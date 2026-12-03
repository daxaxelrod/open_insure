from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from pods.models import (
    Education,
    RegionInfo,
    ReputationAudit,
    ReputationDetails,
    User,
)
from pods.reputation.background.background import (
    determine_region_info_score,
    get_reputation_from_background,
)
from pods.reputation.reputation import determine_reputation_for_user


class BackgroundReputationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("alice", email="a@example.com")

    def test_education_scores_without_crashing(self):
        Education.objects.create(user=self.user, institution_name="State University")
        self.assertEqual(get_reputation_from_background(self.user), 25)

    def test_education_without_institution_name(self):
        Education.objects.create(user=self.user, institution_name=None)
        self.assertEqual(get_reputation_from_background(self.user), 15)

    def test_region_info_is_scored(self):
        RegionInfo.objects.create(
            user=self.user, city="Montgomery", state="Alabama", country="US"
        )
        score = get_reputation_from_background(self.user)
        self.assertGreater(score, 0)
        self.assertLessEqual(score, 25)

    def test_region_score_stays_within_0_and_25(self):
        for rank in (1, 26, 52):
            with patch(
                "pods.reputation.background.background._state_crime_ranks",
                return_value={"Somewhere": rank},
            ):
                region = RegionInfo(state="Somewhere")
                score = determine_region_info_score(region)
            self.assertGreaterEqual(score, 0)
            self.assertLessEqual(score, 25)

    def test_unknown_state_scores_zero(self):
        self.assertEqual(determine_region_info_score(RegionInfo(state="Atlantis")), 0)

    def test_full_reputation_with_background_saves(self):
        Education.objects.create(user=self.user, institution_name="Some College")
        RegionInfo.objects.create(
            user=self.user, city="Montgomery", state="Alabama", country="US"
        )
        reputation = determine_reputation_for_user(self.user)
        self.assertIsNotNone(reputation.pk)


class ReputationAuditViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("alice", email="a@example.com")
        self.admin = User.objects.create_user(
            "admin", email="admin@example.com", is_staff=True
        )
        self.client = APIClient()

    def _reputation(self):
        now = timezone.now()
        return ReputationDetails.objects.create(
            user=self.user,
            calculated_on=now,
            next_refresh_available=now,
            total_score=100,
            payments=100,
            claims=100,
            background=100,
            activity=100,
            lifestyle=100,
        )

    def test_audit_request_without_reputation_returns_400(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(f"/api/v1/users/{self.user.id}/reputation/audit/")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(ReputationAudit.objects.exists())

    def test_audit_request_with_reputation(self):
        self._reputation()
        self.client.force_authenticate(self.user)
        response = self.client.post(f"/api/v1/users/{self.user.id}/reputation/audit/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ReputationAudit.objects.count(), 1)

    def test_admin_completing_missing_audit_returns_404(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post("/api/v1/reputation/audits/999/admin")
        self.assertEqual(response.status_code, 404)

    def test_admin_complete_does_not_redirect_offsite(self):
        audit = ReputationAudit.objects.create(
            user=self.user, latest_reputation=self._reputation()
        )
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f"/api/v1/reputation/audits/{audit.id}/admin",
            HTTP_REFERER="https://evil.example.com/phish",
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/admin/pods/reputationaudit/")

    def test_admin_complete_survives_email_failure(self):
        audit = ReputationAudit.objects.create(
            user=self.user, latest_reputation=self._reputation()
        )
        self.client.force_authenticate(self.admin)
        with patch(
            "django.core.mail.EmailMultiAlternatives.send",
            side_effect=ConnectionRefusedError,
        ):
            response = self.client.post(f"/api/v1/reputation/audits/{audit.id}/admin")
        self.assertEqual(response.status_code, 302)
        audit.refresh_from_db()
        self.assertEqual(audit.performed_by, self.admin)
