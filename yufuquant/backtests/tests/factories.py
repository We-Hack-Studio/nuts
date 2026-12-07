import factory
from backtests.models import Backtest
from factory import DjangoModelFactory
from strategies.tests.factories import StrategyFactory


class BacktestFactory(DjangoModelFactory):
    strategy = factory.SubFactory(StrategyFactory)
    pair = "BTCUSDT"
    parameters = factory.LazyFunction(
        lambda: {
            "entry_price": 100,
            "exit_price": 110,
            "direction": 1,
            "amount": 1,
        }
    )
    initial_capital = 10000
    status = "succeeded"
    candles = factory.LazyFunction(list)
    result = factory.LazyFunction(
        lambda: {
            "total_pnl": 10,
            "total_return": 0.001,
            "trade_count": 1,
            "trades": [],
        }
    )

    class Meta:
        model = Backtest
