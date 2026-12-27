"""RBC TFSA Commission-Free ETF Data Fetcher (Yahoo Finance TSX Daily OHLCV + Yield/Expense Metadata)."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)


def _safe_float(val: Any) -> Optional[float]:
    if val is None or val in ("-", "", "NaN"):
        return None
    try:
        f = float(val)
        return None if (np.isnan(f) or np.isinf(f)) else f
    except Exception:
        return None


def _standardize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    df = df.copy()
    rename_map = {
        "Date": "date", "Datetime": "date",
        "Open": "open", "High": "high", "Low": "low",
        "Close": "close", "Volume": "volume",
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})
    if "date" not in df.columns:
        df["date"] = df.index
    df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None).dt.strftime("%Y-%m-%d")
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce") if col in df.columns else np.nan
    df = df.dropna(subset=["date", "close"]).drop_duplicates(subset=["date"]).sort_values("date")
    df = df[df["close"] > 0]
    return df[["date", "open", "high", "low", "close", "volume"]].reset_index(drop=True)


def fetch_etf_history(symbol: str, lookback_days: int = 340) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Fetch TSX ETF daily OHLCV (auto-adjusted for distributions) and dividend yield via yfinance."""
    end_dt = datetime.now() + timedelta(days=1)
    start_dt = end_dt - timedelta(days=lookback_days)
    meta: Dict[str, Any] = {
        "symbol": symbol,
        "dividend_yield_pct": None,
        "total_assets_cad": None,
        "source": "yfinance_tsx",
    }
    try:
        tk = yf.Ticker(symbol)
        hist = tk.history(start=start_dt.strftime("%Y-%m-%d"), end=end_dt.strftime("%Y-%m-%d"), auto_adjust=True)
        if hist is None or hist.empty:
            hist = yf.download(symbol, period="1y", progress=False, auto_adjust=True)
            if isinstance(hist.columns, pd.MultiIndex):
                hist.columns = [c[0] for c in hist.columns]
        df = _standardize_ohlcv(hist.reset_index() if hist is not None and not hist.empty else pd.DataFrame())
        try:
            info = tk.info or {}
            dy = _safe_float(info.get("yield") or info.get("trailingAnnualDividendYield"))
            if dy is not None:
                meta["dividend_yield_pct"] = round(dy * 100.0 if dy < 1.0 else dy, 2)
            meta["total_assets_cad"] = _safe_float(info.get("totalAssets"))
        except Exception:
            pass
        return df, meta
    except Exception as exc:
        logger.warning("ETF fetch failed for %s: %s", symbol, exc)
        return pd.DataFrame(), meta


def fetch_etf_universe(
    etf_list: List[Dict[str, Any]],
    raw_dir: Path,
    lookback_days: int = 340,
) -> Tuple[Dict[str, pd.DataFrame], Dict[str, Dict[str, Any]]]:
    """Fetch all RBC TFSA ETFs and persist categorized CSVs, metadata, and snapshot."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    results: Dict[str, pd.DataFrame] = {}
    etf_meta: Dict[str, Dict[str, Any]] = {}
    snapshot: List[Dict[str, Any]] = []

    meta_path = raw_dir / "_etf_meta.json"
    cached_meta: Dict[str, Dict[str, Any]] = {}
    if meta_path.exists():
        try:
            cached_meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    for item in etf_list:
        symbol = str(item["symbol"])
        df, meta = fetch_etf_history(symbol, lookback_days=lookback_days)
        csv_path = raw_dir / f"{symbol}.csv"

        if df is not None and not df.empty:
            df.to_csv(csv_path, index=False)
            results[symbol] = df
            etf_meta[symbol] = meta
            last = df.iloc[-1]
            prev = df.iloc[-2] if len(df) > 1 else last
            chg_pct = ((last["close"] - prev["close"]) / prev["close"] * 100.0) if prev["close"] > 0 else 0.0
            snapshot.append({
                "symbol": symbol,
                "name": item.get("name", symbol),
                "category": item.get("category", "其他"),
                "date": str(last["date"]),
                "close": round(float(last["close"]), 3),
                "change_pct": round(float(chg_pct), 2),
                "dividend_yield_pct": meta.get("dividend_yield_pct"),
                "mer": item.get("mer"),
                "rows": int(len(df)),
            })
        elif csv_path.exists():
            cached = pd.read_csv(csv_path)
            if not cached.empty:
                results[symbol] = cached
                etf_meta[symbol] = cached_meta.get(symbol, {})

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    (raw_dir / "_snapshot.json").write_text(
        json.dumps({"updated_at": now_str, "count": len(snapshot), "items": snapshot}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    meta_path.write_text(json.dumps(etf_meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return results, etf_meta
