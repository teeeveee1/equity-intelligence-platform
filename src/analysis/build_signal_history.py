"""Create reproducible historical signal records from PostgreSQL by security."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from database.connect_db import engine
from src.cleaning.adjust_corporate_actions import ADJUSTMENT_VERSION, adjust_prices
from src.analysis.technical_engine import backtest, explain_signal, indicators

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/processed/market/signals"
PER_SECURITY = OUT / "by_equity_security"
EQUITY_SERIES = "'EQ','BE','BZ','SM','ST','SZ'"
SIGNAL_CALCULATION_VERSION = "signal-history-v2-next-open"


def saved_signal_action(saved: dict, expected_rows: int, expected_last: str) -> str:
    """Return resume/rebuild for same-lineage signal outputs; reject changed lineage."""
    if saved.get("rows") != expected_rows or saved.get("last_trade_date") != expected_last:
        return "lineage_changed"
    if (saved.get("corporate_action_adjustment_version") != ADJUSTMENT_VERSION or
            saved.get("signal_calculation_version") != SIGNAL_CALCULATION_VERSION):
        return "rebuild"
    return "resume"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build() -> dict:
    PER_SECURITY.mkdir(parents=True, exist_ok=True)
    with engine.connect() as connection:
        keys = pd.read_sql_query(text(f"SELECT symbol, series, COUNT(*) AS expected_rows, MAX(trade_date) AS expected_last_date FROM daily_prices WHERE source_segment='MAIN_BOARD' AND symbol IS NOT NULL AND BTRIM(symbol)<>'' AND series IN ({EQUITY_SERIES}) AND open >= 0 AND high >= GREATEST(open, low, close) AND low <= LEAST(open, high, close) AND close >= 0 AND volume >= 0 AND turnover >= 0 GROUP BY symbol, series ORDER BY symbol, series"), connection)
    latest_rows, manifest_rows = [], []
    for index, pair in enumerate(keys.itertuples(index=False), 1):
        symbol, series = str(pair.symbol), str(pair.series)
        key = f"{symbol}|{series}"
        suffix = hashlib.sha1(key.encode()).hexdigest()[:10]
        slug = re.sub(r"[^A-Za-z0-9_-]+", "_", symbol)[:40]
        path = PER_SECURITY / f"{slug}_{suffix}.signals.csv.gz"
        meta = path.with_suffix(path.suffix + ".json")
        expected_rows = int(pair.expected_rows)
        expected_last = pd.Timestamp(pair.expected_last_date).date().isoformat()
        if path.exists() and meta.exists():
            saved = json.loads(meta.read_text(encoding="utf-8"))
            saved_action = saved_signal_action(saved, expected_rows, expected_last)
            if saved_action == "resume":
                latest_rows.append(saved["latest"])
                manifest_rows.append({"symbol":symbol,"series":series,"rows":expected_rows,"file":path.name,"resumed":True})
                continue
            if saved_action == "lineage_changed":
                raise RuntimeError(f"Existing signal history has different database lineage; review before replacing: {path}")
        orphan_output = path.exists() and not meta.exists()
        if meta.exists() and not path.exists():
            raise RuntimeError(f"Partial signal output exists; refusing to overwrite: {path}")
        query = text("""SELECT trade_date, symbol, series, open, high, low, close,
                             previous_close, volume, turnover
                      FROM daily_prices
                      WHERE source_segment='MAIN_BOARD' AND symbol=:symbol AND series=:series
                        AND open >= 0 AND high >= GREATEST(open, low, close) AND low <= LEAST(open, high, close)
                        AND close >= 0 AND volume >= 0 AND turnover >= 0
                      ORDER BY trade_date""")
        with engine.connect() as connection:
            frame = pd.read_sql_query(query, connection, params={"symbol": symbol, "series": series}, parse_dates=["trade_date"])
        if frame.empty:
            continue
        if len(frame) != expected_rows or pd.Timestamp(frame["trade_date"].iloc[-1]).date().isoformat() != expected_last:
            raise RuntimeError(f"Database changed while signal history was being generated: {symbol}/{series}")
        adjusted = adjust_prices(frame)
        features = indicators(adjusted)
        signal_frame = features.apply(explain_signal, axis=1, result_type="expand")
        export_cols = ["trade_date", "symbol", "series", "close", "raw_close", "adjusted_close", "adjusted_previous_close", "price_adjustment_factor", "daily_return", "sma_20", "sma_50", "sma_200", "ema_12", "ema_26", "rsi_14", "macd", "macd_signal", "volatility_20", "volume_ratio_20", "drawdown"]
        output = pd.concat([features[export_cols], signal_frame], axis=1)
        latest = output.iloc[-1].to_dict()
        temp = path.with_suffix(path.suffix + ".tmp")
        output.to_csv(temp, index=False, compression={"method":"gzip", "mtime":0}, date_format="%Y-%m-%d")
        if orphan_output:
            if sha256(temp) != sha256(path):
                temp.unlink(missing_ok=True)
                raise RuntimeError(f"Orphan signal output differs from current database data; preserved for review: {path}")
            temp.unlink(missing_ok=True)
        else:
            temp.replace(path)
        _, bt = backtest(features)
        latest_dict = {k: (v.item() if hasattr(v, "item") else v) for k, v in latest.items()}
        latest_dict["trade_date"] = str(latest["trade_date"].date())
        latest_with_backtest = latest_dict | {f"backtest_{k}":v for k,v in bt.items()}
        summary = {"symbol":symbol,"series":series,"rows":len(output),"last_trade_date":latest_dict["trade_date"],"latest":latest_with_backtest,"backtest":bt,"corporate_action_adjustment_version":ADJUSTMENT_VERSION,"signal_calculation_version":SIGNAL_CALCULATION_VERSION,"total_return_accuracy":False}
        meta_temp = meta.with_suffix(meta.suffix + ".tmp")
        meta_temp.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
        meta_temp.replace(meta)
        latest_rows.append(latest_with_backtest)
        manifest_rows.append({"symbol":symbol,"series":series,"rows":len(output),"file":path.name,"resumed":False})
        if index % 100 == 0:
            print(f"securities={index}/{len(keys)}", flush=True)
    pd.DataFrame(latest_rows).to_csv(OUT / "latest_signals.csv", index=False)
    pd.DataFrame(manifest_rows).to_csv(OUT / "signal_manifest.csv", index=False)
    report = {"equity_security_series":len(keys),"equity_series_filter":["EQ","BE","BZ","SM","ST","SZ"],"history_records":int(sum(r["rows"] for r in manifest_rows)),"latest_signals":len(latest_rows),"signal_history_dir":str(PER_SECURITY.relative_to(ROOT)),"source_table":"public.daily_prices","price_basis":"corporate-action-adjusted OHLC; raw_close retained in each history file","corporate_action_adjustment_version":ADJUSTMENT_VERSION,"signal_calculation_version":SIGNAL_CALCULATION_VERSION,"total_return_accuracy":False,"unsupported_actions":["dividends","rights issues"],"strategy":"signal after close; execute at next session open; cash earns 0%","costs_bps_each_side":{"fee":10,"slippage":5}}
    (OUT / "signal_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)
    return report


if __name__ == "__main__":
    build()
    engine.dispose()
