"""Run the documented limit-price strategy against candle closes.

The strategy specification in ``docs/specification.md`` describes
指定价格买入卖出 with ``entry_price``, ``exit_price``, ``direction`` and
``amount``. A long enters when a close is at or below the entry limit and
exits when a later close is at or above the exit limit. A short does the
opposite. Fills use the limit price, not the close. This module does not
talk to an exchange.
"""

from typing import Any, Dict, List, Optional, Tuple

REQUIRED_CODES = ("entry_price", "exit_price", "direction", "amount")
MAX_CANDLES = 2000

Candle = Dict[str, Any]
Parameters = Dict[str, Any]


class BacktestError(Exception):
    def __init__(self, message: str, field: str = "non_field_errors") -> None:
        super().__init__(message)
        self.field = field


def strategy_is_runnable(specification: Any) -> bool:
    if not isinstance(specification, dict):
        return False
    parameters = specification.get("parameters") or []
    if not isinstance(parameters, list):
        return False
    codes = set()
    for item in parameters:
        if isinstance(item, dict) and item.get("code"):
            codes.add(item["code"])
    return set(REQUIRED_CODES).issubset(codes)


def defaults_from_specification(specification: Any) -> Dict[str, Any]:
    if not isinstance(specification, dict):
        return {}
    parameters = specification.get("parameters") or []
    if not isinstance(parameters, list):
        return {}
    defaults: Dict[str, Any] = {}
    for item in parameters:
        if isinstance(item, dict) and item.get("code"):
            defaults[str(item["code"])] = item.get("default")
    return defaults


def run_backtest(
    *,
    parameters: Dict[str, Any],
    candles: List[Any],
    initial_capital: Any,
) -> Tuple[Parameters, List[Candle], Dict[str, Any]]:
    normalized = _normalize_parameters(parameters)
    capital = _positive_number(initial_capital, "初始资金", "initial_capital")
    series = _normalize_candles(candles)
    result = _simulate(normalized, series, capital)
    return normalized, series, result


def _normalize_parameters(parameters: Any) -> Parameters:
    if not isinstance(parameters, dict):
        raise BacktestError("参数必须是 JSON 对象", "parameters")
    entry = _positive_number(parameters.get("entry_price"), "入场价格", "parameters")
    exit_price = _positive_number(parameters.get("exit_price"), "出场价格", "parameters")
    amount = _positive_number(parameters.get("amount"), "数量", "parameters")
    direction = _direction(parameters.get("direction"))
    return {
        "entry_price": entry,
        "exit_price": exit_price,
        "direction": direction,
        "amount": amount,
    }


def _direction(value: Any) -> int:
    if value is None or value == "":
        raise BacktestError("方向不能为空", "parameters")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise BacktestError("方向只能是做多(1)或做空(-1)", "parameters")
    if number not in (1.0, -1.0):
        raise BacktestError("方向只能是做多(1)或做空(-1)", "parameters")
    if number > 0:
        return 1
    return -1


def _positive_number(value: Any, label: str, field: str) -> float:
    if value is None or value == "":
        raise BacktestError("{}不能为空".format(label), field)
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise BacktestError("{}必须是数字".format(label), field)
    if number <= 0:
        raise BacktestError("{}必须大于 0".format(label), field)
    return _num(number)


def _normalize_candles(candles: Any) -> List[Candle]:
    if not isinstance(candles, list) or not candles:
        raise BacktestError("行情不能为空", "candles")
    if len(candles) > MAX_CANDLES:
        raise BacktestError("行情最多 {} 根 K 线".format(MAX_CANDLES), "candles")
    series: List[Candle] = []
    for index, bar in enumerate(candles):
        if not isinstance(bar, dict):
            raise BacktestError("第 {} 根 K 线必须是对象".format(index + 1), "candles")
        timestamp = bar.get("time")
        if not isinstance(timestamp, str) or not timestamp:
            raise BacktestError("第 {} 根 K 线缺少 time".format(index + 1), "candles")
        raw_close = bar.get("close")
        if isinstance(raw_close, bool) or not isinstance(raw_close, (int, float, str)):
            raise BacktestError("第 {} 根 K 线的 close 必须是数字".format(index + 1), "candles")
        try:
            close = float(raw_close)
        except ValueError:
            raise BacktestError("第 {} 根 K 线的 close 必须是数字".format(index + 1), "candles")
        if close <= 0:
            raise BacktestError("第 {} 根 K 线的 close 必须大于 0".format(index + 1), "candles")
        series.append({"time": timestamp, "close": _num(close)})
    return series


def _simulate(
    parameters: Parameters, candles: List[Candle], initial_capital: float
) -> Dict[str, Any]:
    entry = float(parameters["entry_price"])
    exit_price = float(parameters["exit_price"])
    amount = float(parameters["amount"])
    side = "long" if parameters["direction"] == 1 else "short"
    cash = initial_capital
    position: Optional[Dict[str, Any]] = None
    trades: List[Dict[str, Any]] = []
    equity: List[Dict[str, Any]] = []
    skipped_entries = 0

    for bar in candles:
        close = float(bar["close"])
        if position is not None and _should_exit(position["side"], close, exit_price):
            cash, trade = _close_position(cash, position, exit_price, bar["time"])
            trades.append(trade)
            position = None
        if position is None and _should_enter(side, close, entry):
            if side == "long" and cash + 1e-9 < entry * amount:
                skipped_entries += 1
            else:
                cash, position = _open_position(cash, side, entry, amount, bar["time"])
        equity.append(
            {"time": bar["time"], "equity": _num(_mark(cash, position, close))}
        )

    final_equity = equity[-1]["equity"]
    realized = _num(sum(float(trade["pnl"]) for trade in trades))
    total_pnl = _num(final_equity - initial_capital)
    wins = len([trade for trade in trades if float(trade["pnl"]) > 0])
    losses = len([trade for trade in trades if float(trade["pnl"]) < 0])
    return {
        "fill_rule": "close_crosses_limit",
        "trade_count": len(trades),
        "win_count": wins,
        "loss_count": losses,
        "total_pnl": total_pnl,
        "realized_pnl": realized,
        "unrealized_pnl": _num(total_pnl - realized),
        "total_return": _num(total_pnl / initial_capital),
        "final_equity": final_equity,
        "max_drawdown": _max_drawdown(equity),
        "skipped_entries": skipped_entries,
        "trades": trades,
        "equity": equity,
        "open_position": position,
    }


def _should_enter(side: str, close: float, entry: float) -> bool:
    if side == "long":
        return close <= entry
    return close >= entry


def _should_exit(side: str, close: float, exit_price: float) -> bool:
    if side == "long":
        return close >= exit_price
    return close <= exit_price


def _open_position(
    cash: float, side: str, entry: float, amount: float, opened_at: str
) -> Tuple[float, Dict[str, Any]]:
    # A long pays the limit. A short receives the limit and buys it back later.
    if side == "long":
        cash -= entry * amount
    else:
        cash += entry * amount
    position = {
        "side": side,
        "opened_at": opened_at,
        "entry_price": _num(entry),
        "amount": _num(amount),
    }
    return cash, position


def _close_position(
    cash: float, position: Dict[str, Any], exit_price: float, closed_at: str
) -> Tuple[float, Dict[str, Any]]:
    amount = float(position["amount"])
    entry = float(position["entry_price"])
    if position["side"] == "long":
        cash += exit_price * amount
        pnl = (exit_price - entry) * amount
    else:
        cash -= exit_price * amount
        pnl = (entry - exit_price) * amount
    trade = {
        "opened_at": position["opened_at"],
        "closed_at": closed_at,
        "side": position["side"],
        "entry_price": _num(entry),
        "exit_price": _num(exit_price),
        "amount": _num(amount),
        "pnl": _num(pnl),
    }
    return cash, trade


def _mark(cash: float, position: Optional[Dict[str, Any]], close: float) -> float:
    if position is None:
        return cash
    amount = float(position["amount"])
    if position["side"] == "long":
        return cash + close * amount
    return cash - close * amount


def _max_drawdown(equity: List[Dict[str, Any]]) -> float:
    peak = float(equity[0]["equity"])
    max_drawdown = 0.0
    for point in equity:
        value = float(point["equity"])
        if value > peak:
            peak = value
        if peak > 0:
            drawdown = (peak - value) / peak
            if drawdown > max_drawdown:
                max_drawdown = drawdown
    return _num(max_drawdown)


def _num(value: float) -> float:
    return round(float(value), 8)
