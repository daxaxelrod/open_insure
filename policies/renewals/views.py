from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from policies.permissions import IsPolicyMember, get_url_policy
from policies.renewals.serializers import RenewalSerializer


class RenewalModelViewSet(ModelViewSet):
    # Renewals are created (which starts an election) and read. Editing or deleting one
    # would desync it from the coverage extension and election it already created.
    http_method_names = ["get", "post", "head", "options"]
    permission_classes = [IsAuthenticated & IsPolicyMember]
    serializer_class = RenewalSerializer

    def get_queryset(self):
        return get_url_policy(self).renewals.all()

    # gets the policy from the url from the nested serializer
    def perform_create(self, serializer):
        serializer.save(policy=get_url_policy(self))
