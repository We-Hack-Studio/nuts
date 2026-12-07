from core.models import TimeStampedModel
from django.db import models
from django.utils.translation import gettext_lazy as _
from jsonfield import JSONField
from model_utils.choices import Choices


class Backtest(TimeStampedModel, models.Model):
    STATUS = Choices(("succeeded", _("Succeeded")))

    strategy = models.ForeignKey(
        "strategies.Strategy",
        verbose_name=_("strategy"),
        related_name="backtests",
        on_delete=models.PROTECT,
    )
    pair = models.CharField(_("pair"), max_length=30)
    parameters = JSONField(_("parameters"), blank=True, default=dict)
    initial_capital = models.FloatField(_("initial capital"))
    status = models.CharField(
        _("status"), max_length=20, choices=STATUS, default=STATUS.succeeded
    )
    candles = JSONField(_("candles"), blank=True, default=list)
    result = JSONField(_("result"), blank=True, default=dict)

    class Meta:
        verbose_name = _("backtest")
        verbose_name_plural = _("backtests")

    def __str__(self) -> str:
        return "{} #{}".format(self.pair, self.pk)
