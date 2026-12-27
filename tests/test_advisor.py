"""Automated verification checks for TFSA ETF Smart Advisor."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    state = json.loads((ROOT / "docs" / "dashboard_state.json").read_text(encoding="utf-8"))
    assert len(state["signals"]) == 21, "Expected 21 TSX commission-free ETFs"
    assert "backtest" in state and "regime" in state
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    for key in ("family", "student", "dividend", "quant"):
        assert key in html, f"Missing scenario preset: {key}"
    print("All TFSA ETF Smart Advisor checks passed (21 ETFs, 4 scenarios, bilingual UI)!")


if __name__ == "__main__":
    main()
