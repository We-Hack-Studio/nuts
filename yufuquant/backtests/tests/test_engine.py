import unittest

from backtests.engine import BacktestError, run_backtest, strategy_is_runnable
from backtests.sample import SAMPLE_CANDLES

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
