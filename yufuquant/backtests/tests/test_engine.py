import json
import unittest
from pathlib import Path

from backtests.engine import (
    KIND_BREAKDOWN,
    KIND_BREAKOUT,
    KIND_FADE,
    KIND_LIMIT,
    BacktestError,
    run_backtest,
    strategy_is_runnable,
    strategy_kind,
)
from backtests.sample import (
    BREAKDOWN_SAMPLE_CANDLES,
    BREAKOUT_SAMPLE_CANDLES,
    FADE_SAMPLE_CANDLES,
    SAMPLE_CANDLES,
)

LONG_PARAMETERS = {
    "entry_price": 100,
    "exit_price": 110,
    "direction": 1,
    "amount": 1,
}


def _run(parameters, candles, capital=10000):
    return run_backtest(parameters=parameters, candles=candles, initial_capital=capital)


class PriceStrategyEngineTest(unittest.TestCase):
    def test_sample_long_round_trip_matches_console_contract(self):
        normalized, series, result = _run(LONG_PARAMETERS, SAMPLE_CANDLES)

        self.assertEqual(normalized["direction"], 1)
        self.assertEqual(series[2]["time"], "2024-01-03T00:00:00Z")
        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["win_count"], 1)
        self.assertEqual(result["loss_count"], 0)
        self.assertEqual(result["total_pnl"], 10)
        self.assertEqual(result["realized_pnl"], 10)
        self.assertEqual(result["unrealized_pnl"], 0)
        self.assertEqual(result["final_equity"], 10010)
        self.assertEqual(result["total_return"], 0.001)
        self.assertEqual(result["max_drawdown"], 0)
        self.assertEqual(result["skipped_entries"], 0)
        self.assertIsNone(result["open_position"])
        self.assertEqual(result["fill_rule"], "close_crosses_limit")
        trade = result["trades"][0]
        self.assertEqual(trade["side"], "long")
        self.assertEqual(trade["opened_at"], "2024-01-03T00:00:00Z")
        self.assertEqual(trade["closed_at"], "2024-01-07T00:00:00Z")
        self.assertEqual(trade["entry_price"], 100)
        self.assertEqual(trade["exit_price"], 110)
        self.assertEqual(trade["pnl"], 10)

    def test_short_round_trip_on_sample(self):
        _, _, result = _run(
            {
                "entry_price": "106",
                "exit_price": 101,
                "direction": "-1",
                "amount": "1",
            },
            SAMPLE_CANDLES,
        )

        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["trades"][0]["side"], "short")
        self.assertEqual(result["trades"][0]["opened_at"], "2024-01-05T00:00:00Z")
        self.assertEqual(result["trades"][0]["closed_at"], "2024-01-10T00:00:00Z")
        self.assertEqual(result["trades"][0]["pnl"], 5)
        self.assertEqual(result["total_pnl"], 5)
        self.assertEqual(result["max_drawdown"], 0.0004)

    def test_reentry_after_exit(self):
        candles = [
            {"time": "t1", "close": 100},
            {"time": "t2", "close": 110},
            {"time": "t3", "close": 100},
            {"time": "t4", "close": 110},
        ]
        _, _, result = _run(LONG_PARAMETERS, candles)

        self.assertEqual(result["trade_count"], 2)
        self.assertEqual(result["total_pnl"], 20)
        self.assertEqual(result["final_equity"], 10020)

    def test_drawdown_while_position_is_open(self):
        candles = [
            {"time": "t1", "close": 100},
            {"time": "t2", "close": 90},
            {"time": "t3", "close": 110},
        ]
        _, _, result = _run(LONG_PARAMETERS, candles)

        self.assertEqual(result["total_pnl"], 10)
        self.assertEqual(result["max_drawdown"], 0.001)
        self.assertEqual(result["equity"][1]["equity"], 9990)

    def test_open_position_is_marked_to_market(self):
        candles = [
            {"time": "t1", "close": 100},
            {"time": "t2", "close": 105},
        ]
        _, _, result = _run(LONG_PARAMETERS, candles)

        self.assertEqual(result["trade_count"], 0)
        self.assertEqual(result["realized_pnl"], 0)
        self.assertEqual(result["unrealized_pnl"], 5)
        self.assertEqual(result["total_pnl"], 5)
        self.assertEqual(result["final_equity"], 10005)
        self.assertEqual(result["open_position"]["side"], "long")
        self.assertEqual(result["open_position"]["opened_at"], "t1")

    def test_no_fill_when_price_never_reaches_entry(self):
        candles = [{"time": "t1", "close": 150}, {"time": "t2", "close": 160}]
        _, _, result = _run(LONG_PARAMETERS, candles)

        self.assertEqual(result["trade_count"], 0)
        self.assertEqual(result["total_pnl"], 0)
        self.assertEqual(result["final_equity"], 10000)
        self.assertIsNone(result["open_position"])

    def test_long_entry_is_skipped_without_enough_capital(self):
        _, _, result = _run(LONG_PARAMETERS, SAMPLE_CANDLES, capital=50)

        self.assertEqual(result["trade_count"], 0)
        self.assertGreater(result["skipped_entries"], 0)
        self.assertEqual(result["final_equity"], 50)
        self.assertEqual(result["total_pnl"], 0)

    def test_rejects_bad_direction_amount_and_candles(self):
        with self.assertRaises(BacktestError) as direction_error:
            _run(dict(LONG_PARAMETERS, direction=2), SAMPLE_CANDLES)
        self.assertEqual(direction_error.exception.field, "parameters")

        with self.assertRaises(BacktestError) as amount_error:
            _run(dict(LONG_PARAMETERS, amount=0), SAMPLE_CANDLES)
        self.assertIn("数量", str(amount_error.exception))

        with self.assertRaises(BacktestError) as candle_error:
            _run(LONG_PARAMETERS, [])
        self.assertEqual(candle_error.exception.field, "candles")

        with self.assertRaises(BacktestError):
            _run(LONG_PARAMETERS, [{"time": "t1", "close": 0}])

        with self.assertRaises(BacktestError):
            _run(LONG_PARAMETERS, [{"time": "t1", "close": 1}] * 2001)

        with self.assertRaises(BacktestError) as capital_error:
            _run(LONG_PARAMETERS, SAMPLE_CANDLES, capital=-1)
        self.assertEqual(capital_error.exception.field, "initial_capital")

    def test_strategy_spec_must_include_the_price_codes(self):
        self.assertFalse(strategy_is_runnable({}))
        self.assertFalse(strategy_is_runnable({"parameters": []}))
        self.assertFalse(strategy_is_runnable("not-a-spec"))
        self.assertTrue(
            strategy_is_runnable(
                {
                    "parameters": [
                        {"code": "entry_price"},
                        {"code": "exit_price"},
                        {"code": "direction"},
                        {"code": "amount"},
                        {"code": "note"},
                    ]
                }
            )
        )


def _bars(closes, start=0):
    return [
        {"time": "t{}".format(index), "close": close}
        for index, close in enumerate(closes, start)
    ]


def _breakout(lookback=2, exit_lookback=2, amount=1, stop_pct=None, include_stop=False):
    parameters = {
        "lookback": lookback,
        "exit_lookback": exit_lookback,
        "amount": amount,
    }
    if include_stop or stop_pct is not None:
        parameters["stop_pct"] = stop_pct
    return parameters


class CloseBreakoutEngineTest(unittest.TestCase):
    def test_two_round_trips_on_the_contract_series(self):
        _, _, result = _run(_breakout(), _bars([10, 11, 12, 13, 11, 14, 15, 9]))

        self.assertEqual(result["fill_rule"], "triggering_close")
        self.assertEqual(result["trade_count"], 2)
        self.assertEqual(result["total_pnl"], -6)
        self.assertEqual(result["final_equity"], 9994)
        self.assertIsNone(result["open_position"])
        self.assertEqual(
            result["trades"],
            [
                {
                    "opened_at": "t2",
                    "closed_at": "t4",
                    "side": "long",
                    "entry_price": 12,
                    "exit_price": 11,
                    "amount": 1,
                    "pnl": -1,
                },
                {
                    "opened_at": "t5",
                    "closed_at": "t7",
                    "side": "long",
                    "entry_price": 14,
                    "exit_price": 9,
                    "amount": 1,
                    "pnl": -5,
                },
            ],
        )

    def test_prefix_opens_at_the_third_close(self):
        _, _, result = _run(_breakout(), _bars([10, 11, 12]))

        self.assertEqual(result["trade_count"], 0)
        self.assertEqual(result["open_position"]["side"], "long")
        self.assertEqual(result["open_position"]["entry_price"], 12)
        self.assertEqual(result["open_position"]["opened_at"], "t2")
        self.assertEqual(result["open_position"]["amount"], 1)

    def test_partial_window_does_not_enter(self):
        _, _, result = _run(_breakout(), _bars([1, 100]))

        self.assertEqual(result["trade_count"], 0)
        self.assertIsNone(result["open_position"])
        self.assertEqual(result["final_equity"], 10000)

    def test_equal_low_does_not_exit(self):
        _, _, result = _run(
            _breakout(lookback=1, exit_lookback=1),
            _bars([10, 11, 11]),
        )

        self.assertEqual(result["trade_count"], 0)
        self.assertEqual(result["open_position"]["entry_price"], 11)
        self.assertEqual(result["open_position"]["opened_at"], "t1")

    def test_stop_hits_when_close_equals_stop_price(self):
        _, _, result = _run(
            _breakout(lookback=1, exit_lookback=50, stop_pct=10, include_stop=True),
            _bars([90, 100, 90]),
        )

        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["trades"][0]["entry_price"], 100)
        self.assertEqual(result["trades"][0]["exit_price"], 90)
        self.assertEqual(result["trades"][0]["pnl"], -10)
        self.assertIsNone(result["open_position"])

    def test_equal_high_does_not_enter(self):
        _, _, result = _run(_breakout(), _bars([5, 5, 5]))

        self.assertEqual(result["trade_count"], 0)
        self.assertIsNone(result["open_position"])
        self.assertEqual(result["final_equity"], 10000)

    def test_integer_valued_lookback_is_accepted(self):
        _, series, result = _run(
            _breakout(lookback="2", exit_lookback=2.0, amount="1"),
            _bars([10, 11, 12]),
        )

        self.assertEqual(series[2]["close"], 12)
        self.assertEqual(result["open_position"]["entry_price"], 12)
        self.assertEqual(result["trade_count"], 0)

    def test_stop_exits_at_the_triggering_close(self):
        candles = _bars([10, 11, 12, 9.5])
        _, _, result = _run(
            _breakout(lookback=1, exit_lookback=5, stop_pct=10, include_stop=True),
            candles,
        )

        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["fill_rule"], "triggering_close")
        trade = result["trades"][0]
        self.assertEqual(trade["side"], "long")
        self.assertEqual(trade["entry_price"], 11)
        self.assertEqual(trade["exit_price"], 9.5)
        self.assertEqual(trade["pnl"], -1.5)
        self.assertEqual(trade["opened_at"], "t1")
        self.assertEqual(trade["closed_at"], "t3")
        self.assertIsNone(result["open_position"])

    def test_missing_stop_leaves_the_same_series_open(self):
        candles = _bars([10, 11, 12, 9.5])
        cases = (
            _breakout(lookback=1, exit_lookback=5),
            _breakout(lookback=1, exit_lookback=5, include_stop=True),
            _breakout(lookback=1, exit_lookback=5, stop_pct="", include_stop=True),
        )
        for parameters in cases:
            with self.subTest(stop_pct=parameters.get("stop_pct", "omitted")):
                _, _, result = _run(parameters, candles)
                self.assertEqual(result["trade_count"], 0)
                self.assertEqual(result["unrealized_pnl"], -1.5)
                self.assertEqual(result["open_position"]["entry_price"], 11)
                self.assertEqual(result["open_position"]["side"], "long")

    def test_long_entry_is_skipped_without_enough_cash(self):
        _, _, result = _run(_breakout(), _bars([10, 11, 12]), capital=10)

        self.assertEqual(result["skipped_entries"], 1)
        self.assertEqual(result["trade_count"], 0)
        self.assertIsNone(result["open_position"])
        self.assertEqual(result["final_equity"], 10)

    def test_sample_series_round_trip(self):
        self.assertEqual(
            [(bar["time"], bar["close"]) for bar in BREAKOUT_SAMPLE_CANDLES],
            [
                ("2024-02-01T00:00:00Z", 100),
                ("2024-02-02T00:00:00Z", 101),
                ("2024-02-03T00:00:00Z", 102),
                ("2024-02-04T00:00:00Z", 103),
                ("2024-02-05T00:00:00Z", 110),
                ("2024-02-06T00:00:00Z", 108),
                ("2024-02-07T00:00:00Z", 104),
                ("2024-02-08T00:00:00Z", 105),
            ],
        )
        _, _, result = _run(
            _breakout(lookback=3, exit_lookback=2),
            BREAKOUT_SAMPLE_CANDLES,
        )
        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["total_pnl"], 1)
        self.assertEqual(result["final_equity"], 10001)
        self.assertEqual(result["trades"][0]["opened_at"], "2024-02-04T00:00:00Z")
        self.assertEqual(result["trades"][0]["closed_at"], "2024-02-07T00:00:00Z")
        self.assertEqual(result["trades"][0]["entry_price"], 103)
        self.assertEqual(result["trades"][0]["exit_price"], 104)
        self.assertEqual(result["trades"][0]["pnl"], 1)
        self.assertEqual(result["trades"][0]["side"], "long")
        self.assertIsNone(result["open_position"])

    def test_rejects_invalid_breakout_parameters(self):
        candles = _bars([10])
        cases = [
            _breakout(lookback=0),
            _breakout(lookback=-1),
            _breakout(lookback=1.5),
            _breakout(lookback=True),
            _breakout(exit_lookback=0),
            _breakout(amount=0),
            _breakout(stop_pct=0, include_stop=True),
            _breakout(stop_pct=-5, include_stop=True),
            {"entry_price": 100, "lookback": 2},
            {"entry_price": 100, "stop_pct": 10},
        ]
        for parameters in cases:
            with self.subTest(parameters=parameters):
                with self.assertRaises(BacktestError) as error:
                    _run(parameters, candles)
                self.assertEqual(error.exception.field, "parameters")

    def test_strategy_kind_is_exactly_one_code_set(self):
        def spec(codes):
            return {"parameters": [{"code": code} for code in codes]}

        self.assertTrue(
            strategy_is_runnable(
                spec(["entry_price", "exit_price", "direction", "amount"])
            )
        )
        self.assertTrue(
            strategy_is_runnable(spec(["lookback", "exit_lookback", "amount"]))
        )
        self.assertTrue(
            strategy_is_runnable(
                spec(["lookback", "exit_lookback", "amount", "stop_pct"])
            )
        )
        self.assertFalse(strategy_is_runnable({}))
        self.assertFalse(strategy_is_runnable({"parameters": []}))
        self.assertFalse(strategy_is_runnable("not-a-spec"))
        self.assertFalse(
            strategy_is_runnable(
                spec(
                    [
                        "entry_price",
                        "exit_price",
                        "direction",
                        "amount",
                        "lookback",
                        "exit_lookback",
                    ]
                )
            )
        )
        self.assertTrue(
            strategy_is_runnable(spec(["lookback", "exit_lookback", "amount", "fade"]))
        )
        self.assertTrue(
            strategy_is_runnable(
                spec(
                    [
                        "lookback",
                        "exit_lookback",
                        "amount",
                        "trade_side",
                        "fade",
                    ]
                )
            )
        )
        self.assertFalse(strategy_is_runnable(spec(["fade"])))
        self.assertFalse(
            strategy_is_runnable(
                spec(["entry_price", "exit_price", "direction", "amount", "fade"])
            )
        )

    def test_close_breakout_spec_file(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "scripts"
            / "fake"
            / "close-breakout-specification.json"
        )
        specification = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(specification["specificationVersion"], "v1.0")
        self.assertTrue(strategy_is_runnable(specification))
        by_code = {item["code"]: item for item in specification["parameters"]}
        self.assertEqual(
            list(by_code),
            ["lookback", "exit_lookback", "amount", "stop_pct"],
        )
        self.assertEqual(by_code["lookback"]["default"], 3)
        self.assertEqual(by_code["exit_lookback"]["default"], 2)
        self.assertEqual(by_code["amount"]["default"], 1)
        self.assertIsNone(by_code["stop_pct"]["default"])
        self.assertIn("省略", by_code["stop_pct"]["description"])
        self.assertIn("null", by_code["stop_pct"]["description"])
        self.assertNotIn("items", by_code["stop_pct"])
        for item in specification["parameters"]:
            self.assertEqual(
                set(item),
                {"code", "name", "type", "description", "default", "editable"},
            )


def _short(lookback=2, exit_lookback=2, amount=1, stop_pct=None, include_stop=False):
    parameters = _breakout(
        lookback=lookback,
        exit_lookback=exit_lookback,
        amount=amount,
        stop_pct=stop_pct,
        include_stop=include_stop,
    )
    parameters["trade_side"] = "short"
    return parameters


class CloseBreakdownEngineTest(unittest.TestCase):
    def test_short_round_trip(self):
        normalized, _, result = _run(_short(), _bars([15, 14, 13, 12, 14]))

        self.assertEqual(normalized["trade_side"], "short")
        self.assertEqual(result["fill_rule"], "triggering_close")
        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["total_pnl"], -1)
        self.assertIsNone(result["open_position"])
        self.assertEqual(
            result["trades"],
            [
                {
                    "opened_at": "t2",
                    "closed_at": "t4",
                    "side": "short",
                    "entry_price": 13,
                    "exit_price": 14,
                    "amount": 1,
                    "pnl": -1,
                }
            ],
        )

    def test_current_bar_is_outside_the_entry_window(self):
        _, _, result = _run(_short(), _bars([5, 4, 3]))

        self.assertEqual(result["trade_count"], 0)
        self.assertEqual(result["open_position"]["side"], "short")
        self.assertEqual(result["open_position"]["entry_price"], 3)
        self.assertEqual(result["open_position"]["opened_at"], "t2")

    def test_equal_low_does_not_enter(self):
        _, _, result = _run(_short(), _bars([5, 4, 4]))

        self.assertEqual(result["trade_count"], 0)
        self.assertIsNone(result["open_position"])

    def test_equal_high_does_not_exit(self):
        _, _, result = _run(_short(lookback=1, exit_lookback=1), _bars([10, 9, 9]))

        self.assertEqual(result["trade_count"], 0)
        self.assertEqual(result["open_position"]["side"], "short")
        self.assertEqual(result["open_position"]["entry_price"], 9)

    def test_stop_fills_at_the_triggering_close(self):
        _, _, result = _run(
            _short(lookback=1, exit_lookback=50, stop_pct=10, include_stop=True),
            _bars([110, 100, 110]),
        )

        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["fill_rule"], "triggering_close")
        trade = result["trades"][0]
        self.assertEqual(trade["side"], "short")
        self.assertEqual(trade["entry_price"], 100)
        self.assertEqual(trade["exit_price"], 110)
        self.assertEqual(trade["pnl"], -10)
        self.assertIsNone(result["open_position"])

    def test_stop_beyond_the_level_still_fills_at_the_close(self):
        _, _, result = _run(
            _short(lookback=1, exit_lookback=50, stop_pct=10, include_stop=True),
            _bars([110, 100, 115]),
        )

        trade = result["trades"][0]
        self.assertEqual(trade["exit_price"], 115)
        self.assertEqual(trade["pnl"], -15)

    def test_missing_stop_leaves_the_short_open(self):
        candles = _bars([110, 100, 110])
        cases = (
            _short(lookback=1, exit_lookback=50),
            _short(lookback=1, exit_lookback=50, include_stop=True),
            _short(lookback=1, exit_lookback=50, stop_pct="", include_stop=True),
        )
        for parameters in cases:
            with self.subTest(stop_pct=parameters.get("stop_pct", "omitted")):
                _, _, result = _run(parameters, candles)
                self.assertEqual(result["trade_count"], 0)
                self.assertEqual(result["open_position"]["side"], "short")
                self.assertEqual(result["open_position"]["entry_price"], 100)

    def test_profitable_short(self):
        _, _, result = _run(_short(), _bars([10, 9, 8, 5, 6, 7]))

        self.assertEqual(result["trade_count"], 1)
        trade = result["trades"][0]
        self.assertEqual(trade["entry_price"], 8)
        self.assertEqual(trade["exit_price"], 7)
        self.assertEqual(trade["pnl"], 1)
        self.assertEqual(result["total_pnl"], 1)

    def test_short_opens_without_long_cash_check(self):
        _, _, result = _run(_short(), _bars([5, 4, 3]), capital=1)

        self.assertEqual(result["skipped_entries"], 0)
        self.assertEqual(result["open_position"]["side"], "short")
        self.assertEqual(result["open_position"]["entry_price"], 3)
        self.assertEqual(result["final_equity"], 1)

    def test_sample_series_round_trip(self):
        self.assertEqual(
            [(bar["time"], bar["close"]) for bar in BREAKDOWN_SAMPLE_CANDLES],
            [
                ("2024-03-01T00:00:00Z", 100),
                ("2024-03-02T00:00:00Z", 99),
                ("2024-03-03T00:00:00Z", 98),
                ("2024-03-04T00:00:00Z", 97),
                ("2024-03-05T00:00:00Z", 90),
                ("2024-03-06T00:00:00Z", 92),
                ("2024-03-07T00:00:00Z", 96),
                ("2024-03-08T00:00:00Z", 95),
            ],
        )
        _, _, result = _run(
            _short(lookback=3, exit_lookback=2),
            BREAKDOWN_SAMPLE_CANDLES,
        )
        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["total_pnl"], 1)
        self.assertEqual(result["final_equity"], 10001)
        trade = result["trades"][0]
        self.assertEqual(trade["opened_at"], "2024-03-04T00:00:00Z")
        self.assertEqual(trade["closed_at"], "2024-03-07T00:00:00Z")
        self.assertEqual(trade["entry_price"], 97)
        self.assertEqual(trade["exit_price"], 96)
        self.assertEqual(trade["pnl"], 1)
        self.assertEqual(trade["side"], "short")
        self.assertIsNone(result["open_position"])

    def test_omitted_side_stays_long_breakout(self):
        candles = _bars([10, 11, 12, 13, 11, 14, 15, 9])
        normalized, _, result = _run(_breakout(), candles)
        self.assertNotIn("trade_side", normalized)
        self.assertEqual(result["total_pnl"], -6)
        self.assertEqual(result["trade_count"], 2)
        self.assertEqual(
            [trade["side"] for trade in result["trades"]],
            ["long", "long"],
        )
        self.assertEqual(result["trades"][0]["entry_price"], 12)
        self.assertEqual(result["trades"][1]["entry_price"], 14)

        for extra in ("long", None, ""):
            with self.subTest(trade_side=extra):
                parameters = _breakout()
                parameters["trade_side"] = extra
                again_normalized, _, again = _run(parameters, candles)
                self.assertNotIn("trade_side", again_normalized)
                self.assertEqual(again["trades"], result["trades"])
                self.assertEqual(again["total_pnl"], -6)

    def test_limit_sample_total_pnl_stays_10(self):
        _, _, result = _run(LONG_PARAMETERS, SAMPLE_CANDLES)
        self.assertEqual(result["total_pnl"], 10)
        self.assertEqual(result["fill_rule"], "close_crosses_limit")

    def test_rejects_bad_side_and_mixed_codes(self):
        candles = _bars([10, 9, 8])
        cases = [
            {"lookback": 2, "exit_lookback": 2, "amount": 1, "trade_side": "up"},
            {"lookback": 2, "exit_lookback": 2, "amount": 1, "trade_side": 1},
            {"lookback": 2, "exit_lookback": 2, "amount": 1, "trade_side": -1},
            {"lookback": 2, "exit_lookback": 2, "amount": 1, "trade_side": True},
            {"lookback": 2, "exit_lookback": 2, "amount": 1, "trade_side": "SHORT"},
            {"entry_price": 100, "trade_side": "short"},
            {"direction": -1, "lookback": 2},
        ]
        for parameters in cases:
            with self.subTest(parameters=parameters):
                with self.assertRaises(BacktestError) as error:
                    _run(parameters, candles)
                self.assertEqual(error.exception.field, "parameters")

    def test_strategy_kind_separates_breakdown_from_breakout(self):
        def spec(codes):
            return {"parameters": [{"code": code} for code in codes]}

        breakout = spec(["lookback", "exit_lookback", "amount"])
        self.assertEqual(strategy_kind(breakout), KIND_BREAKOUT)
        self.assertTrue(strategy_is_runnable(breakout))
        with_stop = spec(["lookback", "exit_lookback", "amount", "stop_pct"])
        self.assertEqual(strategy_kind(with_stop), KIND_BREAKOUT)
        self.assertTrue(strategy_is_runnable(with_stop))
        breakdown = spec(["lookback", "exit_lookback", "amount", "trade_side"])
        self.assertEqual(strategy_kind(breakdown), KIND_BREAKDOWN)
        self.assertTrue(strategy_is_runnable(breakdown))
        self.assertEqual(
            strategy_kind(spec(["entry_price", "exit_price", "direction", "amount"])),
            KIND_LIMIT,
        )
        self.assertIsNone(strategy_kind(spec(["trade_side"])))
        self.assertFalse(strategy_is_runnable(spec(["trade_side"])))
        limit_and_side = spec(
            [
                "entry_price",
                "exit_price",
                "direction",
                "amount",
                "trade_side",
            ]
        )
        self.assertIsNone(strategy_kind(limit_and_side))
        self.assertFalse(strategy_is_runnable(limit_and_side))
        mixed = spec(
            [
                "entry_price",
                "exit_price",
                "direction",
                "amount",
                "lookback",
                "exit_lookback",
            ]
        )
        self.assertIsNone(strategy_kind(mixed))
        self.assertFalse(strategy_is_runnable(mixed))
        fade = spec(["lookback", "exit_lookback", "amount", "fade"])
        self.assertEqual(strategy_kind(fade), KIND_FADE)
        self.assertTrue(strategy_is_runnable(fade))
        fade_with_side = spec(
            ["lookback", "exit_lookback", "amount", "trade_side", "fade"]
        )
        self.assertEqual(strategy_kind(fade_with_side), KIND_FADE)
        fade_with_stop = spec(
            ["lookback", "exit_lookback", "amount", "stop_pct", "fade"]
        )
        self.assertEqual(strategy_kind(fade_with_stop), KIND_FADE)
        self.assertIsNone(strategy_kind(spec(["fade"])))
        self.assertFalse(strategy_is_runnable(spec(["fade"])))
        self.assertIsNone(strategy_kind(spec(["fade", "trade_side"])))
        limit_and_fade = spec(
            ["entry_price", "exit_price", "direction", "amount", "fade"]
        )
        self.assertIsNone(strategy_kind(limit_and_fade))
        self.assertFalse(strategy_is_runnable(limit_and_fade))

    def test_close_breakdown_spec_file(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "scripts"
            / "fake"
            / "close-breakdown-specification.json"
        )
        specification = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(specification["specificationVersion"], "v1.0")
        self.assertEqual(strategy_kind(specification), KIND_BREAKDOWN)
        self.assertTrue(strategy_is_runnable(specification))
        self.assertIn("收盘价跌破近期最低价时做空", specification["description"])
        self.assertIn("新高", specification["description"])
        self.assertIn("止损", specification["description"])
        by_code = {item["code"]: item for item in specification["parameters"]}
        self.assertEqual(
            list(by_code),
            ["lookback", "exit_lookback", "amount", "stop_pct", "trade_side"],
        )
        self.assertEqual(by_code["trade_side"]["default"], "short")
        self.assertEqual(by_code["trade_side"]["type"], "enum")
        self.assertEqual(
            by_code["trade_side"]["items"],
            [{"value": "short", "display": "做空"}],
        )
        self.assertIsNone(by_code["stop_pct"]["default"])
        self.assertIn("省略", by_code["stop_pct"]["description"])
        self.assertIn("null", by_code["stop_pct"]["description"])
        for item in specification["parameters"]:
            expected = {"code", "name", "type", "description", "default", "editable"}
            if item["code"] == "trade_side":
                expected.add("items")
            self.assertEqual(set(item), expected)


def _fade(
    lookback=2,
    exit_lookback=2,
    amount=1,
    stop_pct=None,
    include_stop=False,
    trade_side="long",
    fade="close",
):
    parameters = {
        "lookback": lookback,
        "exit_lookback": exit_lookback,
        "amount": amount,
        "trade_side": trade_side,
        "fade": fade,
    }
    if include_stop or stop_pct is not None:
        parameters["stop_pct"] = stop_pct
    return parameters


class CloseFadeEngineTest(unittest.TestCase):
    def test_long_round_trip(self):
        candles = _bars([10, 11, 8, 7, 12])
        cases = [_fade()]
        omitted = _fade()
        del omitted["trade_side"]
        cases.append(omitted)
        empty = _fade()
        empty["trade_side"] = ""
        cases.append(empty)
        null_side = _fade()
        null_side["trade_side"] = None
        cases.append(null_side)

        for parameters in cases:
            with self.subTest(trade_side=parameters.get("trade_side", "omitted")):
                normalized, _, result = _run(parameters, candles)
                self.assertEqual(normalized["trade_side"], "long")
                self.assertEqual(normalized["fade"], "close")
                self.assertEqual(result["fill_rule"], "triggering_close")
                self.assertEqual(result["trade_count"], 1)
                self.assertEqual(result["total_pnl"], 4)
                self.assertIsNone(result["open_position"])
                self.assertEqual(
                    result["trades"],
                    [
                        {
                            "opened_at": "t2",
                            "closed_at": "t4",
                            "side": "long",
                            "entry_price": 8,
                            "exit_price": 12,
                            "amount": 1,
                            "pnl": 4,
                        }
                    ],
                )

    def test_short_round_trip(self):
        normalized, _, result = _run(
            _fade(trade_side="short"),
            _bars([10, 9, 8, 12, 11, 7]),
        )

        self.assertEqual(normalized["trade_side"], "short")
        self.assertEqual(normalized["fade"], "close")
        self.assertEqual(result["fill_rule"], "triggering_close")
        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["total_pnl"], 5)
        self.assertIsNone(result["open_position"])
        self.assertEqual(
            result["trades"],
            [
                {
                    "opened_at": "t3",
                    "closed_at": "t5",
                    "side": "short",
                    "entry_price": 12,
                    "exit_price": 7,
                    "amount": 1,
                    "pnl": 5,
                }
            ],
        )

    def test_sample_series_round_trip(self):
        self.assertEqual(
            [(bar["time"], bar["close"]) for bar in FADE_SAMPLE_CANDLES],
            [
                ("2024-04-01T00:00:00Z", 100),
                ("2024-04-02T00:00:00Z", 101),
                ("2024-04-03T00:00:00Z", 102),
                ("2024-04-04T00:00:00Z", 99),
                ("2024-04-05T00:00:00Z", 98),
                ("2024-04-06T00:00:00Z", 103),
                ("2024-04-07T00:00:00Z", 102),
            ],
        )
        _, _, result = _run(
            _fade(lookback=3, exit_lookback=2),
            FADE_SAMPLE_CANDLES,
        )
        self.assertEqual(result["fill_rule"], "triggering_close")
        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["total_pnl"], 4)
        self.assertEqual(result["final_equity"], 10004)
        self.assertIsNone(result["open_position"])
        trade = result["trades"][0]
        self.assertEqual(trade["opened_at"], "2024-04-04T00:00:00Z")
        self.assertEqual(trade["closed_at"], "2024-04-06T00:00:00Z")
        self.assertEqual(trade["entry_price"], 99)
        self.assertEqual(trade["exit_price"], 103)
        self.assertEqual(trade["pnl"], 4)
        self.assertEqual(trade["side"], "long")

    def test_equal_low_does_not_enter_long(self):
        _, _, result = _run(_fade(), _bars([5, 4, 4]))

        self.assertEqual(result["trade_count"], 0)
        self.assertIsNone(result["open_position"])

    def test_equal_high_does_not_exit_long(self):
        _, _, result = _run(_fade(lookback=1, exit_lookback=1), _bars([10, 9, 9]))

        self.assertEqual(result["trade_count"], 0)
        self.assertEqual(result["open_position"]["side"], "long")
        self.assertEqual(result["open_position"]["entry_price"], 9)

    def test_long_stop_fills_at_the_triggering_close(self):
        _, _, result = _run(
            _fade(lookback=1, exit_lookback=50, stop_pct=10, include_stop=True),
            _bars([110, 100, 90]),
        )

        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["fill_rule"], "triggering_close")
        trade = result["trades"][0]
        self.assertEqual(trade["side"], "long")
        self.assertEqual(trade["entry_price"], 100)
        self.assertEqual(trade["exit_price"], 90)
        self.assertEqual(trade["pnl"], -10)
        self.assertEqual(result["open_position"]["side"], "long")
        self.assertEqual(result["open_position"]["entry_price"], 90)
        self.assertEqual(result["open_position"]["opened_at"], "t2")

    def test_long_stop_beyond_the_level_still_fills_at_the_close(self):
        _, _, result = _run(
            _fade(lookback=1, exit_lookback=50, stop_pct=10, include_stop=True),
            _bars([110, 100, 80]),
        )

        trade = result["trades"][0]
        self.assertEqual(trade["exit_price"], 80)
        self.assertEqual(trade["pnl"], -20)

    def test_short_stop_fills_at_the_triggering_close(self):
        _, _, result = _run(
            _fade(
                lookback=1,
                exit_lookback=50,
                stop_pct=10,
                include_stop=True,
                trade_side="short",
            ),
            _bars([90, 100, 110]),
        )

        self.assertEqual(result["trade_count"], 1)
        self.assertEqual(result["fill_rule"], "triggering_close")
        trade = result["trades"][0]
        self.assertEqual(trade["side"], "short")
        self.assertEqual(trade["entry_price"], 100)
        self.assertEqual(trade["exit_price"], 110)
        self.assertEqual(trade["pnl"], -10)
        self.assertEqual(result["open_position"]["side"], "short")
        self.assertEqual(result["open_position"]["entry_price"], 110)
        self.assertEqual(result["open_position"]["opened_at"], "t2")

    def test_missing_stop_leaves_the_long_open(self):
        candles = _bars([110, 100, 90])
        cases = (
            _fade(lookback=1, exit_lookback=50),
            _fade(lookback=1, exit_lookback=50, include_stop=True),
            _fade(lookback=1, exit_lookback=50, stop_pct="", include_stop=True),
        )
        for parameters in cases:
            with self.subTest(stop_pct=parameters.get("stop_pct", "omitted")):
                normalized, _, result = _run(parameters, candles)
                self.assertNotIn("stop_pct", normalized)
                self.assertEqual(result["trade_count"], 0)
                self.assertEqual(result["open_position"]["side"], "long")
                self.assertEqual(result["open_position"]["entry_price"], 100)

    def test_prefix_shorter_than_lookback_does_not_enter(self):
        _, _, result = _run(_fade(lookback=3), _bars([10, 9, 8]))

        self.assertEqual(result["trade_count"], 0)
        self.assertIsNone(result["open_position"])

    def test_long_entry_is_skipped_without_enough_capital(self):
        _, _, result = _run(
            _fade(lookback=1, exit_lookback=1),
            _bars([13, 12]),
            capital=10,
        )

        self.assertEqual(result["skipped_entries"], 1)
        self.assertEqual(result["trade_count"], 0)
        self.assertIsNone(result["open_position"])
        self.assertEqual(result["final_equity"], 10)

    def test_short_opens_when_capital_is_1(self):
        _, _, result = _run(
            _fade(lookback=1, exit_lookback=1, trade_side="short"),
            _bars([10, 12]),
            capital=1,
        )

        self.assertEqual(result["skipped_entries"], 0)
        self.assertEqual(result["open_position"]["side"], "short")
        self.assertEqual(result["open_position"]["entry_price"], 12)

    def test_without_fade_key_stays_long_breakout(self):
        normalized, _, result = _run(
            {"lookback": 1, "exit_lookback": 1, "amount": 1},
            _bars([10, 11, 9]),
        )

        self.assertNotIn("fade", normalized)
        self.assertNotIn("trade_side", normalized)
        self.assertEqual(result["fill_rule"], "triggering_close")
        self.assertEqual(result["trade_count"], 1)
        trade = result["trades"][0]
        self.assertEqual(trade["side"], "long")
        self.assertEqual(trade["entry_price"], 11)
        self.assertEqual(trade["exit_price"], 9)
        self.assertEqual(trade["opened_at"], "t1")
        self.assertEqual(trade["closed_at"], "t2")

    def test_rejects_bad_fade_and_mixed_entry_price(self):
        candles = _bars([10, 9, 8])
        for value in (None, "", True, 1, "fade"):
            with self.subTest(fade=value):
                parameters = _fade()
                parameters["fade"] = value
                with self.assertRaises(BacktestError) as error:
                    _run(parameters, candles)
                self.assertEqual(error.exception.field, "parameters")

        with self.assertRaises(BacktestError) as mixed:
            _run({"entry_price": 100, "fade": "close"}, candles)
        self.assertEqual(mixed.exception.field, "parameters")
        self.assertEqual(str(mixed.exception), "参数不能同时包含限价字段和突破字段")

    def test_close_fade_spec_file(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "scripts"
            / "fake"
            / "close-fade-specification.json"
        )
        specification = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(specification["specificationVersion"], "v1.0")
        self.assertEqual(strategy_kind(specification), KIND_FADE)
        self.assertTrue(strategy_is_runnable(specification))
        self.assertEqual(
            specification["description"],
            "收盘价创近期新低时做多，创近期新高或触及止损时平仓。"
            "trade_side 为 short 时收盘价创近期新高做空，创近期新低或触及止损时买回。",
        )
        by_code = {item["code"]: item for item in specification["parameters"]}
        self.assertEqual(
            list(by_code),
            ["lookback", "exit_lookback", "amount", "stop_pct", "trade_side", "fade"],
        )
        self.assertEqual(by_code["lookback"]["default"], 3)
        self.assertEqual(by_code["exit_lookback"]["default"], 2)
        self.assertIn("新高", by_code["exit_lookback"]["description"])
        self.assertEqual(by_code["amount"]["default"], 1)
        self.assertIsNone(by_code["stop_pct"]["default"])
        self.assertIn("省略", by_code["stop_pct"]["description"])
        self.assertIn("null", by_code["stop_pct"]["description"])
        self.assertEqual(by_code["trade_side"]["default"], "long")
        self.assertEqual(by_code["trade_side"]["type"], "enum")
        self.assertEqual(
            by_code["trade_side"]["description"],
            "long 表示收盘创新低做多，short 表示收盘创新高做空。",
        )
        self.assertEqual(
            by_code["trade_side"]["items"],
            [
                {"value": "long", "display": "做多"},
                {"value": "short", "display": "做空"},
            ],
        )
        self.assertEqual(by_code["fade"]["default"], "close")
        self.assertEqual(by_code["fade"]["type"], "enum")
        self.assertEqual(
            by_code["fade"]["description"],
            "close 表示收盘价创极值后反向开仓。",
        )
        self.assertEqual(
            by_code["fade"]["items"],
            [{"value": "close", "display": "收盘反向"}],
        )
        for item in specification["parameters"]:
            expected = {"code", "name", "type", "description", "default", "editable"}
            if item["code"] in ("trade_side", "fade"):
                expected.add("items")
            self.assertEqual(set(item), expected)
