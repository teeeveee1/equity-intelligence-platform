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
    """Long-only SMA trend strategy. Signal at close, position applied next session."""
    if fee_bps < 0 or slippage_bps < 0:
        raise ValueError("Costs cannot be negative")
    precomputed = {"trade_date", "symbol", "close", "daily_return", "sma_50"}
    data = frame.copy() if precomputed.issubset(frame.columns) else indicators(frame)
    data["desired_position"] = (data["close"] > data["sma_50"]).astype(float)
    data["position"] = data.groupby("symbol", sort=False)["desired_position"].shift(1).fillna(0)
    data["turnover"] = data.groupby("symbol", sort=False)["position"].diff().abs().fillna(data["position"])
    cost = (fee_bps + slippage_bps) / 10000
    data["strategy_return"] = data["position"] * data["daily_return"] - data["turnover"] * cost
    data["benchmark_return"] = data["daily_return"]
    equity = (1 + data["strategy_return"].fillna(0)).cumprod()
    peak = equity.cummax()
    returns = data["strategy_return"].dropna()
    entries = np.flatnonzero(data["position"].diff().fillna(data["position"]).to_numpy() > 0)
    exits = np.flatnonzero(data["position"].diff().fillna(0).to_numpy() < 0)
    completed = []
    for entry in entries:
        exit_candidates = exits[exits > entry]
        if len(exit_candidates):
            end = int(exit_candidates[0])
            completed.append(float((1 + data["strategy_return"].iloc[entry:end + 1].fillna(0)).prod() - 1))
    metrics = {"total_return": float(equity.iloc[-1] - 1) if len(equity) else 0.0,
               "benchmark_return": float((1 + data["benchmark_return"].fillna(0)).prod() - 1),
               "max_drawdown": float((equity / peak - 1).min()) if len(equity) else 0.0,
               "sharpe_annualized": float(returns.mean() / returns.std(ddof=1) * np.sqrt(252)) if len(returns) > 1 and returns.std(ddof=1) else None,
               "trades": int(len(entries)), "completed_trades": len(completed),
               "win_rate": float(np.mean(np.asarray(completed) > 0)) if completed else None,
               "fee_bps": fee_bps, "slippage_bps": slippage_bps,
               "execution": "signal uses close; position starts next available session", "strategy": "long when close > SMA50; otherwise cash"}
    data["equity_curve"] = equity
    return data, metrics


def portfolio_backtest(frame: pd.DataFrame, fee_bps: float = 10, slippage_bps: float = 5) -> tuple[pd.DataFrame, dict]:
    """Equal-weight the available SMA50-long signals across supplied symbols.

    This accepts a bounded portfolio slice rather than loading the full market.
    Signals are shifted one observation per security; weights are computed from
    the active positions on each trade date and transaction costs apply to
    changes in portfolio weights.
    """
    if fee_bps < 0 or slippage_bps < 0:
        raise ValueError("Costs cannot be negative")
    data = indicators(frame)
    data["desired_position"] = (data["close"] > data["sma_50"]).astype(float)
    data["position"] = data.groupby("symbol", sort=False)["desired_position"].shift(1).fillna(0)
    active = data.groupby("trade_date")["position"].transform("sum")
    data["weight"] = data["position"] / active.replace(0, np.nan)
    data["weight"] = data["weight"].fillna(0)
    previous_weight = data.groupby("symbol", sort=False)["weight"].shift(1).fillna(0)
    data["weight_turnover"] = (data["weight"] - previous_weight).abs()
    cost = (fee_bps + slippage_bps) / 10000
    data["net_asset_contribution"] = data["weight"] * data["daily_return"].fillna(0) - data["weight_turnover"] * cost
    portfolio = data.groupby("trade_date", as_index=False).agg(
        strategy_return=("net_asset_contribution", "sum"),
        benchmark_return=("daily_return", "mean"),
        active_securities=("position", "sum"),
        gross_exposure=("weight", "sum"),
        turnover=("weight_turnover", "sum"),
    ).sort_values("trade_date")
    portfolio["benchmark_return"] = portfolio["benchmark_return"].fillna(0)
    portfolio["equity_curve"] = (1 + portfolio["strategy_return"]).cumprod()
    portfolio["benchmark_equity"] = (1 + portfolio["benchmark_return"]).cumprod()
    peak = pd.concat([pd.Series([1.0]), portfolio["equity_curve"].reset_index(drop=True)]).cummax().iloc[1:].reset_index(drop=True)
    returns = portfolio["strategy_return"]
    metrics = {
        "total_return": float(portfolio["equity_curve"].iloc[-1] - 1) if len(portfolio) else 0.0,
        "benchmark_return": float(portfolio["benchmark_equity"].iloc[-1] - 1) if len(portfolio) else 0.0,
        "max_drawdown": float((portfolio["equity_curve"].reset_index(drop=True) / peak - 1).min()) if len(portfolio) else 0.0,
        "sharpe_annualized": float(returns.mean() / returns.std(ddof=1) * np.sqrt(252)) if len(returns) > 1 and returns.std(ddof=1) else None,
        "entries": int(data.groupby("symbol", sort=False)["position"].diff().fillna(data["position"]).gt(0).sum()),
        "positive_session_rate": float(returns.gt(0).mean()) if len(returns) else None,
        "fee_bps": fee_bps, "slippage_bps": slippage_bps,
        "execution": "each security signal uses its close; position starts next available session",
        "strategy": "equal-weight all active securities with close above SMA50; otherwise cash",
        "portfolio_symbols": int(data["symbol"].nunique()),
    }
    return portfolio, metrics
