"""Unit tests for TFSA ETF Smart Advisor (21 TSX ETFs, 4 scenarios, bilingual warm UI)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestTFSAETFSmartAdvisor(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.state = json.loads((ROOT / "docs" / "dashboard_state.json").read_text(encoding="utf-8"))
        cls.html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")

    def test_universe_contains_21_tsx_etfs(self) -> None:
        signals = self.state["signals"]
        self.assertEqual(len(signals), 21)
        tickers = [s["symbol"] for s in signals]
        self.assertEqual(len(set(tickers)), 21)

    def test_each_etf_signal_has_required_fields(self) -> None:
        for s in self.state["signals"]:
            self.assertIn("symbol", s)
            self.assertIn("alpha_score", s)
            self.assertIn("composite_z", s)
            self.assertIn("action", s)
            self.assertIsNotNone(s["alpha_score"])

    def test_backtest_and_macro_regime_sections_present(self) -> None:
        self.assertIn("backtest", self.state)
        self.assertIn("regime", self.state)
        self.assertIsInstance(self.state["backtest"], dict)
        self.assertIsInstance(self.state["regime"], dict)

    def test_all_four_life_scenarios_exist_in_web_app(self) -> None:
        for key in ("family", "student", "dividend", "quant"):
            self.assertIn(key, self.html, f"Missing scenario preset: {key}")

    def test_web_app_uses_warm_editorial_palette(self) -> None:
        self.assertTrue(
            "#fdfaf5" in self.html.lower() or "#fff4e6" in self.html.lower() or "#c2410c" in self.html.lower()
        )

    def test_config_universe_yaml_exists_and_non_empty(self) -> None:
        cfg = ROOT / "config" / "universe.yaml"
        self.assertTrue(cfg.exists())
        self.assertGreater(len(cfg.read_text(encoding="utf-8")), 100)


if __name__ == "__main__":
    unittest.main()
