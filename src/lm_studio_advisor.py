"""Zero-dependency local LM Studio TFSA ETF Advisor & Tax-Drag Copilot.

Reads the precomputed 21-ETF TSX snapshot (`docs/dashboard_state.json`), builds a
deterministic CAD allocation plan across the 4 life scenarios (`family`, `student`,
`dividend`, `quant`), flags US-equity 15% dividend withholding-tax awareness inside
a Canadian TFSA, and optionally queries local LM Studio (`http://localhost:1234/v1`)
with graceful offline fallback.
"""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

DEFAULT_LM_STUDIO_URL = "http://localhost:1234/v1"
DEFAULT_MODEL = "local-model"
ROOT_DIR = Path(__file__).resolve().parent.parent

SCENARIO_PRESETS: Dict[str, List[tuple[str, float]]] = {
    "family": [("XBAL.TO", 0.45), ("XDIV.TO", 0.25), ("XBB.TO", 0.20), ("CMR.TO", 0.10)],
    "student": [("XEQT.TO", 0.55), ("XUS.TO", 0.20), ("XIC.TO", 0.15), ("XSB.TO", 0.10)],
    "dividend": [("XEI.TO", 0.35), ("XDIV.TO", 0.35), ("XRE.TO", 0.15), ("XCB.TO", 0.15)],
}


def build_scenario_plan(
    dashboard_state: Dict[str, Any],
    scenario: str = "student",
    budget_cad: float = 7000.0,
) -> Dict[str, Any]:
    """Compute exact CAD allocation weights and tax-drag notes for a Canadian TFSA scenario."""
    if budget_cad <= 0:
        raise ValueError("budget_cad must be positive")
    signals = dashboard_state.get("signals", [])
    by_sym = {s["symbol"]: s for s in signals}

    if scenario == "quant":
        ranked = sorted(signals, key=lambda s: float(s.get("alpha_score", 0.0)), reverse=True)[:4]
        picks = [(s["symbol"], 0.25) for s in ranked]
    elif scenario in SCENARIO_PRESETS:
        picks = SCENARIO_PRESETS[scenario]
    else:
        raise ValueError(f"Unknown scenario: {scenario}")

    allocations = []
    us_equity_weight = 0.0
    for sym, weight in picks:
        sig = by_sym.get(sym, {})
        dollars = round(budget_cad * weight, 2)
        if sym in ("XUS.TO", "XQQ.TO", "XSP.TO", "XEQT.TO", "XGRO.TO", "XBAL.TO"):
            us_equity_weight += weight * (1.0 if sym in ("XUS.TO", "XQQ.TO", "XSP.TO") else 0.45)
        allocations.append({
            "symbol": sym,
            "weight_pct": round(weight * 100.0, 1),
            "cad_amount": dollars,
            "alpha_score": sig.get("alpha_score"),
            "action": sig.get("action", "HOLD"),
        })

    return {
        "scenario": scenario,
        "budget_cad": round(budget_cad, 2),
        "regime": dashboard_state.get("regime", {}).get("code", "NEUTRAL"),
        "estimated_us_equity_exposure_pct": round(us_equity_weight * 100.0, 1),
        "tfsa_tax_note": (
            "Canadian TSX dividends (XDIV/XEI/XIC) incur 0% withholding tax inside a TFSA; "
            "US-listed dividend streams inside Canadian-domiciled ETFs carry an unrecoverable 15% US withholding tax (~0.20%-0.30%/yr drag)."
        ),
        "allocations": allocations,
    }


def generate_tfsa_advisor_memo(
    plan: Dict[str, Any],
    base_url: str = DEFAULT_LM_STUDIO_URL,
    model: str = DEFAULT_MODEL,
    timeout: float = 12.0,
) -> Dict[str, Any]:
    """Query local LM Studio for a bilingual TFSA ETF explanation with deterministic offline fallback."""
    picks_str = ", ".join(f"{a['symbol']} ({a['weight_pct']:.0f}% / C${a['cad_amount']:,.0f})" for a in plan["allocations"])
    fallback = (
        f"[Deterministic Canadian TFSA Plan — Scenario: {plan['scenario'].upper()} | Budget: C${plan['budget_cad']:,.0f}]\n"
        f"- Suggested Allocation: {picks_str}.\n"
        f"- Macro Regime: {plan['regime']} | Estimated US Equity Sleeve: {plan['estimated_us_equity_exposure_pct']:.1f}%.\n"
        f"- TFSA Tax-Drag Check: {plan['tfsa_tax_note']}"
    )
    endpoint = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.25,
        "max_tokens": 420,
        "messages": [
            {
                "role": "system",
                "content": "You are a friendly Canadian ETF & TFSA educator explaining allocations clearly to family and students.",
            },
            {
                "role": "user",
                "content": f"Explain this CAD TFSA allocation plan in 3 concise, jargon-free bullets: {json.dumps(plan)}",
            },
        ],
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
        content = parsed["choices"][0]["message"]["content"].strip()
        if not content:
            raise ValueError("Empty response from LM Studio")
        return {
            "mode": "lm_studio_live",
            "endpoint": endpoint,
            "model": parsed.get("model", model),
            "memo": content,
        }
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError, OSError) as exc:
        return {
            "mode": "offline_deterministic_fallback",
            "endpoint": endpoint,
            "model": model,
            "fallback_reason": str(exc),
            "memo": fallback,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="Local LM Studio TFSA ETF Smart Advisor CLI")
    parser.add_argument("--scenario", choices=["family", "student", "dividend", "quant"], default="student")
    parser.add_argument("--budget", type=float, default=7000.0)
    parser.add_argument("--lm-studio", action="store_true")
    parser.add_argument("--lm-studio-url", default=DEFAULT_LM_STUDIO_URL)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()

    state = json.loads((ROOT_DIR / "docs" / "dashboard_state.json").read_text(encoding="utf-8"))
    plan = build_scenario_plan(state, scenario=args.scenario, budget_cad=args.budget)
    if args.lm_studio:
        res = generate_tfsa_advisor_memo(plan, base_url=args.lm_studio_url, model=args.model)
        print(f"=== TFSA Copilot ({res['mode']}) ===\n{res['memo']}")
    else:
        res = generate_tfsa_advisor_memo(plan, base_url="http://127.0.0.1:9", timeout=0.05)
        print(res["memo"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
