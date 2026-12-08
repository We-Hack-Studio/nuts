from typing import Any, Dict, List, Optional, Set, Tuple

LIMIT_CODES = ("entry_price", "exit_price", "direction", "amount")
BREAKOUT_CODES = ("lookback", "exit_lookback", "amount")
LIMIT_MARKERS = ("entry_price", "exit_price", "direction")
BREAKOUT_MARKERS = ("lookback", "exit_lookback", "stop_pct", "trade_side", "fade")
TRADE_SIDE_CODE = "trade_side"
FADE_CODE = "fade"
KIND_LIMIT = "limit"
KIND_BREAKOUT = "breakout"
KIND_BREAKDOWN = "breakdown"
KIND_FADE = "fade"
MAX_CANDLES = 2000

Candle = Dict[str, Any]
Parameters = Dict[str, Any]


class BacktestError(Exception):
    def __init__(self, message: str, field: str = "non_field_errors") -> None:
        super().__init__(message)
        self.field = field


def _parameter_codes(specification: Any) -> Optional[Set[str]]:
    if not isinstance(specification, dict):
        return None
    parameters = specification.get("parameters") or []
    if not isinstance(parameters, list):
        return None
    codes: Set[str] = set()
    for item in parameters:
        if isinstance(item, dict) and item.get("code"):
            codes.add(str(item["code"]))
    return codes


def strategy_kind(specification: Any) -> Optional[str]:
    codes = _parameter_codes(specification)
    if codes is None:
        return None
    has_limit = set(LIMIT_CODES).issubset(codes)
    has_breakout = set(BREAKOUT_CODES).issubset(codes)
    has_trade_side = TRADE_SIDE_CODE in codes
    has_fade = FADE_CODE in codes
    if has_limit and (has_breakout or has_trade_side or has_fade):
        return None
    if has_trade_side and not has_breakout:
        return None
    if has_fade and not has_breakout:
        return None
    if has_fade and has_breakout:
        return KIND_FADE
    if has_breakout and has_trade_side:
        return KIND_BREAKDOWN
    if has_breakout:
        return KIND_BREAKOUT
    if has_limit:
        return KIND_LIMIT
    return None


def strategy_is_runnable(specification: Any) -> bool:
    return strategy_kind(specification) is not None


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
    if not isinstance(parameters, dict):
        raise BacktestError("参数必须是 JSON 对象", "parameters")
    if _is_mixed(parameters):
        raise BacktestError("参数不能同时包含限价字段和突破字段", "parameters")
    if "fade" in parameters:
        normalized = _normalize_fade_parameters(parameters)
        simulate = _simulate_fade
    elif _is_breakout(parameters):
        normalized = _normalize_breakout_parameters(parameters)
        simulate = _simulate_breakout
    else:
        normalized = _normalize_parameters(parameters)
        simulate = _simulate
    capital = _positive_number(initial_capital, "初始资金", "initial_capital")
    series = _normalize_candles(candles)
    result = simulate(normalized, series, capital)
    return normalized, series, result


def _is_mixed(parameters: Parameters) -> bool:
    return _contains_any(parameters, LIMIT_MARKERS) and _contains_any(
        parameters, BREAKOUT_MARKERS
    )


def _is_breakout(parameters: Parameters) -> bool:
    return _contains_any(parameters, BREAKOUT_MARKERS)


def _contains_any(parameters: Parameters, keys: Tuple[str, ...]) -> bool:
    return any(key in parameters for key in keys)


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


def _normalize_breakout_parameters(parameters: Parameters) -> Parameters:
    lookback = _positive_int(parameters.get("lookback"), "回看根数")
    exit_lookback = _positive_int(parameters.get("exit_lookback"), "出场回看")
    amount = _positive_number(parameters.get("amount"), "数量", "parameters")
    side = _trade_side(parameters)
    normalized: Parameters = {
        "lookback": lookback,
        "exit_lookback": exit_lookback,
        "amount": amount,
    }
    if side == "short":
        normalized["trade_side"] = "short"
    stop_pct = _optional_stop(parameters)
    if stop_pct is not None:
        normalized["stop_pct"] = stop_pct
    return normalized


def _normalize_fade_parameters(parameters: Parameters) -> Parameters:
    if parameters.get("fade") != "close":
        raise BacktestError("fade 只能是 close", "parameters")
    lookback = _positive_int(parameters.get("lookback"), "回看根数")
    exit_lookback = _positive_int(parameters.get("exit_lookback"), "出场回看")
    amount = _positive_number(parameters.get("amount"), "数量", "parameters")
    side = _trade_side(parameters)
    normalized: Parameters = {
        "lookback": lookback,
        "exit_lookback": exit_lookback,
        "amount": amount,
        "trade_side": side,
        "fade": "close",
    }
    stop_pct = _optional_stop(parameters)
    if stop_pct is not None:
        normalized["stop_pct"] = stop_pct
    return normalized


def _trade_side(parameters: Parameters) -> str:
    if "trade_side" not in parameters:
        return "long"
    value = parameters.get("trade_side")
    if value is None or value == "":
        return "long"
    if value == "long":
        return "long"
    if value == "short":
        return "short"
    raise BacktestError("trade_side 只能是 long 或 short", "parameters")


def _optional_stop(parameters: Parameters) -> Optional[float]:
    if "stop_pct" not in parameters:
        return None
    value = parameters.get("stop_pct")
    if value is None or value == "":
        return None
    return _positive_number(value, "止损百分比", "parameters")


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


def _positive_int(value: Any, label: str) -> int:
    if value is None or value == "":
        raise BacktestError("{}不能为空".format(label), "parameters")
    if isinstance(value, bool):
        raise BacktestError("{}必须是大于 0 的整数".format(label), "parameters")
    try:
        number = float(value)
        whole = int(number)
    except (TypeError, ValueError, OverflowError):
        raise BacktestError("{}必须是大于 0 的整数".format(label), "parameters")
    if number <= 0 or number != whole:
        raise BacktestError("{}必须是大于 0 的整数".format(label), "parameters")
    return whole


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

    return _summary(
        "close_crosses_limit",
        trades,
        equity,
        initial_capital,
        skipped_entries,
        position,
    )


def _simulate_breakout(
    parameters: Parameters, candles: List[Candle], initial_capital: float
) -> Dict[str, Any]:
    lookback = int(parameters["lookback"])
    exit_lookback = int(parameters["exit_lookback"])
    amount = float(parameters["amount"])
    stop_pct = parameters.get("stop_pct")
    side = "short" if parameters.get("trade_side") == "short" else "long"
    closes = [float(bar["close"]) for bar in candles]
    cash = initial_capital
    position: Optional[Dict[str, Any]] = None
    trades: List[Dict[str, Any]] = []
    equity: List[Dict[str, Any]] = []
    skipped_entries = 0

    for index, bar in enumerate(candles):
        close = closes[index]
        if position is not None and _exited_extreme(
            closes,
            index,
            exit_lookback,
            float(position["entry_price"]),
            stop_pct,
            side,
        ):
            cash, trade = _close_position(cash, position, close, bar["time"])
            trades.append(trade)
            position = None
        if position is None and _entered_extreme(closes, index, lookback, side):
            if side == "long" and cash + 1e-9 < close * amount:
                skipped_entries += 1
            else:
                cash, position = _open_position(cash, side, close, amount, bar["time"])
        equity.append(
            {"time": bar["time"], "equity": _num(_mark(cash, position, close))}
        )

    return _summary(
        "triggering_close",
        trades,
        equity,
        initial_capital,
        skipped_entries,
        position,
    )


def _simulate_fade(
    parameters: Parameters, candles: List[Candle], initial_capital: float
) -> Dict[str, Any]:
    lookback = int(parameters["lookback"])
    exit_lookback = int(parameters["exit_lookback"])
    amount = float(parameters["amount"])
    stop_pct = parameters.get("stop_pct")
    side = parameters["trade_side"]
    closes = [float(bar["close"]) for bar in candles]
    cash = initial_capital
    position: Optional[Dict[str, Any]] = None
    trades: List[Dict[str, Any]] = []
    equity: List[Dict[str, Any]] = []
    skipped_entries = 0

    for index, bar in enumerate(candles):
        close = closes[index]
        if position is not None and _fade_exited(
            closes,
            index,
            exit_lookback,
            float(position["entry_price"]),
            stop_pct,
            side,
        ):
            cash, trade = _close_position(cash, position, close, bar["time"])
            trades.append(trade)
            position = None
        if position is None and _fade_entered(closes, index, lookback, side):
            if side == "long" and cash + 1e-9 < close * amount:
                skipped_entries += 1
            else:
                cash, position = _open_position(cash, side, close, amount, bar["time"])
        equity.append(
            {"time": bar["time"], "equity": _num(_mark(cash, position, close))}
        )

    return _summary(
        "triggering_close",
        trades,
        equity,
        initial_capital,
        skipped_entries,
        position,
    )


def _fade_entered(closes: List[float], index: int, lookback: int, side: str) -> bool:
    if index < lookback:
        return False
    window = closes[index - lookback : index]
    close = closes[index]
    if side == "long":
        return close < min(window)
    return close > max(window)


def _fade_exited(
    closes: List[float],
    index: int,
    exit_lookback: int,
    entry_price: float,
    stop_pct: Optional[float],
    side: str,
) -> bool:
    close = closes[index]
    if stop_pct is not None:
        if side == "long" and close <= _num(
            entry_price * (1 - float(stop_pct) / 100.0)
        ):
            return True
        if side == "short" and close >= _num(
            entry_price * (1 + float(stop_pct) / 100.0)
        ):
            return True
    if index < exit_lookback:
        return False
    window = closes[index - exit_lookback : index]
    if side == "long":
        return close > max(window)
    return close < min(window)


def _entered_extreme(closes: List[float], index: int, lookback: int, side: str) -> bool:
    if index < lookback:
        return False
    window = closes[index - lookback : index]
    close = closes[index]
    if side == "long":
        return close > max(window)
    return close < min(window)


def _exited_extreme(
    closes: List[float],
    index: int,
    exit_lookback: int,
    entry_price: float,
    stop_pct: Optional[float],
    side: str,
) -> bool:
    close = closes[index]
    if stop_pct is not None:
        if side == "long" and close <= _num(
            entry_price * (1 - float(stop_pct) / 100.0)
        ):
            return True
        if side == "short" and close >= _num(
            entry_price * (1 + float(stop_pct) / 100.0)
        ):
            return True
    if index < exit_lookback:
        return False
    window = closes[index - exit_lookback : index]
    if side == "long":
        return close < min(window)
    return close > max(window)


def _summary(
    fill_rule: str,
    trades: List[Dict[str, Any]],
    equity: List[Dict[str, Any]],
    initial_capital: float,
    skipped_entries: int,
    position: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    final_equity = equity[-1]["equity"]
    realized = _num(sum(float(trade["pnl"]) for trade in trades))
    total_pnl = _num(final_equity - initial_capital)
    wins = len([trade for trade in trades if float(trade["pnl"]) > 0])
    losses = len([trade for trade in trades if float(trade["pnl"]) < 0])
    return {
        "fill_rule": fill_rule,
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
