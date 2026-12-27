"""RBC TFSA Commission-Free ETF Quantitative Pipeline Orchestrator."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import yaml

from .data_fetcher import fetch_etf_universe
from .news_fetcher import update_etf_news
from .signal_engine import run_tfsa_etf_signals

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "config" / "universe.yaml"
DATA_DIR = ROOT_DIR / "data"


def load_config() -> Dict[str, Any]:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def run_full_pipeline(
    custom_weights: Optional[Dict[str, float]] = None,
    use_cached_prices: bool = False,
) -> Dict[str, Any]:
    cfg = load_config()
    lookback = int(cfg["app"].get("lookback_days", 340))
    benchmark_sym = cfg["app"].get("benchmark_symbol", "XEQT.TO")
    weights = custom_weights or cfg["factor_weights"]
    thresholds = cfg["signal_thresholds"]
    risk_cfg = cfg["risk_management"]
    etf_list = cfg["etf_universe"]

    raw_dir = DATA_DIR / "raw" / "rbc_tfsa_etfs"
    factors_dir = DATA_DIR / "factors"
    signals_dir = DATA_DIR / "signals"
    news_dir = DATA_DIR / "news"
    backtest_dir = DATA_DIR / "backtest"
    for d in [raw_dir, factors_dir, signals_dir, news_dir, backtest_dir]:
        d.mkdir(parents=True, exist_ok=True)

    # 1. Fetch or load ETF daily OHLCV & yield metadata
    if use_cached_prices and list(raw_dir.glob("*.csv")):
        ohlcv_map = {p.stem: pd.read_csv(p) for p in raw_dir.glob("*.csv")}
        meta_path = raw_dir / "_etf_meta.json"
        etf_meta_map = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    else:
        ohlcv_map, etf_meta_map = fetch_etf_universe(etf_list, raw_dir, lookback_days=lookback)

    # 2. Fetch or load macro/ETF news
    news_path = news_dir / "etf_macro_news.json"
    if use_cached_prices and news_path.exists():
        n_doc = json.loads(news_path.read_text(encoding="utf-8"))
        items = n_doc.get("items", [])
        grouped: Dict[str, List[float]] = {}
        for n in items:
            if n.get("symbol") and n["symbol"] != "MACRO":
                grouped.setdefault(n["symbol"], []).append(float(n.get("sentiment_score", 0.0)))
        news_bundle = {
            "updated_at": n_doc.get("updated_at", ""),
            "macro_sentiment": n_doc.get("macro_sentiment", 0.0),
            "ticker_sentiment": {k: round(sum(v) / len(v), 4) for k, v in grouped.items()},
            "news": items,
        }
    else:
        news_bundle = update_etf_news(etf_list, news_dir)

    # 3. Compute 6-Pillar ETF Signals & Rotation Backtest
    res = run_tfsa_etf_signals(
        etf_list, ohlcv_map, etf_meta_map,
        news_bundle["ticker_sentiment"], news_bundle["macro_sentiment"],
        weights, thresholds, risk_cfg,
        benchmark_sym=benchmark_sym,
    )

    today_str = datetime.now().strftime("%Y-%m-%d")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    ft: pd.DataFrame = res["factor_table"]
    if not ft.empty:
        ft.to_csv(factors_dir / f"tfsa_etf_factors_{today_str}.csv", index=False)
        ft.to_csv(factors_dir / "tfsa_etf_factors_latest.csv", index=False)

    sigs = res["signals"]
    if sigs:
        flat_sigs = [
            {k: v for k, v in s.items() if k not in ("history", "pillar_z", "pillar_scores")}
            for s in sigs
        ]
        pd.DataFrame(flat_sigs).to_csv(signals_dir / f"tfsa_etf_signals_{today_str}.csv", index=False)
        pd.DataFrame(flat_sigs).to_csv(signals_dir / "tfsa_etf_signals_latest.csv", index=False)

    if res["backtest"]:
        (backtest_dir / "tfsa_rotation_backtest.json").write_text(
            json.dumps(res["backtest"], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    dashboard_state = {
        "updated_at": now_str,
        "trade_date": today_str,
        "currency": cfg["app"].get("currency", "CAD"),
        "benchmark_symbol": benchmark_sym,
        "factor_weights": weights,
        "regime": res["regime"],
        "macro_sentiment": news_bundle["macro_sentiment"],
        "signals": sigs,
        "backtest": res["backtest"],
        "news": news_bundle["news"],
    }

    (signals_dir / "dashboard_state.json").write_text(
        json.dumps(dashboard_state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return dashboard_state


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    state = run_full_pipeline(use_cached_prices=False)
    print(
        f"RBC TFSA Pipeline complete at {state['updated_at']}: "
        f"{len(state['signals'])} ETFs | Regime={state['regime'].get('code')} | News={len(state['news'])}"
    )
