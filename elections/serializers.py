from rest_framework.serializers import ModelSerializer, ValidationError
from elections.models import Vote, Election


class VoteSerializer(ModelSerializer):
    def validate_election(self, election):
        user = self.context["request"].user
        if not election.pod.members.filter(id=user.id).exists():
            raise ValidationError("You can only vote in elections for your own pods")
        return election

    def create(self, validated_data):
        request = self.context["request"]
        return super().create({**validated_data, "voter": request.user})

    class Meta:
        model = Vote
        fields = "__all__"
        read_only_fields = ["voter"]


class ElectionSerializer(ModelSerializer):
    class Meta:
        model = Election
        fields = "__all__"
