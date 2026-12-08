from typing import Any, Dict

from rest_framework import serializers

from .engine import (
    KIND_BREAKDOWN,
    KIND_BREAKOUT,
    KIND_FADE,
    BacktestError,
    defaults_from_specification,
    run_backtest,
    strategy_kind,
)
from .models import Backtest
from .sample import (
    BREAKDOWN_SAMPLE_CANDLES,
    BREAKOUT_SAMPLE_CANDLES,
    FADE_SAMPLE_CANDLES,
    SAMPLE_CANDLES,
)


class BacktestSerializer(serializers.ModelSerializer):
    strategy_name = serializers.CharField(source="strategy.name", read_only=True)
    parameters = serializers.JSONField(required=False)
    candles = serializers.JSONField(required=False)
    result = serializers.JSONField(read_only=True)

    class Meta:
        model = Backtest
        fields = [
            "id",
            "strategy",
            "strategy_name",
            "pair",
            "parameters",
            "initial_capital",
            "status",
            "candles",
            "result",
            "created_at",
            "modified_at",
        ]
        read_only_fields = ["status", "created_at", "modified_at"]

    def validate(self, attrs: Dict[str, Any]) -> Dict[str, Any]:
        strategy = attrs["strategy"]
        specification = strategy.specification or {}
        kind = strategy_kind(specification)
        if kind is None:
            raise serializers.ValidationError(
                {
                    "strategy": (
                        "该策略规范无法回测。控制台回测只运行指定价格策略"
                        "（entry_price、exit_price、direction、amount）、"
                        "收盘突破策略（lookback、exit_lookback、amount）、"
                        "收盘跌破策略（lookback、exit_lookback、amount、trade_side）"
                        "或收盘反向策略（lookback、exit_lookback、amount、fade）。"
                    )
                }
            )

        supplied = attrs.get("parameters") or {}
        if not isinstance(supplied, dict):
            raise serializers.ValidationError({"parameters": "参数必须是 JSON 对象"})
        merged = defaults_from_specification(specification)
        merged.update(supplied)

        candles = attrs.get("candles", None)
        price_source = "request"
        if candles is None:
            if kind == KIND_BREAKOUT:
                candles = BREAKOUT_SAMPLE_CANDLES
            elif kind == KIND_BREAKDOWN:
                candles = BREAKDOWN_SAMPLE_CANDLES
            elif kind == KIND_FADE:
                candles = FADE_SAMPLE_CANDLES
            else:
                candles = SAMPLE_CANDLES
            price_source = "sample"

        try:
            normalized, series, result = run_backtest(
                parameters=merged,
                candles=candles,
                initial_capital=attrs["initial_capital"],
            )
        except BacktestError as exc:
            raise serializers.ValidationError({exc.field: str(exc)})

        result["price_source"] = price_source
        attrs["parameters"] = normalized
        attrs["candles"] = series
        attrs["result"] = result
        attrs["status"] = Backtest.STATUS.succeeded
        return attrs
