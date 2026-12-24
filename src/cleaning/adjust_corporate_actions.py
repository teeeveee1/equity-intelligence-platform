"""Non-destructive historical price adjustment using the reviewed action ledger.

This module creates adjusted columns beside raw Bhavcopy values. It does not
write to a source file or connect to indicators, dashboards, or backtests.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
LEDGER_PATH = ROOT / "data/reference/corporate_actions.csv"
ADJUSTMENT_VERSION = "corporate-actions-v1"
SUPPORTED_EQUITY_SERIES = frozenset({"EQ", "BE", "BZ", "SM", "ST", "SZ"})
OHLC_COLUMNS = ("open", "high", "low", "close")
LEDGER_COLUMNS = {
    "action_id", "affected_symbol", "source_segment", "action_type",
    "ex_date", "price_adjustment_factor", "fact_status", "factor_status",
}


def load_corporate_action_ledger(path: Path | str = LEDGER_PATH) -> pd.DataFrame:
    """Read and validate the reviewed ledger without changing it."""
    ledger = pd.read_csv(path, dtype={"action_id": "string", "affected_symbol": "string"})
    missing = LEDGER_COLUMNS - set(ledger.columns)
    if missing:
        raise ValueError(f"Corporate-action ledger is missing columns: {sorted(missing)}")
    if ledger["action_id"].isna().any() or ledger["action_id"].duplicated().any():
        raise ValueError("Corporate-action IDs must be present and unique")
    if not ledger["fact_status"].eq("CONFIRMED").all():
        raise ValueError("Only actions with confirmed event facts can be applied")
    ledger["ex_date"] = pd.to_datetime(ledger["ex_date"], errors="raise").dt.normalize()
    ledger["price_adjustment_factor"] = pd.to_numeric(
        ledger["price_adjustment_factor"], errors="raise"
    )
    factors = ledger["price_adjustment_factor"].to_numpy(dtype=float)
    if not np.isfinite(factors).all() or (factors <= 0).any():
        raise ValueError("Corporate-action price factors must be finite and positive")
    ledger["affected_symbol"] = ledger["affected_symbol"].str.strip().str.upper()
    ledger["source_segment"] = ledger["source_segment"].str.strip().str.upper()
    return ledger.sort_values(["ex_date", "action_id"], kind="stable").reset_index(drop=True)


def adjust_prices(
    frame: pd.DataFrame,
    actions: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Return a copy with corporate-action-adjusted OHLC and prior close.

    Each event's multiplicative factor is applied to rows strictly before its
    ex-date. The event is also applied to ``previous_close`` on the ex-date so
    that adjusted prior close and the preceding adjusted close share the same
    price basis. All input/raw columns retain their original values.

    If ``series`` and ``source_segment`` are present, only the listed project
    equity series in the event's source segment are affected. Without those
    columns, callers must pass an equity-only frame for the affected symbols.
    """
    required = {"trade_date", "symbol", *OHLC_COLUMNS}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Price frame is missing columns: {sorted(missing)}")

    ledger = load_corporate_action_ledger() if actions is None else actions.copy(deep=True)
    missing_ledger = LEDGER_COLUMNS - set(ledger.columns)
    if missing_ledger:
        raise ValueError(f"Corporate-action data is missing columns: {sorted(missing_ledger)}")
    ledger["ex_date"] = pd.to_datetime(ledger["ex_date"], errors="raise").dt.normalize()
    ledger["price_adjustment_factor"] = pd.to_numeric(
        ledger["price_adjustment_factor"], errors="raise"
    )
    ledger["affected_symbol"] = ledger["affected_symbol"].astype("string").str.strip().str.upper()
    ledger["source_segment"] = ledger["source_segment"].astype("string").str.strip().str.upper()
    if ledger["action_id"].isna().any() or ledger["action_id"].duplicated().any():
        raise ValueError("Corporate-action IDs must be present and unique")
    if not ledger["fact_status"].eq("CONFIRMED").all():
        raise ValueError("Only actions with confirmed event facts can be applied")
    factors_in_ledger = ledger["price_adjustment_factor"].to_numpy(dtype=float)
    if not np.isfinite(factors_in_ledger).all() or (factors_in_ledger <= 0).any():
        raise ValueError("Corporate-action price factors must be finite and positive")

    out = frame.copy(deep=True)
    dates = pd.to_datetime(out["trade_date"], errors="raise").dt.normalize()
    symbols = out["symbol"].astype("string").str.strip().str.upper()
    prices = out.loc[:, OHLC_COLUMNS].apply(pd.to_numeric, errors="raise").to_numpy(dtype=float)
    if not np.isfinite(prices).all():
        raise ValueError("Raw OHLC values must be finite before adjustment")
    open_, high, low, close = (prices[:, i] for i in range(4))
    if (open_ < 0).any() or (low < 0).any() or (close < 0).any():
        raise ValueError("Raw OHLC values cannot be negative")
    if (high < np.maximum.reduce([open_, low, close])).any():
        raise ValueError("Raw OHLC violates high >= open, low, and close")
    if (low > np.minimum.reduce([open_, high, close])).any():
        raise ValueError("Raw OHLC violates low <= open, high, and close")

    price_factor = np.ones(len(out), dtype=float)
    previous_close_factor = np.ones(len(out), dtype=float)
    price_events: list[list[str]] = [[] for _ in range(len(out))]
    previous_close_events: list[list[str]] = [[] for _ in range(len(out))]
    series = out["series"].astype("string").str.strip().str.upper() if "series" in out else None
    segments = out["source_segment"].astype("string").str.strip().str.upper() if "source_segment" in out else None

    for action in ledger.sort_values(["ex_date", "action_id"], kind="stable").to_dict("records"):
        eligible = symbols.eq(str(action["affected_symbol"]).strip().upper()).fillna(False)
        if segments is not None:
            eligible &= segments.eq(str(action["source_segment"]).strip().upper()).fillna(False)
        if series is not None:
            eligible &= series.isin(SUPPORTED_EQUITY_SERIES)
        ex_date = pd.Timestamp(action["ex_date"]).normalize()
        factor = float(action["price_adjustment_factor"])
        event_id = str(action["action_id"])
        price_mask = eligible & dates.lt(ex_date)
        previous_mask = eligible & dates.le(ex_date)
        price_factor[price_mask.to_numpy()] *= factor
        previous_close_factor[previous_mask.to_numpy()] *= factor
        for i in np.flatnonzero(price_mask.to_numpy()):
            price_events[i].append(event_id)
        for i in np.flatnonzero(previous_mask.to_numpy()):
            previous_close_events[i].append(event_id)

    out["price_adjustment_factor"] = price_factor
    out["previous_close_adjustment_factor"] = previous_close_factor
    for column in OHLC_COLUMNS:
        out[f"adjusted_{column}"] = pd.to_numeric(out[column], errors="raise") * price_factor
    if "previous_close" in out:
        out["adjusted_previous_close"] = (
            pd.to_numeric(out["previous_close"], errors="raise") * previous_close_factor
        )
    out["corporate_action_ids"] = [";".join(ids) for ids in price_events]
    out["previous_close_action_ids"] = [";".join(ids) for ids in previous_close_events]
    out["corporate_action_adjustment_version"] = ADJUSTMENT_VERSION
    return out
