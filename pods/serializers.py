import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.storage import FileSystemStorage
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.serializers import (
    ModelSerializer,
    ValidationError,
    CharField,
    Serializer,
    EmailField,
    ImageField,
    # SerializerMethodField,
    DateTimeField,
)
from pods.models import Pod, PodInvite, ReputationDetails, User, UserPod

from pods.utils.custom_serializers import FieldExcludableModelSerializer
from rest_framework_simplejwt.serializers import (
    TokenObtainPairSerializer as SimpleTokenObtainPairSerializer,
)


class PodMembershipSerializer(ModelSerializer):
    joined_at = DateTimeField(source="created_at")

    class Meta:
        model = UserPod
        fields = [
            "id",
            "pod",
            "user",
            "risk_penalty",
            "is_user_friend_of_the_pod",
            "joined_at",  # alias for created_at
        ]


class PublicMemberSerializer(ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "first_name",
            "last_name",
            "email",
            "created_at",
            "updated_at",
            "picture",
            "verified_email",
        ]


def _request_user(serializer):
    request = serializer.context.get("request")
    return getattr(request, "user", None)


def users_share_a_pod(user_a, user_b) -> bool:
    return Pod.objects.filter(members=user_a).filter(members=user_b).exists()


class PodSerializer(FieldExcludableModelSerializer):
    members = PublicMemberSerializer(many=True, read_only=True)
    memberships = PodMembershipSerializer(
        source="userpod_set", many=True, read_only=True
    )

    def create(self, validated_data):
        return Pod.objects.create(**validated_data)

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        # Member emails are only shown to members of the pod. Without a request in
        # context (internal use) the full representation is kept.
        viewer = _request_user(self)
        if viewer is not None and "members" in representation:
            member_ids = {member["id"] for member in representation["members"]}
            if viewer.pk not in member_ids:
                for member in representation["members"]:
                    member.pop("email", None)
        return representation

    class Meta:
        model = Pod
        fields = "__all__"
        read_only_fields = ["creator"]


# Private, more permissive
class UserSerializer(ModelSerializer):
    pods = PodSerializer(many=True, read_only=True, exclude=["members"])
    password = CharField(write_only=True)
    invite_token = CharField(write_only=True, required=False)

    def validate_email(self, value):
        lower_email = value.lower()
        if User.objects.filter(email__iexact=lower_email).exists():
            raise ValidationError("Email already exists. Try logging in.")
        return lower_email

    def validate(self, attrs):
        password = attrs.get("password")
        if password is not None:
            candidate = User(
                **{k: v for k, v in attrs.items() if k not in ("password", "invite_token")}
            )
            try:
                validate_password(password, user=candidate)
            except DjangoValidationError as e:
                raise ValidationError({"password": list(e.messages)})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        invite_token = validated_data.pop("invite_token", None)
        password = validated_data.pop("password")

        user = User(**validated_data)
        user.set_password(password)
        user.save()

        if invite_token:
            invite = (
                PodInvite.objects.select_for_update()
                .filter(token=invite_token, is_accepted=False)
                .first()
            )
            # raising inside the atomic block rolls back the new user as well
            if invite is None or invite.email.lower() != user.email.lower():
                raise ValidationError("Invalid invite token")
            if invite.is_revoked:
                raise ValidationError("Invite has been revoked")
            if invite.pod.is_full():
                raise ValidationError("This pod is full")

            new_membership = UserPod.objects.create(
                user=user,
                pod=invite.pod,
                is_user_friend_of_the_pod=True,
            )
            invite.membership = new_membership
            invite.is_accepted = True
            invite.accepted_at = timezone.now()
            invite.save()

        return user

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        # Email is private: visible to the user themself and people they share a
        # pod with. Anonymous requests only reach this serializer via registration,
        # where the instance is the registering user.
        viewer = _request_user(self)
        if (
            viewer is not None
            and viewer.is_authenticated
            and viewer.pk != instance.pk
            and not users_share_a_pod(viewer, instance)
        ):
            representation.pop("email", None)
        return representation

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "password",
            "invite_token",
            "first_name",
            "last_name",
            "email",
            "picture",
            "created_at",
            "updated_at",
            "verified_email",
            "pods",
            "linkedin_url",
            "twitter_url",
        ]
        read_only_fields = ["verified_email"]


MAX_PROFILE_PICTURE_BYTES = 5 * 1024 * 1024


class PatchableUserSerializer(ModelSerializer):
    profile_picture = ImageField(write_only=True, required=False)

    def validate_email(self, value):
        lower_email = value.lower()
        if (
            User.objects.filter(email__iexact=lower_email)
            .exclude(pk=getattr(self.instance, "pk", None))
            .exists()
        ):
            raise ValidationError("Email already in use.")
        return lower_email

    def validate_profile_picture(self, value):
        if value.size > MAX_PROFILE_PICTURE_BYTES:
            raise ValidationError(
                f"Profile picture must be under {MAX_PROFILE_PICTURE_BYTES // (1024 * 1024)}MB."
            )
        return value

    def update(self, instance, validated_data):
        if "profile_picture" in validated_data:
            picture = validated_data.pop("profile_picture")
            picture_name = FileSystemStorage(
                location=settings.MEDIA_ROOT + "/profile_pictures"
            ).save(f"user_{instance.id}_" + os.path.basename(picture.name), picture)
            validated_data["picture"] = (
                settings.MEDIA_URL + "profile_pictures/" + picture_name
            )

        new_email = validated_data.get("email")
        if new_email is not None and new_email != (instance.email or "").lower():
            instance.verified_email = False

        return super().update(instance, validated_data)

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "picture", "profile_picture"]
        read_only_fields = ["picture"]


class InviteSerializer(Serializer):
    email = EmailField()


class PodInviteSerializer(ModelSerializer):
    pod = PodSerializer(read_only=True, exclude=["memberships"])
    invitor = PatchableUserSerializer(read_only=True)

    class Meta:
        model = PodInvite
        fields = [
            "email",
            "pod",
            "invitor",
            "membership",
            "created_at",
            "is_accepted",
            "is_revoked_by_user",
            "is_revoked_by_pod",
            "is_revoked_by_admin",
            "is_revoked_by_system",
        ]


class TokenObtainPairSerializer(SimpleTokenObtainPairSerializer):
    default_error_messages = {
        "no_active_account": "Username or password is incorrect",
    }


class ReputationSerializer(ModelSerializer):
    
    def to_representation(self, instance):
        # Customize how the data is represented
        representation = super().to_representation(instance)

        # Add or modify fields in the representation as needed
        representation['components'] = {
            'payments': instance.payments,
            'claims': instance.claims,
            'background': instance.background,
            'activity': instance.activity,
            'lifestyle': instance.lifestyle,
        }

        del representation['payments']
        del representation['claims']
        del representation['background']
        del representation['activity']
        del representation['lifestyle']

        return representation

    class Meta:
        model = ReputationDetails
        fields = "__all__"
