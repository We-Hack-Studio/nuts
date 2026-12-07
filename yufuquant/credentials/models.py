from typing import Dict

from core.models import TimeStampedModel
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _
from django_cryptography.fields import encrypt
from robots.paper_gate import LIVE_FLIP_MESSAGE

from .live_keys import LIVE_KEY_REUSE_MESSAGE, credential_reuses_other_mode


class Credential(TimeStampedModel, models.Model):
    note = models.CharField(_("note"), max_length=30, blank=True)
    api_key = encrypt(models.CharField(_("API Key"), max_length=200))
    secret = encrypt(models.CharField(_("secret"), max_length=200))
    passphrase = encrypt(models.CharField(_("passphrase"), max_length=100, blank=True))
    test_net = models.BooleanField(_("test net"), default=False)
    exchange = models.ForeignKey(
        "exchanges.Exchange",
        verbose_name=_("exchange"),
        on_delete=models.CASCADE,
        related_name="credential_set",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("user"),
        on_delete=models.CASCADE,
        related_name="credential_set",
    )

    class Meta:
        verbose_name = _("credential")
        verbose_name_plural = _("credentials")

    def __str__(self):
        return self.note

    def _reject_enabled_live_flip(self):
        if not self.pk or self.test_net:
            return
        was_test_net = (
            type(self)
            .objects.filter(pk=self.pk)
            .values_list("test_net", flat=True)
            .first()
        )
        if not was_test_net:
            return
        if self.robots.filter(enabled=True).exists():
            raise ValidationError({"test_net": LIVE_FLIP_MESSAGE})

    def _reject_reused_api_key(self):
        if credential_reuses_other_mode(
            self.user_id,
            self.test_net,
            self.api_key,
            exclude_pk=self.pk,
        ):
            raise ValidationError({"api_key": LIVE_KEY_REUSE_MESSAGE})

    def clean(self):
        super().clean()
        self._reject_enabled_live_flip()
        self._reject_reused_api_key()

    def save(self, *args, **kwargs):
        self._reject_enabled_live_flip()
        self._reject_reused_api_key()
        super().save(*args, **kwargs)

    @property
    def key(self) -> Dict[str, str]:
        return {
            "api_key": self.api_key,
            "secret": self.secret,
            "passphrase": self.passphrase,
        }
