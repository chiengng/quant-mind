"""Tests for capex/depreciation evidence diagnostics."""

import unittest
from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_capex_reinvestment import (
    assess_sec_capex_reinvestment,
)
from quantmind.preprocess.sec_edgar import SecFact


def fact(
    *,
    tag: str,
    value: str,
    unit: str = "USD",
    start: date | None = date(2024, 1, 1),
    end: date = date(2024, 12, 31),
    accession: str | None = "0001",
    cik: str = "0000000001",
):
    return SecFact(
        cik=cik,
        taxonomy="us-gaap",
        tag=tag,
        label=tag,
        value=Decimal(value),
        unit=unit,
        start=start,
        end=end,
        accession_number=accession,
        form="10-K",
        filed=date(2025, 2, 15),
        fiscal_year=2024,
        fiscal_period="FY",
        frame=None,
    )


class SecCapexReinvestmentTests(unittest.TestCase):
    def test_exact_context_pair_computes_ratio_and_preserves_facts(self):
        capex = fact(
            tag="PaymentsToAcquirePropertyPlantAndEquipment", value="-120"
        )
        depreciation = fact(
            tag="DepreciationDepletionAndAmortization", value="100"
        )
        result = assess_sec_capex_reinvestment((capex, depreciation))
        self.assertEqual(len(result.candidates), 1)
        candidate = result.candidates[0]
        self.assertEqual(candidate.absolute_capex, Decimal("120"))
        self.assertEqual(candidate.capex_to_depreciation_ratio, Decimal("1.2"))
        self.assertIs(candidate.capex_fact, capex)
        self.assertIs(candidate.depreciation_fact, depreciation)

    def test_different_contexts_units_issuers_or_accessions_do_not_pair(self):
        capex = fact(
            tag="PaymentsToAcquirePropertyPlantAndEquipment",
            value="-120",
        )
        mismatches = (
            fact(
                tag="DepreciationDepletionAndAmortization",
                value="100",
                unit="EUR",
            ),
            fact(
                tag="DepreciationDepletionAndAmortization",
                value="100",
                cik="0000000002",
            ),
            fact(
                tag="DepreciationDepletionAndAmortization",
                value="100",
                accession="0002",
            ),
            fact(
                tag="DepreciationDepletionAndAmortization",
                value="100",
                start=date(2024, 1, 2),
            ),
        )
        result = assess_sec_capex_reinvestment((capex, *mismatches))
        self.assertEqual(result.candidates, ())

    def test_conflicting_same_context_values_are_not_selected(self):
        capex = fact(
            tag="PaymentsToAcquirePropertyPlantAndEquipment",
            value="-120",
        )
        depreciation = fact(
            tag="DepreciationDepletionAndAmortization",
            value="100",
        )
        alternate = fact(
            tag="DepreciationDepletionAndAmortizationPropertyPlantAndEquipment",
            value="90",
        )
        result = assess_sec_capex_reinvestment((capex, depreciation, alternate))
        self.assertEqual(len(result.candidates), 2)
        self.assertTrue(
            all(item.status == "conflict" for item in result.candidates)
        )
        self.assertTrue(any("unresolved" in w for w in result.warnings))

    def test_alternate_depreciation_concepts_remain_unresolved_even_if_values_agree(self):
        capex = fact(
            tag="PaymentsToAcquirePropertyPlantAndEquipment",
            value="-120",
        )
        depreciation = fact(
            tag="DepreciationDepletionAndAmortization",
            value="100",
        )
        alternate = fact(
            tag="DepreciationDepletionAndAmortizationPropertyPlantAndEquipment",
            value="100",
        )
        result = assess_sec_capex_reinvestment((capex, depreciation, alternate))
        self.assertEqual(len(result.candidates), 2)
        self.assertTrue(
            all(item.status == "conflict" for item in result.candidates)
        )

    def test_nonpositive_depreciation_omits_ratio(self):
        capex = fact(
            tag="PaymentsToAcquirePropertyPlantAndEquipment",
            value="-120",
        )
        depreciation = fact(
            tag="DepreciationDepletionAndAmortization", value="0"
        )
        result = assess_sec_capex_reinvestment((capex, depreciation))
        self.assertIsNone(result.candidates[0].capex_to_depreciation_ratio)
        self.assertTrue(any("not positive" in w for w in result.warnings))

    def test_missing_accession_and_missing_counterpart_are_not_zero(self):
        capex = fact(
            tag="PaymentsToAcquirePropertyPlantAndEquipment",
            value="-120",
            accession=None,
        )
        result = assess_sec_capex_reinvestment((capex,))
        self.assertEqual(result.candidates, ())
        self.assertTrue(any("not zero" in w for w in result.warnings))


if __name__ == "__main__":
    unittest.main()
