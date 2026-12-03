"""
Seed a local database with demo data so every logged-in page has something
to show. DEV ONLY: refuses to run unless settings.DEBUG is True.

    pipenv run python manage.py seed_dev

Idempotent: users are created or have their password reset to the documented
value; each demo policy (and its members, risks, premiums, claims, votes) is
only created if a policy with that name does not exist yet.

Logins (username == email):
    admin@example.com / openinsure-admin   (superuser, /admin)
    alice@example.com / openinsure-demo    (creator + escrow manager of "Demo Phone Pod")
    bob@example.com   / openinsure-demo    (member, has an open claim being voted on)
    carol@example.com / openinsure-demo    (member, has a paid claim; creator of "Demo Audio Pod")
    dave@example.com  / openinsure-demo    (no policies; good for joining one)
"""

import io
from datetime import timedelta

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from pods.models import Pod, ReputationDetails, User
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
from policies.perils.models import Peril
from policies.premiums import schedule_premiums
from policies.risk.models import AudioEquipmentRisk, PhoneRisk

ADMIN = {"email": "admin@example.com", "first_name": "Ada", "last_name": "Admin"}
ADMIN_PASSWORD = "openinsure-admin"
DEMO_PASSWORD = "openinsure-demo"
DEMO_USERS = [
    {"email": "alice@example.com", "first_name": "Alice", "last_name": "Anders"},
    {"email": "bob@example.com", "first_name": "Bob", "last_name": "Baker"},
    {"email": "carol@example.com", "first_name": "Carol", "last_name": "Chen"},
    {"email": "dave@example.com", "first_name": "Dave", "last_name": "Diaz"},
]

PHONE_POLICY_NAME = "Demo Phone Pod"
AUDIO_POLICY_NAME = "Demo Audio Pod"

PERILS = [
    ("Cracked screen", "Accidental drops that crack the screen", "mobile"),
    ("Theft", "Stolen device, police report required", "lock"),
    ("Water damage", "Liquid damage, including submersion", "cloud"),
]


def _avatar(first, last):
    return (
        "https://ui-avatars.com/api/?background=0D8ABC&color=fff&size=128"
        f"&name={first}+{last}"
    )


def _tiny_png():
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (220, 60, 60)).save(buf, format="PNG")
    return ContentFile(buf.getvalue(), name="seed-cracked-screen.png")


class Command(BaseCommand):
    help = "DEV ONLY: create demo users, policies, premiums and claims (idempotent)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "seed_dev only runs with DEBUG=True (it creates users with "
                "well-known passwords). Refusing to run."
            )

        with transaction.atomic():
            users = self._users()
            perils = self._perils()
            self._phone_policy(users, perils)
            self._audio_policy(users, perils)

        self.stdout.write(self.style.SUCCESS("Seeded dev data. Logins:"))
        self.stdout.write(f"  {ADMIN['email']} / {ADMIN_PASSWORD} (superuser)")
        for u in DEMO_USERS:
            self.stdout.write(f"  {u['email']} / {DEMO_PASSWORD}")

    # ------------------------------------------------------------------ users
    def _upsert_user(self, data, password, **extra):
        user, _ = User.objects.get_or_create(
            username=data["email"],
            defaults={
                "email": data["email"],
                "first_name": data["first_name"],
                "last_name": data["last_name"],
                "picture": _avatar(data["first_name"], data["last_name"]),
                "verified_email": True,
                **extra,
            },
        )
        for k, v in extra.items():
            setattr(user, k, v)
        user.set_password(password)
        user.save()
        return user

    def _users(self):
        users = {
            "admin": self._upsert_user(
                ADMIN, ADMIN_PASSWORD, is_staff=True, is_superuser=True
            )
        }
        for data in DEMO_USERS:
            users[data["first_name"].lower()] = self._upsert_user(data, DEMO_PASSWORD)

        now = timezone.now()
        for key in ("alice", "bob", "carol"):
            ReputationDetails.objects.get_or_create(
                user=users[key],
                defaults=dict(
                    calculated_on=now,
                    next_refresh_available=now + timedelta(days=7),
                    total_score=82,
                    payments=90,
                    claims=80,
                    background=75,
                    activity=85,
                    lifestyle=80,
                ),
            )
        return users

    def _perils(self):
        return [
            Peril.objects.get_or_create(
                name=name, defaults={"description": desc, "icon_name": icon}
            )[0]
            for name, desc, icon in PERILS
        ]

    # --------------------------------------------------------------- helpers
    def _risk(self, policy, user, klass, insured_type, make, model, value_cents):
        content = klass.objects.create(
            make=make, model=model, condition="great", market_value=value_cents
        )
        return Risk.objects.create(
            policy=policy,
            user=user,
            risk_score=1000,  # basis points: 10% chance of total loss
            value_at_risk=value_cents // 10,
            premium_amount=max(100, value_cents // 120),
            underlying_insured_type=insured_type,
            content_type=ContentType.objects.get_for_model(klass),
            object_id=content.id,
        )

    def _pay_past_premiums(self, policy, marked_by):
        today = timezone.now().date()
        total = 0
        for premium in Premium.objects.filter(policy=policy, due_date__lte=today):
            premium.paid = True
            premium.paid_date = premium.due_date
            premium.marked_paid_by = marked_by
            premium.save()
            total += premium.amount
        return total

    # --------------------------------------------------------------- policies
    def _phone_policy(self, users, perils):
        if Policy.objects.filter(name=PHONE_POLICY_NAME).exists():
            self.stdout.write(f"'{PHONE_POLICY_NAME}' already exists, skipping")
            return
        alice, bob, carol = users["alice"], users["bob"], users["carol"]

        pod = Pod.objects.create(
            name="Phone Friends",
            description="Friends pooling money to cover cracked and stolen phones",
            creator=alice,  # post_save signal adds the creator as a member
            max_pod_size=10,
        )
        pod.members.add(bob, carol)

        start = timezone.now() - relativedelta(months=3)
        policy = Policy.objects.create(
            name=PHONE_POLICY_NAME,
            description="Covers cracked screens, theft and water damage. $500 per claim.",
            pod=pod,
            coverage_type="m_property",
            premium_pool_type="perpetual_pool",
            governance_type="direct_democracy",
            available_underlying_insured_types=["cell_phone"],
            premium_payment_frequency=1,
            coverage_duration=12,
            coverage_start_date=start,
            escrow_manager=alice,
            claim_payout_limit=50000,
            lifetime_payout_limit=200000,
            is_public=True,
        )
        policy.perils.set(perils)

        self._risk(policy, alice, PhoneRisk, "cell_phone", "Apple", "iPhone 15", 99900)
        self._risk(policy, bob, PhoneRisk, "cell_phone", "Google", "Pixel 9", 79900)
        self._risk(
            policy, carol, PhoneRisk, "cell_phone", "Samsung", "Galaxy S24", 89900
        )
        schedule_premiums(policy)
        collected = self._pay_past_premiums(policy, marked_by=alice)

        # A paid claim (approved by everyone else, paid out by the escrow manager)
        paid = Claim.objects.create(
            policy=policy,
            claimant=carol,
            title="Dropped phone on the subway",
            description="Screen shattered when it fell between the train and the platform.",
            amount=15000,
            occurance_date=(start + timedelta(days=20)).date(),
            location_description="Union Square station",
        )
        for voter in (alice, bob):
            ClaimApproval.objects.create(
                claim=paid,
                approver=voter,
                approved=True,
                approved_on=start + timedelta(days=21),
                viewed_on=start + timedelta(days=21),
            )
        paid.approved_on = start + timedelta(days=21)
        paid.paid_on = start + timedelta(days=22)
        paid.save()

        # An open claim with evidence and a split vote: alice approved, carol pending
        open_claim = Claim.objects.create(
            policy=policy,
            claimant=bob,
            title="Cracked screen at the park",
            description="Phone slipped out of my pocket while biking; screen is cracked.",
            amount=22000,
            occurance_date=(timezone.now() - timedelta(days=2)).date(),
            location_description="Prospect Park loop",
        )
        ClaimEvidence.objects.create(
            claim=open_claim,
            policy=policy,
            owner=bob,
            evidence_type="photo",
            image=_tiny_png(),
            photo_order=0,
        )
        ClaimApproval.objects.create(
            claim=open_claim,
            approver=alice,
            approved=True,
            approved_on=timezone.now(),
            viewed_on=timezone.now(),
            comment="Saw it happen, legit.",
        )
        ClaimApproval.objects.create(claim=open_claim, approver=carol, approved=None)
        ClaimComment.objects.create(
            claim=open_claim, commenter=alice, comment="Sorry Bob! Approved."
        )
        ClaimView.objects.create(claim=open_claim, viewer=alice, source="web")

        policy.pool_balance = collected - paid.amount
        policy.save()
        self.stdout.write(f"Created '{PHONE_POLICY_NAME}' (id={policy.id})")

    def _audio_policy(self, users, perils):
        """A second public policy alice/bob/dave are not in, so search/join has data."""
        if Policy.objects.filter(name=AUDIO_POLICY_NAME).exists():
            self.stdout.write(f"'{AUDIO_POLICY_NAME}' already exists, skipping")
            return
        carol = users["carol"]
        pod = Pod.objects.create(
            name="Headphone Club",
            description="Pooling for headphones and earbuds",
            creator=carol,
            max_pod_size=20,
        )
        policy = Policy.objects.create(
            name=AUDIO_POLICY_NAME,
            description="Headphones and earbuds, $300 per claim.",
            pod=pod,
            coverage_type="m_property",
            premium_pool_type="perpetual_pool",
            governance_type="direct_democracy",
            available_underlying_insured_types=["audio_equipment"],
            premium_payment_frequency=1,
            coverage_duration=12,
            coverage_start_date=timezone.now() + timedelta(days=14),
            escrow_manager=carol,
            claim_payout_limit=30000,
            is_public=True,
        )
        policy.perils.set(perils[:2])
        self._risk(
            policy,
            carol,
            AudioEquipmentRisk,
            "audio_equipment",
            "Sony",
            "WH-1000XM5",
            39900,
        )
        schedule_premiums(policy)
        self.stdout.write(f"Created '{AUDIO_POLICY_NAME}' (id={policy.id})")
