"""ETF-Specialized Multi-Factor Quantitative Library (6 Pillars, 20 Factors for RBC TFSA Allocation)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


def _ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / (avg_loss.replace(0, np.nan))
    return (100.0 - (100.0 / (1.0 + rs))).fillna(50.0)


def _atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high, low, prev_close = df["high"], df["low"], df["close"].shift(1)
    tr = pd.concat([(high - low), (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()


def _adx_signed(df: pd.DataFrame, period: int = 14) -> pd.Series:
    up_move = df["high"].diff()
    down_move = -df["low"].diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
    atr = _atr(df, period).replace(0, np.nan)
    plus_di = 100.0 * pd.Series(plus_dm, index=df.index).ewm(alpha=1.0 / period, adjust=False).mean() / atr
    minus_di = 100.0 * pd.Series(minus_dm, index=df.index).ewm(alpha=1.0 / period, adjust=False).mean() / atr
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    adx = dx.ewm(alpha=1.0 / period, adjust=False).mean().fillna(0.0)
    return np.sign((plus_di - minus_di).fillna(0.0)) * (adx / 50.0).clip(0, 2.0)


def _mfi(df: pd.DataFrame, period: int = 14) -> pd.Series:
    tp = (df["high"] + df["low"] + df["close"]) / 3.0
    raw_mf = tp * df["volume"].fillna(0.0)
    pos_mf = pd.Series(np.where(tp > tp.shift(1), raw_mf, 0.0), index=df.index)
    neg_mf = pd.Series(np.where(tp < tp.shift(1), raw_mf, 0.0), index=df.index)
    mfr = pos_mf.rolling(period).sum() / neg_mf.rolling(period).sum().replace(0, np.nan)
    return (100.0 - (100.0 / (1.0 + mfr))).fillna(50.0)


def compute_etf_factors(
    df: pd.DataFrame,
    sentiment_score: float = 0.0,
    etf_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute 20 ETF-tailored quantitative factors across 6 pillars."""
    if df is None or len(df) < 35:
        return {}

    meta = etf_meta or {}
    d = df.sort_values("date").reset_index(drop=True).copy()
    close = d["close"].astype(float)
    high = d["high"].astype(float)
    low = d["low"].astype(float)
    vol = d["volume"].fillna(0.0).astype(float)
    ret = close.pct_change().fillna(0.0)

    # 1. Momentum (Dual & Risk-Adjusted Momentum)
    ret_5d = float(close.iloc[-1] / close.iloc[-6] - 1.0) if len(close) > 6 else 0.0
    ret_20d = float(close.iloc[-1] / close.iloc[-21] - 1.0) if len(close) > 21 else 0.0
    ret_60d = float(close.iloc[-1] / close.iloc[-61] - 1.0) if len(close) > 61 else ret_20d
    ret_120d = float(close.iloc[-1] / close.iloc[-121] - 1.0) if len(close) > 121 else ret_60d
    vol_60d = max(float(ret.tail(60).std() * np.sqrt(252)) if len(ret) >= 20 else 0.12, 0.015)
    mom_quality = ret_60d / vol_60d

    # 2. Trend
    ema10, ema20, ema60, ema120 = _ema(close, 10), _ema(close, 20), _ema(close, 60), _ema(close, 120)
    c_last = float(close.iloc[-1])
    ma_alignment = sum([
        1.0 if c_last > float(ema10.iloc[-1]) else -1.0,
        1.0 if float(ema10.iloc[-1]) > float(ema20.iloc[-1]) else -1.0,
        1.0 if float(ema20.iloc[-1]) > float(ema60.iloc[-1]) else -1.0,
        1.0 if float(ema60.iloc[-1]) > float(ema120.iloc[-1]) else -1.0,
    ]) / 4.0
    macd_line = _ema(close, 12) - _ema(close, 26)
    macd_hist_norm = float((macd_line - _ema(macd_line, 9)).iloc[-1] / c_last) * 100.0
    adx_trend = float(_adx_signed(d, 14).iloc[-1])
    high_20, low_20 = float(high.tail(20).max()), float(low.tail(20).min())
    donchian_pos = ((c_last - low_20) / (high_20 - low_20)) if (high_20 > low_20) else 0.5

    # 3. Mean Reversion (Dip-Buy Timing for TFSA DCA)
    rsi_series = _rsi(close, 14)
    rsi_14 = float(rsi_series.iloc[-1])
    rsi_reversion = float((55.0 - rsi_14) / 25.0)
    ma20 = close.rolling(20).mean()
    std20 = close.rolling(20).std().replace(0, np.nan)
    bb_val = ((close - ma20) / std20).iloc[-1]
    bb_zscore_rev = -float(bb_val) if pd.notna(bb_val) else 0.0
    ret_5d_rev = -ret_5d

    # 4. Volume & Liquidity Flow
    v_ma5, v_ma20 = float(vol.tail(5).mean()), float(vol.tail(20).mean())
    vol_ratio = (v_ma5 / v_ma20) if v_ma20 > 0 else 1.0
    vol_surge_signed = (vol_ratio - 1.0) * (1.0 if ret_5d >= 0 else -1.0)
    obv = (np.sign(ret) * vol).cumsum()
    obv_tail = obv.tail(20).values
    obv_slope_20 = (
        float(np.polyfit(np.arange(len(obv_tail)), obv_tail, 1)[0] / (np.std(obv_tail) + 1e-9))
        if len(obv_tail) >= 10 and np.std(obv_tail) > 0
        else 0.0
    )
    mfi_14 = float(_mfi(d, 14).iloc[-1])
    mfi_centered = (mfi_14 - 50.0) / 25.0
    pv_corr = float(close.tail(20).corr(vol.tail(20))) if vol.tail(20).std() > 0 else 0.0
    if np.isnan(pv_corr):
        pv_corr = 0.0

    # 5. TFSA Risk & Drawdown Control
    win_ret = ret.tail(120)
    ann_ret = float(win_ret.mean() * 252)
    ann_vol = max(float(win_ret.std() * np.sqrt(252)), 0.015)
    sharpe_120 = ann_ret / ann_vol
    cum_curve = (1.0 + win_ret).cumprod()
    dd_series = (cum_curve / cum_curve.cummax()) - 1.0
    max_dd_120 = float(dd_series.min())
    curr_dd = float(dd_series.iloc[-1])
    calmar_120 = ann_ret / max(abs(max_dd_120), 0.02)
    low_vol_60 = -vol_60d

    atr_14 = float(_atr(d, 14).iloc[-1])
    if np.isnan(atr_14) or atr_14 <= 0:
        atr_14 = c_last * 0.012

    chart_df = d.tail(90).copy()
    chart_df["ema20"] = ema20.tail(90).values
    chart_df["ema60"] = ema60.tail(90).values
    history_points = [
        {
            "date": str(r["date"]),
            "close": round(float(r["close"]), 3),
            "ema20": round(float(r["ema20"]), 3) if pd.notna(r["ema20"]) else None,
            "ema60": round(float(r["ema60"]), 3) if pd.notna(r["ema60"]) else None,
        }
        for _, r in chart_df.iterrows()
    ]

    prev_close = float(close.iloc[-2]) if len(close) > 1 else c_last
    day_chg_pct = (c_last / prev_close - 1.0) * 100.0 if prev_close > 0 else 0.0

    return {
        "last_date": str(d["date"].iloc[-1]),
        "close": round(c_last, 3),
        "day_change_pct": round(day_chg_pct, 2),
        "above_ema60": bool(c_last > float(ema60.iloc[-1])),
        "atr_14": round(atr_14, 3),
        "rsi_14": round(rsi_14, 2),
        "mfi_14": round(mfi_14, 2),
        "vol_ratio": round(vol_ratio, 2),
        "dividend_yield_pct": meta.get("dividend_yield_pct"),
        "ann_ret_120d": round(ann_ret * 100.0, 2),
        "ann_vol_60d": round(vol_60d * 100.0, 2),
        "sharpe_120d": round(sharpe_120, 2),
        "calmar_120d": round(calmar_120, 2),
        "max_dd_120d": round(max_dd_120 * 100.0, 2),
        "ret_5d_pct": round(ret_5d * 100.0, 2),
        "ret_20d_pct": round(ret_20d * 100.0, 2),
        "ret_60d_pct": round(ret_60d * 100.0, 2),
        "raw_factors": {
            "ret_20d": ret_20d,
            "ret_60d": ret_60d,
            "ret_120d": ret_120d,
            "mom_quality": mom_quality,
            "ma_alignment": ma_alignment,
            "macd_hist_norm": macd_hist_norm,
            "adx_trend": adx_trend,
            "donchian_pos": donchian_pos,
            "rsi_reversion": rsi_reversion,
            "bb_zscore_rev": bb_zscore_rev,
            "ret_5d_rev": ret_5d_rev,
            "vol_surge_signed": vol_surge_signed,
            "obv_slope_20": obv_slope_20,
            "mfi_centered": mfi_centered,
            "pv_corr": pv_corr,
            "low_vol_60": low_vol_60,
            "sharpe_120": sharpe_120,
            "calmar_120": calmar_120,
            "drawdown_ctrl": curr_dd,
            "news_sentiment": float(sentiment_score),
        },
        "history": history_points,
    }


PILLAR_MAP: Dict[str, List[str]] = {
    "momentum": ["ret_20d", "ret_60d", "ret_120d", "mom_quality"],
    "trend": ["ma_alignment", "macd_hist_norm", "adx_trend", "donchian_pos"],
    "volatility_risk": ["low_vol_60", "sharpe_120", "calmar_120", "drawdown_ctrl"],
    "mean_reversion": ["rsi_reversion", "bb_zscore_rev", "ret_5d_rev"],
    "volume_flow": ["vol_surge_signed", "obv_slope_20", "mfi_centered", "pv_corr"],
    "sentiment": ["news_sentiment"],
}

PILLAR_LABELS_ZH: Dict[str, str] = {
    "momentum": "动量轮动",
    "trend": "趋势跟踪",
    "volatility_risk": "回撤风控",
    "mean_reversion": "逢低定投",
    "volume_flow": "量价资金",
    "sentiment": "宏观舆情",
}
