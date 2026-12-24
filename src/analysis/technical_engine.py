"""Deterministic, explainable technical analysis for NSE daily bars."""
from __future__ import annotations

import numpy as np
import pandas as pd


def _wilder_average(values: pd.Series, window: int = 14) -> pd.Series:
    """Wilder RMA with an initial simple-average seed and gap-safe reset."""
    raw = values.to_numpy(dtype=float)
    result = np.full(len(raw), np.nan)
    run_start = 0
    i = 0
    while i < len(raw):
        if not np.isfinite(raw[i]):
            i += 1
            run_start = i
            continue
        seed_end = run_start + window - 1
        if i == seed_end:
            result[i] = np.mean(raw[run_start:i + 1])
        elif i > seed_end:
            result[i] = (result[i - 1] * (window - 1) + raw[i]) / window
        i += 1
    return pd.Series(result, index=values.index)


def indicators(frame: pd.DataFrame) -> pd.DataFrame:
    required = {"trade_date", "symbol", "close", "volume"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing indicator columns: {sorted(missing)}")
    out = frame.copy()
    # The ingestion table remains raw. Callers that have run the corporate-action
    # transform pass its adjusted columns here; technical calculations use those
    # prices while keeping the source values available as raw_* columns.
    for column in ("open", "high", "low", "close"):
        adjusted = f"adjusted_{column}"
        if adjusted in out:
            if f"raw_{column}" not in out:
                out[f"raw_{column}"] = out[column]
            out[column] = out[adjusted]
    out["trade_date"] = pd.to_datetime(out["trade_date"])
    out = out.sort_values(["symbol", "trade_date"], kind="stable")
    if "adjusted_previous_close" in out:
        if "raw_previous_close" not in out and "previous_close" in out:
            out["raw_previous_close"] = out["previous_close"]
        out["previous_close"] = out["adjusted_previous_close"]
    groups = out.groupby("symbol", sort=False, group_keys=False)
    out["daily_return"] = groups["close"].pct_change(fill_method=None)
    if "adjusted_previous_close" in out:
        reference_return = out["close"].div(out["adjusted_previous_close"].where(out["adjusted_previous_close"] > 0)).sub(1)
        has_prior_observation = out.groupby("symbol", sort=False).cumcount().gt(0)
        use_reference = reference_return.notna() & has_prior_observation
        out.loc[use_reference, "daily_return"] = reference_return.loc[use_reference]
    out["cumulative_return"] = groups["close"].transform(lambda s: s / s.dropna().iloc[0] - 1 if s.notna().any() else s)
    for window in (20, 50, 200):
        out[f"sma_{window}"] = groups["close"].transform(lambda s: s.rolling(window, min_periods=window).mean())
    out["ema_12"] = groups["close"].transform(lambda s: s.ewm(span=12, min_periods=12, adjust=False).mean())
    out["ema_26"] = groups["close"].transform(lambda s: s.ewm(span=26, min_periods=26, adjust=False).mean())
    out["macd"] = out["ema_12"] - out["ema_26"]
    out["macd_signal"] = out.groupby("symbol", sort=False)["macd"].transform(lambda s: s.ewm(span=9, min_periods=9, adjust=False).mean())
    delta = groups["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.groupby(out["symbol"], sort=False).transform(_wilder_average)
    avg_loss = loss.groupby(out["symbol"], sort=False).transform(_wilder_average)
    rs = avg_gain / avg_loss.replace(0, np.nan)
    out["rsi_14"] = (100 - 100 / (1 + rs)).where(avg_loss.ne(0), 100)
    out["volatility_20"] = groups["daily_return"].transform(lambda s: s.rolling(20, min_periods=20).std(ddof=1) * np.sqrt(252))
    out["volume_sma_20"] = groups["volume"].transform(lambda s: s.rolling(20, min_periods=20).mean())
    out["volume_ratio_20"] = out["volume"] / out["volume_sma_20"].replace(0, np.nan)
    out["running_peak"] = groups["close"].cummax()
    out["drawdown"] = out["close"] / out["running_peak"] - 1
    out["trend"] = np.select([out["close"].gt(out["sma_50"]), out["close"].lt(out["sma_50"])], ["UP", "DOWN"], default="UNKNOWN")
    return out


def explain_signal(row: pd.Series) -> dict:
    """Score transparent trend/momentum/volume evidence; neutral on warm-up rows."""
    checks = [row.get("close", np.nan) > row.get("sma_50", np.nan),
              row.get("macd", np.nan) > row.get("macd_signal", np.nan),
              50 < row.get("rsi_14", np.nan) < 70]
    valid = all(pd.notna(x) for x in [row.get("sma_50"), row.get("macd"), row.get("macd_signal"), row.get("rsi_14")])
    if not valid:
        return {"signal": "HOLD", "score": 0, "confidence": 0, "explanation": "Insufficient indicator history; remain neutral.", "risk": "Indicator history is incomplete.", "invalidation": "Reassess after 50 sessions and valid RSI/MACD warm-up."}
    score = sum(bool(x) for x in checks) - sum(bool(x) for x in [row["close"] < row["sma_50"], row["macd"] < row["macd_signal"], row["rsi_14"] < 40])
    vol = row.get("volume_ratio_20", np.nan)
    label = "BUY" if score >= 2 else "SELL" if score <= -2 else "HOLD"
    trend_text = "above" if row["close"] > row["sma_50"] else "below" if row["close"] < row["sma_50"] else "at"
    if pd.isna(vol):
        volume_text = "volume confirmation unavailable"
    elif vol >= 1.2:
        volume_text = f"volume {vol:.2f}x 20-session average; participation confirms the move"
    elif vol < 0.8:
        volume_text = f"volume {vol:.2f}x 20-session average; thin participation contradicts the move"
    else:
        volume_text = f"volume {vol:.2f}x 20-session average; participation is neutral"
    reasons = [f"trend {trend_text} 50-session SMA", f"MACD={'positive' if checks[1] else 'negative'} vs signal", f"RSI={row['rsi_14']:.1f}", volume_text]
    invalidation = "Close crossing the 50-session SMA or MACD crossing the signal line invalidates the directional case."
    risk = "volatility history unavailable"
    if pd.notna(row.get("volatility_20")):
        risk = f"annualized 20-session volatility {row['volatility_20']:.1%}"
    if pd.notna(row.get("drawdown")):
        risk += f"; current drawdown {row['drawdown']:.1%}"
    return {"signal": label, "score": score, "confidence": int(round(abs(score) / 3 * 100)),
            "explanation": "; ".join(reasons), "risk": risk, "invalidation": invalidation}


def backtest(frame: pd.DataFrame, fee_bps: float = 10, slippage_bps: float = 5) -> tuple[pd.DataFrame, dict]:
    """Long-only SMA50 strategy with next-session-open execution.

    A valid close above SMA50 is observed after session t closes. The resulting
    target is executed at session t+1 open. The old position earns the close to
    open return; the new position earns open to close. If the open field is
    absent entirely, next-session-close execution is used. A present but invalid
    open defers the trade and preserves the existing position for that session.
    """
    if fee_bps < 0 or slippage_bps < 0:
        raise ValueError("Costs cannot be negative")
    precomputed = {"trade_date", "symbol", "close", "daily_return", "sma_50"}
    data = frame.copy() if precomputed.issubset(frame.columns) else indicators(frame)
    data = data.sort_values(["symbol", "trade_date"], kind="stable").reset_index(drop=True)
    cost_rate = (fee_bps + slippage_bps) / 10000
    data["desired_position"] = np.nan
    data["target_position"] = 0.0
    data["position"] = 0.0
    data["overnight_return"] = np.nan
    data["intraday_return"] = np.nan
    data["turnover"] = 0.0
    data["transaction_cost"] = 0.0
    data["execution_price"] = np.nan
    data["execution_type"] = "NONE"
    data["strategy_return"] = np.nan
    data["benchmark_return"] = np.nan

    for _, group in data.groupby("symbol", sort=False):
        indices = group.index.to_numpy()
        closes = pd.to_numeric(group["close"], errors="coerce")
        sma = pd.to_numeric(group["sma_50"], errors="coerce")
        valid_signal = closes.gt(0) & np.isfinite(closes) & sma.notna() & np.isfinite(sma)
        signal = (closes.gt(sma).astype(float)).where(valid_signal)
        target = signal.ffill().shift(1).fillna(0.0)
        data.loc[indices, "desired_position"] = signal.to_numpy()
        data.loc[indices, "target_position"] = target.to_numpy()
        previous_close = None
        previous_position = 0.0
        has_open_column = "open" in data.columns
        for index in indices:
            close = pd.to_numeric(pd.Series([data.at[index, "close"]]), errors="coerce").iloc[0]
            close_valid = pd.notna(close) and np.isfinite(close) and close > 0
            target_position = float(data.at[index, "target_position"])
            if not close_valid:
                data.at[index, "position"] = previous_position
                data.at[index, "strategy_return"] = np.nan
                continue
            benchmark_return = close / previous_close - 1 if previous_close is not None else np.nan
            data.at[index, "benchmark_return"] = benchmark_return
            if has_open_column:
                open_price = pd.to_numeric(pd.Series([data.at[index, "open"]]), errors="coerce").iloc[0]
                open_valid = pd.notna(open_price) and np.isfinite(open_price) and open_price > 0
                if open_valid:
                    overnight = open_price / previous_close - 1 if previous_close is not None else 0.0
                    intraday = close / open_price - 1
                    turnover = abs(target_position - previous_position)
                    transaction_cost = turnover * cost_rate
                    strategy_return = ((1 + previous_position * overnight) *
                                       (1 - transaction_cost) *
                                       (1 + target_position * intraday) - 1)
                    data.at[index, "overnight_return"] = overnight
                    data.at[index, "intraday_return"] = intraday
                    data.at[index, "turnover"] = turnover
                    data.at[index, "transaction_cost"] = transaction_cost
                    data.at[index, "execution_price"] = open_price
                    data.at[index, "execution_type"] = "NEXT_OPEN"
                    previous_position = target_position
                else:
                    turnover = 0.0
                    strategy_return = previous_position * benchmark_return if pd.notna(benchmark_return) else 0.0
                    data.at[index, "execution_type"] = "DEFERRED_INVALID_OPEN"
                data.at[index, "position"] = previous_position
                data.at[index, "strategy_return"] = strategy_return
            else:
                # Close-only inputs execute at the next available close. The
                # old holding earns the close-to-close move; the new one starts
                # earning from the following observation.
                turnover = abs(target_position - previous_position)
                gross = previous_position * benchmark_return if pd.notna(benchmark_return) else 0.0
                transaction_cost = turnover * cost_rate
                data.at[index, "strategy_return"] = (1 + gross) * (1 - transaction_cost) - 1
                data.at[index, "turnover"] = turnover
                data.at[index, "transaction_cost"] = transaction_cost
                data.at[index, "execution_price"] = close
                data.at[index, "execution_type"] = "NEXT_CLOSE_FALLBACK"
                previous_position = target_position
                data.at[index, "position"] = previous_position
            previous_close = close

    daily_strategy = data["strategy_return"].fillna(0.0)
    equity = (1 + daily_strategy).cumprod()
    peak = pd.concat([pd.Series([1.0]), equity.reset_index(drop=True)]).cummax().iloc[1:].reset_index(drop=True)
    returns = data["strategy_return"].dropna()
    executed_changes = data.groupby("symbol", sort=False)["position"].diff().fillna(data["position"])
    entries = np.flatnonzero(executed_changes.to_numpy() > 0)
    exits = np.flatnonzero(executed_changes.to_numpy() < 0)
    completed = []
    for entry in entries:
        exit_candidates = exits[exits > entry]
        if len(exit_candidates):
            end = int(exit_candidates[0])
            completed.append(float((1 + daily_strategy.iloc[entry:end + 1]).prod() - 1))
    benchmark = (1 + data["benchmark_return"].fillna(0.0)).cumprod()
    metrics = {"total_return": float(equity.iloc[-1] - 1) if len(equity) else 0.0,
               "benchmark_return": float(benchmark.iloc[-1] - 1) if len(benchmark) else 0.0,
               "max_drawdown": float((equity.reset_index(drop=True) / peak - 1).min()) if len(equity) else 0.0,
               "sharpe_annualized": float(returns.mean() / returns.std(ddof=1) * np.sqrt(252)) if len(returns) > 1 and returns.std(ddof=1) else None,
               "trades": int(len(entries)), "completed_trades": len(completed),
               "win_rate": float(np.mean(np.asarray(completed) > 0)) if completed else None,
               "fee_bps": fee_bps, "slippage_bps": slippage_bps,
               "execution": "signal after close; execute next session open; defer invalid open; close-only inputs execute next session close",
               "cash_treatment": "cash earns 0%; inactive position weight is 0",
               "strategy": "long when close > SMA50; otherwise cash"}
    data["equity_curve"] = equity.to_numpy()
    data["benchmark_equity"] = benchmark.to_numpy()
    return data, metrics


def portfolio_backtest(frame: pd.DataFrame, fee_bps: float = 10, slippage_bps: float = 5) -> tuple[pd.DataFrame, dict]:
    """Equal-weight active SMA50 signals, executed at the next session open.

    Signals become available after each security's close. Open-to-close returns
    belong to the post-trade weights; close-to-open returns belong to the
    pre-trade holdings. Before daily rebalancing, prior weights drift with
    overnight returns, and costs apply to the gross absolute notional traded.
    Cash earns zero. If an open needed for a rebalance is invalid/missing, the
    whole rebalance is deferred for that date and existing holdings are marked
    using available close-to-close returns. If the input has no open column at
    all, the next available close is the execution fallback.
    """
    if fee_bps < 0 or slippage_bps < 0:
        raise ValueError("Costs cannot be negative")
    data = indicators(frame).sort_values(["trade_date", "symbol"], kind="stable").reset_index(drop=True)
    valid_signal = data["close"].gt(0) & np.isfinite(data["close"]) & data["sma_50"].notna() & np.isfinite(data["sma_50"])
    data["desired_position"] = (data["close"].gt(data["sma_50"]).astype(float)).where(valid_signal)
    data["target_position"] = data.groupby("symbol", sort=False)["desired_position"].transform(
        lambda values: values.ffill().shift(1)
    ).fillna(0.0)
    symbols = list(data["symbol"].drop_duplicates())
    dates = sorted(data["trade_date"].drop_duplicates())
    symbol_rows = {symbol: group.set_index("trade_date", drop=False) for symbol, group in data.groupby("symbol", sort=False)}
    holdings: dict[str, float] = {}
    cash_weight = 1.0
    last_close: dict[str, float] = {}
    rows = []
    cost_rate = (fee_bps + slippage_bps) / 10000
    entry_count = 0
    for trade_date in dates:
        day = {symbol: table.loc[trade_date] for symbol, table in symbol_rows.items() if trade_date in table.index}
        close_returns: dict[str, float] = {}
        for symbol, row in day.items():
            close = pd.to_numeric(pd.Series([row["close"]]), errors="coerce").iloc[0]
            close_returns[symbol] = (float(close / last_close[symbol] - 1)
                                     if pd.notna(close) and np.isfinite(close) and close > 0 and symbol in last_close else np.nan)
        valid_benchmark = [value for value in close_returns.values() if pd.notna(value)]
        benchmark_return = float(np.mean(valid_benchmark)) if valid_benchmark else np.nan
        target_flags = {symbol: float(row["target_position"]) for symbol, row in day.items()}
        relevant = {symbol for symbol, weight in holdings.items() if weight > 1e-12}
        relevant.update(symbol for symbol, active_flag in target_flags.items() if active_flag > 0)
        has_open_column = "open" in data.columns
        all_relevant_open = has_open_column
        for symbol in relevant:
            if not has_open_column:
                break
            row = day.get(symbol)
            if row is None:
                all_relevant_open = False
                break
            open_price = pd.to_numeric(pd.Series([row.get("open", np.nan)]), errors="coerce").iloc[0]
            close = pd.to_numeric(pd.Series([row["close"]]), errors="coerce").iloc[0]
            if pd.isna(open_price) or not np.isfinite(open_price) or open_price <= 0 or pd.isna(close) or not np.isfinite(close) or close <= 0:
                all_relevant_open = False
                break

        turnover = 0.0
        transaction_cost = 0.0
        overnight_return = 0.0
        intraday_return = 0.0
        if not has_open_column:
            target_symbols = [symbol for symbol, flag in target_flags.items() if flag > 0]
            target = {symbol: (1.0 / len(target_symbols) if symbol in target_symbols else 0.0) for symbol in symbols}
            gross_close_return = float(sum(weight * (close_returns.get(symbol, 0.0) if pd.notna(close_returns.get(symbol, np.nan)) else 0.0)
                                           for symbol, weight in holdings.items()))
            close_growth = 1 + gross_close_return
            drifted_holdings = ({symbol: weight * (1 + (close_returns.get(symbol, 0.0) if pd.notna(close_returns.get(symbol, np.nan)) else 0.0)) / close_growth
                                for symbol, weight in holdings.items()} if close_growth > 0 else dict(holdings))
            turnover = float(sum(abs(target.get(symbol, 0.0) - drifted_holdings.get(symbol, 0.0)) for symbol in symbols))
            transaction_cost = turnover * cost_rate
            strategy_return = (1 + gross_close_return) * (1 - transaction_cost) - 1
            entry_count += sum(1 for symbol, weight in target.items() if weight > 0 and holdings.get(symbol, 0.0) <= 1e-12)
            holdings = {symbol: weight for symbol, weight in target.items() if weight > 0}
            cash_weight = 1.0 - sum(holdings.values())
            execution_type = "NEXT_CLOSE_FALLBACK"
        elif all_relevant_open:
            overnight_asset = {}
            for symbol, weight in holdings.items():
                row = day.get(symbol)
                if row is not None and symbol in last_close:
                    overnight_asset[symbol] = float(row["open"] / last_close[symbol] - 1)
                else:
                    overnight_asset[symbol] = 0.0
            overnight_return = float(sum(weight * overnight_asset.get(symbol, 0.0) for symbol, weight in holdings.items()))
            overnight_factor = 1 + overnight_return
            drifted = {symbol: weight * (1 + overnight_asset.get(symbol, 0.0)) / overnight_factor
                       for symbol, weight in holdings.items()} if overnight_factor > 0 else dict(holdings)
            drifted_cash = cash_weight / overnight_factor if overnight_factor > 0 else cash_weight
            active_symbols = [symbol for symbol, flag in target_flags.items() if flag > 0]
            target = {symbol: (1.0 / len(active_symbols) if symbol in active_symbols else 0.0) for symbol in symbols}
            turnover = float(sum(abs(target.get(symbol, 0.0) - drifted.get(symbol, 0.0)) for symbol in symbols))
            transaction_cost = turnover * cost_rate
            intraday_asset = {}
            for symbol in active_symbols:
                row = day[symbol]
                intraday_asset[symbol] = float(row["close"] / row["open"] - 1)
            intraday_return = float(sum(weight * intraday_asset.get(symbol, 0.0) for symbol, weight in target.items()))
            strategy_return = overnight_factor * (1 - transaction_cost) * (1 + intraday_return) - 1
            next_holdings = {symbol: weight * (1 + intraday_asset.get(symbol, 0.0)) / (1 + intraday_return)
                             for symbol, weight in target.items() if weight > 0 and 1 + intraday_return > 0}
            next_cash = (1.0 - sum(target.values())) / (1 + intraday_return) if 1 + intraday_return > 0 else 1.0
            entry_count += sum(1 for symbol, weight in target.items() if weight > 0 and drifted.get(symbol, 0.0) <= 1e-12)
            holdings, cash_weight = next_holdings, next_cash
            execution_type = "NEXT_OPEN"
        else:
            # No trade is made where the required open/close is unavailable.
            # Existing positions receive available close-to-close returns.
            strategy_return = float(sum(weight * (close_returns.get(symbol, 0.0) if pd.notna(close_returns.get(symbol, np.nan)) else 0.0)
                                        for symbol, weight in holdings.items()))
            growth = 1 + strategy_return
            if growth > 0:
                holdings = {symbol: weight * (1 + (close_returns.get(symbol, 0.0) if pd.notna(close_returns.get(symbol, np.nan)) else 0.0)) / growth
                            for symbol, weight in holdings.items()}
                cash_weight = cash_weight / growth
            execution_type = "DEFERRED_INVALID_OPEN"

        for symbol, row in day.items():
            close = pd.to_numeric(pd.Series([row["close"]]), errors="coerce").iloc[0]
            if pd.notna(close) and np.isfinite(close) and close > 0:
                last_close[symbol] = float(close)
        rows.append({"trade_date": trade_date, "strategy_return": strategy_return,
            "benchmark_return": benchmark_return, "active_securities": int(sum(weight > 1e-12 for weight in holdings.values())),
            "gross_exposure": float(sum(holdings.values())), "cash_weight": float(cash_weight),
            "turnover": turnover, "transaction_cost": transaction_cost,
            "overnight_return": overnight_return, "intraday_return": intraday_return,
            "execution_type": execution_type})
    portfolio = pd.DataFrame(rows).sort_values("trade_date").reset_index(drop=True)
    portfolio["benchmark_return"] = portfolio["benchmark_return"].fillna(0.0)
    portfolio["equity_curve"] = (1 + portfolio["strategy_return"].fillna(0.0)).cumprod()
    portfolio["benchmark_equity"] = (1 + portfolio["benchmark_return"]).cumprod()
    peak = pd.concat([pd.Series([1.0]), portfolio["equity_curve"]]).cummax().iloc[1:].reset_index(drop=True)
    returns = portfolio["strategy_return"].dropna()
    metrics = {
        "total_return": float(portfolio["equity_curve"].iloc[-1] - 1) if len(portfolio) else 0.0,
        "benchmark_return": float(portfolio["benchmark_equity"].iloc[-1] - 1) if len(portfolio) else 0.0,
        "max_drawdown": float((portfolio["equity_curve"].reset_index(drop=True) / peak - 1).min()) if len(portfolio) else 0.0,
        "sharpe_annualized": float(returns.mean() / returns.std(ddof=1) * np.sqrt(252)) if len(returns) > 1 and returns.std(ddof=1) else None,
        "entries": int(entry_count),
        "positive_session_rate": float(returns.gt(0).mean()) if len(returns) else None,
        "fee_bps": fee_bps, "slippage_bps": slippage_bps,
        "execution": "signals after close; rebalance at next session open; defer the whole rebalance if a required open/close is invalid; close-only inputs execute next session close",
        "cost_basis": "gross absolute security-weight turnover including drift before rebalance",
        "cash_treatment": "uninvested weight remains cash and earns 0%",
        "strategy": "equal-weight all active securities with close above SMA50; otherwise cash",
        "portfolio_symbols": int(data["symbol"].nunique()),
    }
    return portfolio, metrics
