"""RBC TFSA Commission-Free ETF Cross-Sectional Signal Engine, Regime Detector & Rotation Backtest."""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd

from .factors import PILLAR_LABELS_ZH, PILLAR_MAP, compute_etf_factors


def _winsorized_zscore(series: pd.Series) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce")
    valid = s.dropna()
    if len(valid) < 2 or valid.std(ddof=0) < 1e-9:
        return pd.Series(0.0, index=s.index)
    lo, hi = valid.quantile(0.05), valid.quantile(0.95)
    clipped = s.clip(lo, hi)
    std = clipped.std(ddof=0)
    if std < 1e-9:
        return pd.Series(0.0, index=s.index)
    return ((clipped - clipped.mean()) / std).fillna(0.0).clip(-3.0, 3.0)


def _z_to_score_100(z: float) -> float:
    return round(float(50.0 + 18.0 * np.tanh(z * 0.75) * 2.5), 1)


def _detect_market_regime(computed: Dict[str, Dict[str, Any]], benchmark_sym: str) -> Dict[str, Any]:
    """Determine overall Risk-On / Neutral / Risk-Off regime for TFSA asset allocation."""
    bench = computed.get(benchmark_sym) or computed.get("XUS.TO")
    if not bench:
        return {"code": "NEUTRAL", "label": "均衡定投 (Neutral)", "desc": "数据初始化中，建议按目标股债比例分批定投。"}
    above_ma = bench.get("above_ema60", True)
    vol = bench.get("ann_vol_60d", 15.0)
    ret20 = bench.get("ret_20d_pct", 0.0)
    if above_ma and vol < 20.0 and ret20 >= -1.0:
        return {
            "code": "RISK_ON",
            "label": "🟢 积极配置 (Risk-On)",
            "desc": f"基准 {benchmark_sym} 站稳 EMA60 上方且波动率温和 ({vol:.1f}%)，适合顺势增配高动量股票型免佣 ETF。",
        }
    if not above_ma and (vol >= 20.0 or ret20 <= -3.0):
        return {
            "code": "RISK_OFF",
            "label": "🔴 防御避险 (Risk-Off)",
            "desc": f"基准 {benchmark_sym} 跌破 EMA60 且波动放大 ({vol:.1f}%)，建议保护 TFSA 额度，增配 XBB/XSB/CMR 防御型 ETF。",
        }
    return {
        "code": "NEUTRAL",
        "label": "🟡 均衡定投 (Neutral)",
        "desc": f"基准 {benchmark_sym} 处于震荡区间（20日涨跌 {ret20:+.1f}%），建议保持核心宽基定投，逢回调分批吸纳高股息与债券。",
    }


def _build_rationale(pillar_z: Dict[str, float], rec: Dict[str, Any], meta_item: Dict[str, Any]) -> str:
    sorted_p = sorted(pillar_z.items(), key=lambda kv: kv[1], reverse=True)
    top_pos = [f"{PILLAR_LABELS_ZH[k]}({v:+.2f}σ)" for k, v in sorted_p[:2] if v > 0.15]
    top_neg = [f"{PILLAR_LABELS_ZH[k]}({v:+.2f}σ)" for k, v in sorted_p[-2:] if v < -0.15]
    parts = []
    if top_pos:
        parts.append("优势因子: " + "、".join(top_pos))
    if top_neg:
        parts.append("偏弱因子: " + "、".join(top_neg))
    extras = [f"RSI={rec['rsi_14']:.1f}", f"夏普={rec['sharpe_120d']:.2f}", f"MER={meta_item.get('mer', '--')}%"]
    if rec.get("dividend_yield_pct") is not None:
        extras.append(f"年化股息={rec['dividend_yield_pct']:.2f}%")
    parts.append(" / ".join(extras))
    return "；".join(parts)


def run_tfsa_etf_signals(
    etf_list: List[Dict[str, Any]],
    ohlcv_map: Dict[str, pd.DataFrame],
    etf_meta_map: Dict[str, Dict[str, Any]],
    ticker_sentiment: Dict[str, float],
    macro_sentiment: float,
    factor_weights: Dict[str, float],
    thresholds: Dict[str, float],
    risk_cfg: Dict[str, float],
    benchmark_sym: str = "XEQT.TO",
) -> Dict[str, Any]:
    meta_by_sym = {str(t["symbol"]): t for t in etf_list}
    computed: Dict[str, Dict[str, Any]] = {}
    factor_rows: List[Dict[str, Any]] = []

    for sym, df in ohlcv_map.items():
        t_sent = ticker_sentiment.get(sym)
        blended_sent = (0.65 * t_sent + 0.35 * macro_sentiment) if t_sent is not None else macro_sentiment
        res = compute_etf_factors(df, sentiment_score=blended_sent, etf_meta=etf_meta_map.get(sym, {}))
        if not res:
            continue
        computed[sym] = res
        row = {"symbol": sym}
        row.update(res["raw_factors"])
        factor_rows.append(row)

    if not factor_rows:
        return {"signals": [], "factor_table": pd.DataFrame(), "backtest": {}, "regime": {}}

    fdf = pd.DataFrame(factor_rows).set_index("symbol")
    zdf = pd.DataFrame({col: _winsorized_zscore(fdf[col]) for col in fdf.columns}, index=fdf.index)

    pillar_z_df = pd.DataFrame(index=fdf.index)
    for pillar, cols in PILLAR_MAP.items():
        valid_cols = [c for c in cols if c in zdf.columns]
        pillar_z_df[pillar] = zdf[valid_cols].mean(axis=1) if valid_cols else 0.0

    total_w = sum(float(factor_weights.get(p, 0.0)) for p in PILLAR_MAP) or 1.0
    norm_w = {p: float(factor_weights.get(p, 0.0)) / total_w for p in PILLAR_MAP}

    composite_z = _winsorized_zscore(sum(pillar_z_df[p] * norm_w[p] for p in PILLAR_MAP))

    strong_buy_th = float(thresholds.get("strong_buy", 0.80))
    buy_th = float(thresholds.get("buy", 0.30))
    trim_th = float(thresholds.get("trim", -0.35))
    avoid_th = float(thresholds.get("avoid", -0.85))

    max_pos = float(risk_cfg.get("max_single_position_pct", 25.0))
    dip_mult = float(risk_cfg.get("atr_dip_buy_mult", 1.5))
    tp_mult = float(risk_cfg.get("atr_take_profit_mult", 3.0))

    buy_raw_weights: Dict[str, float] = {}
    for sym in composite_z.index:
        cz = float(composite_z.loc[sym])
        if cz >= buy_th:
            ann_vol = max(computed[sym]["ann_vol_60d"] / 100.0, 0.04)
            buy_raw_weights[sym] = max(0.15, cz) / ann_vol
    sum_buy_w = sum(buy_raw_weights.values()) or 1.0

    signals: List[Dict[str, Any]] = []
    for sym in composite_z.index:
        rec = computed[sym]
        cz = float(composite_z.loc[sym])
        if cz >= strong_buy_th:
            action, action_code = "强烈增配", "STRONG_BUY"
        elif cz >= buy_th:
            action, action_code = "建议定投", "BUY"
        elif cz <= avoid_th:
            action, action_code = "暂时规避", "STRONG_SELL"
        elif cz <= trim_th:
            action, action_code = "逢高调仓", "SELL"
        else:
            action, action_code = "持有不动", "HOLD"

        pillar_z = {p: round(float(pillar_z_df.loc[sym, p]), 3) for p in PILLAR_MAP}
        pillar_scores = {p: _z_to_score_100(pillar_z[p]) for p in PILLAR_MAP}

        close = rec["close"]
        atr = rec["atr_14"]
        dip_buy_zone = round(max(0.01, close - dip_mult * atr), 2)
        take_profit_zone = round(close + tp_mult * atr, 2)
        pos_pct = (
            round(min(max_pos, (buy_raw_weights[sym] / sum_buy_w) * 100.0), 1)
            if sym in buy_raw_weights
            else 0.0
        )

        m = meta_by_sym.get(sym, {"name": sym, "category": "其他", "risk_tier": "平衡", "mer": 0.2, "note": ""})
        signals.append({
            "symbol": sym,
            "name": m.get("name", sym),
            "category": m.get("category", "其他"),
            "risk_tier": m.get("risk_tier", "平衡"),
            "mer": m.get("mer"),
            "note": m.get("note", ""),
            "last_date": rec["last_date"],
            "close": close,
            "day_change_pct": rec["day_change_pct"],
            "composite_z": round(cz, 3),
            "alpha_score": _z_to_score_100(cz),
            "action": action,
            "action_code": action_code,
            "suggested_weight_pct": pos_pct,
            "dip_buy_zone": dip_buy_zone,
            "take_profit_zone": take_profit_zone,
            "atr_14": atr,
            "rsi_14": rec["rsi_14"],
            "dividend_yield_pct": rec["dividend_yield_pct"],
            "ret_5d_pct": rec["ret_5d_pct"],
            "ret_20d_pct": rec["ret_20d_pct"],
            "ret_60d_pct": rec["ret_60d_pct"],
            "ann_ret_120d": rec["ann_ret_120d"],
            "ann_vol_60d": rec["ann_vol_60d"],
            "sharpe_120d": rec["sharpe_120d"],
            "calmar_120d": rec["calmar_120d"],
            "max_dd_120d": rec["max_dd_120d"],
            "pillar_z": pillar_z,
            "pillar_scores": pillar_scores,
            "rationale": _build_rationale(pillar_z, rec, m),
            "history": rec["history"],
        })

    signals.sort(key=lambda x: x["composite_z"], reverse=True)
    for rank, item in enumerate(signals, start=1):
        item["rank"] = rank

    export_df = pd.concat([fdf, pillar_z_df.add_prefix("z_pillar_"), composite_z.rename("composite_z")], axis=1)
    export_df.insert(0, "category", [meta_by_sym.get(s, {}).get("category", "") for s in export_df.index])
    export_df.insert(0, "name", [meta_by_sym.get(s, {}).get("name", s) for s in export_df.index])
    export_df = export_df.sort_values("composite_z", ascending=False).reset_index()

    regime = _detect_market_regime(computed, benchmark_sym)
    backtest = run_etf_rotation_backtest(ohlcv_map, benchmark_sym=benchmark_sym, top_k=4)

    return {
        "signals": signals,
        "factor_table": export_df,
        "backtest": backtest,
        "regime": regime,
    }


def run_etf_rotation_backtest(
    ohlcv_map: Dict[str, pd.DataFrame],
    benchmark_sym: str = "XEQT.TO",
    top_k: int = 4,
) -> Dict[str, Any]:
    """Walk-forward monthly TFSA ETF rotation backtest (Top-4 Risk-Adjusted Momentum vs XEQT.TO Buy & Hold)."""
    close_dict = {
        sym: df.set_index("date")["close"].astype(float)
        for sym, df in ohlcv_map.items()
        if df is not None and len(df) >= 65
    }
    if len(close_dict) < 4:
        return {}
    prices = pd.DataFrame(close_dict).sort_index().ffill().dropna(how="all")
    if len(prices) < 75:
        return {}
    rets = prices.pct_change().fillna(0.0)
    dates = list(prices.index)
    has_bench = benchmark_sym in prices.columns

    strat_rets, bench_rets, curve_dates = [], [], []
    weights = pd.Series(1.0 / len(prices.columns), index=prices.columns)

    for i in range(60, len(dates)):
        if (i - 60) % 20 == 0:
            win = rets.iloc[i - 60 : i]
            mom = (prices.iloc[i - 1] / prices.iloc[i - 60] - 1.0).fillna(-999)
            vol = (win.std() * np.sqrt(252)).replace(0, np.nan).fillna(0.15).clip(lower=0.04)
            score = mom / vol
            top_syms = score.nlargest(top_k).index
            inv_vol = 1.0 / vol.loc[top_syms]
            weights = pd.Series(0.0, index=prices.columns)
            weights.loc[top_syms] = inv_vol / inv_vol.sum()
        r_day = rets.iloc[i]
        strat_rets.append(float((r_day * weights).sum()))
        bench_rets.append(float(r_day[benchmark_sym]) if has_bench else float(r_day.mean()))
        curve_dates.append(str(dates[i]))

    sr, br = pd.Series(strat_rets), pd.Series(bench_rets)
    strat_nav, bench_nav = (1.0 + sr).cumprod(), (1.0 + br).cumprod()

    def _stats(r: pd.Series, nav: pd.Series) -> Dict[str, float]:
        ann_r = float(r.mean() * 252)
        ann_v = float(r.std() * np.sqrt(252)) or 0.01
        max_dd = float(((nav / nav.cummax()) - 1.0).min())
        return {
            "total_return_pct": round((float(nav.iloc[-1]) - 1.0) * 100.0, 2),
            "ann_return_pct": round(ann_r * 100.0, 2),
            "ann_vol_pct": round(ann_v * 100.0, 2),
            "sharpe": round(ann_r / ann_v, 2),
            "calmar": round(ann_r / max(abs(max_dd), 0.01), 2),
            "max_drawdown_pct": round(max_dd * 100.0, 2),
            "win_rate_pct": round(float((r > 0).mean()) * 100.0, 1),
        }

    return {
        "benchmark_symbol": benchmark_sym if has_bench else "等权基准",
        "rebalance_days": 20,
        "top_k": top_k,
        "strategy_stats": _stats(sr, strat_nav),
        "benchmark_stats": _stats(br, bench_nav),
        "curve": [
            {"date": d, "strategy": round(float(s), 4), "benchmark": round(float(b), 4)}
            for d, s, b in zip(curve_dates, strat_nav.values, bench_nav.values)
        ],
    }
