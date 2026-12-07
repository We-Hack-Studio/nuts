from core.serializers import MaskedCharField
from exchanges.serializers import ExchangeSerializer
from rest_framework import serializers

from .live_keys import LIVE_KEY_REUSE_MESSAGE, credential_reuses_other_mode
from .models import Credential


class CredentialListSerializer(serializers.ModelSerializer):
    api_key = MaskedCharField(read_only=True, help_text="Partial masked API key.")
    secret = MaskedCharField(read_only=True, help_text="Partial masked secret key.")
    passphrase = MaskedCharField(
        read_only=True, mask_all=True, help_text="Completely masked passphrase."
    )
    exchange = ExchangeSerializer(read_only=True)

    class Meta:
        model = Credential
        fields = [
            "id",
            "note",
            "api_key",
            "secret",
            "passphrase",
            "test_net",
            "exchange",
            "created_at",
            "modified_at",
        ]

        extra_kwargs = {
            "test_net": {"help_text": "Is a credential of exchange test net or not."},
        }


class CredentialCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Credential
        fields = [
            "id",
            "note",
            "api_key",
            "secret",
            "passphrase",
            "test_net",
            "exchange",
            "created_at",
            "modified_at",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "modified_at",
        ]
        extra_kwargs = {
            "exchange": {"write_only": True},
            "api_key": {"write_only": True},
            "secret": {"write_only": True},
            "passphrase": {"write_only": True},
        }

    def validate(self, attrs):
        attrs = super().validate(attrs)
        self._reject_reused_api_key(attrs)
        return attrs

    def _reject_reused_api_key(self, attrs):
        instance = self.instance
        if instance is None:
            test_net = attrs.get("test_net", False)
            api_key = attrs.get("api_key", "")
            user_id = _request_user_id(self)
            exclude_pk = None
        else:
            test_net = attrs.get("test_net", instance.test_net)
            api_key = attrs.get("api_key", instance.api_key)
            user_id = instance.user_id
            exclude_pk = instance.pk
        if credential_reuses_other_mode(
            user_id, test_net, api_key, exclude_pk=exclude_pk
        ):
            raise serializers.ValidationError({"api_key": LIVE_KEY_REUSE_MESSAGE})


def _request_user_id(serializer):
    request = serializer.context.get("request")
    user = getattr(request, "user", None)
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    return user.pk


class CredentialUpdateSerializer(CredentialCreateSerializer):
    def validate(self, attrs):
        attrs = serializers.ModelSerializer.validate(self, attrs)
        if self.instance is not None and self.instance.test_net:
            test_net = attrs.get("test_net", self.instance.test_net)
            if not test_net and self.instance.robots.filter(enabled=True).exists():
                from robots.paper_gate import LIVE_FLIP_MESSAGE

                raise serializers.ValidationError({"test_net": LIVE_FLIP_MESSAGE})
        self._reject_reused_api_key(attrs)
        return attrs
