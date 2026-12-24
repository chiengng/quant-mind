import unittest
from decimal import Decimal as D

from quantmind.knowledge.ko_greenwald_case import (
    Inputs,
    earnings_power_value,
    net_debt_adjustment,
    reproduction_cost,
    sensitivity,
    valuation,
)


class TestKoGreenwaldCase(unittest.TestCase):
    def test_debt_includes_loans_and_notes_payable(self):
        self.assertEqual(
            net_debt_adjustment(Inputs()), D("37.305") - D("41.619")
        )

    def test_maintenance_capex_is_explicitly_deducted(self):
        i = Inputs()
        result = earnings_power_value(i)
        self.assertGreater(result["maintenance_capex_bn"], D("0"))
        self.assertLess(
            result["epv_per_share"],
            (
                result["normalized_nopat_bn"] / i.capitalization_rate
                + net_debt_adjustment(i)
            )
            / i.shares_outstanding_bn,
        )

    def test_reproduction_bridge_exposes_unpriced_network(self):
        result = reproduction_cost(Inputs())
        self.assertGreater(result["brand_investment_proxy_bn"], D("0"))
        self.assertGreater(result["ppe_replacement_cost_bn"], D("0"))
        # This proxy intentionally does not claim a bottler-network appraisal.
        self.assertIn("equity_reproduction_value_bn", result)

    def test_sensitivity_has_all_combinations(self):
        self.assertEqual(len(sensitivity(Inputs())), 9)

    def test_valuation_reconciles_franchise_residual(self):
        result = valuation(Inputs())
        self.assertEqual(
            result["franchise_residual_per_share"],
            result["epv_epv_per_share"]
            - result["reproduction_reproduction_value_per_share"],
        )


if __name__ == "__main__":
    unittest.main()
