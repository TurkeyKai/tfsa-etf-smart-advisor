"""Unit tests for TFSA ETF Smart Advisor (21 TSX ETFs, 4 scenarios, bilingual warm UI)."""

from __future__ import annotations

import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from lm_studio_advisor import build_scenario_plan, generate_tfsa_advisor_memo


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

    def test_scenario_plan_allocates_full_budget_across_all_modes(self) -> None:
        for mode in ("family", "student", "dividend", "quant"):
            plan = build_scenario_plan(self.state, scenario=mode, budget_cad=7000.0)
            self.assertEqual(len(plan["allocations"]), 4)
            self.assertAlmostEqual(sum(a["cad_amount"] for a in plan["allocations"]), 7000.0, delta=1.0)
            self.assertIn("withholding tax", plan["tfsa_tax_note"].lower())

    def test_lm_studio_tfsa_advisor_live_mocked(self) -> None:
        plan = build_scenario_plan(self.state, scenario="dividend", budget_cad=7000.0)
        fake = {
            "model": "qwen2.5-7b",
            "choices": [{"message": {"content": "Canadian dividend ETFs XEI.TO and XDIV.TO enjoy 0% TFSA tax drag."}}],
        }

        class _Resp(io.BytesIO):
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass

        with patch("urllib.request.urlopen", return_value=_Resp(json.dumps(fake).encode("utf-8"))):
            res = generate_tfsa_advisor_memo(plan)
        self.assertEqual(res["mode"], "lm_studio_live")
        self.assertIn("XEI.TO", res["memo"])

    def test_lm_studio_tfsa_advisor_offline_fallback(self) -> None:
        plan = build_scenario_plan(self.state, scenario="family", budget_cad=10000.0)
        with patch("urllib.request.urlopen", side_effect=OSError("LM Studio offline")):
            res = generate_tfsa_advisor_memo(plan)
        self.assertEqual(res["mode"], "offline_deterministic_fallback")
        self.assertIn("XBAL.TO", res["memo"])
        self.assertIn("10,000", res["memo"])


if __name__ == "__main__":
    unittest.main()
