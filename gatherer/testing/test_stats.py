import json

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from gatherer.models import (
    PolicyLineProperty,
    PropertyLifeExpectancyGuess,
    PropertyLifeLossGuess,
)
from gatherer.utils import calculate_summary_statistics


class SummaryStatisticsTests(TestCase):
    def test_empty_data_returns_nulls_not_nan(self):
        summary = calculate_summary_statistics([])
        self.assertEqual(summary["count"], 0)
        self.assertIsNone(summary["mean"])
        # must be strict-JSON serialisable (DRF rejects NaN)
        json.dumps(summary, allow_nan=False)

    def test_all_none_data(self):
        summary = calculate_summary_statistics([None, None])
        self.assertEqual(summary["count"], 0)

    def test_values(self):
        summary = calculate_summary_statistics([1, None, 3])
        self.assertEqual(summary["count"], 2)
        self.assertEqual(summary["mean"], 2)
        self.assertEqual(summary["sum"], 4)


class PolicyLineRetrieveTests(TestCase):
    def setUp(self):
        self.line = PolicyLineProperty.objects.create(name="Handbag")
        self.client = APIClient()

    def _add_guess(self, with_losses=True, purchase_date=True):
        guess = PropertyLifeExpectancyGuess.objects.create(
            property_type=self.line,
            purchase_price=1000,
            purchase_date=(timezone.now() - timezone.timedelta(days=400))
            if purchase_date
            else None,
            age_of_ownership=400,
            yearly_loss_rate_bsp=100,
            property_make="Make",
        )
        if with_losses:
            PropertyLifeLossGuess.objects.create(
                guess=guess,
                loss_date=timezone.now() - timezone.timedelta(days=10),
                loss_amount=10,
                loss_reason="damaged",
            )
        return guess

    def test_retrieve_line_without_guesses(self):
        response = self.client.get(f"/api/v1/policy-lines/{self.line.id}/")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["actuary_details"]["count"], 0)

    def test_retrieve_line_with_guess_missing_purchase_date(self):
        self._add_guess(purchase_date=False)
        response = self.client.get(f"/api/v1/policy-lines/{self.line.id}/")
        self.assertEqual(response.status_code, 200, response.content)

    def test_retrieve_does_not_issue_queries_per_guess(self):
        self._add_guess()
        with CaptureQueriesContext(connection) as one:
            self.client.get(f"/api/v1/policy-lines/{self.line.id}/")
        for _ in range(5):
            self._add_guess()
        with CaptureQueriesContext(connection) as many:
            self.client.get(f"/api/v1/policy-lines/{self.line.id}/")
        self.assertEqual(len(one), len(many))


class GuessCreateEdgeCaseTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.line = PolicyLineProperty.objects.create(
            name="Phone", search_tags="phone,cell"
        )

    def _post(self, **overrides):
        data = {
            "property_type": "Phone",
            "purchase_price": 100000,
            "purchase_date": (timezone.now() - timezone.timedelta(days=200)).isoformat(),
            "losses": [],
        }
        data.update(overrides)
        return self.client.post("/api/v1/guess/", data, format="json")

    def test_guess_without_purchase_date(self):
        response = self._post(purchase_date=None)
        self.assertEqual(response.status_code, 201, response.content)

    def test_guess_with_losses_but_no_purchase_price(self):
        response = self._post(
            purchase_price=None,
            losses=[
                {
                    "loss_date": timezone.now().isoformat(),
                    "loss_reason": "lost",
                    "loss_amount": 100,
                }
            ],
        )
        self.assertEqual(response.status_code, 201, response.content)

    def test_property_type_matching_several_lines(self):
        PolicyLineProperty.objects.create(name="Smartphone", search_tags="phone")
        response = self._post(property_type="phone")
        self.assertEqual(response.status_code, 201, response.content)
        # exact (case-insensitive) name match wins over a tag match
        self.assertEqual(
            PropertyLifeExpectancyGuess.objects.get().property_type, self.line
        )
