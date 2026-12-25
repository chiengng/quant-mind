"""Tests for the evidence-linked Greenwald asset-value bridge."""

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import (
    GreenwaldAnalystAssumption,
    GreenwaldEvidenceReference,
)
from quantmind.knowledge.greenwald_asset_valuation import (
    GreenwaldAssetValueInput,
    build_greenwald_asset_value_bridge,
)


def _inputs():
    as_of = datetime(2026, 12, 20, tzinfo=timezone.utc)
    source = SourceRef(kind="manual", uri="research://asset-bridge")
    evidence = [
        GreenwaldEvidenceReference(
            evidence_id="sec:ppe",
            relationship="supports",
            interpretation="Reported property and equipment.",
        ),
        GreenwaldEvidenceReference(
            evidence_id="sec:cash",
            relationship="supports",
            interpretation="Reported cash and equivalents.",
        ),
        GreenwaldEvidenceReference(
            evidence_id="sec:liabilities",
            relationship="supports",
            interpretation="Reported total liabilities.",
        ),
        GreenwaldEvidenceReference(
            evidence_id="sec:preferred",
            relationship="supports",
            interpretation="Reported preferred claims.",
        ),
        GreenwaldEvidenceReference(
            evidence_id="sec:shares",
            relationship="supports",
            interpretation="Diluted weighted average shares.",
        ),
    ]
    assumptions = [
        GreenwaldAnalystAssumption(
            name="replacement-cost-uplift",
            value="35",
            unit="USD millions",
            rationale="Independent replacement-cost estimate.",
            as_of=as_of,
            source=source,
        )
    ]
    assets = [
        GreenwaldAssetValueInput(
            name="Property and equipment",
            reported_value=Decimal("100"),
            adjusted_value=Decimal("135"),
            adjustment_rationale="Independent replacement-cost estimate.",
            evidence_ids=["sec:ppe"],
            adjustment_assumption_name="replacement-cost-uplift",
        ),
        GreenwaldAssetValueInput(
            name="Cash",
            reported_value=Decimal("40"),
            adjusted_value=Decimal("40"),
            evidence_ids=["sec:cash"],
        ),
    ]
    common = {
        "as_of": as_of,
        "source": source,
        "company": "Example Co",
        "valuation_basis": "reproduction",
        "business_viability": "viable",
        "unit": "USD millions",
        "period": "FY2025",
        "assets": assets,
        "total_liabilities": Decimal("60"),
        "total_liabilities_evidence_ids": ["sec:liabilities"],
        "preferred_claims": Decimal("5"),
        "preferred_claims_evidence_ids": ["sec:preferred"],
        "diluted_shares": Decimal("10"),
        "diluted_shares_unit": "million shares",
        "diluted_shares_evidence_ids": ["sec:shares"],
        "evidence": evidence,
        "assumptions": assumptions,
        "unresolved_comparison_ids": ["comparison:liabilities"],
    }
    return common


class GreenwaldAssetValueBridgeTests(unittest.TestCase):
    def test_asset_input_rejects_blank_names_and_lineage(self):
        base = {
            "name": "Cash",
            "reported_value": Decimal("40"),
            "adjusted_value": Decimal("40"),
            "evidence_ids": ["sec:cash"],
        }
        cases = [
            ("name", "  ", "asset input name must not be blank"),
            (
                "evidence_ids",
                ["  "],
                "asset evidence_ids must not contain blank",
            ),
            (
                "adjustment_assumption_name",
                "  ",
                "asset adjustment assumption name must not be blank",
            ),
        ]
        for field_name, value, message in cases:
            with self.subTest(field_name=field_name):
                with self.assertRaisesRegex(ValueError, message):
                    GreenwaldAssetValueInput(**{**base, field_name: value})

    def test_adjusted_asset_rejects_blank_assumption_binding(self):
        with self.assertRaisesRegex(
            ValueError, "asset adjustment assumption name must not be blank"
        ):
            GreenwaldAssetValueInput(
                name="Property and equipment",
                reported_value=Decimal("100"),
                adjusted_value=Decimal("135"),
                adjustment_rationale="Independent estimate.",
                evidence_ids=["sec:ppe"],
                adjustment_assumption_name="  ",
            )

    def test_builds_nav_and_preserves_lineage(self):
        bridge = build_greenwald_asset_value_bridge(**_inputs())
        self.assertEqual(bridge.valuation.adjusted_asset_value, Decimal("175"))
        self.assertEqual(bridge.valuation.net_asset_value, Decimal("110"))
        self.assertEqual(bridge.valuation.value_per_share, Decimal("11"))
        self.assertEqual(bridge.diluted_shares_unit, "million shares")
        self.assertEqual(bridge.period, "FY2025")
        self.assertEqual(bridge.asset_inputs, _inputs()["assets"])
        self.assertEqual(
            bridge.evidence_ids,
            [
                "sec:ppe",
                "sec:cash",
                "sec:liabilities",
                "sec:preferred",
                "sec:shares",
            ],
        )
        self.assertEqual(bridge.assumption_names, ["replacement-cost-uplift"])
        self.assertEqual(
            bridge.unresolved_comparison_ids, ["comparison:liabilities"]
        )
        restored = type(bridge).model_validate_json(bridge.model_dump_json())
        self.assertEqual(restored, bridge)
        self.assertEqual(restored.diluted_shares_unit, "million shares")

    def test_serialized_bridge_rejects_blank_lineage_values(self):
        bridge = build_greenwald_asset_value_bridge(**_inputs())
        for field_name in (
            "evidence_ids",
            "assumption_names",
            "unresolved_comparison_ids",
        ):
            with self.subTest(field_name=field_name):
                payload = bridge.model_dump()
                payload[field_name] = list(payload[field_name]) + ["  "]
                with self.assertRaisesRegex(
                    ValueError, f"{field_name} must not contain blank values"
                ):
                    type(bridge).model_validate(payload)

    def test_adjusted_asset_values_require_per_asset_input_lineage(self):
        bridge = build_greenwald_asset_value_bridge(**_inputs())
        payload = bridge.model_dump()
        payload["asset_inputs"] = []
        with self.assertRaisesRegex(
            ValueError, "adjusted asset values require per-asset input lineage"
        ):
            type(bridge).model_validate(payload)

    def test_asset_input_lineage_must_match_nested_valuation(self):
        bridge = build_greenwald_asset_value_bridge(**_inputs())
        payload = bridge.model_dump()
        payload["asset_inputs"][0]["evidence_ids"] = ["not-in-bridge"]
        with self.assertRaisesRegex(
            ValueError, "asset input evidence IDs must be included"
        ):
            type(bridge).model_validate(payload)

        payload = bridge.model_dump()
        payload["asset_inputs"][0]["adjusted_value"] = Decimal("136")
        with self.assertRaisesRegex(
            ValueError, "asset_inputs must match the nested valuation"
        ):
            type(bridge).model_validate(payload)

    def test_bridge_units_must_match_nested_valuation(self):
        bridge = build_greenwald_asset_value_bridge(**_inputs())
        payload = bridge.model_dump()
        payload["unit"] = "USD thousands"
        with self.assertRaisesRegex(ValueError, "must match the nested"):
            type(bridge).model_validate(payload)
        payload = bridge.model_dump()
        payload["diluted_shares_unit"] = "shares"
        with self.assertRaisesRegex(ValueError, "must match the nested"):
            type(bridge).model_validate(payload)

    def test_bridge_period_must_match_nested_valuation(self):
        bridge = build_greenwald_asset_value_bridge(**_inputs())
        payload = bridge.model_dump()
        payload["period"] = "FY2024"
        with self.assertRaisesRegex(ValueError, "bridge period must match"):
            type(bridge).model_validate(payload)
        payload = bridge.model_dump()
        payload["valuation"]["period"] = "FY2024"
        with self.assertRaisesRegex(ValueError, "bridge period must match"):
            type(bridge).model_validate(payload)

    def test_rejects_contradictory_asset_evidence(self):
        inputs = _inputs()
        inputs["evidence"] = [
            item.model_copy(update={"relationship": "contradicts"})
            if item.evidence_id == "sec:ppe"
            else item
            for item in inputs["evidence"]
        ]
        with self.assertRaisesRegex(ValueError, "contradicting evidence"):
            build_greenwald_asset_value_bridge(**inputs)

    def test_requires_supporting_asset_evidence(self):
        inputs = _inputs()
        inputs["evidence"] = [
            item.model_copy(update={"relationship": "context"})
            if item.evidence_id == "sec:ppe"
            else item
            for item in inputs["evidence"]
        ]
        with self.assertRaisesRegex(ValueError, "supporting evidence"):
            build_greenwald_asset_value_bridge(**inputs)

    def test_rejects_duplicate_asset_names(self):
        inputs = _inputs()
        inputs["assets"] = [
            inputs["assets"][0],
            inputs["assets"][1].model_copy(
                update={"name": "Property and equipment"}
            ),
        ]
        with self.assertRaisesRegex(ValueError, "asset names must be unique"):
            build_greenwald_asset_value_bridge(**inputs)

    def test_rejects_adjustment_assumption_cutoff_mismatch(self):
        inputs = _inputs()
        inputs["assumptions"] = [
            inputs["assumptions"][0].model_copy(
                update={"as_of": datetime(2026, 12, 19, tzinfo=timezone.utc)}
            )
        ]
        with self.assertRaisesRegex(ValueError, "must match valuation cutoff"):
            build_greenwald_asset_value_bridge(**inputs)

    def test_rejects_adjustment_assumption_mismatch(self):
        inputs = _inputs()
        inputs["assumptions"] = [
            inputs["assumptions"][0].model_copy(update={"value": "30"})
        ]
        with self.assertRaisesRegex(ValueError, "does not match"):
            build_greenwald_asset_value_bridge(**inputs)

    def test_rejects_missing_or_unattached_asset_evidence(self):
        inputs = _inputs()
        inputs["assets"] = [
            inputs["assets"][0].model_copy(
                update={"evidence_ids": ["missing"]}
            ),
            inputs["assets"][1],
        ]
        with self.assertRaisesRegex(ValueError, "unattached evidence"):
            build_greenwald_asset_value_bridge(**inputs)

    def test_requires_assumption_for_changed_asset_value(self):
        with self.assertRaisesRegex(ValueError, "adjustment_assumption_name"):
            GreenwaldAssetValueInput(
                name="Inventory",
                reported_value=Decimal("20"),
                adjusted_value=Decimal("15"),
                adjustment_rationale="Conservative liquidation haircut.",
                evidence_ids=["sec:inventory"],
            )

    def test_requires_asset_adjustment_assumption_unit(self):
        inputs = _inputs()
        inputs["assumptions"] = [
            inputs["assumptions"][0].model_copy(update={"unit": None})
        ]
        with self.assertRaisesRegex(ValueError, "must use unit"):
            build_greenwald_asset_value_bridge(**inputs)

    def test_rejects_asset_adjustment_assumption_unit_mismatch(self):
        inputs = _inputs()
        inputs["assumptions"] = [
            inputs["assumptions"][0].model_copy(
                update={"unit": "USD thousands"}
            )
        ]
        with self.assertRaisesRegex(ValueError, "must use unit"):
            build_greenwald_asset_value_bridge(**inputs)

    def test_requires_matching_diluted_share_scale(self):
        inputs = _inputs()
        inputs["diluted_shares_unit"] = "shares"
        with self.assertRaisesRegex(ValueError, "diluted_shares_unit must be"):
            build_greenwald_asset_value_bridge(**inputs)

    def test_accepts_unscaled_currency_with_individual_shares(self):
        inputs = _inputs()
        inputs["unit"] = "USD"
        inputs["diluted_shares_unit"] = "shares"
        inputs["assumptions"] = [
            inputs["assumptions"][0].model_copy(update={"unit": "usd"})
        ]
        bridge = build_greenwald_asset_value_bridge(**inputs)
        self.assertEqual(bridge.valuation.value_per_share, Decimal("11"))

    def test_requires_evidence_for_zero_preferred_claims(self):
        inputs = _inputs()
        inputs["preferred_claims"] = Decimal("0")
        inputs["preferred_claims_evidence_ids"] = []
        with self.assertRaisesRegex(ValueError, "preferred_claims requires"):
            build_greenwald_asset_value_bridge(**inputs)

    def test_requires_evidence_for_liabilities_and_shares(self):
        inputs = _inputs()
        inputs["diluted_shares_evidence_ids"] = []
        with self.assertRaisesRegex(ValueError, "diluted_shares requires"):
            build_greenwald_asset_value_bridge(**inputs)


if __name__ == "__main__":
    unittest.main()
