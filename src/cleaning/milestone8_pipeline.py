"""Incremental, auditable standardisation of the acquired NSE Bhavcopies."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

from src.cleaning.standardize_bhavcopy import (
    MAIN_BOARD_DIR, SME_DIR, STANDARD_COLUMNS, process_main_board,
    process_sme, standardize_dataset, get_sme_date,
)

ROOT = Path(__file__).resolve().parents[2]
ACQUISITION_MANIFEST = ROOT / "reports/milestone7_acquisition_manifest.csv"
OUT = ROOT / "data/processed/market"
BY_SOURCE = OUT / "by_source"
QUALITY = OUT / "quality"
VERSION = "m8-1"
OPTIONAL_COLUMNS = ["isin", "last_price", "total_trades", "instrument_type", "instrument_name"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _check_rows(frame: pd.DataFrame, expected_date: pd.Timestamp) -> tuple[pd.Series, pd.DataFrame]:
    df = standardize_dataset(frame)
    issues = []
    key = ["trade_date", "source_segment", "symbol", "series"]
    dupe = df.duplicated(key, keep="first")
    if dupe.any():
        issues.extend({"row": int(i), "issue": "duplicate_key", "symbol": df.at[i, "symbol"]} for i in df.index[dupe])
    bad_date = df["trade_date"].isna() | df["trade_date"].dt.normalize().ne(expected_date.normalize())
    bad_symbol = df["symbol"].isna() | df["symbol"].str.strip().eq("")
    bad_series = df["series"].isna() | df["series"].str.strip().eq("")
    bad_ohlc = df[["open", "high", "low", "close"]].isna().any(axis=1) | df["open"].lt(0) | df["low"].lt(0) | df["close"].lt(0) | df["high"].lt(df[["open", "low", "close"]].max(axis=1)) | df["low"].gt(df[["open", "high", "close"]].min(axis=1))
    bad_activity = df["volume"].lt(0) | df["turnover"].lt(0)
    for mask, name in [(bad_date, "missing_or_mismatched_trade_date"), (bad_symbol, "missing_symbol"), (bad_series, "missing_series"), (bad_ohlc, "invalid_ohlc"), (bad_activity, "negative_volume_or_turnover")]:
        issues.extend({"row": int(i), "issue": name, "symbol": df.at[i, "symbol"]} for i in df.index[mask])
    suspicious = df["previous_close"].gt(0) & df["close"].gt(0) & ((df["close"] / df["previous_close"] > 10) | (df["close"] / df["previous_close"] < 0.1))
    issues.extend({"row": int(i), "issue": "suspicious_close_ratio_review_only", "symbol": df.at[i, "symbol"]} for i in df.index[suspicious])
    invalid = bad_date | bad_symbol | bad_series | bad_ohlc | bad_activity
    keep = ~invalid & ~dupe
    return keep, pd.DataFrame(issues, columns=["row", "issue", "symbol"])


def run_standardization() -> dict:
    if not ACQUISITION_MANIFEST.exists():
        raise FileNotFoundError(ACQUISITION_MANIFEST)
    manifest = pd.read_csv(ACQUISITION_MANIFEST, dtype={"source_file": "string"})
    # Reset the filtered index before appending separately acquired SME CSVs;
    # retaining manifest row labels can collide with the appended row number.
    success = manifest.loc[manifest["status"].eq("SUCCESS")].copy().reset_index(drop=True)
    if success.empty:
        raise RuntimeError("The acquisition manifest has no successful dates")
    success["trade_date"] = pd.to_datetime(success["trade_date"], errors="raise").dt.normalize()
    main_files = {p.name: p for p in MAIN_BOARD_DIR.glob("*.csv")}
    sme_files = {p.name: p for p in SME_DIR.glob("*.csv")}
    success["raw_csv"] = success["source_file"].astype(str).str.removesuffix(".zip")
    expected_names = set(success["raw_csv"].dropna())
    missing = sorted(expected_names - set(main_files))
    if missing:
        raise RuntimeError(f"Acquisition manifest files missing from raw folders: {missing[:10]} ({len(missing)} total)")
    extras = sorted(set(main_files) - expected_names)
    if extras:
        raise RuntimeError(f"Untracked Main Board CSVs require review: {extras[:10]} ({len(extras)} total)")
    for name in sme_files:
        success.loc[len(success)] = {"trade_date": pd.NaT, "source_file": name, "format": "SME", "csv_sha256": pd.NA, "raw_csv": name}

    BY_SOURCE.mkdir(parents=True, exist_ok=True)
    QUALITY.mkdir(parents=True, exist_ok=True)
    rows, summaries, rejects = [], [], []
    for record in success.sort_values("trade_date").to_dict("records"):
        name = str(record["raw_csv"])
        source = main_files.get(name) or sme_files.get(name)
        expected_hash = record.get("csv_sha256")
        actual_hash = sha256(source)
        if pd.notna(expected_hash) and actual_hash != expected_hash:
            raise RuntimeError(f"Raw CSV hash differs from Milestone 7 manifest: {source}")
        target = BY_SOURCE / f"{source.stem}.standardized.csv"
        metadata = target.with_suffix(target.suffix + ".json")
        if target.exists() or metadata.exists():
            if not target.is_file() or not metadata.is_file():
                raise RuntimeError(f"Partial processed output exists; refusing to overwrite: {target}")
            saved = json.loads(metadata.read_text(encoding="utf-8"))
            if saved.get("source_sha256") == actual_hash and saved.get("version") == VERSION:
                if "optional_missing_counts" not in saved:
                    cached_data = pd.read_csv(target, usecols=OPTIONAL_COLUMNS)
                    saved["optional_missing_counts"] = {column: int(cached_data[column].isna().sum()) for column in OPTIONAL_COLUMNS}
                    meta_temp = metadata.with_suffix(metadata.suffix + ".tmp")
                    meta_temp.write_text(json.dumps(saved, indent=2), encoding="utf-8")
                    meta_temp.replace(metadata)
                rows.append(int(saved["clean_rows"]))
                summaries.append(saved)
                # Rebuild detailed issue rows from immutable raw CSVs on
                # incremental runs so the quality report remains complete.
                if saved.get("rejected_rows", 0) or saved.get("review_flags", 0):
                    raw = process_main_board(source) if source.parent == MAIN_BOARD_DIR else process_sme(source)
                    expected_date = pd.Timestamp(record["trade_date"]) if pd.notna(record["trade_date"]) else pd.Timestamp(get_sme_date(source))
                    _, issues = _check_rows(raw, expected_date)
                    if not issues.empty:
                        issues.insert(0, "source_file", name)
                        issues.insert(1, "trade_date", expected_date.date().isoformat())
                        rejects.append(issues)
                continue
            raise RuntimeError(f"Processed output exists with different lineage/version; move it manually after review: {target}")
        raw = process_main_board(source) if source.parent == MAIN_BOARD_DIR else process_sme(source)
        expected_date = pd.Timestamp(record["trade_date"]) if pd.notna(record["trade_date"]) else pd.Timestamp(get_sme_date(source))
        keep, issues = _check_rows(raw, expected_date)
        if not issues.empty:
            issues.insert(0, "source_file", name)
            issues.insert(1, "trade_date", expected_date.date().isoformat())
            rejects.append(issues)
        clean = standardize_dataset(raw.loc[keep].copy())
        temp = target.with_suffix(target.suffix + ".tmp")
        clean.to_csv(temp, index=False, date_format="%Y-%m-%d")
        temp.replace(target)
        summary = {
            "trade_date": expected_date.date().isoformat(), "source_file": name,
            "source_sha256": actual_hash, "format": record.get("format"),
            "source_rows": len(raw), "clean_rows": len(clean),
            "rejected_rows": int((~keep).sum()),
            "review_flags": int(issues.get("issue", pd.Series(dtype=str)).eq("suspicious_close_ratio_review_only").sum()),
            "missing_optional_fields": int(clean[OPTIONAL_COLUMNS].isna().all(axis=1).sum()),
            "optional_missing_counts": {column: int(clean[column].isna().sum()) for column in OPTIONAL_COLUMNS},
            "version": VERSION,
        }
        metadata.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        rows.append(len(clean))
        summaries.append(summary)
        print(f"{len(summaries)}/{len(success)} {expected_date.date()} rows={len(clean)}", flush=True)
    pd.DataFrame(summaries).sort_values("trade_date").to_csv(QUALITY / "standardization_manifest.csv", index=False)
    issue_frame = pd.concat(rejects, ignore_index=True) if rejects else pd.DataFrame(columns=["source_file", "trade_date", "row", "issue", "symbol"])
    issue_frame.to_csv(QUALITY / "row_issues.csv", index=False)
    report = {"input_success_dates": int(manifest["status"].eq("SUCCESS").sum()), "input_csv_files": len(main_files) + len(sme_files), "standardized_outputs": len(summaries), "source_rows": int(sum(x.get("source_rows", 0) for x in summaries)), "standardized_rows": int(sum(rows)), "invalid_or_duplicate_rows": int(sum(x.get("rejected_rows", 0) for x in summaries)), "rows_with_all_optional_fields_missing": int(sum(x.get("missing_optional_fields", 0) for x in summaries)), "optional_missing_counts": {column: int(sum(x.get("optional_missing_counts", {}).get(column, 0) for x in summaries)) for column in OPTIONAL_COLUMNS}, "review_only_suspicious_values": int(sum(x.get("review_flags", 0) for x in summaries)), "source_format_counts": pd.Series([str(x.get("format")) for x in summaries]).value_counts().to_dict(), "output_dir": str(BY_SOURCE.relative_to(ROOT)), "incremental": True, "version": VERSION}
    (QUALITY / "standardization_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(run_standardization(), indent=2))
