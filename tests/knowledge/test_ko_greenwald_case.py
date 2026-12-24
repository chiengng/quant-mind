"""Tests for the evidence-linked Coca-Cola Greenwald case."""

import unittest
from decimal import Decimal

from quantmind.knowledge.ko_greenwald_case import build_ko_greenwald_case

D = Decimal


class TestKoGreenwaldCase(unittest.TestCase):
    def test_case_uses_shared_greenwald_contracts(self):
        case = build_ko_greenwald_case()
        self.assertEqual(
            case.normalization.metrics[0].normalized_value, D("15.337")
        )
        self.assertEqual(
            case.earnings_power.valuation.normalized_operating_earnings,
            D("15.337"),
        )
        self.assertEqual(
            case.normalization.metrics[0].reported_period, "FY2025"
        )
        self.assertEqual(case.earnings_power.valuation.net_debt, D("4.314"))
        self.assertEqual(
            case.earnings_power.valuation.diluted_shares, D("4.313")
        )
        self.assertEqual(
            case.earnings_power.normalized_metric,
            case.normalization.metrics[0],
        )
        source_register = dict(case.source_register)
        self.assertIn("sec:fy2025-operating-income", source_register)
        self.assertIn("sec:9m2026-operating-income", source_register)
        self.assertNotEqual(
            source_register["sec:fy2025-operating-income"],
            source_register["sec:9m2026-operating-income"],
        )

    def test_epv_bridge_preserves_evidence_and_assumption_lineage(self):
        case = build_ko_greenwald_case()
        bridge = case.earnings_power
        self.assertIn("sec:fy2025-operating-income", bridge.evidence_ids)
        self.assertIn("sec:9m2026-operating-income", bridge.evidence_ids)
        self.assertIn("sec:9m2025-operating-income", bridge.evidence_ids)
        self.assertEqual(
            bridge.assumption_bindings["maintenance_capex_after_tax"],
            "maintenance-capex-after-tax",
        )
        self.assertGreater(bridge.valuation.value_per_share, D("0"))

    def test_partial_reproduction_bridge_reconciles(self):
        case = build_ko_greenwald_case()
        bridge = case.partial_reproduction
        self.assertEqual(
            bridge.valuation.adjusted_asset_value, D("81.6246")
        )
        self.assertEqual(bridge.valuation.total_liabilities, D("68.417"))
        self.assertEqual(bridge.valuation.net_asset_value, D("13.2076"))
        self.assertIn("ppe-replacement-uplift", bridge.assumption_names)
        self.assertIn("brand-investment-proxy", bridge.assumption_names)
        self.assertEqual(len(bridge.asset_inputs), len(bridge.valuation.assets))

    def test_case_does_not_claim_a_complete_franchise_appraisal(self):
        case = build_ko_greenwald_case()
        self.assertNotIn(
            "franchise_value",
            case.earnings_power.model_dump(),
        )
        self.assertIn(
            "derived:total-liabilities",
            case.partial_reproduction.evidence_ids,
        )


if __name__ == "__main__":
    unittest.main()
