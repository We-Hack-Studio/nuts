import json
from pathlib import Path
from typing import Any, List, TypedDict

from backtests.models import Backtest
from backtests.sample import (
    BREAKDOWN_SAMPLE_CANDLES,
    BREAKOUT_SAMPLE_CANDLES,
    FADE_SAMPLE_CANDLES,
    SAMPLE_CANDLES,
)
from backtests.tests.factories import BacktestFactory
from django.contrib.auth import get_user_model
from freezegun import freeze_time
from strategies.models import Strategy
from test_plus.test import APITestCase

User = get_user_model()


class EnumItem(TypedDict):
    value: int
    display: str


class PriceParameter(TypedDict, total=False):
    code: str
    name: str
    type: str
    default: Any
    editable: bool
    items: List[EnumItem]


class PriceSpec(TypedDict):
    specificationVersion: str
    description: str
    parameters: List[PriceParameter]


PRICE_SPEC: PriceSpec = {
    "specificationVersion": "v1.0",
    "description": "指定价格买入卖出",
    "parameters": [
        {
            "code": "entry_price",
            "name": "入场价格",
            "type": "float",
            "default": None,
            "editable": True,
        },
        {
            "code": "exit_price",
            "name": "出场价格",
            "type": "float",
            "default": None,
            "editable": True,
        },
        {
            "code": "direction",
            "name": "方向",
            "type": "enum",
            "default": None,
            "editable": True,
            "items": [
                {"value": 1, "display": "做多"},
                {"value": -1, "display": "做空"},
            ],
        },
        {
            "code": "amount",
            "name": "数量",
            "type": "float",
            "default": None,
            "editable": True,
        },
    ],
}


class BacktestViewSetTestCase(APITestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(
            username="admin", password="password", email="admin@yufuquant.cc"
        )
        self.normal_user = self.make_user(username="normal", password="password")
        self.list_url = self.reverse("api:backtest-list")
        self.strategy = Strategy.objects.create(
            name="价格策略",
            specification=PRICE_SPEC,
        )

    def _login_admin(self):
        self.login(username=self.admin_user.username, password="password")

    def _payload(self, **overrides):
        data = {
            "strategy": self.strategy.pk,
            "pair": "BTCUSDT",
            "initial_capital": 10000,
            "parameters": {
                "entry_price": 100,
                "exit_price": 110,
                "direction": 1,
                "amount": 1,
            },
        }
        data.update(overrides)
        return data

    def test_price_spec_direction_items_use_value_and_display(self):
        direction = next(
            item for item in PRICE_SPEC["parameters"] if item["code"] == "direction"
        )
        self.assertEqual(
            direction["items"],
            [
                {"value": 1, "display": "做多"},
                {"value": -1, "display": "做空"},
            ],
        )

    def test_collection_route_exists(self):
        self.assertEqual(self.list_url, "/api/v1/backtests/")

    def test_list_permission(self):
        response = self.get(self.list_url)
        self.response_401(response)

        self.login(username=self.normal_user.username, password="password")
        response = self.get(self.list_url)
        self.response_403(response)

    def test_list_backtests(self):
        BacktestFactory.create_batch(2)
        self._login_admin()
        response = self.get(self.list_url)
        self.response_200(response)
        self.assertEqual(len(response.data["results"]), 2)
        self.assertIn("strategy_name", response.data["results"][0])
        self.assertIn("result", response.data["results"][0])

    def test_list_orders_newest_first(self):
        self._login_admin()
        with freeze_time("2024-01-01T00:00:00Z"):
            first = self.post(self.list_url, data=self._payload())
            self.response_201(first)
        with freeze_time("2024-01-02T00:00:00Z"):
            second = self.post(self.list_url, data=self._payload(pair="ETHUSDT"))
            self.response_201(second)

        response = self.get(self.list_url)
        self.response_200(response)
        ids = [item["id"] for item in response.data["results"]]
        self.assertEqual(ids, [second.data["id"], first.data["id"]])

    def test_retrieve_permission_and_missing(self):
        backtest = BacktestFactory()
        response = self.get("api:backtest-detail", pk=backtest.pk)
        self.response_401(response)

        self.login(username=self.normal_user.username, password="password")
        response = self.get("api:backtest-detail", pk=backtest.pk)
        self.response_403(response)

        self._login_admin()
        response = self.get("api:backtest-detail", pk=999999)
        self.response_404(response)

    def test_retrieve_backtest(self):
        backtest = BacktestFactory(strategy=self.strategy, pair="BTCUSDT")
        self._login_admin()
        response = self.get("api:backtest-detail", pk=backtest.pk)
        self.response_200(response)
        self.assertEqual(response.data["strategy_name"], "价格策略")
        self.assertEqual(response.data["pair"], "BTCUSDT")
        self.assertEqual(response.data["result"]["total_pnl"], 10)

    def test_create_permission(self):
        response = self.post(self.list_url, data=self._payload())
        self.response_401(response)

        self.login(username=self.normal_user.username, password="password")
        response = self.post(self.list_url, data=self._payload())
        self.response_403(response)
        self.assertEqual(Backtest.objects.count(), 0)

    def test_create_runs_sample_candles_for_price_strategy(self):
        self._login_admin()
        response = self.post(self.list_url, data=self._payload())
        self.response_201(response)

        self.assertEqual(Backtest.objects.count(), 1)
        self.assertEqual(response.data["status"], "succeeded")
        self.assertEqual(response.data["strategy"], self.strategy.pk)
        self.assertEqual(response.data["strategy_name"], "价格策略")
        self.assertEqual(response.data["pair"], "BTCUSDT")
        self.assertEqual(response.data["parameters"]["entry_price"], 100)
        self.assertEqual(response.data["parameters"]["direction"], 1)
        self.assertEqual(response.data["candles"], SAMPLE_CANDLES)
        result = response.data["result"]
        self.assertEqual(result["price_source"], "sample")
        self.assertEqual(result["total_pnl"], 10)
        self.assertEqual(result["total_return"], 0.001)
        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["trades"][0]["opened_at"], "2024-01-03T00:00:00Z")
        self.assertEqual(result["trades"][0]["closed_at"], "2024-01-07T00:00:00Z")
        self.assertEqual(result["trades"][0]["pnl"], 10)

        stored = Backtest.objects.get()
        self.assertEqual(stored.result["total_pnl"], 10)
        self.assertEqual(stored.candles[0]["close"], 102)

    def test_create_uses_specification_defaults(self):
        self.strategy.specification = {
            "parameters": [
                {"code": "entry_price", "default": 100},
                {"code": "exit_price", "default": 110},
                {"code": "direction", "default": 1},
                {"code": "amount", "default": 1},
            ]
        }
        self.strategy.save()
        self._login_admin()
        response = self.post(
            self.list_url,
            data={
                "strategy": self.strategy.pk,
                "pair": "BTCUSDT",
                "initial_capital": 10000,
            },
        )
        self.response_201(response)
        self.assertEqual(response.data["result"]["total_pnl"], 10)
        self.assertEqual(response.data["parameters"]["amount"], 1)

    def test_create_uses_request_candles(self):
        self._login_admin()
        candles = [
            {"time": "2024-02-01T00:00:00Z", "close": 100},
            {"time": "2024-02-02T00:00:00Z", "close": 90},
            {"time": "2024-02-03T00:00:00Z", "close": 110},
        ]
        response = self.post(self.list_url, data=self._payload(candles=candles))
        self.response_201(response)
        result = response.data["result"]
        self.assertEqual(result["price_source"], "request")
        self.assertEqual(result["total_pnl"], 10)
        self.assertEqual(result["max_drawdown"], 0.001)
        self.assertEqual(response.data["candles"], candles)
        self.assertNotEqual(response.data["candles"], SAMPLE_CANDLES)

    def test_create_rejects_strategy_that_cannot_run(self):
        empty = Strategy.objects.create(name="空策略", specification={"parameters": []})
        self._login_admin()
        response = self.post(self.list_url, data=self._payload(strategy=empty.pk))
        self.response_400(response)
        self.assertIn("无法回测", response.data["strategy"][0])
        self.assertEqual(Backtest.objects.count(), 0)

    def test_create_rejects_bad_parameters_without_saving(self):
        self._login_admin()
        response = self.post(
            self.list_url,
            data=self._payload(
                parameters={
                    "entry_price": 100,
                    "exit_price": 110,
                    "direction": 1,
                    "amount": 0,
                }
            ),
        )
        self.response_400(response)
        self.assertIn("数量", response.data["parameters"][0])
        self.assertEqual(Backtest.objects.count(), 0)

    def test_create_rejects_missing_strategy(self):
        self._login_admin()
        response = self.post(self.list_url, data=self._payload(strategy=999999))
        self.response_400(response)
        self.assertIn("strategy", response.data)
        self.assertEqual(Backtest.objects.count(), 0)

    def _breakout_specification(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "scripts"
            / "fake"
            / "close-breakout-specification.json"
        )
        return json.loads(path.read_text(encoding="utf-8"))

    def test_create_breakout_uses_breakout_sample(self):
        strategy = Strategy.objects.create(
            name="突破策略",
            specification=self._breakout_specification(),
        )
        self._login_admin()
        response = self.post(
            self.list_url,
            data={
                "strategy": strategy.pk,
                "pair": "BTCUSDT",
                "initial_capital": 10000,
                "parameters": {
                    "lookback": 3,
                    "exit_lookback": 2,
                    "amount": 1,
                },
            },
        )
        self.response_201(response)

        self.assertEqual(response.data["status"], "succeeded")
        self.assertEqual(response.data["candles"], BREAKOUT_SAMPLE_CANDLES)
        self.assertNotEqual(response.data["candles"], SAMPLE_CANDLES)
        result = response.data["result"]
        self.assertEqual(result["price_source"], "sample")
        self.assertEqual(result["fill_rule"], "triggering_close")
        self.assertEqual(result["total_pnl"], 1)
        self.assertEqual(result["final_equity"], 10001)
        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["trades"][0]["opened_at"], "2024-02-04T00:00:00Z")
        self.assertEqual(result["trades"][0]["closed_at"], "2024-02-07T00:00:00Z")
        self.assertEqual(result["trades"][0]["entry_price"], 103)
        self.assertEqual(result["trades"][0]["exit_price"], 104)
        self.assertEqual(result["trades"][0]["pnl"], 1)
        stored = Backtest.objects.get()
        self.assertEqual(stored.result["total_pnl"], 1)
        self.assertEqual(stored.candles[0]["time"], "2024-02-01T00:00:00Z")

    def test_create_limit_without_candles_still_uses_price_sample(self):
        self._login_admin()
        response = self.post(self.list_url, data=self._payload())
        self.response_201(response)
        self.assertEqual(response.data["candles"], SAMPLE_CANDLES)
        self.assertEqual(response.data["result"]["total_pnl"], 10)
        self.assertEqual(response.data["result"]["fill_rule"], "close_crosses_limit")
        self.assertEqual(response.data["result"]["price_source"], "sample")

    def test_create_breakout_rejects_lookback_zero_without_saving(self):
        strategy = Strategy.objects.create(
            name="突破策略",
            specification=self._breakout_specification(),
        )
        self._login_admin()
        response = self.post(
            self.list_url,
            data={
                "strategy": strategy.pk,
                "pair": "BTCUSDT",
                "initial_capital": 10000,
                "parameters": {
                    "lookback": 0,
                    "exit_lookback": 2,
                    "amount": 1,
                },
            },
        )
        self.response_400(response)
        self.assertIn("parameters", response.data)
        self.assertEqual(Backtest.objects.count(), 0)

    def _breakdown_specification(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "scripts"
            / "fake"
            / "close-breakdown-specification.json"
        )
        return json.loads(path.read_text(encoding="utf-8"))

    def test_create_breakdown_uses_breakdown_sample(self):
        strategy = Strategy.objects.create(
            name="跌破策略",
            specification=self._breakdown_specification(),
        )
        self._login_admin()
        response = self.post(
            self.list_url,
            data={
                "strategy": strategy.pk,
                "pair": "ETHUSDT",
                "initial_capital": 10000,
                "parameters": {
                    "lookback": 3,
                    "exit_lookback": 2,
                    "amount": 1,
                    "trade_side": "short",
                },
            },
        )
        self.response_201(response)
        self.assertEqual(response.data["candles"], BREAKDOWN_SAMPLE_CANDLES)
        self.assertNotEqual(response.data["candles"], BREAKOUT_SAMPLE_CANDLES)
        result = response.data["result"]
        self.assertEqual(result["price_source"], "sample")
        self.assertEqual(result["fill_rule"], "triggering_close")
        self.assertEqual(result["total_pnl"], 1)
        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["trades"][0]["side"], "short")
        self.assertEqual(result["trades"][0]["opened_at"], "2024-03-04T00:00:00Z")
        self.assertEqual(result["trades"][0]["closed_at"], "2024-03-07T00:00:00Z")
        self.assertEqual(result["trades"][0]["entry_price"], 97)
        self.assertEqual(result["trades"][0]["exit_price"], 96)
        self.assertEqual(result["trades"][0]["pnl"], 1)

    def test_create_breakdown_uses_spec_default_side(self):
        strategy = Strategy.objects.create(
            name="跌破策略",
            specification=self._breakdown_specification(),
        )
        self._login_admin()
        response = self.post(
            self.list_url,
            data={
                "strategy": strategy.pk,
                "pair": "ETHUSDT",
                "initial_capital": 10000,
                "parameters": {
                    "lookback": 3,
                    "exit_lookback": 2,
                    "amount": 1,
                },
            },
        )
        self.response_201(response)
        self.assertEqual(response.data["result"]["total_pnl"], 1)
        self.assertEqual(response.data["result"]["trades"][0]["side"], "short")
        self.assertEqual(response.data["parameters"]["trade_side"], "short")

    def _fade_specification(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "scripts"
            / "fake"
            / "close-fade-specification.json"
        )
        return json.loads(path.read_text(encoding="utf-8"))

    def test_create_fade_uses_fade_sample(self):
        strategy = Strategy.objects.create(
            name="回归策略",
            specification=self._fade_specification(),
        )
        self._login_admin()
        response = self.post(
            self.list_url,
            data={
                "strategy": strategy.pk,
                "pair": "BTCUSDT",
                "initial_capital": 10000,
                "parameters": {
                    "lookback": 3,
                    "exit_lookback": 2,
                    "amount": 1,
                },
            },
        )
        self.response_201(response)
        self.assertEqual(response.data["candles"], FADE_SAMPLE_CANDLES)
        self.assertNotEqual(response.data["candles"], SAMPLE_CANDLES)
        result = response.data["result"]
        self.assertEqual(result["price_source"], "sample")
        self.assertEqual(result["fill_rule"], "triggering_close")
        self.assertEqual(result["total_pnl"], 4)
        self.assertEqual(result["final_equity"], 10004)
        self.assertEqual(result["trade_count"], 1)
        self.assertIsNone(result["open_position"])
        trade = result["trades"][0]
        self.assertEqual(trade["side"], "long")
        self.assertEqual(trade["opened_at"], "2024-04-04T00:00:00Z")
        self.assertEqual(trade["closed_at"], "2024-04-06T00:00:00Z")
        self.assertEqual(trade["entry_price"], 99)
        self.assertEqual(trade["exit_price"], 103)
        self.assertEqual(trade["pnl"], 4)
        self.assertEqual(response.data["parameters"]["trade_side"], "long")
        self.assertEqual(response.data["parameters"]["fade"], "close")
        stored = Backtest.objects.get()
        self.assertEqual(stored.parameters["trade_side"], "long")
        self.assertEqual(stored.parameters["fade"], "close")
        self.assertEqual(stored.result["total_pnl"], 4)
        self.assertEqual(stored.candles[0]["time"], "2024-04-01T00:00:00Z")

    def test_create_fade_omitted_side_and_fade_use_spec_defaults(self):
        strategy = Strategy.objects.create(
            name="回归策略",
            specification=self._fade_specification(),
        )
        self._login_admin()
        response = self.post(
            self.list_url,
            data={
                "strategy": strategy.pk,
                "pair": "BTCUSDT",
                "initial_capital": 10000,
                "parameters": {
                    "lookback": 3,
                    "exit_lookback": 2,
                    "amount": 1,
                },
            },
        )
        self.response_201(response)
        self.assertEqual(response.data["candles"], FADE_SAMPLE_CANDLES)
        result = response.data["result"]
        self.assertEqual(result["price_source"], "sample")
        self.assertEqual(result["total_pnl"], 4)
        self.assertEqual(result["final_equity"], 10004)
        self.assertEqual(result["trade_count"], 1)
        trade = result["trades"][0]
        self.assertEqual(trade["side"], "long")
        self.assertEqual(trade["entry_price"], 99)
        self.assertEqual(trade["exit_price"], 103)
        self.assertEqual(trade["pnl"], 4)
        self.assertEqual(response.data["parameters"]["trade_side"], "long")
        self.assertEqual(response.data["parameters"]["fade"], "close")

    def test_update_and_delete_are_not_allowed(self):
        backtest = BacktestFactory()
        self._login_admin()
        response = self.patch("api:backtest-detail", pk=backtest.pk, data={"pair": "X"})
        self.response_405(response)
        response = self.delete("api:backtest-detail", pk=backtest.pk)
        self.response_405(response)
        self.assertTrue(Backtest.objects.filter(pk=backtest.pk).exists())
